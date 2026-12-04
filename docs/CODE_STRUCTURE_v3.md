# Employee Management System — Feature-to-File Map (v3.0)

The root directory is the **Python backend**. `app.py` is deliberately retained as the entry point because both local startup and Render's `gunicorn app:app` depend on it.

| Area | File | Feature |
| --- | --- | --- |
| Backend | `app.py` | Flask setup, login/logout, main dashboard, workers, departments, module registration |
| Backend | `db.py` | MySQL connection, commit/rollback context |
| Backend | `accounts_roles_dashboards.py` | Admin-created accounts, passwords, employee/supervisor dashboards, employee complaints |
| Backend | `attendance_payroll_complaints.py` | Attendance, overtime, leave, payroll, final settlement and HR complaint handling |
| Backend | `shifts_compliance.py` | Shift assignments, compliance rules and alerts |
| Backend | `notice_board.py` | Notice publishing, listing, updates |
| Backend | `employee_private_chat.py` | Authorization and private 1:1 messages, polling endpoint |
| Backend | `owner_admin_signup.py` | One-time secret-gated main admin signup |
| Backend | `salary_math.py` | Salary calculation formulas |
| Backend | `validators.py` | Input validation |
| Frontend | `frontend/templates/base.html` | Header, top three links, hamburger dropdown, shared layout |
| Frontend | `frontend/templates/login.html` | Login + Admin Sign Up link |
| Frontend | `frontend/templates/owner_admin_signup.html` | Secure main admin registration |
| Frontend | `frontend/templates/employee_messages.html` | Colleague directory |
| Frontend | `frontend/templates/employee_conversation.html` | Personal chat thread |
| Frontend | `frontend/templates/employee_dashboard.html` | Employee overview |
| Frontend | `frontend/templates/supervisor_dashboard.html` | Supervisor overview |
| Frontend | `frontend/templates/notices.html` | Notice Board |
| Frontend | `frontend/templates/complaints.html`, `frontend/templates/employee_complaints.html` | Complaint UI |
| Frontend | `frontend/static/style.css`, `frontend/static/landscape.css`, `frontend/static/ui_cleanup.css` | Existing visual styles |
| Frontend | `frontend/static/menu_chat_v3.css` | Compact navigation and messaging styles |
| SQL | `database/sql/01_schema_v1.sql` | Original 26 tables |
| SQL | `database/sql/07_role_upgrade.sql` | Account roles/worker linking |
| SQL | `database/sql/08_complaints_noticeboard.sql` | 27th table: notices |
| SQL | `database/sql/09_private_employee_chat.sql` | 28th table: direct_messages |
| Tests | `tests/` | Existing unit tests (plus manual role/privacy tests required) |

## Security and onboarding
- `WORKER` and `SUPERVISOR` sessions can only open their own conversations with *active, account-linked* coworkers in the same factory.
- Every direct-message query checks the participants server-side. Chat is persisted in MySQL, not end-to-end encrypted.
- Existing administrators **continue to log in**. The signup page is only for **secret-authorized, one-time main admin setup**. Normal staff accounts remain administrator-provisioned.
- Never place `.env`, admin signup codes, database backup files, or chat records in the public GitHub repository.
- Admin signup has no email verification or password reset flow. Keep it disabled on public deployments except during explicit setup.
