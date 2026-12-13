-- Reference schema (PostgreSQL). The application creates these tables itself.
CREATE TABLE logs (
  id SERIAL PRIMARY KEY,
  timestamp TIMESTAMP NOT NULL,          -- when the event happened (UTC)
  received_at TIMESTAMP NOT NULL,        -- when we stored it (UTC)
  level VARCHAR(10) NOT NULL,            -- DEBUG | INFO | WARNING | ERROR | CRITICAL
  service VARCHAR(100) NOT NULL,
  message TEXT NOT NULL,
  source VARCHAR(100),
  fingerprint VARCHAR(40) NOT NULL,      -- groups identical errors together
  fields JSON,                           -- extracted data (ip, user, http_status ...)
  raw TEXT                               -- original entry
);
CREATE INDEX ix_logs_timestamp ON logs (timestamp);
CREATE INDEX ix_logs_level ON logs (level);
CREATE INDEX ix_logs_service ON logs (service);
CREATE INDEX ix_logs_fingerprint ON logs (fingerprint);
CREATE INDEX ix_logs_service_ts ON logs (service, timestamp);
CREATE INDEX ix_logs_level_ts ON logs (level, timestamp);

CREATE TABLE alert_rules (id SERIAL PRIMARY KEY, name VARCHAR(120) NOT NULL, kind VARCHAR(20) NOT NULL,
  level VARCHAR(10) NOT NULL, service VARCHAR(100), threshold INT NOT NULL, window_seconds INT NOT NULL,
  severity VARCHAR(10) NOT NULL, enabled BOOLEAN NOT NULL);
CREATE TABLE alerts (id SERIAL PRIMARY KEY, rule_id INT, rule_name VARCHAR(120), severity VARCHAR(10) NOT NULL,
  service VARCHAR(100), title VARCHAR(255) NOT NULL, message TEXT, fingerprint VARCHAR(40),
  status VARCHAR(15) NOT NULL, count INT NOT NULL, created_at TIMESTAMP NOT NULL, updated_at TIMESTAMP NOT NULL,
  resolved_at TIMESTAMP, log_id INT);
CREATE TABLE settings (key VARCHAR(60) PRIMARY KEY, value VARCHAR(500) NOT NULL);
