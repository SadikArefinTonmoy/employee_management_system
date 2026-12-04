"""Secret-gated, one-time main-admin signup. No unrestricted public ADMIN accounts."""
import hmac
import os
import re

import mysql.connector
from flask import flash, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash

SIGNUP_MARKER = '3.0-owner-signup'  # unique schema_versions.version_no (VARCHAR(20))


def register_owner_admin_signup(app, database):
    @app.route('/admin-signup', methods=['GET', 'POST'])
    def owner_admin_signup():
        if session.get('user_id'):
            return redirect(url_for('dashboard'))

        token = os.environ.get('ADMIN_SIGNUP_CODE', '')
        enabled = (os.environ.get('ADMIN_SIGNUP_ENABLED', '').strip() == '1'
                   and len(token) >= 24 and not token.startswith('REPLACE_WITH_'))
        owner_username = os.environ.get('OWNER_ADMIN_USERNAME', 'main_admin').strip()
        if not re.fullmatch(r'[A-Za-z0-9_.-]{3,80}', owner_username):
            enabled = False

        with database() as db:
            c = db.cursor()
            c.execute('SELECT COUNT(*) FROM schema_versions WHERE version_no=%s', (SIGNUP_MARKER,))
            consumed = bool(c.fetchone()[0])
            c.close()
        available = enabled and not consumed

        if request.method == 'POST':
            password = request.form.get('password', '')
            confirm = request.form.get('confirm_password', '')
            submitted_code = request.form.get('signup_code', '')
            if not available:
                flash('Admin signup is currently closed. Contact the existing administrator.', 'error')
            elif not hmac.compare_digest(submitted_code, token):
                flash('Invalid administrator setup code.', 'error')
            elif not (12 <= len(password) <= 128) or password != confirm:
                flash('Password must have 12–128 characters and both fields must match.', 'error')
            else:
                try:
                    with database() as db:
                        c = db.cursor()
                        # This marker has a unique PK. Only one successful signup is possible,
                        # even if two requests arrive at the same time.
                        c.execute('''INSERT INTO schema_versions (version_no, description)
                                    VALUES (%s,%s)''',
                                  (SIGNUP_MARKER, 'One-time owner admin signup completed'))
                        c.execute('''INSERT INTO users(username,password_hash,user_role,
                                    factory_id,worker_id,must_change_password)
                                    VALUES(%s,%s,'ADMIN',NULL,NULL,0)''',
                                  (owner_username, generate_password_hash(password)))
                        c.close()
                    flash('Main admin account created. You can now sign in.', 'success')
                    return redirect(url_for('login'))
                except mysql.connector.IntegrityError:
                    flash('Admin signup has already been used, or username exists.', 'error')
        return render_template('owner_admin_signup.html', available=available,
                               owner_username=owner_username)
