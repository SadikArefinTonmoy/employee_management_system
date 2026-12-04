# Employee Management System — Project Source Map (v3.3)

Keep `app.py` in the root; this is the stable entry point for `python app.py` and Render's `gunicorn app:app`. The remainder of the application is grouped by responsibility.

```text
Employee_Management_System/
├── app.py                         # Flask entry point (Render/local)
├── backend/                       # Python business logic and services
│   ├── application.py             # Flask configuration, login, dashboard, employees/departments
│   ├── database_connection.py     # MySQL connector and transaction context
│   ├── accounts_roles_dashboards.py # Admin/HR/Supervisor/Employee roles, accounts
│   ├── attendance_payroll_complaints.py # Attendance, leave, payroll, complaints, exits
│   ├── shifts_compliance.py       # Shifts and compliance records
│   ├── notice_board.py            # Notices publish/read
│   ├── private_employee_chat.py   # Same-role, same-factory private messages
│   ├── owner_admin_signup.py      # One-time secret-gated admin signup
│   ├── salary_calculations.py     # Proration and money calculations
│   ├── input_validation.py        # Form validation
│   ├── check_database_connection.py  # MySQL health check
│   ├── create_admin_account.py    # Local admin account setup
│   └── demo_half_month_salary.py  # Offline example
├── frontend/
│   ├── templates/                 # All Jinja HTML templates
│   └── static/                    # CSS and JS
│       ├── refined_ui_v33.css     # Vertical menu and messenger chat styles
│       ├── menu_chat_v3.css       # Original menu/chat widget styles
│       └── employee_chat_launcher.js # Bottom-right chat picker
├── database/
│   └── sql/                       # Database schema, seed, migration scripts
│       ├── 01_schema_v1.sql
│       ├── 02_demo_setup.sql
│       ├── 07_role_upgrade.sql
│       ├── 08_complaints_noticeboard.sql
│       └── 09_private_employee_chat.sql
├── tests/                          # Pure unit tests
├── docs/                           # ER diagram, project map, test checklists
├── db.py, salary_math.py, validators.py  # Old import compatibility wrappers
├── check_db.py, create_admin.py    # Old command compatibility wrappers
├── requirements.txt
├── .env.example                     # No real passwords
└── run_windows.bat / setup_windows.bat
```

## Backend and frontend responsibility

- **Backend:** `backend/application.py` and feature route modules. Enforces login/role permissions and calls MySQL through `backend/database_connection.py`.
- **Frontend:** `frontend/templates/` (Jinja pages) and `frontend/static/` (CSS/JS). No access control is based only on hiding buttons.
- **Database:** `database/sql/` maintains structure/seed/migrations; currently 28 tables if notice and direct-message migrations were executed.
- **Tests:** `tests/` unit tests; run `python -m pytest -q` with the project environment.

## Important compatibility

- Keep root `app.py` so **Render Start Command is still `gunicorn app:app`**.
- Keep root `check_db.py` and `create_admin.py` for existing course setup instructions.
- Existing MySQL database is not renamed or modified by the v3.3 installer. Do **not** re-run old migrations.
- Actual credential file `database/sql/03_create_app_user.sql` remains private and ignored by Git.

## Changes requested by the instructor

1. Left side compact menu with **one vertical column**, Change Password and Sign Out in menu footer, three frequent links at top.
2. Signup is **secret-gated, one-time only and disabled by default**. It is NOT a public unrestricted admin signup.
3. Organized backend, frontend, database, tests and documentation source trees.
4. Bottom-right blue 3-dot bubble opens same-role colleague picker on authenticated pages. Admin↔Admin, HR↔HR, Supervisor↔Supervisor, Employee↔Employee only. Actual messaging is within the same factory and MySQL-backed. These messages are **not end-to-end encrypted**.
5. Messenger-style conversation bubbles and compose box.
6. Remove redundant `(Factory 1)` in dropdown labels and instructional clutter without modifying the relational constraints.

## Before deployment

- Local test all roles, complaint workflow, notices, salary, signup and messaging.
- Check `git status`/`git diff` and **never commit `.env`, password-containing SQL, or cloud backups**.
- If Clever Cloud already has `direct_messages`, **do not run the migration again**.
- Push tested changes to GitHub, then Render Manual Deploy (for Public Git Repository connection).
