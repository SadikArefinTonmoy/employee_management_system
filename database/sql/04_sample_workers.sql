-- OPTIONAL extra fictional worker. 02_demo_setup.sql already creates W001 and W002.
USE employee_management_system;
INSERT IGNORE INTO workers (factory_id,worker_code,full_name,joining_date,department_id,designation_id)
SELECT 1,'W003','Sample Worker Three','2026-10-01',d.department_id,g.designation_id
FROM departments d JOIN designations g ON d.factory_id=g.factory_id
WHERE d.factory_id=1 AND d.department_name='Quality Control' AND g.designation_name='Quality Inspector';
INSERT IGNORE INTO worker_salary_assignments(worker_id,grade_version_id,effective_from)
SELECT w.worker_id,1,'2026-10-01' FROM workers w
WHERE w.factory_id=1 AND w.worker_code='W003';
