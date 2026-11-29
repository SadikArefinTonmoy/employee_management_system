# Employee Management System — Database Design

The full physical schema is `sql/01_schema_v1.sql` (**26 tables**). These simplified Mermaid diagrams show the most relevant PK/FK relationships; FK constraints are authoritative.

## Workforce, leave and attendance

```mermaid
erDiagram
  factories ||--o{ departments : owns
  factories ||--o{ designations : owns
  factories ||--o{ workers : employs
  departments ||--o{ workers : contains
  designations ||--o{ workers : assigned
  workers ||--o{ attendance : records
  workers ||--o{ overtime_requests : submits
  workers ||--o{ leave_requests : requests
  leave_types ||--o{ leave_requests : categorizes
  factories ||--o{ shifts : defines
  shifts ||--o{ shift_assignments : assigned_in
  workers ||--o{ shift_assignments : assigned_to
  workers ||--o{ complaints : files
```

## Salary grades, payroll and final settlement

```mermaid
erDiagram
  factories ||--o{ salary_grades : owns
  salary_grades ||--o{ salary_grade_versions : versions
  workers ||--o{ worker_salary_assignments : salary_history
  salary_grade_versions ||--o{ worker_salary_assignments : applied_to
  factories ||--o{ payroll_policies : policies
  factories ||--o{ payroll_periods : periods
  payroll_periods ||--o{ payroll_records : contains
  workers ||--o{ payroll_records : receives
  payroll_records ||--o{ payroll_items : details
  payroll_records ||--o{ payroll_payments : payments
  workers ||--o| employee_exits : exit_case
  employee_exits ||--o{ settlement_adjustments : adjustments
  payroll_records o|--o| employee_exits : settled_in
  factories ||--o{ compliance_rules : defines
  compliance_rules ||--o{ compliance_alerts : triggers_manual_alerts
```

**Primary Keys:** `worker_id`, `attendance_id`, `payroll_id`, `exit_id` etc.  
**Foreign Keys:** `attendance.worker_id → workers.worker_id`, `employee_exits.worker_id → workers.worker_id`, `employee_exits.final_payroll_id → payroll_records.payroll_id`, etc.

### Viva explanation

A worker has many attendance rows; one month has many payroll rows (one per worker); a payroll row has many earning/deduction components and zero or more payments. There is at most one recorded exit per worker employment ID. Draft settlement allowances and deductions are stored separately. Upon finalization, the settlement becomes a locked payroll record linked to the employee exit.

### Advanced design choices

- Worker status is not enough to represent a financial exit: `employee_exits` captures exact date, reason, calculation record and finalization status.
- Reusable payroll policy is effective-dated (`payroll_policies`).
- `payroll_records.policy_snapshot` makes the salary calculation explainable after policy changes.
- Monetary data use MySQL `DECIMAL`, Python `Decimal`, not binary floating point.
- Avoid hard deleting payroll, workers and exits; retain financial and audit histories.
