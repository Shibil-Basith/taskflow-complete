-- Run with the existing RDS MySQL admin user.
CREATE DATABASE IF NOT EXISTS taskflow
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE taskflow;

CREATE TABLE IF NOT EXISTS task (
  id INT NOT NULL AUTO_INCREMENT,
  title VARCHAR(200) NOT NULL,
  completed BOOLEAN NOT NULL DEFAULT FALSE,
  created_at DATETIME,
  PRIMARY KEY (id)
) ENGINE=InnoDB;

-- Keep existing rows if this file is run again.
INSERT IGNORE INTO task (id, title, completed, created_at) VALUES
  (1, 'Learn Docker basics', FALSE, UTC_TIMESTAMP()),
  (2, 'Build TaskFlow with Jenkins', FALSE, UTC_TIMESTAMP()),
  (3, 'Deploy TaskFlow with Argo CD', FALSE, UTC_TIMESTAMP());
