"""Shift, salary assignment closure and basic human-reviewed compliance workflows."""
from datetime import date
import mysql.connector
from flask import abort, flash, redirect, render_template, request, session, url_for


def register_extra_routes(app, database, login_required, visible_factory_id, permitted_factory, log_action):
    def role(*allowed):
        if session.get('user_role') not in allowed:
            abort(403)

    def as_date(value):
        return date.fromisoformat(value)

    def as_id(value):
        x = int(value)
        if x <= 0:
            raise ValueError('Invalid ID')
        return x

    def rows(sql, params=()):
        with database() as conn:
            cur=conn.cursor(dictionary=True)
            cur.execute(sql,params)
            return cur.fetchall()

    def scope(table_alias=''):
        fid=visible_factory_id()
        col=f'{table_alias}.factory_id' if table_alias else 'factory_id'
        return (f' WHERE {col}=%s',(fid,)) if fid else ('',())

    def fail(err, endpoint):
        flash(str(err) if isinstance(err,ValueError) else 'Invalid or duplicate database record','error')
        return redirect(url_for(endpoint))

    @app.route('/shifts',methods=['GET','POST'])
    @login_required
    def shifts_page():
        role('ADMIN','HR')
        if request.method=='POST':
            role('ADMIN','HR')
            try:
                with database() as conn:
                    c=conn.cursor(dictionary=True)
                    action=request.form.get('action')
                    if action=='new':
                        fid=as_id(request.form['factory_id'])
                        if not permitted_factory(fid):abort(403)
                        minutes=int(request.form['unpaid_break_minutes'])
                        if not 0<=minutes<=720:raise ValueError('Invalid break duration')
                        c.execute('INSERT INTO shifts(factory_id,shift_name,start_time,end_time,unpaid_break_minutes) VALUES(%s,%s,%s,%s,%s)',
                                  (fid,request.form['shift_name'].strip()[:80],request.form['start_time'],request.form['end_time'],minutes))
                        log_action(c,'CREATE','shifts',c.lastrowid,{'factory':fid})
                    elif action=='assign':
                        wid=as_id(request.form['worker_id']);sid=as_id(request.form['shift_id'])
                        effective=as_date(request.form['effective_from'])
                        c.execute('SELECT * FROM workers WHERE worker_id=%s',(wid,))
                        w=c.fetchone()
                        if not w:abort(404)
                        if not permitted_factory(w['factory_id']):abort(403)
                        if effective<w['joining_date']:raise ValueError('Shift starts before employment')
                        c.execute('SELECT factory_id FROM shifts WHERE shift_id=%s AND is_active=1',(sid,))
                        sh=c.fetchone()
                        if not sh or sh['factory_id']!=w['factory_id']:raise ValueError('Shift must belong to worker factory')
                        c.execute('SELECT COUNT(*) AS n FROM shift_assignments WHERE worker_id=%s AND (effective_to IS NULL OR effective_to >=%s)',(wid,effective))
                        if c.fetchone()['n']:raise ValueError('Close current shift assignment first')
                        c.execute('INSERT INTO shift_assignments(worker_id,shift_id,effective_from) VALUES(%s,%s,%s)',(wid,sid,effective))
                        log_action(c,'CREATE','shift_assignments',c.lastrowid,{'worker_id':wid})
                    elif action=='close':
                        aid=as_id(request.form['assignment_id']);effective_to=as_date(request.form['effective_to'])
                        c.execute('''SELECT a.*,w.factory_id FROM shift_assignments a JOIN workers w ON w.worker_id=a.worker_id
                             WHERE a.shift_assignment_id=%s FOR UPDATE''',(aid,))
                        a=c.fetchone()
                        if not a:abort(404)
                        if not permitted_factory(a['factory_id']):abort(403)
                        if a['effective_to'] or effective_to<a['effective_from']:raise ValueError('Invalid shift end date')
                        c.execute('UPDATE shift_assignments SET effective_to=%s WHERE shift_assignment_id=%s',(effective_to,aid))
                        log_action(c,'CLOSE','shift_assignments',aid,{'to':str(effective_to)})
                    else:raise ValueError('Unknown shift action')
                flash('Shift data saved','success')
            except (ValueError,KeyError,mysql.connector.IntegrityError) as err:return fail(err,'shifts_page')
            return redirect(url_for('shifts_page'))
        where,params=scope()
        shifts=rows('SELECT * FROM shifts'+where+' ORDER BY shift_name',params)
        ass_where,ass_params=scope('w')
        assignments=rows('''SELECT a.*,w.worker_code,w.full_name,s.shift_name FROM shift_assignments a
              JOIN workers w ON w.worker_id=a.worker_id JOIN shifts s ON s.shift_id=a.shift_id'''+
              ass_where+' ORDER BY a.shift_assignment_id DESC LIMIT 100',ass_params)
        workers=rows('SELECT worker_id,worker_code,full_name FROM workers'+where+' ORDER BY full_name',params)
        factories=rows('SELECT factory_id,factory_name FROM factories WHERE is_active=1'+
                       (' AND factory_id=%s' if params else '')+' ORDER BY factory_name',params)
        return render_template('shifts.html',shifts=shifts,assignments=assignments,workers=workers,factories=factories)

    @app.post('/salary/assignment/<int:assignment_id>/close')
    @login_required
    def close_salary_assignment(assignment_id):
        role('ADMIN','HR')
        try:
            end=as_date(request.form['effective_to'])
            with database() as conn:
                c=conn.cursor(dictionary=True)
                c.execute('''SELECT a.*,w.factory_id FROM worker_salary_assignments a
                   JOIN workers w ON w.worker_id=a.worker_id WHERE a.assignment_id=%s FOR UPDATE''',(assignment_id,))
                a=c.fetchone()
                if not a:abort(404)
                if not permitted_factory(a['factory_id']):abort(403)
                if a['effective_to'] or end<a['effective_from']:raise ValueError('Invalid salary end date')
                c.execute('''SELECT COUNT(*) AS n FROM payroll_records pr JOIN payroll_periods pp ON pp.period_id=pr.period_id
                    WHERE pr.worker_id=%s AND pr.record_status<>'DRAFT' AND pp.month_start>%s''',(a['worker_id'],end))
                if c.fetchone()['n']:raise ValueError('Cannot close an assignment before already-finalized payroll')
                c.execute('UPDATE worker_salary_assignments SET effective_to=%s WHERE assignment_id=%s',(end,assignment_id))
                log_action(c,'CLOSE','worker_salary_assignments',assignment_id,{'end':str(end)})
            flash('Old salary assignment closed','success')
        except (ValueError,mysql.connector.IntegrityError) as err:flash(str(err),'error')
        return redirect(url_for('salary_setup'))

    @app.route('/compliance',methods=['GET','POST'])
    @login_required
    def compliance_page_v2():
        role('ADMIN','HR','COMPLIANCE')
        if request.method=='POST':
            try:
                with database() as conn:
                    c=conn.cursor(dictionary=True)
                    action=request.form.get('action')
                    if action=='rule':
                        fid=as_id(request.form['factory_id'])
                        if not permitted_factory(fid):abort(403)
                        code=request.form['rule_code'].strip().upper()[:60]
                        name=request.form['rule_name'].strip()[:200]
                        if not code or not name:raise ValueError('Rule code and name required')
                        c.execute('''INSERT INTO compliance_rules(factory_id,rule_code,rule_name,rule_description,
                          effective_from,reference_source) VALUES(%s,%s,%s,%s,%s,%s)''',
                          (fid,code,name,request.form.get('rule_description','')[:1000],
                           as_date(request.form['effective_from']),request.form.get('reference_source','')[:255]))
                        log_action(c,'CREATE','compliance_rules',c.lastrowid,{'code':code})
                    elif action=='alert':
                        rid=as_id(request.form['rule_id'])
                        c.execute('SELECT factory_id FROM compliance_rules WHERE rule_id=%s',(rid,))
                        rule=c.fetchone()
                        if not rule:abort(404)
                        if rule['factory_id'] is not None and not permitted_factory(rule['factory_id']):abort(403)
                        wid=as_id(request.form['worker_id']) if request.form.get('worker_id') else None
                        if wid:
                            c.execute('SELECT factory_id FROM workers WHERE worker_id=%s',(wid,))
                            worker=c.fetchone()
                            if not worker:abort(404)
                            if not permitted_factory(worker['factory_id']):abort(403)
                            if rule['factory_id']!=worker['factory_id']:raise ValueError('Rule and worker factory mismatch')
                        severity=request.form['severity']
                        if severity not in ('LOW','MEDIUM','HIGH'):raise ValueError('Invalid severity')
                        msg=request.form['alert_message'].strip()[:500]
                        if not msg:raise ValueError('Message required')
                        c.execute('''INSERT INTO compliance_alerts(rule_id,worker_id,alert_date,severity,alert_message)
                            VALUES(%s,%s,%s,%s,%s)''',(rid,wid,date.today(),severity,msg))
                        log_action(c,'CREATE','compliance_alerts',c.lastrowid,{'rule':rid})
                    elif action=='review':
                        aid=as_id(request.form['alert_id']);status=request.form['alert_status']
                        if status not in ('OPEN','REVIEWING','RESOLVED','DISMISSED'):raise ValueError('Invalid alert status')
                        c.execute('''SELECT r.factory_id FROM compliance_alerts a JOIN compliance_rules r ON r.rule_id=a.rule_id
                            WHERE a.alert_id=%s FOR UPDATE''',(aid,))
                        r=c.fetchone()
                        if not r:abort(404)
                        if r['factory_id'] is not None and not permitted_factory(r['factory_id']):abort(403)
                        c.execute('UPDATE compliance_alerts SET alert_status=%s WHERE alert_id=%s',(status,aid))
                        log_action(c,'UPDATE','compliance_alerts',aid,{'status':status})
                    else:raise ValueError('Invalid compliance action')
                flash('Compliance record saved','success')
            except (ValueError,KeyError,mysql.connector.IntegrityError) as err:return fail(err,'compliance_page_v2')
            return redirect(url_for('compliance_page_v2'))
        where,params=scope('r')
        rules=rows('SELECT r.* FROM compliance_rules r'+where+' ORDER BY r.rule_id DESC',params)
        alerts=rows('''SELECT a.*,r.rule_name,w.worker_code,w.full_name FROM compliance_alerts a
            JOIN compliance_rules r ON r.rule_id=a.rule_id LEFT JOIN workers w ON w.worker_id=a.worker_id'''+
            where+' ORDER BY a.alert_id DESC LIMIT 150',params)
        w_where,w_params=scope()
        workers=rows('SELECT worker_id,worker_code,full_name FROM workers'+w_where+' ORDER BY full_name',w_params)
        factories=rows('SELECT factory_id,factory_name FROM factories WHERE is_active=1'+
                       (' AND factory_id=%s' if w_params else '')+' ORDER BY factory_name',w_params)
        return render_template('compliance.html',rows=alerts,rules=rules,workers=workers,factories=factories)
