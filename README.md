# Employee Management System

**DBMS Course:** ICE 3324 — Database Management Lab  
**Stack:** Python 3.11+ · Flask · MySQL 8.0.16+ · HTML/CSS/JavaScript · MySQL Workbench  
**Context:** Fictional Bangladesh garment factory; suitable for a 3-person university team.  
**Project version:** 2.0 — newly reconstructed from the earlier course prototype, with mid-month employee exits and final salary settlement.
5. Copy `database/sql/03_create_app_user.example.sql` to `database/sql/03_create_app_user.sql`. Replace the example password with a strong password. Execute the copied SQL file in MySQL Workbench and use the same password in your local `.env` file. Never upload actual passwords to GitHub.
## What is included?

- Admin login with hashed password and CSRF protection.
- Dashboard, employee and department management (create, view, edit, deactivate).
- Shift creation, shift assignment and closing dated shift assignments.
- Monthly salary grades, effective-dated salary versions, worker salary assignments, and configurable factory payroll policy.
- Attendance record and correction, overtime request and approval, leave requests and approval.
- Monthly per-worker payroll draft, detailed payslip, finalize and partial/full payment posting.
- **Mid-month resignation / final settlement:** last working day, calendar-day or fixed-30 proration, recorded unpaid days, approved overtime, manually reviewed additional dues and lawful deductions, locked final payslip, RESIGNED status, payment history.
- Worker complaints, manual compliance rule/alert review, audit history.
- SQL DDL, DML, CRUD, joins, aggregates, correlated queries, stored procedure, view, PK/FK, CHECK, UNIQUE and transaction examples for viva.

> **Important scope:** The code implements educational workflows, not a certified HR/payroll or labour-law compliance product. Full automated Bangladesh legal separation benefits are NOT claimed. No actual financial transfer is performed. Use fictional employee data only.

## Windows setup (beginner-friendly)

**0. Install:** Python, MySQL Server 8.x, MySQL Workbench and VS Code. **Python 3.11 or 3.12 is recommended.**

**1. Extract the ZIP** and open folder `Employee_Management_System` in VS Code.

**2. Prepare MySQL in Workbench** (sign in as your MySQL admin user). Execute these scripts IN ORDER using `File > Open SQL Script` and the lightning-bolt Execute button:

1. `database/sql/01_schema_v1.sql` — database `employee_management_system`, 26 tables
2. `database/sql/02_demo_setup.sql` — fictional factory, departments, positions, salary policy and TWO example workers W001/W002
3. Copy `database/sql/03_create_app_user.example.sql` to `database/sql/03_create_app_user.sql`. Replace the example password with your own strong password. Run the copied SQL file in MySQL Workbench and use the same password in your local `.env` file. Never upload real passwords to GitHub.
4. Optional: `database/sql/04_sample_workers.sql` adds W003; `database/sql/06_optional_advanced_sql.sql` adds views/procedures for demonstration.

**3. Configure:** In the project folder, copy `.env.example` to `.env` and edit it with Notepad. Example:

```env
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_DATABASE=employee_management_system
MYSQL_USER=ems_app
MYSQL_PASSWORD=YOUR_STRONG_PASSWORD_FROM_SQL_SCRIPT
APP_SECRET_KEY=YOUR_OWN_64_CHARACTER_RANDOM_HEX_STRING
```

Generate a secret in PowerShell:

```powershell
py -c "import secrets; print(secrets.token_hex(32))"
```

Never upload `.env` to GitHub. Keep the app on your PC/LAN for demo only; it has no production security review.

**4. Install Python dependencies:** Double-click `setup_windows.bat` or use PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**5. Verify MySQL and create admin:**

```powershell
.\.venv\Scripts\python.exe check_db.py
.\.venv\Scripts\python.exe create_admin.py
```

Choose an admin username and a password **at least 12 characters**. Admin creation is interactive; there are no default admin passwords.

**6. Start:** Double-click `run_windows.bat` or run:

```powershell
.\.venv\Scripts\python.exe app.py
```

Open `http://127.0.0.1:5000` in your browser and sign in.

### Quick demonstration of the NEW feature

Run with the sample data from script 02. The example salary grade totals **BDT 18,000** monthly (Basic 10,000; House 5,000; Medical 750; Transport 450; Food 1,800).

1. Login -> open **Salary Setup**. Verify factory policy `CALENDAR_DAYS`, overtime rate BDT 100/hour, and workers W001/W002 salary assignments.
2. Optionally open **Attendance** and set W002 present or absent days for November 2026. **Unrecorded days are assumed payable** in this demo—HR must check before finalizing.
3. Open **Exit Settlement** -> select `W002` (joined 2026-11-01) -> last working day `2026-11-15` -> reason `RESIGNATION` -> submit.
4. Open the exit draft. It should show November 1–15 = **15 calendar service days**, 30-day divisor, and **BDT 9,000** base gross before approved OT, other dues or deductions (if no unpaid days).
5. Optionally add reviewed adjustments: `LEAVE_ENCASHMENT` +BDT 1,000; `ADVANCE_RECOVERY` -BDT 500. The preview then shows BDT 9,500. If you additionally approve 6 hours of OT at the demo rate BDT 100/h, net becomes BDT 10,100.
6. Check the acknowledgement and click **Finalize Settlement**. Employee becomes RESIGNED; the same month's payroll cannot be paid a second time.
7. Open payslip and **Record Payment**. The system logs the amount and remaining balance. It does not send actual money.

**Different scenarios** to demonstrate: Joining 7 November and leaving 15 November (9 days); January has 31 days; February 2028 has 29; absent half-day; duplicate finalization; partial payment and attempt to overpay.

## Mid-month salary calculation

`Payable days = employment calendar days overlapping the salary month − recorded unpaid absence days` (in `FIXED_30` mode, a full month's credited days become 30). Includes calendar weekends and holidays within service period; approved unpaid leave is subtracted, while paid leave is not. Explicit `ABSENT = 1` and `HALF_DAY = 0.5` are subtracted. Conflicting absence entries are deduplicated by date. This is a demo calculation policy, not a universal statutory formula.

```
Monthly wage = Basic + House + Medical + Transport + Food
Prorated regular wage = Sum of each wage component × payable days / divisor
Approved overtime = approved minutes / 60 × configured rate per hour
Net settlement = prorated regular wage + overtime + reviewed extra dues − reviewed deductions
```

**Divisor:** `CALENDAR_DAYS` = actual days in month (28/29/30/31); `FIXED_30` = demo 30-day policy. The application stores a policy snapshot and itemized wage components with each payslip.

**Legal safeguards:** Employment class, resignation vs termination, notice, benefits based on tenure, annual leave encashment, gratuity, provident fund, outstanding bonus and final-payment timing may differ. These are **not** auto-calculated; the HR/Accounts operator must verify the governing law, contract, wage gazette and authorized payroll policy and enter any due components. Example sources to verify independently: Bangladesh Labour Rules 2015 (and subsequent amendments), Bangladesh Labour Act 2006 as amended, and relevant wage gazettes. Do not use fixed demo rate BDT 100/hour for real payroll.

## Database design

**26 tables:** `schema_versions`, `factories`, `departments`, `designations`, `salary_grades`, `salary_grade_versions`, `workers`, `worker_salary_assignments`, `shifts`, `shift_assignments`, `attendance`, `users`, `overtime_requests`, `leave_types`, `leave_requests`, `payroll_periods`, `payroll_records`, `payroll_items`, `payroll_payments`, `compliance_rules`, `compliance_alerts`, `complaints`, `audit_logs`, **`payroll_policies`**, **`employee_exits`**, **`settlement_adjustments`**.

**Important SQL integrity mechanisms**:

- UNIQUE `(factory_id, worker_code)` avoids duplicate Worker ID inside a factory.
- UNIQUE `(worker_id, work_date)` prevents duplicate attendance for the same date.
- UNIQUE `(period_id, worker_id)` prevents duplicate payroll for one person and month, even when there is an exit.
- UNIQUE `employee_exits(worker_id)` protects against repeat resignation cases in the same employment record (rehire would need a new employment record).
- `SELECT ... FOR UPDATE` and MySQL InnoDB transactions protect payroll finalization and payment from conflicting concurrent requests.
- `audit_logs` record meaningful changes, salary-grade versions and `policy_snapshot` preserve historical context.
- Proper foreign keys prevent orphan references.

See `docs/ER_DIAGRAM.md` and `database/sql/05_sql_queries_for_viva.sql` for relational diagrams and SQL.

## Testing and project status

Run the offline 15-day demo using `python demo_half_month_salary.py`, or run all offline math and validation tests:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

**Tests run in authoring environment:** 17 pure Python validation/calculation unit tests passed, and all 20 HTML templates parsed. `python -m py_compile` passed. **Not run here:** Flask/MySQL integration, SQL schema execution, live web login, or full UI end-to-end testing, because this authoring environment did not have a MySQL server or the Flask dependencies and could not download them. Execute `docs/TEST_CHECKLIST.md` on Windows before submission.

**Known scope limits:** Demo UI is not a certified attendance/biometric system; no bulk payroll generation, live bank/MFS integration, automatic full statutory settlement, employee self-service portal, or fully automatic compliance detection. Some master data (factory, designation) are seeded from SQL. Future rule changes effective within a month need explicit HR review. Export/print uses browser printing; no production payslip PDF generator.

## Team contribution plan (3 people)

- Member 1: Frontend UI, forms, dashboards and testing.
- Member 2: MySQL design, schema, SQL queries, ER diagram and testing.
- Member 3: Flask backend, salary calculations, transaction correctness and testing.

Create a shared **GitHub repository**. All three should make meaningful commits, maintain README and show working database interactions for DBMS demonstration.
## Installation Guide

For complete installation and configuration instructions, see:

[English Setup Guide](SETUP_GUIDE_EN.md)

## Version 3.0 — Compact Navigation, Main Admin Signup, Private Messaging

See [v3 source code map](docs/CODE_STRUCTURE_v3.md).
Run `database/sql/09_private_employee_chat.sql` in both local and online databases **before** deploying v3.
Admin signup is disabled by default. To authorize a one-time Main Admin signup,
set `ADMIN_SIGNUP_ENABLED=1`, `OWNER_ADMIN_USERNAME`, and a random, private
24+ character `ADMIN_SIGNUP_CODE` in `.env` or Render environment variables.
Turn signup off again immediately after account creation. Normal account provisioning
remains available on the Accounts page.
Employee and supervisor accounts linked to active workers may send private text messages
within their factory. MySQL stores messages; this is **not end-to-end encrypted**.


## Updated project folders (v3.3)
Python logic: `backend/` (entry point remains `app.py`). UI: `frontend/templates/` and `frontend/static/`. MySQL scripts: `database/sql/`. See `docs/PROJECT_STRUCTURE_v33.md`.
The login/role rules, complaint lifecycle, payroll calculation and database schema are unchanged.
