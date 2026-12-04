"""Employee Management System: beginner-readable Flask and MySQL course project.

Starter features: login, dashboard, factories, department CRUD, worker CRUD.
Future modules already have database tables; business workflows come next.
"""
import json
import os
from functools import wraps

import mysql.connector
from dotenv import load_dotenv
from flask import (Flask, abort, flash, redirect, render_template,
                   request, session, url_for)
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash

from backend.database_connection import database
from backend.input_validation import department_payload, worker_payload

load_dotenv()
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
app = Flask(__name__, template_folder=str(PROJECT_ROOT / 'frontend' / 'templates'),
            static_folder=str(PROJECT_ROOT / 'frontend' / 'static'))
secret = os.getenv("APP_SECRET_KEY", "")
if len(secret) < 32 or secret == "PUT_RANDOM_SECRET_HERE":
    raise RuntimeError("Please set a random APP_SECRET_KEY (32+ characters) in .env")
app.config.update(
    SECRET_KEY=secret,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    WTF_CSRF_ENABLED=True,
)
CSRFProtect(app)


def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return function(*args, **kwargs)
    return wrapper


def edit_required(function):
    @wraps(function)
    @login_required
    def wrapper(*args, **kwargs):
        if session.get("user_role") not in ("ADMIN", "HR"):
            abort(403)
        return function(*args, **kwargs)
    return wrapper


def visible_factory_id():
    """HR can access only their factory; admin can access all factories."""
    if session.get("user_role") == "ADMIN":
        return None
    factory_id = session.get("factory_id")
    if factory_id is None:
        abort(403)
    return factory_id


def permitted_factory(factory_id):
    allowed = visible_factory_id()
    return allowed is None or int(allowed) == int(factory_id)


def fetch_factories():
    with database() as conn:
        cur = conn.cursor(dictionary=True)
        if visible_factory_id() is None:
            cur.execute("SELECT factory_id, factory_name FROM factories WHERE is_active=1 ORDER BY factory_name")
        else:
            cur.execute("SELECT factory_id, factory_name FROM factories WHERE factory_id=%s AND is_active=1",
                        (visible_factory_id(),))
        result = cur.fetchall()
        cur.close()
        return result


def log_action(cur, action, table, record_id, summary):
    """Write audit data in the same transaction as the change."""
    cur.execute(
        "INSERT INTO audit_logs (actor_user_id, action_name, table_name, record_id, change_summary) "
        "VALUES (%s,%s,%s,%s,%s)",
        (session.get("user_id"), action, table, record_id, json.dumps(summary)),
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        with database() as conn:
            cur = conn.cursor(dictionary=True)
            cur.execute("SELECT user_id, username, password_hash, user_role, factory_id, worker_id, must_change_password "
                        "FROM users WHERE username=%s AND is_active=1", (username,))
            user = cur.fetchone()
            cur.close()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session.update(user_id=user["user_id"], username=user["username"],
                           user_role=user["user_role"], factory_id=user["factory_id"],
                           worker_id=user["worker_id"], must_change_password=bool(user["must_change_password"]))
            return redirect(url_for("change_password" if user["must_change_password"] else "dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")


@app.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def dashboard():
    if session.get("user_role") == "WORKER":
        return redirect(url_for("employee_dashboard"))
    if session.get("user_role") == "SUPERVISOR":
        return redirect(url_for("supervisor_dashboard"))
    if session.get("user_role") not in ("ADMIN", "HR"):
        abort(403)
    allowed = visible_factory_id()
    with database() as conn:
        cur = conn.cursor(dictionary=True)
        clause = "" if allowed is None else " WHERE factory_id=%s"
        params = () if allowed is None else (allowed,)
        cur.execute("SELECT COUNT(*) AS total FROM workers" + clause, params)
        total_workers = cur.fetchone()["total"]
        active_clause = " WHERE employment_status='ACTIVE'" + ("" if allowed is None else " AND factory_id=%s")
        cur.execute("SELECT COUNT(*) AS total FROM workers" + active_clause, params)
        active_workers = cur.fetchone()["total"]
        cur.execute("SELECT COUNT(*) AS total FROM departments" + clause, params)
        total_departments = cur.fetchone()["total"]
        cur.execute("SELECT w.worker_code, w.full_name, w.joining_date, d.department_name "
                    "FROM workers w JOIN departments d ON w.department_id=d.department_id "
                    + ("" if allowed is None else "WHERE w.factory_id=%s ")
                    + "ORDER BY w.worker_id DESC LIMIT 5", params)
        recent_workers = cur.fetchall()
        cur.close()
    return render_template("dashboard.html", total_workers=total_workers,
                           active_workers=active_workers,
                           total_departments=total_departments, recent_workers=recent_workers)


@app.route("/workers")
@login_required
def workers():
    if session.get("user_role") not in ("ADMIN", "HR", "SUPERVISOR"):
        abort(403)
    search = request.args.get("q", "").strip()[:100]
    status = request.args.get("status", "ALL").upper()
    if status not in ("ALL", "ACTIVE", "ON_LEAVE", "RESIGNED", "INACTIVE"):
        status = "ALL"
    parts, params = [], []
    allowed = visible_factory_id()
    if allowed is not None:
        parts.append("w.factory_id=%s")
        params.append(allowed)
    if search:
        parts.append("(w.worker_code LIKE %s OR w.full_name LIKE %s)")
        params.extend([f"%{search}%", f"%{search}%"])
    if status != "ALL":
        parts.append("w.employment_status=%s")
        params.append(status)
    if session.get("user_role") == "SUPERVISOR":
        with database() as conn:
            c = conn.cursor(dictionary=True)
            c.execute("SELECT department_id FROM workers WHERE worker_id=%s AND employment_status='ACTIVE'", (session.get("worker_id"),))
            supervisor = c.fetchone()
            c.close()
        if not supervisor:
            abort(403)
        parts.append("w.department_id=%s")
        params.append(supervisor["department_id"])
    where = " WHERE " + " AND ".join(parts) if parts else ""
    with database() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT w.*, f.factory_name, d.department_name, g.designation_name "
                    "FROM workers w "
                    "JOIN factories f ON f.factory_id=w.factory_id "
                    "JOIN departments d ON d.department_id=w.department_id "
                    "JOIN designations g ON g.designation_id=w.designation_id "
                    + where + " ORDER BY w.worker_id DESC LIMIT 200", tuple(params))
        rows = cur.fetchall()
        cur.close()
    return render_template("workers.html", workers=rows, search=search, status=status)


def worker_form_options():
    factories = fetch_factories()
    ids = [f["factory_id"] for f in factories]
    if not ids:
        return factories, [], []
    placeholders = ",".join(["%s"] * len(ids))
    with database() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT department_id, factory_id, department_name, is_active FROM departments "
                    f"WHERE factory_id IN ({placeholders}) ORDER BY department_name", tuple(ids))
        departments = cur.fetchall()
        cur.execute("SELECT designation_id, factory_id, designation_name, is_active FROM designations "
                    f"WHERE factory_id IN ({placeholders}) ORDER BY designation_name", tuple(ids))
        designations = cur.fetchall()
        cur.close()
    return factories, departments, designations


def valid_worker_relations(cur, data):
    if not permitted_factory(data["factory_id"]):
        return False
    cur.execute("SELECT COUNT(*) AS n FROM factories WHERE factory_id=%s AND is_active=1",
                (data["factory_id"],))
    if cur.fetchone()["n"] != 1:
        return False
    cur.execute("SELECT COUNT(*) AS n FROM departments WHERE department_id=%s AND factory_id=%s AND is_active=1",
                (data["department_id"], data["factory_id"]))
    if cur.fetchone()["n"] != 1:
        return False
    cur.execute("SELECT COUNT(*) AS n FROM designations WHERE designation_id=%s AND factory_id=%s AND is_active=1",
                (data["designation_id"], data["factory_id"]))
    return cur.fetchone()["n"] == 1


def render_worker_form(worker=None, errors=None):
    factories, departments, designations = worker_form_options()
    return render_template("worker_form.html", worker=worker or {},
                           factories=factories, departments=departments,
                           designations=designations, errors=errors or [])


@app.route("/workers/new", methods=["GET", "POST"])
@edit_required
def new_worker():
    if request.method == "GET":
        return render_worker_form()
    data, errors = worker_payload(request.form)
    if not errors:
        try:
            with database() as conn:
                cur = conn.cursor(dictionary=True)
                if not valid_worker_relations(cur, data):
                    errors.append("Selected factory, department, or designation is invalid or inactive.")
                elif data["employment_status"] == "RESIGNED":
                    errors.append("Use Exit & Final Settlement to mark a worker resigned.")
                else:
                    cur.execute("INSERT INTO workers (factory_id, worker_code, full_name, phone, email, "
                                "joining_date, department_id, designation_id, employment_status) "
                                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                                (data["factory_id"], data["worker_code"], data["full_name"],
                                 data["phone"] or None, data["email"] or None, data["joining_date"],
                                 data["department_id"], data["designation_id"], data["employment_status"]))
                    new_id = cur.lastrowid
                    log_action(cur, "CREATE", "workers", new_id,
                               {"worker_code": data["worker_code"]})
                cur.close()
            if not errors:
                flash("Worker added successfully.", "success")
                return redirect(url_for("workers"))
        except mysql.connector.IntegrityError:
            errors.append("Worker ID already exists in this factory, or a relationship is invalid.")
    return render_worker_form(dict(request.form), errors), 400


@app.route("/workers/<int:worker_id>/edit", methods=["GET", "POST"])
@edit_required
def edit_worker(worker_id):
    with database() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM workers WHERE worker_id=%s", (worker_id,))
        existing = cur.fetchone()
        cur.close()
    if existing is None:
        abort(404)
    if not permitted_factory(existing["factory_id"]):
        abort(403)
    if existing['employment_status'] == 'RESIGNED':
        abort(403, 'Finalized former employees cannot be edited; preserve their payroll history.')
    if request.method == "GET":
        return render_worker_form(existing)
    data, errors = worker_payload(request.form)
    if not errors:
        try:
            with database() as conn:
                cur = conn.cursor(dictionary=True)
                if not valid_worker_relations(cur, data):
                    errors.append("Selected factory, department, or designation is invalid or inactive.")
                elif data["employment_status"] == "RESIGNED":
                    errors.append("Use Exit & Final Settlement to mark a worker resigned.")
                else:
                    # Keep a worker within the same factory to preserve associated records.
                    if data["factory_id"] != existing["factory_id"]:
                        errors.append("Factory transfer is not supported; this preserves pay history.")
                    else:
                        cur.execute("UPDATE workers SET worker_code=%s, full_name=%s, phone=%s, "
                                    "email=%s, joining_date=%s, department_id=%s, designation_id=%s, "
                                    "employment_status=%s WHERE worker_id=%s",
                                    (data["worker_code"], data["full_name"], data["phone"] or None,
                                     data["email"] or None, data["joining_date"], data["department_id"],
                                     data["designation_id"], data["employment_status"], worker_id))
                        log_action(cur, "UPDATE", "workers", worker_id,
                                   {"worker_code": data["worker_code"], "previous_code": existing["worker_code"]})
                cur.close()
            if not errors:
                flash("Worker updated successfully.", "success")
                return redirect(url_for("workers"))
        except mysql.connector.IntegrityError:
            errors.append("Duplicate Worker ID or database relationship error.")
    return render_worker_form(dict(request.form), errors), 400


@app.post("/workers/<int:worker_id>/toggle")
@edit_required
def toggle_worker(worker_id):
    with database() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT factory_id, employment_status FROM workers WHERE worker_id=%s FOR UPDATE",
                    (worker_id,))
        worker = cur.fetchone()
        if worker is None:
            abort(404)
        if not permitted_factory(worker["factory_id"]):
            abort(403)
        cur.execute("SELECT COUNT(*) AS n FROM employee_exits WHERE worker_id=%s AND exit_status='DRAFT'",(worker_id,))
        if cur.fetchone()['n']:
            abort(400, 'An exit case is open. Complete or cancel it before changing employment status.')
        if worker["employment_status"] not in ("ACTIVE", "INACTIVE"):
            abort(400, "Only Active/Inactive workers can be toggled here.")
        new_status = "INACTIVE" if worker["employment_status"] == "ACTIVE" else "ACTIVE"
        cur.execute("UPDATE workers SET employment_status=%s WHERE worker_id=%s",
                    (new_status, worker_id))
        log_action(cur, "STATUS", "workers", worker_id, {"status": new_status})
        cur.close()
    flash("Worker status updated. History was retained.", "success")
    return redirect(url_for("workers"))


@app.route("/departments")
@login_required
def departments():
    if session.get("user_role") not in ("ADMIN", "HR"):
        abort(403)
    allowed = visible_factory_id()
    with database() as conn:
        cur = conn.cursor(dictionary=True)
        where = "" if allowed is None else " WHERE d.factory_id=%s"
        params = () if allowed is None else (allowed,)
        cur.execute("SELECT d.*, f.factory_name, "
                    "(SELECT COUNT(*) FROM workers w WHERE w.department_id=d.department_id) AS worker_count "
                    "FROM departments d JOIN factories f ON f.factory_id=d.factory_id "
                    + where + " ORDER BY f.factory_name, d.department_name", params)
        rows = cur.fetchall()
        cur.close()
    return render_template("departments.html", departments=rows)


@app.route("/departments/new", methods=["GET", "POST"])
@edit_required
def new_department():
    if request.method == "GET":
        return render_template("department_form.html", department={}, factories=fetch_factories(), errors=[])
    data, errors = department_payload(request.form)
    if not errors and not permitted_factory(data["factory_id"]):
        errors.append("You are not allowed to manage this factory.")
    if not errors:
        try:
            with database() as conn:
                cur = conn.cursor()
                cur.execute("INSERT INTO departments (factory_id, department_name) VALUES (%s,%s)",
                            (data["factory_id"], data["department_name"]))
                log_action(cur, "CREATE", "departments", cur.lastrowid, data)
                cur.close()
            flash("Department created.", "success")
            return redirect(url_for("departments"))
        except mysql.connector.IntegrityError:
            errors.append("This department already exists or the factory was not found.")
    return render_template("department_form.html", department=dict(request.form),
                           factories=fetch_factories(), errors=errors), 400


@app.route("/departments/<int:department_id>/edit", methods=["GET", "POST"])
@edit_required
def edit_department(department_id):
    with database() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM departments WHERE department_id=%s", (department_id,))
        existing = cur.fetchone()
        cur.close()
    if existing is None:
        abort(404)
    if not permitted_factory(existing["factory_id"]):
        abort(403)
    if request.method == "GET":
        return render_template("department_form.html", department=existing,
                               factories=fetch_factories(), errors=[])
    data, errors = department_payload(request.form)
    if not errors and data["factory_id"] != existing["factory_id"]:
        errors.append("Moving a department between factories is not allowed.")
    if not errors:
        try:
            with database() as conn:
                cur = conn.cursor()
                cur.execute("UPDATE departments SET department_name=%s WHERE department_id=%s",
                            (data["department_name"], department_id))
                log_action(cur, "UPDATE", "departments", department_id, data)
                cur.close()
            flash("Department updated.", "success")
            return redirect(url_for("departments"))
        except mysql.connector.IntegrityError:
            errors.append("Another department already uses this name.")
    return render_template("department_form.html", department=dict(request.form),
                           factories=fetch_factories(), errors=errors), 400


@app.post("/departments/<int:department_id>/toggle")
@edit_required
def toggle_department(department_id):
    with database() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT factory_id, is_active FROM departments WHERE department_id=%s FOR UPDATE",
                    (department_id,))
        dept = cur.fetchone()
        if dept is None:
            abort(404)
        if not permitted_factory(dept["factory_id"]):
            abort(403)
        active = 0 if dept["is_active"] else 1
        if not active:
            cur.execute("SELECT COUNT(*) AS n FROM workers WHERE department_id=%s "
                        "AND employment_status IN ('ACTIVE','ON_LEAVE')", (department_id,))
            if cur.fetchone()["n"]:
                flash("Move active workers to another department before deactivating this department.", "error")
                return redirect(url_for("departments"))
        cur.execute("UPDATE departments SET is_active=%s WHERE department_id=%s",
                    (active, department_id))
        log_action(cur, "STATUS", "departments", department_id, {"active": bool(active)})
        cur.close()
    flash("Department status updated; related worker records were retained.", "success")
    return redirect(url_for("departments"))


from backend.attendance_payroll_complaints import register_feature_routes
register_feature_routes(app, database, login_required, visible_factory_id, permitted_factory, log_action)
from backend.shifts_compliance import register_extra_routes
register_extra_routes(app, database, login_required, visible_factory_id, permitted_factory, log_action)
from backend.accounts_roles_dashboards import register_role_routes
register_role_routes(app, database, login_required, log_action)
from backend.notice_board import register_notice_routes
register_notice_routes(app, database, login_required, log_action)


from backend.private_employee_chat import register_employee_private_chat
register_employee_private_chat(app, database, login_required)
from backend.owner_admin_signup import register_owner_admin_signup
register_owner_admin_signup(app, database)

@app.errorhandler(403)
def forbidden(error):
    return render_template("error.html", code=403, message="You do not have permission."), 403


@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", code=404, message="Record or page not found."), 404


@app.errorhandler(mysql.connector.Error)
def mysql_error(error):
    app.logger.exception("Database error")
    return render_template("error.html", code=500,
                           message="Database operation failed. Check server setup and application logs."), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
