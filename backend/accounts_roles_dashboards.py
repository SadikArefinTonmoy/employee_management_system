"""Four role-based dashboards and invite-only accounts for the DBMS project.

Role labels: ADMIN, HR, SUPERVISOR, WORKER (displayed as Employee).
A user with WORKER/SUPERVISOR role must be linked to a workers row.
"""
from datetime import date, datetime
from decimal import Decimal
from functools import wraps

import mysql.connector
from flask import abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


def register_role_routes(app, database, login_required, log_action):
    def allowed(*roles):
        if session.get('user_role') not in roles:
            abort(403)

    def query(sql, params=(), one=False):
        with database() as db:
            c = db.cursor(dictionary=True)
            c.execute(sql, params)
            return c.fetchone() if one else c.fetchall()

    def own_worker_id():
        allowed('WORKER')
        worker_id = session.get('worker_id')
        if not worker_id:
            abort(403)
        return worker_id

    @app.before_request
    def require_initial_password_change():
        if session.get('user_id') and session.get('must_change_password'):
            if request.endpoint not in ('change_password', 'logout', 'static'):
                return redirect(url_for('change_password'))

    @app.route('/change-password', methods=['GET', 'POST'])
    @login_required
    def change_password():
        if request.method == 'POST':
            old = request.form.get('current_password','')
            new = request.form.get('new_password','')
            confirm = request.form.get('confirm_password','')
            user = query('SELECT password_hash FROM users WHERE user_id=%s AND is_active=1', (session['user_id'],), True)
            if not user or not check_password_hash(user['password_hash'], old):
                flash('Current password is incorrect.', 'error')
            elif len(new) < 12 or new != confirm:
                flash('New password must be at least 12 characters and both fields must match.', 'error')
            elif old == new:
                flash('Choose a different new password.', 'error')
            else:
                with database() as db:
                    c = db.cursor()
                    c.execute('UPDATE users SET password_hash=%s,must_change_password=0 WHERE user_id=%s',
                              (generate_password_hash(new), session['user_id']))
                session['must_change_password'] = False
                flash('Password changed successfully.', 'success')
                return redirect(url_for('dashboard'))
        return render_template('change_password.html')

    @app.route('/accounts', methods=['GET', 'POST'])
    @login_required
    def accounts_page():
        allowed('ADMIN','HR')
        role = session['user_role']
        scope = session.get('factory_id')
        if role == 'HR' and not scope:
            abort(403)
        if request.method == 'POST':
            name = request.form.get('username','').strip()
            password = request.form.get('temporary_password','')
            chosen = request.form.get('user_role','')
            user_role = 'WORKER' if chosen == 'EMPLOYEE' else chosen
            if user_role not in (('ADMIN','HR','SUPERVISOR','WORKER') if role == 'ADMIN' else ('SUPERVISOR','WORKER')):
                abort(403)
            if not name or len(name) > 80 or len(password) < 12:
                flash('Username required (max 80 chars); temporary password must be 12+ characters.', 'error')
                return redirect(url_for('accounts_page'))
            try:
                factory_id = int(request.form.get('factory_id') or 0) if user_role != 'ADMIN' else None
                if role == 'HR':
                    factory_id = scope
                if user_role != 'ADMIN' and not factory_id:
                    raise ValueError('Select a factory.')
                worker_id = int(request.form.get('worker_id') or 0) if user_role in ('WORKER','SUPERVISOR') else None
                with database() as db:
                    c = db.cursor(dictionary=True)
                    if factory_id:
                        c.execute('SELECT is_active FROM factories WHERE factory_id=%s', (factory_id,))
                        f = c.fetchone()
                        if not f or not f['is_active']:
                            raise ValueError('Selected factory is unavailable.')
                    if worker_id:
                        c.execute('SELECT worker_id FROM workers WHERE worker_id=%s AND factory_id=%s AND employment_status=%s',
                                  (worker_id, factory_id, 'ACTIVE'))
                        if not c.fetchone():
                            raise ValueError('Select an active employee of this factory.')
                    c.execute('''INSERT INTO users(username,password_hash,user_role,factory_id,worker_id,
                                 must_change_password,created_by) VALUES(%s,%s,%s,%s,%s,1,%s)''',
                              (name,generate_password_hash(password),user_role,factory_id,worker_id,session['user_id']))
                    log_action(c,'CREATE','users',c.lastrowid,{'role':user_role,'worker_id':worker_id})
                flash('Account created. Give the user their username and temporary password securely.', 'success')
                return redirect(url_for('accounts_page'))
            except (ValueError, mysql.connector.IntegrityError) as err:
                flash('Account not created: invalid/duplicate username or employee link.' if not isinstance(err,ValueError) else str(err),'error')
                return redirect(url_for('accounts_page'))
        factories = query('SELECT factory_id,factory_name FROM factories WHERE is_active=1' +
                          (' AND factory_id=%s' if scope and role=='HR' else '')+' ORDER BY factory_name',
                          (scope,) if scope and role=='HR' else ())
        workers = query('''SELECT w.worker_id,w.worker_code,w.full_name,w.factory_id FROM workers w
                 LEFT JOIN users u ON u.worker_id=w.worker_id
                 WHERE w.employment_status='ACTIVE' AND u.user_id IS NULL''' +
                (' AND w.factory_id=%s' if role=='HR' else '') + ' ORDER BY w.full_name',
                (scope,) if role=='HR' else ())
        accounts = query('''SELECT u.user_id,u.username,u.user_role,u.is_active,u.must_change_password,
                   w.worker_code,w.full_name,f.factory_name
                   FROM users u LEFT JOIN workers w ON w.worker_id=u.worker_id
                   LEFT JOIN factories f ON f.factory_id=u.factory_id''' +
                   (' WHERE u.factory_id=%s' if role=='HR' else '')+
                   ' ORDER BY u.user_id DESC LIMIT 100', (scope,) if role=='HR' else ())
        return render_template('accounts.html',factories=factories,workers=workers,accounts=accounts)

    @app.route('/supervisor')
    @login_required
    def supervisor_dashboard():
        allowed('SUPERVISOR')
        wid = session.get('worker_id')
        if not wid:
            abort(403)
        supervisor = query('''SELECT worker_id,full_name,worker_code,department_id,factory_id
             FROM workers WHERE worker_id=%s AND employment_status='ACTIVE' ''', (wid,), True)
        if not supervisor or supervisor['factory_id']!=session.get('factory_id'):
            abort(403)
        workers = query('''SELECT worker_code,full_name,employment_status FROM workers
              WHERE factory_id=%s AND department_id=%s ORDER BY full_name LIMIT 150''',
              (supervisor['factory_id'], supervisor['department_id']))
        stats = query('''SELECT
           (SELECT COUNT(*) FROM overtime_requests o JOIN workers w ON o.worker_id=w.worker_id
            WHERE w.factory_id=%s AND w.department_id=%s AND o.approval_status='PENDING') AS pending_overtime,
           (SELECT COUNT(*) FROM leave_requests l JOIN workers w ON l.worker_id=w.worker_id
            WHERE w.factory_id=%s AND w.department_id=%s AND l.approval_status='PENDING') AS pending_leave''',
            (supervisor['factory_id'],supervisor['department_id'],supervisor['factory_id'],supervisor['department_id']), True)
        notices = query('''SELECT notice_id, title, body, created_at FROM notices WHERE is_published=1 AND (expires_on IS NULL OR expires_on>=CURRENT_DATE()) ORDER BY created_at DESC, notice_id DESC LIMIT 3''')
        return render_template('supervisor_dashboard.html', supervisor=supervisor,workers=workers,stats=stats,notices=notices)

    @app.route('/my')
    @login_required
    def employee_dashboard():
        wid = own_worker_id()
        worker = query('''SELECT w.*,d.department_name,g.designation_name FROM workers w
                   JOIN departments d ON d.department_id=w.department_id
                   JOIN designations g ON g.designation_id=w.designation_id
                   WHERE w.worker_id=%s AND w.factory_id=%s''', (wid,session['factory_id']), True)
        if not worker:abort(403)
        attendance = query('SELECT work_date,attendance_status FROM attendance WHERE worker_id=%s ORDER BY work_date DESC LIMIT 12',(wid,))
        payslips = query('''SELECT pr.payroll_id,pr.record_status,pr.net_amount,pr.record_type,pp.month_start
                   FROM payroll_records pr JOIN payroll_periods pp ON pp.period_id=pr.period_id
                   WHERE pr.worker_id=%s AND pr.record_status<>'DRAFT' ORDER BY pp.month_start DESC''',(wid,))
        leave = query('''SELECT l.*,t.leave_name FROM leave_requests l JOIN leave_types t
                 ON t.leave_type_id=l.leave_type_id WHERE l.worker_id=%s ORDER BY l.leave_request_id DESC LIMIT 15''',(wid,))
        overtime = query('SELECT started_at,ended_at,approved_minutes,approval_status FROM overtime_requests WHERE worker_id=%s ORDER BY overtime_id DESC LIMIT 12',(wid,))
        notices = query('''SELECT notice_id, title, body, created_at FROM notices WHERE is_published=1 AND (expires_on IS NULL OR expires_on>=CURRENT_DATE()) ORDER BY created_at DESC, notice_id DESC LIMIT 3''')
        return render_template('employee_dashboard.html',worker=worker,attendance=attendance,payslips=payslips,leave=leave,overtime=overtime,notices=notices)

    def complaint_worker_id():
        # Supervisors can raise complaints as employees, not on behalf of the team.
        allowed('WORKER', 'SUPERVISOR')
        worker_id = session.get('worker_id')
        if not worker_id:
            abort(403)
        worker = query('SELECT factory_id FROM workers WHERE worker_id=%s',
                       (worker_id,), True)
        if not worker or worker['factory_id'] != session.get('factory_id'):
            abort(403)
        return worker_id

    @app.route('/my/complaints', methods=['GET', 'POST'])
    @login_required
    def employee_complaints():
        wid = complaint_worker_id()
        if request.method == 'POST':
            subject = request.form.get('subject', '').strip()[:160]
            detail = request.form.get('description', '').strip()[:2000]
            if not subject or not detail:
                flash('Subject and description are required.', 'error')
            else:
                with database() as db:
                    c = db.cursor()
                    c.execute('INSERT INTO complaints(worker_id,subject,description) VALUES(%s,%s,%s)',
                              (wid, subject, detail))
                    log_action(c, 'CREATE', 'complaints', c.lastrowid, {'worker_id': wid})
                flash('Your complaint was submitted.', 'success')
                return redirect(url_for('employee_complaints'))
        rows = query('''SELECT complaint_id, subject, description, complaint_status,
                       created_at, resolution_notes FROM complaints
                       WHERE worker_id=%s AND deleted_at IS NULL
                       ORDER BY complaint_id DESC''', (wid,))
        return render_template('employee_complaints.html', rows=rows)

    @app.post('/my/complaints/<int:complaint_id>/delete')
    @login_required
    def delete_own_complaint(complaint_id):
        wid = complaint_worker_id()
        with database() as db:
            c = db.cursor()
            c.execute('''UPDATE complaints SET deleted_at=NOW()
                         WHERE complaint_id=%s AND worker_id=%s AND deleted_at IS NULL''',
                      (complaint_id, wid))
            if c.rowcount != 1:
                abort(404)
            log_action(c, 'HIDE', 'complaints', complaint_id,
                       {'worker_id': wid, 'reason': 'submitter_removed'})
        flash('Complaint removed from your list.', 'success')
        return redirect(url_for('employee_complaints'))

    @app.route('/my/leave', methods=['GET', 'POST'])
    @login_required
    def employee_leave():
        wid = own_worker_id()
        if request.method=='POST':
            try:
                start = date.fromisoformat(request.form.get('starts_on',''))
                end = date.fromisoformat(request.form.get('ends_on',''))
                leave_type = int(request.form.get('leave_type_id') or 0)
                reason = request.form.get('reason','').strip()[:255]
                with database() as db:
                    c=db.cursor(dictionary=True)
                    c.execute('SELECT joining_date,employment_status FROM workers WHERE worker_id=%s FOR UPDATE',(wid,))
                    w=c.fetchone()
                    if not w or w['employment_status']!='ACTIVE' or start<w['joining_date'] or end<start:
                        raise ValueError('Leave dates must be valid and employee must be active.')
                    c.execute('SELECT leave_type_id FROM leave_types WHERE leave_type_id=%s AND is_active=1',(leave_type,))
                    if not c.fetchone():raise ValueError('Invalid leave type.')
                    c.execute('''SELECT COUNT(*) AS n FROM leave_requests
                         WHERE worker_id=%s AND approval_status IN('PENDING','APPROVED')
                         AND starts_on<=%s AND ends_on>=%s''',(wid,end,start))
                    if c.fetchone()['n']:raise ValueError('An overlapping leave request exists.')
                    c.execute('''SELECT COUNT(*) AS n FROM payroll_records pr JOIN payroll_periods pp ON pp.period_id=pr.period_id
                         WHERE pr.worker_id=%s AND pr.record_status<>'DRAFT'
                         AND pp.month_start<=%s AND pp.month_end>=%s''',(wid,end,start))
                    if c.fetchone()['n']:raise ValueError('Payroll is already finalized for this period.')
                    c.execute('INSERT INTO leave_requests(worker_id,leave_type_id,starts_on,ends_on,reason) VALUES(%s,%s,%s,%s,%s)',
                              (wid,leave_type,start,end,reason))
                    log_action(c,'CREATE','leave_requests',c.lastrowid,{'worker_id':wid})
                flash('Leave request submitted.','success')
                return redirect(url_for('employee_leave'))
            except (ValueError,mysql.connector.IntegrityError) as e:
                flash(str(e) if isinstance(e,ValueError) else 'Leave request could not be saved.','error')
        types = query('SELECT leave_type_id,leave_name FROM leave_types WHERE is_active=1 ORDER BY leave_name')
        rows = query('''SELECT l.*,t.leave_name FROM leave_requests l JOIN leave_types t ON t.leave_type_id=l.leave_type_id
                        WHERE l.worker_id=%s ORDER BY l.leave_request_id DESC''',(wid,))
        return render_template('employee_leave.html',types=types,rows=rows)

    @app.route('/my/payslip/<int:payroll_id>')
    @login_required
    def employee_payslip(payroll_id):
        wid = own_worker_id()
        p = query('''SELECT pr.*,pp.month_start,pp.month_end FROM payroll_records pr
            JOIN payroll_periods pp ON pp.period_id=pr.period_id
            WHERE pr.payroll_id=%s AND pr.worker_id=%s AND pr.record_status<>'DRAFT' ''',(payroll_id,wid),True)
        if not p:abort(404)
        items = query('SELECT item_type,item_code,amount,explanation FROM payroll_items WHERE payroll_id=%s',(payroll_id,))
        pays = query('SELECT payment_date,amount,payment_method,payment_status FROM payroll_payments WHERE payroll_id=%s',(payroll_id,))
        return render_template('employee_payslip.html',p=p,items=items,payments=pays)
