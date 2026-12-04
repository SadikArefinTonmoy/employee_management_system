"""Employee-to-employee direct messages. All authorization happens on the server.

Messages are readable by their two participants (and authorized database operators),
not end-to-end encrypted. Users can message active, same-role, same-factory colleagues only. Uses existing CSRFProtect(app) for message POST requests.
"""
from flask import abort, flash, jsonify, redirect, render_template, request, session, url_for

ALLOWED_ROLES = ('ADMIN', 'HR', 'SUPERVISOR', 'WORKER')


def register_employee_private_chat(app, database, login_required):
    def current_employee():
        # Validate active account; employee roles need an active worker link.
        if session.get('user_role') not in ALLOWED_ROLES or not session.get('user_id'):
            abort(403)
        with database() as db:
            c = db.cursor(dictionary=True)
            c.execute('''SELECT u.user_id, u.factory_id, u.user_role,
                             COALESCE(w.full_name, u.username) AS full_name
                      FROM users u LEFT JOIN workers w ON w.worker_id=u.worker_id
                      WHERE u.user_id=%s AND u.is_active=1 AND u.user_role IN
                            ('ADMIN','HR','SUPERVISOR','WORKER')
                        AND (u.user_role IN ('ADMIN','HR')
                            OR (w.worker_id IS NOT NULL AND w.employment_status='ACTIVE'
                                AND w.factory_id=u.factory_id))''',
                      (session['user_id'],))
            account = c.fetchone()
            c.close()
        if not account or account['factory_id'] != session.get('factory_id') or account['user_role'] != session.get('user_role'):
            abort(403)
        return account

    def permitted_peer(peer_id, me):
        # Enforce same role/factory on every conversation endpoint.
        if peer_id == me['user_id']:
            abort(404)
        with database() as db:
            c = db.cursor(dictionary=True)
            c.execute('''SELECT u.user_id, COALESCE(w.full_name, u.username) AS full_name,
                             COALESCE(w.worker_code, u.user_role) AS worker_code,
                             w.phone AS phone, w.email AS email
                      FROM users u LEFT JOIN workers w ON w.worker_id=u.worker_id
                      WHERE u.user_id=%s AND u.user_role=%s
                        AND u.factory_id <=> %s AND u.is_active=1
                        AND (u.user_role IN ('ADMIN','HR')
                            OR (w.worker_id IS NOT NULL AND w.employment_status='ACTIVE'
                                AND w.factory_id=u.factory_id))''',
                      (peer_id, me['user_role'], me['factory_id']))
            peer = c.fetchone()
            c.close()
        if not peer:
            abort(404)
        return peer

    def colleague_list(me):
        # Show only active same-role, same-factory colleagues.
        with database() as db:
            c = db.cursor(dictionary=True)
            c.execute('''SELECT u.user_id, COALESCE(w.full_name, u.username) AS full_name,
                             COALESCE(w.worker_code, u.user_role) AS worker_code
                      FROM users u LEFT JOIN workers w ON w.worker_id=u.worker_id
                      WHERE u.user_role=%s AND u.is_active=1
                        AND u.factory_id <=> %s AND u.user_id<>%s
                        AND (u.user_role IN ('ADMIN','HR')
                            OR (w.worker_id IS NOT NULL AND w.employment_status='ACTIVE'
                                AND w.factory_id=u.factory_id))
                      ORDER BY full_name, worker_code LIMIT 300''',
                      (me['user_role'], me['factory_id'], me['user_id']))
            colleagues = c.fetchall()
            c.close()
        return colleagues

    @app.get('/messages')
    @login_required
    def employee_messages():
        me = current_employee()
        return render_template('employee_messages.html', colleagues=colleague_list(me))

    @app.get('/messages/colleagues')
    @login_required
    def employee_chat_colleagues():
        me = current_employee()
        contacts = colleague_list(me)
        response = jsonify({'colleagues': [
            {'user_id': c['user_id'], 'full_name': c['full_name'],
             'worker_code': c['worker_code'],
             'url': url_for('employee_conversation', peer_id=c['user_id'])}
            for c in contacts
        ]})
        response.headers['Cache-Control'] = 'no-store'
        return response

    @app.route('/messages/<int:peer_id>', methods=['GET', 'POST'])
    @login_required
    def employee_conversation(peer_id):
        me = current_employee()
        peer = permitted_peer(peer_id, me)
        if request.method == 'POST':
            message = request.form.get('message', '').strip()
            if not message or len(message) > 2000:
                flash('Message must contain 1 to 2000 characters.', 'error')
                return redirect(url_for('employee_conversation', peer_id=peer_id))
            with database() as db:
                c = db.cursor()
                # Prevent accidental rapid repeats on constrained free hosting.
                c.execute('''SELECT EXISTS(
                      SELECT 1 FROM direct_messages WHERE sender_user_id=%s
                      AND recipient_user_id=%s AND created_at > (NOW() - INTERVAL 1 SECOND)
                      )''', (me['user_id'], peer_id))
                too_fast = c.fetchone()[0]
                if too_fast:
                    flash('Please send one message at a time.', 'error')
                else:
                    c.execute('''INSERT INTO direct_messages
                           (sender_user_id, recipient_user_id, message_text)
                           VALUES (%s,%s,%s)''', (me['user_id'], peer_id, message))
                c.close()
            return redirect(url_for('employee_conversation', peer_id=peer_id))
        with database() as db:
            c = db.cursor(dictionary=True)
            c.execute('''SELECT message_id, sender_user_id, recipient_user_id,
                      message_text, created_at, read_at FROM direct_messages
                      WHERE (sender_user_id=%s AND recipient_user_id=%s)
                         OR (sender_user_id=%s AND recipient_user_id=%s)
                      ORDER BY message_id DESC LIMIT 100''',
                      (me['user_id'], peer_id, peer_id, me['user_id']))
            rows = c.fetchall()
            c.execute('''UPDATE direct_messages SET read_at=NOW()
                        WHERE sender_user_id=%s AND recipient_user_id=%s AND read_at IS NULL''',
                      (peer_id, me['user_id']))
            c.close()
        rows.reverse()
        return render_template('employee_conversation.html', messages=rows, peer=peer,
                               current_user_id=me['user_id'])

    @app.get('/messages/<int:peer_id>/updates')
    @login_required
    def employee_conversation_updates(peer_id):
        me = current_employee()
        permitted_peer(peer_id, me)
        try:
            after = max(0, int(request.args.get('after', '0')))
        except ValueError:
            abort(400)
        with database() as db:
            c = db.cursor(dictionary=True)
            c.execute('''SELECT message_id, sender_user_id, message_text, created_at
                      FROM direct_messages
                      WHERE message_id>%s AND
                      ((sender_user_id=%s AND recipient_user_id=%s)
                      OR (sender_user_id=%s AND recipient_user_id=%s))
                      ORDER BY message_id LIMIT 100''',
                      (after, me['user_id'], peer_id, peer_id, me['user_id']))
            rows = c.fetchall()
            c.close()
        return jsonify({'messages': [
            {'id': r['message_id'], 'mine': r['sender_user_id'] == me['user_id'],
             'text': r['message_text'], 'created_at': r['created_at'].isoformat()}
            for r in rows
        ]})
