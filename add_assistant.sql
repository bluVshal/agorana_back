-- Run once on a database made before the assistant existed. Safe to run again.
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS questions integer NOT NULL DEFAULT 0;
CREATE TABLE IF NOT EXISTS ai_usage (day date PRIMARY KEY, questions integer NOT NULL);
