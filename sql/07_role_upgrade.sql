-- Employee Management System - Non-destructive role dashboard migration.
-- Run ONCE in MySQL Workbench with an administrative DB account, AFTER making a backup.
-- Never re-run sql/01_schema_v1.sql or delete existing employee/payroll data.
USE employee_management_system;

ALTER TABLE users
    ADD COLUMN worker_id INT NULL,
    ADD COLUMN must_change_password BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN created_by INT NULL,
    ADD UNIQUE KEY uq_user_worker (worker_id),
    ADD CONSTRAINT fk_users_worker FOREIGN KEY (worker_id)
        REFERENCES workers(worker_id) ON DELETE RESTRICT,
    ADD CONSTRAINT fk_users_creator FOREIGN KEY (created_by)
        REFERENCES users(user_id) ON DELETE SET NULL;

INSERT INTO schema_versions (version_no, description)
VALUES ('1.1', 'Separate Admin/HR/Supervisor/Employee dashboards and HR-provisioned accounts');

-- Non-sensitive verification:
SELECT column_name FROM information_schema.columns
WHERE table_schema='employee_management_system'
  AND table_name='users' AND column_name IN ('worker_id','must_change_password','created_by')
ORDER BY column_name;
