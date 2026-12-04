# Employee Management System — Installation and Setup Guide

## 1. System Requirements

Before setting up the project, ensure the following software is installed:

- Python 3.11 or 3.12 (recommended)
- MySQL Server 8.0 or later
- MySQL Workbench
- Visual Studio Code
- Git (optional)

## 2. Project Setup Instructions

**Step 1: Open the Project**

Download or clone the Employee Management System repository from GitHub.

Extract the ZIP file if downloaded, and open the `Employee_Management_System` folder in Visual Studio Code.

**Step 2: Prepare the Database**

Open MySQL Workbench and connect to your MySQL Server using an administrator account.

Execute the following SQL scripts in order:

1. `database/sql/01_schema_v1.sql` — Creates the `employee_management_system` database and its 26 tables.
2. `database/sql/02_demo_setup.sql` — Inserts demonstration records, including a fictional factory, sample employees W001 and W002, salary grades, and payroll policies.

**Step 3: Create the MySQL Application User**

1. Copy `database/sql/03_create_app_user.example.sql`.
2. Save the copy as `database/sql/03_create_app_user.sql`.
3. Replace `REPLACE_WITH_A_STRONG_PASSWORD` with a strong, unique password.
4. Execute the copied SQL script in MySQL Workbench using the administrator account.
5. Keep the original example file unchanged.

**Security Note:** Never upload the actual database password or the configured `03_create_app_user.sql` file to GitHub.

**Step 4: Configure Environment Variables**

Copy `.env.example` and rename the copy to `.env`.

Update the MySQL connection settings using your local database credentials.

Set `MYSQL_PASSWORD` to the same password used when creating the MySQL application user.

Generate a secure Flask application secret key by running:

```powershell
py -c "import secrets;print(secrets.token_hex(32))"
```

Copy the generated value into `APP_SECRET_KEY` in your local `.env` file.

Never commit `.env` to GitHub.

**Step 5: Install Python Dependencies**

Run the following file:

```powershell
.\setup_windows.bat
```

This installs the required Python packages and prepares the project environment.

**Step 6: Verify the Database Connection**

Open the VS Code terminal and execute:

```powershell
.\.venv\Scripts\python.exe check_db.py
```

A successful connection should confirm access to the `employee_management_system` database.

**Step 7: Create an Administrator Account**

Execute:

```powershell
.\.venv\Scripts\python.exe create_admin.py
```

Follow the terminal instructions to create the administrator username and password.

**Step 8: Start the Application**

Run:

```powershell
.\run_windows.bat
```

Open a web browser and visit:

http://127.0.0.1:5000

Log in using the administrator credentials.

## 3. Example: Mid-Month Employee Resignation and Final Salary Settlement

The system supports final salary settlement when an employee leaves before completing a full working month.

### Example Employee Information

| Field | Value |
|---|---|
| Employee ID | W002 |
| Joining Date | November 1, 2026 |
| Monthly Basic Salary | BDT 18,000 |
| Last Working Day | November 15, 2026 |
| Service Days | 15 days |
| Salary Divisor | 30 days |

### Step 1: Initiate Employee Exit

Open the **Exit Settlement** section.

Select employee W002 and enter the last working day as `2026-11-15`.

### Step 2: Calculate Prorated Salary

Assuming there are no unpaid absence days, the basic salary is calculated as:

**Prorated Salary = Monthly Salary × Service Days / Salary Divisor**

Prorated Salary = 18,000 × 15 / 30

**Final Prorated Basic Salary = BDT 9,000**

### Step 3: Review Additional Payments and Deductions

Authorized users can review and enter applicable adjustments, including:

- Approved overtime payments
- Leave encashment
- Additional reviewed employee dues
- Advance salary recovery
- Other legally permitted deductions

These adjustments are reviewed separately before finalizing the settlement.

### Step 4: Finalize the Settlement

Review the settlement preview and select **Finalize Settlement**.

The employee's status will change to `RESIGNED`.

The system prevents duplicate salary posting for the same employee and settlement period.

### Step 5: Record the Payment

Open the **Payslip** section and record the settlement payment.

**Important:** This feature maintains payment records in the database. It does not perform actual bank transfers or financial transactions.

## 4. Important Payroll and Legal Considerations

The Employee Management System is an educational database project designed to demonstrate practical HR and payroll workflows.

The system includes two demonstration salary-proration policies:

- `CALENDAR_DAYS` — Uses the actual number of calendar days in the relevant month.
- `FIXED_30` — Uses a fixed 30-day divisor.

A 30-day divisor is not necessarily mandatory for every organization in Bangladesh.

For real-world deployment, current employment laws, leave policies, notice requirements, employee benefits, gratuity rules, and legally permitted deductions must be verified.

The application is not a certified payroll or labor-law compliance system.

## 5. Additional Documentation

For detailed project features, database structure, and technical information, refer to:

- `README.md` — Main project documentation
- `docs/ER_DIAGRAM.md` — Database relationship documentation
- `docs/TEST_CHECKLIST.md` — System testing checklist
- `database/sql/05_sql_queries_for_viva.sql` — SQL demonstration queries for the DBMS viva

---

**Project:** Employee Management System   
**Technology:** Python Flask, MySQL, HTML, CSS, JavaScript  
**Project Type:** University DBMS Laboratory Project