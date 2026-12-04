"""Additional Employee Management System workflows.

Every query uses bound parameters. Audit and payroll changes share an InnoDB transaction.
The salary proration is a configurable educational example, NOT definitive legal dues.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
import json

import mysql.connector
from flask import abort, flash, redirect, render_template, request, session, url_for

from backend.salary_calculations import cash, month_bounds, prorate, date_span


def form_date(value):
    return date.fromisoformat(value)


def positive_id(value):
    num = int(value)
    if num <= 0:
        raise ValueError('Invalid ID')
    return num


def register_feature_routes(app, database, login_required, visible_factory_id, permitted_factory, log_action):
    def require_role(*roles):
        if session.get('user_role') not in roles:
            abort(403)

    def fetch(query, params=(), one=False):
        with database() as conn:
            cur = conn.cursor(dictionary=True)
            cur.execute(query, params)
            result = cur.fetchone() if one else cur.fetchall()
            cur.close()
        return result

    def factories():
        fid = visible_factory_id()
        return fetch('SELECT factory_id,factory_name FROM factories WHERE is_active=1 '
                     + ('AND factory_id=%s ' if fid else '') + 'ORDER BY factory_name',
                     (fid,) if fid else ())

    def supervisor_department():
        if session.get('user_role') != 'SUPERVISOR':
            return None
        worker_id = session.get('worker_id')
        if not worker_id:
            abort(403)
        w = fetch('SELECT department_id,factory_id FROM workers WHERE worker_id=%s AND employment_status="ACTIVE"',
                  (worker_id,), True)
        if not w or w['factory_id'] != session.get('factory_id'):
            abort(403)
        return w['department_id']

    def worker_view_scope():
        fid = visible_factory_id()
        dept = supervisor_department()
        conditions, params = [], []
        if fid is not None:
            conditions.append('w.factory_id=%s'); params.append(fid)
        if dept is not None:
            conditions.append('w.department_id=%s'); params.append(dept)
        return (' WHERE ' + ' AND '.join(conditions) if conditions else ''), tuple(params)

    def worker_options(active_only=False):
        fid = visible_factory_id()
        dept = supervisor_department()
        where = ' WHERE employment_status="ACTIVE" ' if active_only else ' WHERE 1=1 '
        params = []
        if fid is not None:
            where += ' AND factory_id=%s '; params.append(fid)
        if dept is not None:
            where += ' AND department_id=%s '; params.append(dept)
        return fetch('SELECT worker_id,worker_code,full_name,factory_id,joining_date,employment_status '
                     'FROM workers' + where + ' ORDER BY full_name', tuple(params))

    def scoped_worker(cur, worker_id, for_update=False):
        cur.execute('SELECT * FROM workers WHERE worker_id=%s' + (' FOR UPDATE' if for_update else ''), (worker_id,))
        worker = cur.fetchone()
        if not worker:
            abort(404)
        if not permitted_factory(worker['factory_id']):
            abort(403)
        dept = supervisor_department()
        if dept is not None and worker['department_id'] != dept:
            abort(403)
        return worker

    def notify_error(exc, endpoint):
        flash(str(exc) if isinstance(exc, ValueError) else 'Database rule prevented this action. Check duplicates and relationships.', 'error')
        return redirect(url_for(endpoint))

    def changed_payroll_exists(cur, worker_id, day):
        cur.execute('''SELECT COUNT(*) AS n FROM payroll_records pr
          JOIN payroll_periods pp ON pp.period_id=pr.period_id
          WHERE pr.worker_id=%s AND pr.record_status<>'DRAFT'
          AND %s BETWEEN pp.month_start AND pp.month_end''', (worker_id, day))
        return cur.fetchone()['n'] > 0

    def build_salary(cur, worker, month, exit_row=None):
        start, end = month_bounds(month)
        service_start = max(start, worker['joining_date'])
        if exit_row:
            last_day = exit_row['last_working_day']
        else:
            cur.execute('SELECT last_working_day FROM employee_exits WHERE worker_id=%s', (worker['worker_id'],))
            pending_exit = cur.fetchone()
            if pending_exit and start <= pending_exit['last_working_day'] <= end:
                raise ValueError('Use Final Settlement for workers exiting during this month')
            last_day = pending_exit['last_working_day'] if pending_exit else None
        service_end = min(end, last_day or end)
        if service_start > service_end:
            raise ValueError('Employee has no service days during the selected month')
        cur.execute('''SELECT gv.basic_salary, gv.house_allowance, gv.medical_allowance,
             gv.transport_allowance, gv.food_allowance, g.factory_id,
             gv.effective_from AS grade_start, gv.effective_to AS grade_end,
             a.effective_from AS assignment_start, a.effective_to AS assignment_end
             FROM worker_salary_assignments a
             JOIN salary_grade_versions gv ON gv.grade_version_id=a.grade_version_id
             JOIN salary_grades g ON g.grade_id=gv.grade_id
             WHERE a.worker_id=%s AND a.effective_from <= %s
               AND (a.effective_to IS NULL OR a.effective_to >= %s)
               AND gv.effective_from <= %s
               AND (gv.effective_to IS NULL OR gv.effective_to >= %s)
             ORDER BY a.effective_from DESC LIMIT 1''',
             (worker['worker_id'], service_start, service_end, service_start, service_end))
        salary = cur.fetchone()
        if not salary:
            raise ValueError('No salary grade covers this full service period. Assign a salary grade first.')
        if salary['factory_id'] != worker['factory_id']:
            raise ValueError('Salary grade belongs to a different factory')
        cur.execute('''SELECT proration_method,overtime_hourly_rate,effective_from
             FROM payroll_policies WHERE factory_id=%s AND effective_from<=%s AND is_active=1
             ORDER BY effective_from DESC LIMIT 1''', (worker['factory_id'],service_start))
        policy = cur.fetchone()
        if not policy:
            raise ValueError('No payroll policy configured. Add one on Salary Setup page.')
        cur.execute('''SELECT work_date,attendance_status FROM attendance
            WHERE worker_id=%s AND work_date BETWEEN %s AND %s''',
            (worker['worker_id'], service_start, service_end))
        absences={}
        for row in cur.fetchall():
            if row['attendance_status'] in ('ABSENT','HALF_DAY'):
                absences[row['work_date']] = Decimal('1') if row['attendance_status']=='ABSENT' else Decimal('0.5')
        cur.execute('''SELECT l.starts_on,l.ends_on FROM leave_requests l
            JOIN leave_types t ON t.leave_type_id=l.leave_type_id
            WHERE l.worker_id=%s AND l.approval_status='APPROVED' AND t.is_paid=0
            AND l.starts_on <= %s AND l.ends_on >= %s''',
            (worker['worker_id'], service_end, service_start))
        for leave in cur.fetchall():
            for day in date_span(max(leave['starts_on'], service_start), min(leave['ends_on'], service_end)):
                absences[day] = Decimal('1')
        cur.execute('''SELECT COALESCE(SUM(approved_minutes),0) AS minutes
            FROM overtime_requests WHERE worker_id=%s AND approval_status='APPROVED'
            AND started_at >= %s AND ended_at < %s''',
            (worker['worker_id'], datetime.combine(service_start,datetime.min.time()),
             datetime.combine(service_end+timedelta(days=1),datetime.min.time())))
        ot_min = int(cur.fetchone()['minutes'])
        extras=[]
        if exit_row:
            cur.execute('SELECT item_type,item_code,description,amount FROM settlement_adjustments '
                        'WHERE exit_id=%s ORDER BY adjustment_id', (exit_row['exit_id'],))
            extras=cur.fetchall()
        result=prorate({
            'BASIC':salary['basic_salary'], 'HOUSE':salary['house_allowance'],
            'MEDICAL':salary['medical_allowance'], 'TRANSPORT':salary['transport_allowance'],
            'FOOD':salary['food_allowance']},
            start,worker['joining_date'],last_day,policy['proration_method'],
            absences,ot_min,policy['overtime_hourly_rate'],extras)
        result['worker']=worker
        result['ot_minutes']=ot_min
        result['policy_effective_from']=policy['effective_from']
        result['monthly_gross']=cash(sum([salary[x] for x in ['basic_salary','house_allowance','medical_allowance','transport_allowance','food_allowance']]))
        result['warning']='Unrecorded days are assumed payable. HR must review attendance, paid leave, legal benefits and deductions before finalization.'
        return result

    def persist_payroll(cur, worker, result, kind):
        month_start, month_end=result['month_start'],result['month_end']
        cur.execute('''INSERT INTO payroll_periods(factory_id,month_start,month_end)
                       VALUES(%s,%s,%s)
                       ON DUPLICATE KEY UPDATE period_id=LAST_INSERT_ID(period_id)''',
                    (worker['factory_id'],month_start,month_end))
        period_id=cur.lastrowid
        cur.execute('''SELECT payroll_id,record_status FROM payroll_records
            WHERE period_id=%s AND worker_id=%s FOR UPDATE''', (period_id,worker['worker_id']))
        existing=cur.fetchone()
        if existing and existing['record_status']!='DRAFT':
            raise ValueError('A finalized or paid payroll exists for this worker and month. Cannot pay twice.')
        snap={k:str(v) for k,v in result.items() if k in
              ('service_start','service_end','service_days','unpaid_days','payable_days',
               'denominator','policy','monthly_gross','ot_minutes','policy_effective_from')}
        if existing:
            payroll_id=existing['payroll_id']
            cur.execute('DELETE FROM payroll_items WHERE payroll_id=%s',(payroll_id,))
            cur.execute('''UPDATE payroll_records SET gross_amount=%s,deduction_amount=%s,
              net_amount=%s,record_type=%s,record_status='DRAFT',policy_snapshot=%s
              WHERE payroll_id=%s''',
              (result['gross'],result['deductions'],result['net'],kind,json.dumps(snap),payroll_id))
        else:
            cur.execute('''INSERT INTO payroll_records
              (period_id,worker_id,gross_amount,deduction_amount,net_amount,record_type,policy_snapshot)
              VALUES(%s,%s,%s,%s,%s,%s,%s)''',
              (period_id,worker['worker_id'],result['gross'],result['deductions'],result['net'],kind,json.dumps(snap)))
            payroll_id=cur.lastrowid
        for item in result['items']:
            cur.execute('''INSERT INTO payroll_items
               (payroll_id,item_type,item_code,amount,explanation) VALUES(%s,%s,%s,%s,%s)''',
               (payroll_id,item['type'],item['code'],item['amount'],item['description']))
        return payroll_id

    @app.route('/salary',methods=['GET','POST'])
    @login_required
    def salary_setup():
        require_role('ADMIN','HR','ACCOUNTS')
        if request.method=='POST':
            require_role('ADMIN','HR')
            try:
                action=request.form.get('action')
                with database() as conn:
                    c=conn.cursor(dictionary=True)
                    if action=='grade':
                        fid=positive_id(request.form['factory_id'])
                        if not permitted_factory(fid): abort(403)
                        c.execute('INSERT INTO salary_grades(factory_id,grade_code,grade_name) VALUES(%s,%s,%s)',
                                  (fid,request.form['grade_code'].strip(),request.form['grade_name'].strip()))
                        log_action(c,'CREATE','salary_grades',c.lastrowid,{'grade':request.form['grade_code']})
                    elif action=='version':
                        grade=positive_id(request.form['grade_id'])
                        c.execute('SELECT factory_id FROM salary_grades WHERE grade_id=%s',(grade,))
                        gr=c.fetchone()
                        if not gr: abort(404)
                        if not permitted_factory(gr['factory_id']): abort(403)
                        values=[cash(request.form[x]) for x in ('basic_salary','house_allowance','medical_allowance','transport_allowance','food_allowance')]
                        if any(x<0 for x in values): raise ValueError('Salary components cannot be negative')
                        c.execute('''INSERT INTO salary_grade_versions
                           (grade_id,effective_from,basic_salary,house_allowance,medical_allowance,transport_allowance,food_allowance)
                           VALUES(%s,%s,%s,%s,%s,%s,%s)''',(grade,form_date(request.form['effective_from']),*values))
                        log_action(c,'CREATE','salary_grade_versions',c.lastrowid,{'grade':grade})
                    elif action=='assign':
                        w=scoped_worker(c,positive_id(request.form['worker_id']),True)
                        version=positive_id(request.form['grade_version_id'])
                        c.execute('''SELECT g.factory_id FROM salary_grade_versions gv JOIN salary_grades g ON g.grade_id=gv.grade_id
                                      WHERE gv.grade_version_id=%s''',(version,))
                        grade=c.fetchone()
                        if not grade or grade['factory_id'] != w['factory_id']: raise ValueError('Grade must belong to the employee factory')
                        effective=form_date(request.form['effective_from'])
                        if effective < w['joining_date']: raise ValueError('Salary assignment cannot begin before joining date')
                        c.execute('''SELECT COUNT(*) AS n FROM worker_salary_assignments
                            WHERE worker_id=%s AND (effective_to IS NULL OR effective_to >= %s)''',
                            (w['worker_id'],effective))
                        if c.fetchone()['n']:
                            raise ValueError('Close the earlier salary period before starting a new one (see README).')
                        c.execute('''INSERT INTO worker_salary_assignments(worker_id,grade_version_id,effective_from)
                           VALUES(%s,%s,%s)''',(w['worker_id'],version,effective))
                        log_action(c,'CREATE','worker_salary_assignments',c.lastrowid,{'worker':w['worker_id']})
                    elif action=='policy':
                        fid=positive_id(request.form['factory_id'])
                        if not permitted_factory(fid): abort(403)
                        method=request.form['proration_method']
                        if method not in ('CALENDAR_DAYS','FIXED_30'): raise ValueError('Invalid proration policy')
                        rate=cash(request.form['overtime_hourly_rate'])
                        if rate<0: raise ValueError('Hourly rate cannot be negative')
                        c.execute('''INSERT INTO payroll_policies(factory_id,effective_from,proration_method,overtime_hourly_rate)
                            VALUES(%s,%s,%s,%s)''',(fid,form_date(request.form['effective_from']),method,rate))
                        log_action(c,'CREATE','payroll_policies',c.lastrowid,{'factory':fid,'method':method})
                    else: raise ValueError('Unknown salary action')
                    c.close()
                flash('Salary settings saved. Previous versions remain in the database.','success')
            except (ValueError,KeyError,InvalidOperation,mysql.connector.IntegrityError) as e:
                return notify_error(e,'salary_setup')
            return redirect(url_for('salary_setup'))
        fid=visible_factory_id()
        where=' WHERE g.factory_id=%s' if fid else ''
        grades=fetch('''SELECT g.grade_id,g.factory_id,g.grade_code,g.grade_name,f.factory_name
                   FROM salary_grades g JOIN factories f ON f.factory_id=g.factory_id'''+where+' ORDER BY g.grade_id DESC',
                   (fid,) if fid else ())
        versions=fetch('''SELECT gv.grade_version_id,g.grade_code,gv.effective_from,gv.basic_salary,
                   gv.house_allowance,gv.medical_allowance,gv.transport_allowance,gv.food_allowance,g.factory_id
                   FROM salary_grade_versions gv JOIN salary_grades g ON g.grade_id=gv.grade_id'''+where+' ORDER BY gv.grade_version_id DESC',
                   (fid,) if fid else ())
        assignments=fetch('''SELECT a.assignment_id,w.worker_code,w.full_name,g.grade_code,a.effective_from,a.effective_to
             FROM worker_salary_assignments a JOIN workers w ON w.worker_id=a.worker_id
             JOIN salary_grade_versions gv ON a.grade_version_id=gv.grade_version_id
             JOIN salary_grades g ON gv.grade_id=g.grade_id'''
             + (' WHERE w.factory_id=%s' if fid else '') + ' ORDER BY a.assignment_id DESC LIMIT 100',
             (fid,) if fid else ())
        policies=fetch('SELECT * FROM payroll_policies' + (' WHERE factory_id=%s' if fid else '') + ' ORDER BY effective_from DESC',
                       (fid,) if fid else ())
        return render_template('salary.html',factories=factories(),grades=grades,versions=versions,
                               assignments=assignments,workers=worker_options(),policies=policies)

    @app.route('/attendance',methods=['GET','POST'])
    @login_required
    def attendance_page():
        require_role('ADMIN','HR','SUPERVISOR','ACCOUNTS')
        if request.method=='POST':
            require_role('ADMIN','HR','SUPERVISOR')
            try:
                worker_id=positive_id(request.form['worker_id'])
                day=form_date(request.form['work_date'])
                status=request.form['attendance_status']
                if status not in ('PRESENT','ABSENT','LEAVE','HOLIDAY','HALF_DAY'): raise ValueError('Invalid attendance status')
                with database() as conn:
                    c=conn.cursor(dictionary=True)
                    w=scoped_worker(c,worker_id,True)
                    if day<w['joining_date']: raise ValueError('Attendance cannot start before joining date')
                    c.execute('SELECT last_working_day FROM employee_exits WHERE worker_id=%s',(worker_id,))
                    ex=c.fetchone()
                    if ex and day>ex['last_working_day']: raise ValueError('Attendance cannot be added after exit date')
                    if changed_payroll_exists(c,worker_id,day): raise ValueError('This month is finalized/paid. Attendance is locked.')
                    c.execute('''INSERT INTO attendance(worker_id,work_date,attendance_status,notes)
                        VALUES(%s,%s,%s,%s) ON DUPLICATE KEY UPDATE attendance_status=VALUES(attendance_status),notes=VALUES(notes)''',
                        (worker_id,day,status,request.form.get('notes','')[:255]))
                    log_action(c,'UPSERT','attendance',worker_id,{'date':str(day),'status':status})
                flash('Attendance saved.','success')
            except (ValueError,KeyError,mysql.connector.IntegrityError) as e: return notify_error(e,'attendance_page')
            return redirect(url_for('attendance_page'))
        where, params=worker_view_scope()
        rows=fetch('''SELECT a.*,w.worker_code,w.full_name FROM attendance a
              JOIN workers w ON w.worker_id=a.worker_id'''+where+
              ' ORDER BY a.work_date DESC,a.attendance_id DESC LIMIT 150',params)
        return render_template('attendance.html',rows=rows,workers=worker_options())

    @app.route('/overtime',methods=['GET','POST'])
    @login_required
    def overtime_page():
        require_role('ADMIN','HR','SUPERVISOR','ACCOUNTS')
        if request.method=='POST':
            require_role('ADMIN','HR','SUPERVISOR')
            try:
                with database() as conn:
                    c=conn.cursor(dictionary=True)
                    if request.form.get('action')=='create':
                        w=scoped_worker(c,positive_id(request.form['worker_id']))
                        start=datetime.fromisoformat(request.form['started_at'])
                        end=datetime.fromisoformat(request.form['ended_at'])
                        minutes=int((end-start).total_seconds()//60)
                        if not 0 < minutes <= 24*60: raise ValueError('Overtime must be within 1 minute to 24 hours')
                        if start.date()<w['joining_date']: raise ValueError('Overtime predates joining')
                        c.execute('SELECT last_working_day FROM employee_exits WHERE worker_id=%s',(w['worker_id'],))
                        exit_row=c.fetchone()
                        if exit_row and end.date()>exit_row['last_working_day']:
                            raise ValueError('Overtime cannot extend beyond last working day')
                        if changed_payroll_exists(c,w['worker_id'],start.date()): raise ValueError('Payroll finalized for this month')
                        c.execute('''INSERT INTO overtime_requests
                           (worker_id,started_at,ended_at,requested_minutes,notes) VALUES(%s,%s,%s,%s,%s)''',
                           (w['worker_id'],start,end,minutes,request.form.get('notes','')[:255]))
                        log_action(c,'CREATE','overtime_requests',c.lastrowid,{'minutes':minutes})
                    else:
                        oid=positive_id(request.form['overtime_id']);status=request.form['decision']
                        if status not in ('APPROVED','REJECTED'):raise ValueError('Invalid decision')
                        c.execute('''SELECT o.*,w.factory_id,w.department_id FROM overtime_requests o
                             JOIN workers w ON w.worker_id=o.worker_id WHERE o.overtime_id=%s FOR UPDATE''',(oid,))
                        row=c.fetchone()
                        if not row:abort(404)
                        if not permitted_factory(row['factory_id']):abort(403)
                        dept=supervisor_department()
                        if dept is not None and row['department_id']!=dept:abort(403)
                        if row['approval_status']!='PENDING': raise ValueError('Request already reviewed')
                        if changed_payroll_exists(c,row['worker_id'],row['started_at'].date()):raise ValueError('Payroll finalized for this period')
                        c.execute('''UPDATE overtime_requests SET approval_status=%s,
                            approved_minutes=%s,approved_by=%s,approved_at=NOW() WHERE overtime_id=%s''',
                            (status,row['requested_minutes'] if status=='APPROVED' else 0,session['user_id'],oid))
                        log_action(c,'APPROVE' if status=='APPROVED' else 'REJECT','overtime_requests',oid,{'status':status})
                flash('Overtime updated.','success')
            except (ValueError,KeyError,mysql.connector.IntegrityError) as e:return notify_error(e,'overtime_page')
            return redirect(url_for('overtime_page'))
        where, params=worker_view_scope()
        rows=fetch('''SELECT o.*,w.full_name,w.worker_code FROM overtime_requests o
          JOIN workers w ON w.worker_id=o.worker_id'''+where+
          ' ORDER BY o.overtime_id DESC LIMIT 150',params)
        return render_template('overtime.html',rows=rows,workers=worker_options())

    @app.route('/leave',methods=['GET','POST'])
    @login_required
    def leave_page():
        require_role('ADMIN','HR','SUPERVISOR','ACCOUNTS')
        if request.method=='POST':
            require_role('ADMIN','HR','SUPERVISOR')
            try:
                with database() as conn:
                    c=conn.cursor(dictionary=True)
                    if request.form.get('action')=='create':
                        w=scoped_worker(c,positive_id(request.form['worker_id']))
                        start=form_date(request.form['starts_on']);end=form_date(request.form['ends_on'])
                        if end<start or start<w['joining_date']: raise ValueError('Invalid leave date range')
                        c.execute('SELECT last_working_day FROM employee_exits WHERE worker_id=%s',(w['worker_id'],))
                        exit_row=c.fetchone()
                        if exit_row and end>exit_row['last_working_day']:raise ValueError('Leave extends beyond last working day')
                        c.execute('''SELECT COUNT(*) AS n FROM leave_requests
                          WHERE worker_id=%s AND approval_status IN('PENDING','APPROVED')
                          AND starts_on<=%s AND ends_on>=%s''',(w['worker_id'],end,start))
                        if c.fetchone()['n']:raise ValueError('Overlapping leave request already exists')
                        if changed_payroll_exists(c,w['worker_id'],start):raise ValueError('Payroll finalized for this month')
                        c.execute('''INSERT INTO leave_requests(worker_id,leave_type_id,starts_on,ends_on,reason)
                            VALUES(%s,%s,%s,%s,%s)''',(w['worker_id'],positive_id(request.form['leave_type_id']),start,end,request.form.get('reason','')[:255]))
                        log_action(c,'CREATE','leave_requests',c.lastrowid,{'start':str(start)})
                    else:
                        lid=positive_id(request.form['leave_request_id']);decision=request.form['decision']
                        if decision not in ('APPROVED','REJECTED'): raise ValueError('Invalid decision')
                        c.execute('''SELECT l.*,w.factory_id,w.department_id FROM leave_requests l
                           JOIN workers w ON w.worker_id=l.worker_id WHERE leave_request_id=%s FOR UPDATE''',(lid,))
                        row=c.fetchone()
                        if not row:abort(404)
                        if not permitted_factory(row['factory_id']):abort(403)
                        dept=supervisor_department()
                        if dept is not None and row['department_id']!=dept:abort(403)
                        if row['approval_status']!='PENDING':raise ValueError('Already reviewed')
                        if changed_payroll_exists(c,row['worker_id'],row['starts_on']):raise ValueError('Payroll finalized')
                        c.execute('UPDATE leave_requests SET approval_status=%s WHERE leave_request_id=%s',(decision,lid))
                        log_action(c,'REVIEW','leave_requests',lid,{'decision':decision})
                flash('Leave request updated.','success')
            except (ValueError,KeyError,mysql.connector.IntegrityError) as e:return notify_error(e,'leave_page')
            return redirect(url_for('leave_page'))
        where, params=worker_view_scope()
        rows=fetch('''SELECT l.*,w.full_name,w.worker_code,t.leave_name,t.is_paid FROM leave_requests l
           JOIN workers w ON w.worker_id=l.worker_id JOIN leave_types t ON t.leave_type_id=l.leave_type_id'''+
           where+' ORDER BY l.leave_request_id DESC LIMIT 150',params)
        return render_template('leave.html',rows=rows,workers=worker_options(),
                               leave_types=fetch('SELECT * FROM leave_types WHERE is_active=1 ORDER BY leave_name'))

    @app.route('/complaints', methods=['GET', 'POST'])
    @login_required
    def complaints_page():
        require_role('ADMIN', 'HR')
        if request.method == 'POST':
            try:
                with database() as conn:
                    c = conn.cursor(dictionary=True)
                    cid = positive_id(request.form['complaint_id'])
                    status = request.form['complaint_status']
                    if status not in ('OPEN', 'IN_REVIEW', 'RESOLVED', 'CLOSED'):
                        raise ValueError('Invalid complaint status')
                    c.execute('''SELECT c.worker_id, w.factory_id, c.deleted_at,
                                        c.review_dismissed_at
                                 FROM complaints c JOIN workers w ON w.worker_id=c.worker_id
                                 WHERE c.complaint_id=%s FOR UPDATE''', (cid,))
                    row = c.fetchone()
                    if not row:
                        abort(404)
                    if not permitted_factory(row['factory_id']):
                        abort(403)
                    if row['deleted_at'] is not None or row['review_dismissed_at'] is not None:
                        flash('Complaint is no longer in the active review queue.', 'error')
                        return redirect(url_for('complaints_page'))
                    c.execute('''UPDATE complaints
                                 SET complaint_status=%s, resolution_notes=%s,
                                     review_dismissed_at=NOW()
                                 WHERE complaint_id=%s''',
                              (status, request.form.get('resolution_notes', '')[:2000], cid))
                    log_action(c, 'REVIEW', 'complaints', cid,
                               {'status': status, 'removed_from_queue': True})
                flash('Review saved. Complaint moved to archive.', 'success')
            except (ValueError, KeyError, mysql.connector.IntegrityError) as err:
                return notify_error(err, 'complaints_page')
            return redirect(url_for('complaints_page'))

        archived = request.args.get('view') == 'archive'
        fid = visible_factory_id()
        where = ' WHERE c.deleted_at IS NULL AND c.review_dismissed_at IS '
        where += 'NOT NULL' if archived else 'NULL'
        params = ()
        if fid is not None:
            where += ' AND w.factory_id=%s'
            params = (fid,)
        rows = fetch('''SELECT c.*, w.worker_code, w.full_name
                      FROM complaints c JOIN workers w ON w.worker_id=c.worker_id''' +
                     where + ' ORDER BY c.complaint_id DESC LIMIT 150', params)
        return render_template('complaints.html', rows=rows, archived=archived)

    @app.route('/payroll',methods=['GET','POST'])
    @login_required
    def payroll_page():
        require_role('ADMIN','HR','ACCOUNTS')
        if request.method=='POST':
            require_role('ADMIN','HR','ACCOUNTS')
            try:
                month=request.form['month'];month_bounds(month)
                with database() as conn:
                    c=conn.cursor(dictionary=True)
                    w=scoped_worker(c,positive_id(request.form['worker_id']),True)
                    if w['employment_status']=='RESIGNED':raise ValueError('Use existing final payslip for resigned workers')
                    result=build_salary(c,w,month)
                    pid=persist_payroll(c,w,result,'REGULAR')
                    log_action(c,'GENERATE','payroll_records',pid,{'month':month,'net':str(result['net'])})
                flash('Draft payroll calculated. Review the payslip before finalizing.','success')
                return redirect(url_for('payslip',payroll_id=pid))
            except (ValueError,KeyError,mysql.connector.IntegrityError) as e:return notify_error(e,'payroll_page')
        fid=visible_factory_id()
        rows=fetch('''SELECT pr.*,pp.month_start,w.worker_code,w.full_name, f.factory_name,
          COALESCE((SELECT SUM(p.amount) FROM payroll_payments p WHERE p.payroll_id=pr.payroll_id
            AND p.payment_status='POSTED'),0) AS total_paid
          FROM payroll_records pr JOIN payroll_periods pp ON pp.period_id=pr.period_id
          JOIN workers w ON w.worker_id=pr.worker_id JOIN factories f ON f.factory_id=w.factory_id'''+
          (' WHERE w.factory_id=%s' if fid else '')+' ORDER BY pr.payroll_id DESC LIMIT 150',(fid,) if fid else ())
        return render_template('payroll.html',rows=rows,workers=worker_options(),month=date.today().strftime('%Y-%m'))

    @app.route('/payroll/<int:payroll_id>')
    @login_required
    def payslip(payroll_id):
        require_role('ADMIN','HR','ACCOUNTS')
        row=fetch('''SELECT pr.*,pp.month_start,pp.month_end,w.worker_code,w.full_name,w.factory_id
          FROM payroll_records pr JOIN payroll_periods pp ON pp.period_id=pr.period_id
          JOIN workers w ON w.worker_id=pr.worker_id WHERE pr.payroll_id=%s''',(payroll_id,),True)
        if not row:abort(404)
        if not permitted_factory(row['factory_id']):abort(403)
        if isinstance(row.get('policy_snapshot'), (str,bytes,bytearray)):
            row['policy_snapshot']=json.loads(row['policy_snapshot'])
        items=fetch('SELECT * FROM payroll_items WHERE payroll_id=%s ORDER BY item_type,item_code',(payroll_id,))
        payments=fetch('SELECT * FROM payroll_payments WHERE payroll_id=%s ORDER BY payment_id',(payroll_id,))
        paid=sum((r['amount'] for r in payments if r['payment_status']=='POSTED'), Decimal('0'))
        return render_template('payslip.html',p=row,items=items,payments=payments,paid=paid,
                               remaining=cash(row['net_amount']-paid))

    @app.post('/payroll/<int:payroll_id>/finalize')
    @login_required
    def finalize_payslip(payroll_id):
        require_role('ADMIN','HR','ACCOUNTS')
        try:
            with database() as conn:
                c=conn.cursor(dictionary=True)
                c.execute('''SELECT pr.*,w.factory_id FROM payroll_records pr
                      JOIN workers w ON w.worker_id=pr.worker_id
                      WHERE pr.payroll_id=%s FOR UPDATE''',(payroll_id,))
                row=c.fetchone()
                if not row:abort(404)
                if not permitted_factory(row['factory_id']):abort(403)
                if row['record_type']=='FINAL_SETTLEMENT':raise ValueError('Final settlement must be finalized from the Exit page')
                if row['record_status']!='DRAFT':raise ValueError('This payroll is already finalized')
                c.execute('UPDATE payroll_records SET record_status="FINALIZED",finalized_at=NOW() WHERE payroll_id=%s',(payroll_id,))
                log_action(c,'FINALIZE','payroll_records',payroll_id,{})
            flash('Payslip finalized.','success')
        except ValueError as e:flash(str(e),'error')
        return redirect(url_for('payslip',payroll_id=payroll_id))

    @app.post('/payroll/<int:payroll_id>/pay')
    @login_required
    def pay_salary(payroll_id):
        require_role('ADMIN','HR','ACCOUNTS')
        try:
            method=request.form['payment_method']
            if method not in ('CASH','BANK','MFS','OTHER'):raise ValueError('Invalid payment method')
            amount=cash(request.form['amount'])
            if amount<=0:raise ValueError('Payment must be positive')
            with database() as conn:
                c=conn.cursor(dictionary=True)
                c.execute('''SELECT pr.*,w.factory_id FROM payroll_records pr JOIN workers w ON w.worker_id=pr.worker_id
                    WHERE pr.payroll_id=%s FOR UPDATE''',(payroll_id,))
                record=c.fetchone()
                if not record:abort(404)
                if not permitted_factory(record['factory_id']):abort(403)
                if record['record_status'] not in ('FINALIZED','PAID'): raise ValueError('Finalize first')
                c.execute('''SELECT COALESCE(SUM(amount),0) AS paid FROM payroll_payments
                  WHERE payroll_id=%s AND payment_status='POSTED' ''',(payroll_id,))
                paid=c.fetchone()['paid']
                if amount>record['net_amount']-paid:raise ValueError('Payment exceeds remaining balance')
                reference=request.form.get('reference_code','').strip()[:100] or None
                if reference:
                    c.execute('''SELECT COUNT(*) AS n FROM payroll_payments WHERE payroll_id=%s
                          AND reference_code=%s''',(payroll_id,reference))
                    if c.fetchone()['n']:raise ValueError('This payment reference was already used')
                c.execute('''INSERT INTO payroll_payments
                  (payroll_id,payment_date,amount,payment_method,reference_code) VALUES(%s,%s,%s,%s,%s)''',
                  (payroll_id,date.today(),amount,method,reference))
                log_action(c,'PAY','payroll_payments',c.lastrowid,{'payroll':payroll_id,'amount':str(amount)})
                if amount+paid==record['net_amount']:
                    c.execute('UPDATE payroll_records SET record_status="PAID" WHERE payroll_id=%s',(payroll_id,))
            flash('Payment recorded.','success')
        except (ValueError,mysql.connector.IntegrityError,KeyError) as e:
            flash(str(e) if isinstance(e,ValueError) else 'Payment not saved.','error')
        return redirect(url_for('payslip',payroll_id=payroll_id))

    @app.route('/exits',methods=['GET','POST'])
    @login_required
    def exits_page():
        require_role('ADMIN','HR','ACCOUNTS')
        if request.method=='POST':
            require_role('ADMIN','HR')
            try:
                wid=positive_id(request.form['worker_id'])
                last=form_date(request.form['last_working_day'])
                reason=request.form['exit_reason']
                if reason not in ('RESIGNATION','TERMINATION','CONTRACT_END','OTHER'):
                    raise ValueError('Invalid exit reason')
                if last>date.today():raise ValueError('Enter a last working date that has already passed')
                with database() as conn:
                    c=conn.cursor(dictionary=True)
                    w=scoped_worker(c,wid,True)
                    if w['employment_status'] not in ('ACTIVE','ON_LEAVE'):raise ValueError('Only currently employed workers can start an exit')
                    if last < w['joining_date']:raise ValueError('Exit date cannot precede joining date')
                    if changed_payroll_exists(c,wid,last):
                        raise ValueError('This month already has finalized or paid payroll. Reconcile it before opening an exit.')
                    c.execute('INSERT INTO employee_exits(worker_id,last_working_day,exit_reason,notes,created_by) '
                              'VALUES(%s,%s,%s,%s,%s)',
                              (wid,last,reason,request.form.get('notes','')[:500],session['user_id']))
                    eid=c.lastrowid
                    log_action(c,'CREATE','employee_exits',eid,{'last_day':str(last)})
                flash('Exit opened. Add any reviewed settlement items and finalize.','success')
                return redirect(url_for('exit_detail',exit_id=eid))
            except (ValueError,KeyError,mysql.connector.IntegrityError) as e:return notify_error(e,'exits_page')
        fid=visible_factory_id()
        rows=fetch('''SELECT e.*,w.worker_code,w.full_name,w.factory_id FROM employee_exits e
             JOIN workers w ON w.worker_id=e.worker_id'''+(' WHERE w.factory_id=%s' if fid else '')+
             ' ORDER BY e.exit_id DESC LIMIT 150',(fid,) if fid else ())
        return render_template('exits.html',rows=rows,workers=worker_options(active_only=True))

    def load_exit(cur,exit_id,lock=False):
        cur.execute('''SELECT e.*,w.worker_code,w.full_name,w.factory_id,w.joining_date,w.employment_status
           FROM employee_exits e JOIN workers w ON w.worker_id=e.worker_id
           WHERE e.exit_id=%s'''+(' FOR UPDATE' if lock else ''),(exit_id,))
        row=cur.fetchone()
        if not row:abort(404)
        if not permitted_factory(row['factory_id']):abort(403)
        return row

    @app.route('/exits/<int:exit_id>')
    @login_required
    def exit_detail(exit_id):
        require_role('ADMIN','HR','ACCOUNTS')
        with database() as conn:
            c=conn.cursor(dictionary=True)
            e=load_exit(c,exit_id)
            adjustments=[]
            c.execute('SELECT * FROM settlement_adjustments WHERE exit_id=%s ORDER BY adjustment_id',(exit_id,))
            adjustments=c.fetchall()
            calc=None;err=None
            if e['exit_status']=='DRAFT':
                try:
                    worker=scoped_worker(c,e['worker_id'])
                    calc=build_salary(c,worker,e['last_working_day'].strftime('%Y-%m'),e)
                except ValueError as ex: err=str(ex)
            c.close()
        return render_template('exit_detail.html',e=e,adjustments=adjustments,calc=calc,error=err)

    @app.post('/exits/<int:exit_id>/adjustment')
    @login_required
    def exit_adjustment(exit_id):
        require_role('ADMIN','HR','ACCOUNTS')
        try:
            kind=request.form['item_type'];code=request.form['item_code'].strip().upper();desc=request.form['description'].strip()
            amount=cash(request.form['amount'])
            if kind not in ('EARNING','DEDUCTION') or not code or len(code)>50 or not desc or len(desc)>255 or amount<0:
                raise ValueError('Invalid settlement adjustment')
            with database() as conn:
                c=conn.cursor(dictionary=True)
                e=load_exit(c,exit_id,True)
                if e['exit_status']!='DRAFT':raise ValueError('Finalized settlement is locked')
                c.execute('''INSERT INTO settlement_adjustments
                 (exit_id,item_type,item_code,description,amount) VALUES(%s,%s,%s,%s,%s)''',
                 (exit_id,kind,code,desc,amount))
                log_action(c,'CREATE','settlement_adjustments',c.lastrowid,{'code':code,'amount':str(amount)})
            flash('Adjustment added. Recheck the preview.','success')
        except (KeyError,ValueError,mysql.connector.IntegrityError) as e:
            flash(str(e) if isinstance(e,ValueError) else 'Duplicate or invalid settlement adjustment.','error')
        return redirect(url_for('exit_detail',exit_id=exit_id))

    @app.post('/exits/<int:exit_id>/adjustment/<int:adjustment_id>/delete')
    @login_required
    def exit_adjustment_delete(exit_id,adjustment_id):
        require_role('ADMIN','HR')
        with database() as conn:
            c=conn.cursor(dictionary=True)
            e=load_exit(c,exit_id,True)
            if e['exit_status']!='DRAFT':abort(403)
            c.execute('DELETE FROM settlement_adjustments WHERE adjustment_id=%s AND exit_id=%s',(adjustment_id,exit_id))
            log_action(c,'DELETE','settlement_adjustments',adjustment_id,{'exit':exit_id})
        flash('Draft adjustment removed.','success')
        return redirect(url_for('exit_detail',exit_id=exit_id))

    @app.post('/exits/<int:exit_id>/finalize')
    @login_required
    def exit_finalize(exit_id):
        require_role('ADMIN','HR','ACCOUNTS')
        try:
            if request.form.get('confirm_review')!='yes':
                raise ValueError('Confirm HR review of attendance, adjustments and applicable legal dues')
            with database() as conn:
                c=conn.cursor(dictionary=True)
                e=load_exit(c,exit_id,True)
                if e['exit_status']!='DRAFT':raise ValueError('This settlement is already finalized')
                w=scoped_worker(c,e['worker_id'],True)
                if w['employment_status'] not in ('ACTIVE','ON_LEAVE'):raise ValueError('Worker status prevents settlement')
                result=build_salary(c,w,e['last_working_day'].strftime('%Y-%m'),e)
                payroll_id=persist_payroll(c,w,result,'FINAL_SETTLEMENT')
                c.execute('''UPDATE payroll_records SET record_status='FINALIZED',finalized_at=NOW()
                    WHERE payroll_id=%s''',(payroll_id,))
                c.execute('''UPDATE employee_exits SET exit_status='FINALIZED',finalized_at=NOW(),
                    final_payroll_id=%s WHERE exit_id=%s''',(payroll_id,exit_id))
                c.execute('UPDATE workers SET employment_status="RESIGNED" WHERE worker_id=%s',(w['worker_id'],))
                log_action(c,'FINALIZE','employee_exits',exit_id,{'payroll':payroll_id,'net':str(result['net'])})
            flash('Final settlement finalized; employee marked RESIGNED. Payment can now be recorded.','success')
            return redirect(url_for('payslip',payroll_id=payroll_id))
        except (ValueError,mysql.connector.IntegrityError) as e:
            flash(str(e) if isinstance(e,ValueError) else 'Database prevented duplicate or inconsistent settlement.','error')
            return redirect(url_for('exit_detail',exit_id=exit_id))

    @app.route('/audit')
    @login_required
    def audit_page():
        require_role('ADMIN','HR','ACCOUNTS','COMPLIANCE')
        fid=visible_factory_id()
        # Actor may be an admin with no factory; audit record may not encode a factory.
        # For safety, show all audit only to global admin; other roles get own actions.
        rows=fetch('''SELECT a.*,u.username FROM audit_logs a LEFT JOIN users u ON u.user_id=a.actor_user_id'''
             + (' WHERE a.actor_user_id=%s' if session['user_role']!='ADMIN' else '')
             + ' ORDER BY a.audit_id DESC LIMIT 200',
             (session['user_id'],) if session['user_role']!='ADMIN' else ())
        return render_template('audit.html',rows=rows)

