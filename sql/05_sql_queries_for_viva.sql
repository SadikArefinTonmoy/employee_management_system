-- Run in MySQL Workbench after installing the schema.
-- Some queries will show no results until corresponding modules have data.
USE employee_management_system;

-- 1. JOIN: each worker with department and designation.
SELECT w.worker_code, w.full_name, f.factory_name,
       d.department_name, g.designation_name, w.employment_status
FROM workers w
JOIN factories f ON f.factory_id = w.factory_id
JOIN departments d ON d.department_id = w.department_id
JOIN designations g ON g.designation_id = w.designation_id
ORDER BY f.factory_name, d.department_name, w.worker_code;

-- 2. GROUP BY + LEFT JOIN: department-wise active workers (also shows empty departments).
SELECT d.department_name,
       COUNT(w.worker_id) AS active_worker_count
FROM departments d
LEFT JOIN workers w ON w.department_id = d.department_id
                   AND w.employment_status = 'ACTIVE'
GROUP BY d.department_id, d.department_name
ORDER BY active_worker_count DESC;

-- 3. Subquery: workers without a salary grade assignment.
SELECT w.worker_code, w.full_name
FROM workers w
WHERE NOT EXISTS (
    SELECT 1 FROM worker_salary_assignments a
    WHERE a.worker_id = w.worker_id
);

-- 4. Aggregate attendance by worker for a specific month (demo: November 2026).
SELECT w.worker_code, w.full_name,
       COALESCE(SUM(a.attendance_status = 'PRESENT'), 0) AS present_days,
       COALESCE(SUM(a.attendance_status = 'ABSENT'), 0) AS absent_days
FROM workers w
LEFT JOIN attendance a ON a.worker_id = w.worker_id
                      AND a.work_date >= '2026-11-01'
                      AND a.work_date < '2026-12-01'
GROUP BY w.worker_id, w.worker_code, w.full_name;

-- 5. Pending overtime approvals.
SELECT w.worker_code, w.full_name, o.started_at, o.ended_at, o.requested_minutes
FROM overtime_requests o
JOIN workers w ON w.worker_id = o.worker_id
WHERE o.approval_status = 'PENDING'
ORDER BY o.started_at;

-- 6. Worker salary summary after the payroll module is implemented.
SELECT p.month_start, w.worker_code, w.full_name,
       r.gross_amount, r.deduction_amount, r.net_amount
FROM payroll_records r
JOIN payroll_periods p ON p.period_id = r.period_id
JOIN workers w ON w.worker_id = r.worker_id
ORDER BY p.month_start DESC, w.worker_code;

-- 7. Payroll totals by month and factory.
SELECT f.factory_name, p.month_start,
       COUNT(r.payroll_id) AS workers_in_payroll,
       COALESCE(SUM(r.net_amount),0) AS net_payroll_total
FROM payroll_periods p
JOIN factories f ON f.factory_id = p.factory_id
LEFT JOIN payroll_records r ON r.period_id = p.period_id
GROUP BY f.factory_id, f.factory_name, p.period_id, p.month_start
ORDER BY p.month_start DESC;

-- 8. Audit trail for worker record updates.
SELECT a.audit_id, u.username, a.action_name, a.table_name,
       a.record_id, a.change_summary, a.created_at
FROM audit_logs a
LEFT JOIN users u ON u.user_id = a.actor_user_id
WHERE a.table_name = 'workers'
ORDER BY a.created_at DESC LIMIT 50;

-- NEW VERSION 2: Show employees who resigned and their final salary.
SELECT w.worker_code, w.full_name, e.last_working_day,
       p.gross_amount, p.deduction_amount, p.net_amount,
       p.record_status
FROM employee_exits e
JOIN workers w ON w.worker_id=e.worker_id
LEFT JOIN payroll_records p ON p.payroll_id=e.final_payroll_id
ORDER BY e.exit_id DESC;

-- Show month-wise employee payroll total and number of workers.
SELECT pp.month_start, COUNT(pr.payroll_id) AS payroll_count,
       SUM(pr.net_amount) AS total_net_salary
FROM payroll_periods pp
JOIN payroll_records pr ON pr.period_id=pp.period_id
GROUP BY pp.month_start
HAVING COUNT(pr.payroll_id) > 0
ORDER BY pp.month_start DESC;

-- LEFT JOIN + correlated subquery: Amount still due for each payroll record.
SELECT w.worker_code, w.full_name, p.payroll_id, p.net_amount,
       p.net_amount - COALESCE((SELECT SUM(x.amount) FROM payroll_payments x
         WHERE x.payroll_id=p.payroll_id AND x.payment_status='POSTED'),0) AS remaining_due
FROM payroll_records p
JOIN workers w ON w.worker_id=p.worker_id
WHERE p.record_status IN ('FINALIZED','PAID');

-- Count unpaid absence, grouped by worker; half day counts as 0.5.
SELECT w.worker_code, w.full_name,
       SUM(CASE WHEN a.attendance_status='ABSENT' THEN 1
                WHEN a.attendance_status='HALF_DAY' THEN 0.5 ELSE 0 END) AS unpaid_days
FROM workers w LEFT JOIN attendance a ON a.worker_id=w.worker_id
GROUP BY w.worker_id,w.worker_code,w.full_name
ORDER BY unpaid_days DESC;
