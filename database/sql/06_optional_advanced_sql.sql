-- OPTIONAL: demonstration of a view and a stored procedure in MySQL 8.x.
-- Run as MySQL administrator in Workbench after creating the schema. Salary calculation is done in Python.
USE employee_management_system;

CREATE OR REPLACE VIEW v_worker_directory AS
SELECT w.worker_id, w.worker_code, w.full_name, w.employment_status,
       f.factory_name, d.department_name, g.designation_name
FROM workers w
JOIN factories f ON f.factory_id=w.factory_id
JOIN departments d ON d.department_id=w.department_id
JOIN designations g ON g.designation_id=w.designation_id;

DROP PROCEDURE IF EXISTS sp_department_worker_summary;
DELIMITER $$
CREATE PROCEDURE sp_department_worker_summary(IN p_factory_id INT)
BEGIN
  SELECT d.department_name,
         COUNT(w.worker_id) AS total_workers,
         COALESCE(SUM(w.employment_status='ACTIVE'), 0) AS active_workers
  FROM departments d
  LEFT JOIN workers w ON w.department_id=d.department_id
  WHERE d.factory_id=p_factory_id
  GROUP BY d.department_id, d.department_name
  ORDER BY d.department_name;
END $$
DELIMITER ;

-- Examples:
-- SELECT * FROM v_worker_directory;
-- CALL sp_department_worker_summary(1);

-- Advanced View: payroll/exit/payment audit-friendly summary.
CREATE OR REPLACE VIEW v_final_settlement_summary AS
SELECT e.exit_id,w.worker_code,w.full_name,e.last_working_day,e.exit_reason,e.exit_status,
       p.payroll_id,p.net_amount,p.record_status,
       COALESCE(SUM(CASE WHEN pay.payment_status='POSTED' THEN pay.amount ELSE 0 END),0) AS paid_amount
FROM employee_exits e
JOIN workers w ON e.worker_id=w.worker_id
LEFT JOIN payroll_records p ON p.payroll_id=e.final_payroll_id
LEFT JOIN payroll_payments pay ON pay.payroll_id=p.payroll_id
GROUP BY e.exit_id,w.worker_code,w.full_name,e.last_working_day,e.exit_reason,e.exit_status,
         p.payroll_id,p.net_amount,p.record_status;

-- Example: SELECT * FROM v_final_settlement_summary;
