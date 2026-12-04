-- EMS v3.0 - secure, database-persisted employee direct messages.
-- Run in the active LOCAL database first. Run in the ONLINE database only after tests.
-- No USE statement: verify SELECT DATABASE() before executing.
-- No DROP, DELETE, or change to payroll data.
SELECT DATABASE() AS database_to_modify;

CREATE TABLE IF NOT EXISTS direct_messages (
    message_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    sender_user_id INT NOT NULL,
    recipient_user_id INT NOT NULL,
    message_text TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    read_at DATETIME NULL,
    KEY idx_dm_sender_recipient (sender_user_id, recipient_user_id, message_id),
    KEY idx_dm_recipient_sender (recipient_user_id, sender_user_id, message_id),
    CONSTRAINT chk_dm_distinct_users CHECK (sender_user_id <> recipient_user_id),
    CONSTRAINT chk_dm_nonempty CHECK (CHAR_LENGTH(TRIM(message_text)) BETWEEN 1 AND 2000),
    CONSTRAINT fk_dm_sender FOREIGN KEY (sender_user_id)
        REFERENCES users(user_id) ON DELETE RESTRICT,
    CONSTRAINT fk_dm_recipient FOREIGN KEY (recipient_user_id)
        REFERENCES users(user_id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT IGNORE INTO schema_versions (version_no, description)
VALUES ('3.0-chat', 'Private employee direct messaging');

SELECT COUNT(*) AS messages_table_count
FROM information_schema.tables
WHERE table_schema=DATABASE() AND table_name='direct_messages';
