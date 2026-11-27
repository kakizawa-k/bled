-- The product side of the guard for the tickets example (world: ../world.sql). The core (bled/guard/sql/core.sql) names none of this.
-- Run by the admin role after core.sql and ../world.sql, before the generated rule table (python -m bled.guard gen-checks) and seal.sql.
-- The expression rows below are written by ../gen.py from the contracts (python gen.py): number n*1000 + (slot - 1) for operation n (file order, 1-based).
-- Two role gates: g2 = agent or admin, g3 = admin only. bled.gate_ok(key) is one function for all operations, so each gate has its own key.
\set ON_ERROR_STOP on

-- (1) hooks ───────────────────────────────────────────────────────────────
CREATE TABLE app.tenant_hold (tenant_id text PRIMARY KEY REFERENCES app.tenants(id));
CREATE FUNCTION bled.actor() RETURNS TABLE (user_id text, tenant_id text, role text) LANGUAGE sql STABLE AS $$
  SELECT u.id, u.tenant_id, u.role FROM app.users u WHERE u.id = bled.ticket_user() AND u.tenant_id = bled.tenant() $$;
-- bled.has_role and the role gate bled.gate_ok are generated from the contracts (bled.guard gen-checks), from bled.actor() above.
CREATE OR REPLACE FUNCTION bled.gate() RETURNS text LANGUAGE sql STABLE AS $$
  SELECT CASE WHEN bled.tenant() IS NULL OR bled.ticket_user() IS NULL THEN 'A'
              WHEN NOT EXISTS (SELECT 1 FROM bled.actor()) THEN 'A'
              WHEN EXISTS (SELECT 1 FROM app.tenant_hold h WHERE h.tenant_id = bled.tenant()) THEN 'S'
              ELSE '' END $$;
INSERT INTO bled.cfg VALUES ('audit_table', 'app.audit_log'), ('audit_exempt', '') ON CONFLICT (k) DO UPDATE SET v = EXCLUDED.v;

-- (2) privileges and row policies ─────────────────────────────────────────
GRANT USAGE ON SCHEMA app TO bled_exec;
GRANT SELECT ON app.users TO bled_exec;
GRANT SELECT, INSERT, DELETE ON app.tickets TO bled_exec;
GRANT UPDATE (status, assignee_id, updated_at) ON app.tickets TO bled_exec;
GRANT SELECT, INSERT, DELETE ON app.ticket_messages TO bled_exec;
GRANT SELECT, INSERT ON app.audit_log TO bled_exec;
GRANT SELECT ON app.tenant_hold TO bled_exec;
ALTER TABLE app.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.tickets ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.ticket_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.audit_log ENABLE ROW LEVEL SECURITY;
CREATE POLICY bled_exec_users ON app.users FOR SELECT TO bled_exec USING (tenant_id = bled.tenant());
CREATE POLICY bled_exec_tickets ON app.tickets TO bled_exec USING (tenant_id = bled.tenant()) WITH CHECK (tenant_id = bled.tenant());
CREATE POLICY bled_exec_messages ON app.ticket_messages TO bled_exec USING (tenant_id = bled.tenant()) WITH CHECK (tenant_id = bled.tenant());
CREATE POLICY bled_exec_audit ON app.audit_log TO bled_exec USING (tenant_id = bled.tenant()) WITH CHECK (tenant_id = bled.tenant());
-- an application policy that widens the table for everybody (the net built by the seal makes bled_exec immune to it)
CREATE POLICY tenant_isolation ON app.tickets USING (tenant_id = current_setting('app.tenant_id', true));

-- (3) expressions ─────────────────────────────────────────────────────────
