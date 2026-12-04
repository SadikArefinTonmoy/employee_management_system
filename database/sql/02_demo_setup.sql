-- Run after 01_schema_v1.sql. These are fictional demo organization records only.
USE employee_management_system;
INSERT IGNORE INTO factories (factory_id, factory_code, factory_name, address)
VALUES (1, 'DEMO-FACTORY', 'ABC Garments Ltd. (Demo)', 'Gazipur, Bangladesh');
INSERT IGNORE INTO departments (factory_id, department_name)
VALUES (1,'Sewing'),(1,'Cutting'),(1,'Finishing'),(1,'Quality Control'),(1,'HR & Admin');
INSERT IGNORE INTO designations (factory_id, designation_name)
VALUES (1,'Machine Operator'),(1,'Helper'),(1,'Quality Inspector'),(1,'Supervisor'),(1,'HR Officer');
INSERT IGNORE INTO shifts (factory_id, shift_name, start_time, end_time, unpaid_break_minutes)
VALUES (1,'Morning', '08:00:00','17:00:00',60),
       (1,'Evening', '14:00:00','23:00:00',60);
INSERT IGNORE INTO leave_types (leave_name, is_paid)
VALUES ('Casual',TRUE),('Sick',TRUE),('Earned',TRUE),('Unpaid',FALSE);


-- Fictional sample salary; NOT a claim about current legal minimum wage.
INSERT IGNORE INTO salary_grades (grade_id,factory_id,grade_code,grade_name)
VALUES (1,1,'DEMO-G1','Demo Salary Grade');
INSERT IGNORE INTO salary_grade_versions
 (grade_version_id,grade_id,effective_from,basic_salary,house_allowance,medical_allowance,transport_allowance,food_allowance)
VALUES (1,1,'2026-01-01',10000.00,5000.00,750.00,450.00,1800.00);
INSERT IGNORE INTO payroll_policies
 (factory_id,effective_from,proration_method,overtime_hourly_rate)
VALUES (1,'2026-01-01','CALENDAR_DAYS',100.00);

-- Sample workers can be used to test mid-month resignation with LAST DAY 2026-11-15.
INSERT IGNORE INTO workers
 (worker_id,factory_id,worker_code,full_name,joining_date,department_id,designation_id)
SELECT 1,1,'W001','Sample Worker One','2026-01-01',d.department_id,g.designation_id
FROM departments d JOIN designations g ON d.factory_id=g.factory_id
WHERE d.factory_id=1 AND d.department_name='Sewing' AND g.designation_name='Machine Operator';
INSERT IGNORE INTO workers
 (worker_id,factory_id,worker_code,full_name,joining_date,department_id,designation_id)
SELECT 2,1,'W002','Sample Worker Two','2026-11-01',d.department_id,g.designation_id
FROM departments d JOIN designations g ON d.factory_id=g.factory_id
WHERE d.factory_id=1 AND d.department_name='Cutting' AND g.designation_name='Helper';
INSERT IGNORE INTO worker_salary_assignments
 (worker_id,grade_version_id,effective_from)
VALUES (1,1,'2026-01-01'),(2,1,'2026-11-01');
