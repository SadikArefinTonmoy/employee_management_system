"""Notice Board for the Employee Management System.

Only Admin can publish or unpublish notices. All signed-in users can read
published, unexpired notices. No existing payroll or user data is changed.
"""
from datetime import date

from flask import abort, flash, redirect, render_template, request, session, url_for


def register_notice_routes(app, database, login_required, log_action):
    @app.route('/notices', methods=['GET', 'POST'])
    @login_required
    def notices_page():
        role = session.get('user_role')
        if role not in ('ADMIN', 'HR', 'SUPERVISOR', 'WORKER'):
            abort(403)

        if request.method == 'POST':
            if role != 'ADMIN':
                abort(403)
            action = request.form.get('action', '')
            if action == 'create':
                title = request.form.get('title', '').strip()
                body = request.form.get('body', '').strip()
                expiry_text = request.form.get('expires_on', '').strip()
                if not title or not body or len(title) > 160 or len(body) > 5000:
                    flash('Title (max 160) and message (max 5000) are required.', 'error')
                    return redirect(url_for('notices_page'))
                try:
                    expiry = date.fromisoformat(expiry_text) if expiry_text else None
                except ValueError:
                    flash('Invalid expiration date.', 'error')
                    return redirect(url_for('notices_page'))
                if expiry is not None and expiry < date.today():
                    flash('Expiration date cannot be in the past.', 'error')
                    return redirect(url_for('notices_page'))
                with database() as conn:
                    cur = conn.cursor()
                    cur.execute(
                        '''INSERT INTO notices(title, body, created_by, expires_on, is_published)
                           VALUES(%s, %s, %s, %s, 1)''',
                        (title, body, session['user_id'], expiry),
                    )
                    log_action(cur, 'CREATE', 'notices', cur.lastrowid, {'title': title})
                flash('Notice published successfully.', 'success')
                return redirect(url_for('notices_page'))

            if action in ('publish', 'unpublish'):
                try:
                    notice_id = int(request.form.get('notice_id', '0'))
                except (ValueError, TypeError):
                    abort(400)
                if notice_id < 1:
                    abort(400)
                published = 1 if action == 'publish' else 0
                with database() as conn:
                    cur = conn.cursor(dictionary=True)
                    cur.execute('SELECT notice_id FROM notices WHERE notice_id=%s FOR UPDATE', (notice_id,))
                    if not cur.fetchone():
                        abort(404)
                    cur.execute('UPDATE notices SET is_published=%s WHERE notice_id=%s', (published, notice_id))
                    log_action(cur, 'UPDATE', 'notices', notice_id, {'is_published': bool(published)})
                flash('Notice visibility updated.', 'success')
                return redirect(url_for('notices_page'))
            abort(400)

        with database() as conn:
            cur = conn.cursor(dictionary=True)
            if role == 'ADMIN':
                cur.execute('''SELECT n.*, u.username AS publisher
                               FROM notices n JOIN users u ON u.user_id=n.created_by
                               ORDER BY n.created_at DESC, n.notice_id DESC LIMIT 100''')
            else:
                cur.execute('''SELECT n.*, u.username AS publisher
                               FROM notices n JOIN users u ON u.user_id=n.created_by
                               WHERE n.is_published=1
                                 AND (n.expires_on IS NULL OR n.expires_on>=CURRENT_DATE())
                               ORDER BY n.created_at DESC, n.notice_id DESC LIMIT 100''')
            notices = cur.fetchall()
        return render_template('notices.html', notices=notices, can_manage=(role == 'ADMIN'))
