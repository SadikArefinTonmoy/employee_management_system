-- Employee Management System | Version 1.0 | MySQL 8.0.16+
-- Educational demo only: wage/leave/overtime legal rules must be verified before real use.
-- Run in MySQL Workbench as a user allowed to CREATE DATABASE and TABLE.

CREATE DATABASE IF NOT EXISTS employee_management_system
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE employee_management_system;

CREATE TABLE IF NOT EXISTS schema_versions (
  version_no VARCHAR(20) PRIMARY KEY,
  description VARCHAR(255) NOT NULL,
  applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS factories (
  factory_id INT AUTO_INCREMENT PRIMARY KEY,
  factory_code VARCHAR(20) NOT NULL UNIQUE,
  factory_name VARCHAR(150) NOT NULL,
  address VARCHAR(255),
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS departments (
  department_id INT AUTO_INCREMENT PRIMARY KEY,
  factory_id INT NOT NULL,
  department_name VARCHAR(100) NOT NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  UNIQUE KEY uq_department_name (factory_id, department_name),
  UNIQUE KEY uq_department_factory_id (factory_id, department_id),
  CONSTRAINT fk_department_factory FOREIGN KEY (factory_id)
      REFERENCES factories(factory_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS designations (
  designation_id INT AUTO_INCREMENT PRIMARY KEY,
  factory_id INT NOT NULL,
  designation_name VARCHAR(100) NOT NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  UNIQUE KEY uq_designation_name (factory_id, designation_name),
  UNIQUE KEY uq_designation_factory_id (factory_id, designation_id),
  CONSTRAINT fk_designation_factory FOREIGN KEY (factory_id)
      REFERENCES factories(factory_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS salary_grades (
  grade_id INT AUTO_INCREMENT PRIMARY KEY,
  factory_id INT NOT NULL,
  grade_code VARCHAR(25) NOT NULL,
  grade_name VARCHAR(100) NOT NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  UNIQUE KEY uq_salary_grade (factory_id, grade_code),
  CONSTRAINT fk_grade_factory FOREIGN KEY (factory_id)
      REFERENCES factories(factory_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS salary_grade_versions (
  grade_version_id INT AUTO_INCREMENT PRIMARY KEY,
  grade_id INT NOT NULL,
  effective_from DATE NOT NULL,
  effective_to DATE NULL,
  basic_salary DECIMAL(12,2) NOT NULL,
  house_allowance DECIMAL(12,2) NOT NULL DEFAULT 0,
  medical_allowance DECIMAL(12,2) NOT NULL DEFAULT 0,
  transport_allowance DECIMAL(12,2) NOT NULL DEFAULT 0,
  food_allowance DECIMAL(12,2) NOT NULL DEFAULT 0,
  UNIQUE KEY uq_grade_effective (grade_id, effective_from),
  CONSTRAINT chk_grade_dates CHECK (effective_to IS NULL OR effective_to >= effective_from),
  CONSTRAINT chk_grade_amounts CHECK (basic_salary >= 0 AND house_allowance >= 0 AND
      medical_allowance >= 0 AND transport_allowance >= 0 AND food_allowance >= 0),
  CONSTRAINT fk_version_grade FOREIGN KEY (grade_id)
      REFERENCES salary_grades(grade_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS workers (
  worker_id INT AUTO_INCREMENT PRIMARY KEY,
  factory_id INT NOT NULL,
  worker_code VARCHAR(25) NOT NULL,
  full_name VARCHAR(150) NOT NULL,
  phone VARCHAR(20),
  email VARCHAR(150),
  joining_date DATE NOT NULL,
  department_id INT NOT NULL,
  designation_id INT NOT NULL,
  employment_status ENUM('ACTIVE','ON_LEAVE','RESIGNED','INACTIVE') NOT NULL DEFAULT 'ACTIVE',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_worker_code (factory_id, worker_code),
  KEY idx_worker_name (full_name),
  KEY idx_worker_status (factory_id, employment_status),
  CONSTRAINT fk_worker_factory FOREIGN KEY (factory_id)
      REFERENCES factories(factory_id) ON DELETE RESTRICT,
  CONSTRAINT fk_worker_department FOREIGN KEY (factory_id, department_id)
      REFERENCES departments(factory_id, department_id) ON DELETE RESTRICT,
  CONSTRAINT fk_worker_designation FOREIGN KEY (factory_id, designation_id)
      REFERENCES designations(factory_id, designation_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

-- Keep salary assignment history rather than overwriting old wages.
CREATE TABLE IF NOT EXISTS worker_salary_assignments (
  assignment_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  worker_id INT NOT NULL,
  grade_version_id INT NOT NULL,
  effective_from DATE NOT NULL,
  effective_to DATE NULL,
  CONSTRAINT chk_salary_assignment_dates CHECK (effective_to IS NULL OR effective_to >= effective_from),
  UNIQUE KEY uq_worker_salary_start (worker_id, effective_from),
  CONSTRAINT fk_salary_assignment_worker FOREIGN KEY (worker_id)
      REFERENCES workers(worker_id) ON DELETE RESTRICT,
  CONSTRAINT fk_salary_assignment_version FOREIGN KEY (grade_version_id)
      REFERENCES salary_grade_versions(grade_version_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS shifts (
  shift_id INT AUTO_INCREMENT PRIMARY KEY,
  factory_id INT NOT NULL,
  shift_name VARCHAR(80) NOT NULL,
  start_time TIME NOT NULL,
  end_time TIME NOT NULL,
  unpaid_break_minutes SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  UNIQUE KEY uq_shift_name (factory_id, shift_name),
  CONSTRAINT fk_shift_factory FOREIGN KEY (factory_id)
      REFERENCES factories(factory_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS shift_assignments (
  shift_assignment_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  worker_id INT NOT NULL,
  shift_id INT NOT NULL,
  effective_from DATE NOT NULL,
  effective_to DATE NULL,
  CONSTRAINT chk_shift_assignment_dates CHECK (effective_to IS NULL OR effective_to >= effective_from),
  UNIQUE KEY uq_shift_assignment_start (worker_id, effective_from),
  CONSTRAINT fk_shift_assignment_worker FOREIGN KEY (worker_id)
      REFERENCES workers(worker_id) ON DELETE RESTRICT,
  CONSTRAINT fk_shift_assignment_shift FOREIGN KEY (shift_id)
      REFERENCES shifts(shift_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS attendance (
  attendance_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  worker_id INT NOT NULL,
  work_date DATE NOT NULL,
  check_in DATETIME NULL,
  check_out DATETIME NULL,
  attendance_status ENUM('PRESENT','ABSENT','LEAVE','HOLIDAY','HALF_DAY') NOT NULL,
  notes VARCHAR(255),
  UNIQUE KEY uq_worker_workday (worker_id, work_date),
  KEY idx_attendance_date (work_date),
  CONSTRAINT chk_attendance_time CHECK (check_out IS NULL OR check_in IS NULL OR check_out >= check_in),
  CONSTRAINT fk_attendance_worker FOREIGN KEY (worker_id)
      REFERENCES workers(worker_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS users (
  user_id INT AUTO_INCREMENT PRIMARY KEY,
  factory_id INT NULL,
  username VARCHAR(80) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  user_role ENUM('ADMIN','HR','SUPERVISOR','ACCOUNTS','COMPLIANCE','WORKER') NOT NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_user_factory FOREIGN KEY (factory_id)
      REFERENCES factories(factory_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS overtime_requests (
  overtime_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  worker_id INT NOT NULL,
  started_at DATETIME NOT NULL,
  ended_at DATETIME NOT NULL,
  requested_minutes INT UNSIGNED NOT NULL,
  approved_minutes INT UNSIGNED NOT NULL DEFAULT 0,
  approval_status ENUM('PENDING','APPROVED','REJECTED','CANCELLED') NOT NULL DEFAULT 'PENDING',
  approved_by INT NULL,
  approved_at DATETIME NULL,
  notes VARCHAR(255),
  UNIQUE KEY uq_worker_overtime_start (worker_id, started_at),
  CONSTRAINT chk_overtime_duration CHECK (ended_at > started_at AND approved_minutes <= requested_minutes),
  CONSTRAINT fk_overtime_worker FOREIGN KEY (worker_id)
      REFERENCES workers(worker_id) ON DELETE RESTRICT,
  CONSTRAINT fk_overtime_approver FOREIGN KEY (approved_by)
      REFERENCES users(user_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS leave_types (
  leave_type_id INT AUTO_INCREMENT PRIMARY KEY,
  leave_name VARCHAR(80) NOT NULL UNIQUE,
  is_paid BOOLEAN NOT NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS leave_requests (
  leave_request_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  worker_id INT NOT NULL,
  leave_type_id INT NOT NULL,
  starts_on DATE NOT NULL,
  ends_on DATE NOT NULL,
  reason VARCHAR(255),
  approval_status ENUM('PENDING','APPROVED','REJECTED','CANCELLED') NOT NULL DEFAULT 'PENDING',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT chk_leave_period CHECK (ends_on >= starts_on),
  KEY idx_leave_worker_period (worker_id, starts_on),
  CONSTRAINT fk_leave_worker FOREIGN KEY (worker_id)
      REFERENCES workers(worker_id) ON DELETE RESTRICT,
  CONSTRAINT fk_leave_type FOREIGN KEY (leave_type_id)
      REFERENCES leave_types(leave_type_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS payroll_periods (
  period_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  factory_id INT NOT NULL,
  month_start DATE NOT NULL,
  month_end DATE NOT NULL,
  payroll_status ENUM('DRAFT','FINALIZED','PAID') NOT NULL DEFAULT 'DRAFT',
  finalized_at DATETIME NULL,
  UNIQUE KEY uq_factory_payroll_month (factory_id, month_start),
  CONSTRAINT chk_payroll_period CHECK (month_end >= month_start),
  CONSTRAINT fk_payroll_factory FOREIGN KEY (factory_id)
      REFERENCES factories(factory_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS payroll_records (
  payroll_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  period_id BIGINT NOT NULL,
  worker_id INT NOT NULL,
  gross_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
  deduction_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
  net_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
  record_status ENUM('DRAFT','FINALIZED','PAID') NOT NULL DEFAULT 'DRAFT',
  record_type ENUM('REGULAR','FINAL_SETTLEMENT') NOT NULL DEFAULT 'REGULAR',
  policy_snapshot JSON NULL,
  finalized_at DATETIME NULL,
  generated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_worker_payroll (period_id, worker_id),
  CONSTRAINT chk_payroll_amount CHECK (gross_amount >= 0 AND deduction_amount >= 0 AND net_amount >= 0),
  CONSTRAINT fk_payroll_record_period FOREIGN KEY (period_id)
      REFERENCES payroll_periods(period_id) ON DELETE RESTRICT,
  CONSTRAINT fk_payroll_record_worker FOREIGN KEY (worker_id)
      REFERENCES workers(worker_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS payroll_items (
  payroll_item_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  payroll_id BIGINT NOT NULL,
  item_type ENUM('EARNING','DEDUCTION') NOT NULL,
  item_code VARCHAR(50) NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  explanation VARCHAR(255),
  CONSTRAINT chk_payroll_item CHECK (amount >= 0),
  UNIQUE KEY uq_payroll_item (payroll_id, item_type, item_code),
  CONSTRAINT fk_payroll_item_record FOREIGN KEY (payroll_id)
      REFERENCES payroll_records(payroll_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS payroll_payments (
  payment_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  payroll_id BIGINT NOT NULL,
  payment_date DATE NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  payment_method ENUM('CASH','BANK','MFS','OTHER') NOT NULL,
  reference_code VARCHAR(100),
  payment_status ENUM('POSTED','REVERSED') NOT NULL DEFAULT 'POSTED',
  CONSTRAINT chk_payment_amount CHECK (amount > 0),
  KEY idx_payment_payroll (payroll_id),
  CONSTRAINT fk_payment_payroll FOREIGN KEY (payroll_id)
      REFERENCES payroll_records(payroll_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS compliance_rules (
  rule_id INT AUTO_INCREMENT PRIMARY KEY,
  factory_id INT NULL,
  rule_code VARCHAR(60) NOT NULL,
  rule_name VARCHAR(200) NOT NULL,
  rule_description TEXT,
  effective_from DATE NOT NULL,
  effective_to DATE NULL,
  threshold_value DECIMAL(14,4) NULL,
  threshold_unit VARCHAR(50) NULL,
  reference_source VARCHAR(255) NULL,
  CONSTRAINT chk_rule_dates CHECK (effective_to IS NULL OR effective_to >= effective_from),
  UNIQUE KEY uq_rule_effective (factory_id, rule_code, effective_from),
  CONSTRAINT fk_rule_factory FOREIGN KEY (factory_id)
      REFERENCES factories(factory_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS compliance_alerts (
  alert_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  rule_id INT NOT NULL,
  worker_id INT NULL,
  alert_date DATE NOT NULL,
  severity ENUM('LOW','MEDIUM','HIGH') NOT NULL,
  alert_message VARCHAR(500) NOT NULL,
  alert_status ENUM('OPEN','REVIEWING','RESOLVED','DISMISSED') NOT NULL DEFAULT 'OPEN',
  CONSTRAINT fk_alert_rule FOREIGN KEY (rule_id)
      REFERENCES compliance_rules(rule_id) ON DELETE RESTRICT,
  CONSTRAINT fk_alert_worker FOREIGN KEY (worker_id)
      REFERENCES workers(worker_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS complaints (
  complaint_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  worker_id INT NOT NULL,
  subject VARCHAR(160) NOT NULL,
  description TEXT NOT NULL,
  complaint_status ENUM('OPEN','IN_REVIEW','RESOLVED','CLOSED') NOT NULL DEFAULT 'OPEN',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  resolution_notes TEXT,
  CONSTRAINT fk_complaint_worker FOREIGN KEY (worker_id)
      REFERENCES workers(worker_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS audit_logs (
  audit_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  actor_user_id INT NULL,
  action_name VARCHAR(40) NOT NULL,
  table_name VARCHAR(80) NOT NULL,
  record_id BIGINT NOT NULL,
  change_summary JSON NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_audit_lookup (table_name, record_id, created_at),
  CONSTRAINT fk_audit_actor FOREIGN KEY (actor_user_id)
      REFERENCES users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;

INSERT IGNORE INTO schema_versions (version_no, description)
VALUES ('1.0', 'Initial relational schema: factory, worker, payroll, compliance');


-- Version 2: Mid-month resignation and final-settlement support.
-- Policy settings are DEMO assumptions, not automatic legal advice.
CREATE TABLE IF NOT EXISTS payroll_policies (
  policy_id INT AUTO_INCREMENT PRIMARY KEY,
  factory_id INT NOT NULL,
  effective_from DATE NOT NULL,
  proration_method ENUM('CALENDAR_DAYS','FIXED_30') NOT NULL DEFAULT 'CALENDAR_DAYS',
  overtime_hourly_rate DECIMAL(12,2) NOT NULL DEFAULT 0,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  UNIQUE KEY uq_policy_factory_date (factory_id,effective_from),
  CONSTRAINT chk_policy_rate CHECK (overtime_hourly_rate >= 0),
  CONSTRAINT fk_policy_factory FOREIGN KEY (factory_id) REFERENCES factories(factory_id)
) ENGINE=InnoDB;

-- A worker is marked RESIGNED only after final settlement is finalized.
CREATE TABLE IF NOT EXISTS employee_exits (
  exit_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  worker_id INT NOT NULL,
  last_working_day DATE NOT NULL,
  exit_reason ENUM('RESIGNATION','TERMINATION','CONTRACT_END','OTHER') NOT NULL DEFAULT 'RESIGNATION',
  exit_status ENUM('DRAFT','FINALIZED') NOT NULL DEFAULT 'DRAFT',
  notes VARCHAR(500),
  final_payroll_id BIGINT NULL,
  created_by INT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  finalized_at DATETIME NULL,
  UNIQUE KEY uq_exit_worker (worker_id),
  UNIQUE KEY uq_exit_payroll (final_payroll_id),
  CONSTRAINT fk_exit_worker FOREIGN KEY (worker_id) REFERENCES workers(worker_id),
  CONSTRAINT fk_exit_payroll FOREIGN KEY (final_payroll_id) REFERENCES payroll_records(payroll_id),
  CONSTRAINT fk_exit_creator FOREIGN KEY (created_by) REFERENCES users(user_id)
) ENGINE=InnoDB;

-- Reviewed manual settlement components; statutory obligations depend on contract/law.
CREATE TABLE IF NOT EXISTS settlement_adjustments (
  adjustment_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  exit_id BIGINT NOT NULL,
  item_type ENUM('EARNING','DEDUCTION') NOT NULL,
  item_code VARCHAR(50) NOT NULL,
  description VARCHAR(255) NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_exit_component (exit_id,item_type,item_code),
  CONSTRAINT chk_settlement_component CHECK (amount >= 0),
  CONSTRAINT fk_adjustment_exit FOREIGN KEY (exit_id) REFERENCES employee_exits(exit_id)
) ENGINE=InnoDB;

INSERT IGNORE INTO schema_versions (version_no,description)
VALUES ('2.0', 'Employee exit, prorated final settlement and payroll policy');
