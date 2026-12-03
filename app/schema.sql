-- Agorana HR: a demo HR app for a fictional company.
-- Every visitor gets a private copy of the company, called a workspace. Each
-- foreign key includes the workspace, so the database itself refuses to link
-- one visitor's data to another's.

DROP TABLE IF EXISTS ai_usage, activity, policies, leave_requests, employees, workspaces CASCADE;

CREATE TABLE workspaces (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  -- Questions asked to the assistant. The questions themselves are never kept.
  questions  integer NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE employees (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  -- The person's number in the sample company; NULL for people added by HR.
  seed_no      integer,
  first_name   text NOT NULL,
  last_name    text NOT NULL,
  email        text NOT NULL,
  job          text NOT NULL,
  department   text NOT NULL,
  role         text NOT NULL CHECK (role IN ('employee', 'manager', 'hr')),
  manager_id   bigint,
  start_date   date NOT NULL,
  annual_days  integer NOT NULL DEFAULT 22 CHECK (annual_days BETWEEN 0 AND 60),
  carried_days integer NOT NULL DEFAULT 0 CHECK (carried_days BETWEEN 0 AND 10),
  sick_days    integer NOT NULL DEFAULT 15 CHECK (sick_days BETWEEN 0 AND 60),
  active       boolean NOT NULL DEFAULT true,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, email),
  FOREIGN KEY (workspace_id, manager_id) REFERENCES employees (workspace_id, id),
  CHECK (manager_id <> id)
);

CREATE TABLE leave_requests (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  workspace_id uuid NOT NULL,
  employee_id  bigint NOT NULL,
  kind         text NOT NULL CHECK (kind IN ('annual', 'sick')),
  start_date   date NOT NULL,
  end_date     date NOT NULL,
  -- Working days, counted when the request was made.
  days         integer NOT NULL CHECK (days > 0),
  note         text,
  status       text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'refused', 'cancelled')),
  decided_by   bigint,
  decided_at   timestamptz,
  comment      text,
  created_at   timestamptz NOT NULL DEFAULT now(),
  CHECK (end_date >= start_date),
  CHECK (extract(year FROM start_date) = extract(year FROM end_date)),
  -- Nobody can approve their own leave, whatever the code does.
  CHECK (decided_by IS NULL OR decided_by <> employee_id),
  FOREIGN KEY (workspace_id, employee_id) REFERENCES employees (workspace_id, id) ON DELETE CASCADE,
  FOREIGN KEY (workspace_id, decided_by) REFERENCES employees (workspace_id, id)
);
CREATE INDEX leave_employee_idx ON leave_requests (workspace_id, employee_id);
CREATE INDEX leave_dates_idx ON leave_requests (workspace_id, start_date, end_date);

CREATE TABLE policies (
  workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  slug         text NOT NULL,
  lang         text NOT NULL CHECK (lang IN ('en', 'fr')),
  position     integer NOT NULL,
  title        text NOT NULL,
  -- [{"heading": "...", "text": "..."}]
  sections     jsonb NOT NULL,
  updated_at   timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (workspace_id, slug, lang)
);

-- Who changed what. HR can read it; nothing can edit it.
CREATE TABLE activity (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  actor_id     bigint NOT NULL,
  action       text NOT NULL,
  about        text NOT NULL,
  created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX activity_idx ON activity (workspace_id, id DESC);

-- How many questions everyone asked each day, to limit the cost.
CREATE TABLE ai_usage (
  day       date PRIMARY KEY,
  questions integer NOT NULL
);
