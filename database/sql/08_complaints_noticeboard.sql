-- ============================================================
-- Employee Management System - Complaints and Notice Board v1.2
-- Run ONCE in each database: local MySQL and Clever Cloud MySQL.
-- Connect to the correct database FIRST. Never share credentials.
-- No DROP TABLE, DELETE FROM, or payroll changes in this migration.
-- ============================================================
SELECT DATABASE() AS database_to_modify;

-- Soft delete: hides a complaint without destroying its audit history.
-- Review dismissal: hides a reviewed complaint from Admin/HR active queue.
ALTER TABLE complaints
    ADD COLUMN deleted_at DATETIME NULL DEFAULT NULL,
    ADD COLUMN review_dismissed_at DATETIME NULL DEFAULT NULL;

CREATE TABLE IF NOT EXISTS notices (
    notice_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(160) NOT NULL,
    body TEXT NOT NULL,
    created_by INT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_on DATE NULL,
    is_published BOOLEAN NOT NULL DEFAULT TRUE,
    INDEX idx_notices_visible (is_published, expires_on, created_at),
    CONSTRAINT fk_notice_admin FOREIGN KEY (created_by)
        REFERENCES users(user_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

INSERT IGNORE INTO schema_versions (version_no, description)
VALUES ('1.2', 'Complaint visibility controls and Admin Notice Board');

-- Verification: should return 2 complaint columns and 1 notices table.
SELECT COLUMN_NAME
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='complaints'
  AND COLUMN_NAME IN ('deleted_at', 'review_dismissed_at')
ORDER BY COLUMN_NAME;

SELECT COUNT(*) AS notice_table_count
FROM information_schema.TABLES
WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='notices';
