-- The product side of the guard for the notes example (world: ../world.sql). The core (bled/guard/sql/core.sql) names none of this.
-- Run by the admin role after core.sql and ../world.sql, before the generated part (python -m bled.guard gen-checks) and seal.sql.
-- Contents: (1) hooks: the actor, the gate, the audit table  (2) privileges and row policies for bled_exec  (3) the two common expressions  (4) rules of the two common expressions.
-- The expressions of the operations, their rules and the role gate (bled.gate_ok) are NOT written here: they are generated from the contracts (gen-checks) and
-- `guard check` compares the database with them. Expression numbers: common = 1..99 (c.ctx = 1, c.audit_perm = 3); contract number k of operation n
-- (n = position of the contract file in sorted order, 1-based) is n*1000 + (k - expr_base).
\set ON_ERROR_STOP on

-- (1) hooks ───────────────────────────────────────────────────────────────
-- A tenant on hold: the gate closes with the mark 'S' for everybody of that tenant.
CREATE TABLE app.tenant_hold (tenant_id text PRIMARY KEY REFERENCES app.tenants(id));
-- The user a ticket names (tenant and user come from the verified ticket, never from the request).
CREATE FUNCTION bled.actor() RETURNS TABLE (user_id text, tenant_id text, role text) LANGUAGE sql STABLE AS $$
  SELECT u.id, u.tenant_id, u.role FROM app.users u WHERE u.id = bled.ticket_user() AND u.tenant_id = bled.tenant() $$;
-- bled.has_role is generated from the contracts (bled.guard gen-checks), from bled.actor() above.
-- The gate (hook): '' = pass, 'A' = no valid user, 'S' = tenant on hold. Runs once per request, inside open.
CREATE OR REPLACE FUNCTION bled.gate() RETURNS text LANGUAGE sql STABLE AS $$
  SELECT CASE WHEN bled.tenant() IS NULL OR bled.ticket_user() IS NULL THEN 'A'
              WHEN NOT EXISTS (SELECT 1 FROM bled.actor()) THEN 'A'
              WHEN EXISTS (SELECT 1 FROM app.tenant_hold h WHERE h.tenant_id = bled.tenant()) THEN 'S'
              ELSE '' END $$;
-- The audit table, and the tables that need no audit row when written (queue plumbing).
INSERT INTO bled.cfg VALUES ('audit_table', 'app.audit_log'), ('audit_exempt', 'app.outbox, app.jobs') ON CONFLICT (k) DO UPDATE SET v = EXCLUDED.v;

-- (2) privileges and row policies ─────────────────────────────────────────
-- The mouth role gets nothing here: it can run api.call and nothing else.
GRANT USAGE ON SCHEMA app TO bled_exec;
GRANT SELECT ON app.users TO bled_exec;
GRANT SELECT, INSERT, DELETE ON app.notes TO bled_exec;
GRANT UPDATE (title, pinned) ON app.notes TO bled_exec;
GRANT SELECT, INSERT ON app.idempotency_keys, app.outbox, app.jobs, app.audit_log TO bled_exec;
GRANT SELECT ON app.tenant_hold TO bled_exec;
GRANT EXECUTE ON FUNCTION bled.actor() TO bled_exec;   -- the guard gives bled_exec no function of schema bled by default: the facts functions are granted by name
ALTER TABLE app.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.notes ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.idempotency_keys ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.outbox ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.audit_log ENABLE ROW LEVEL SECURITY;
-- Policies written for bled_exec alone (the net is built from these).
CREATE POLICY bled_exec_users ON app.users FOR SELECT TO bled_exec USING (tenant_id = bled.tenant());
CREATE POLICY bled_exec_notes ON app.notes TO bled_exec USING (tenant_id = bled.tenant()) WITH CHECK (tenant_id = bled.tenant());
CREATE POLICY bled_exec_idem ON app.idempotency_keys TO bled_exec USING (tenant_id = bled.tenant()) WITH CHECK (tenant_id = bled.tenant());
CREATE POLICY bled_exec_outbox ON app.outbox TO bled_exec USING (tenant_id = bled.tenant()) WITH CHECK (tenant_id = bled.tenant());
CREATE POLICY bled_exec_jobs ON app.jobs TO bled_exec USING (tenant_id = bled.tenant()) WITH CHECK (tenant_id = bled.tenant());
CREATE POLICY bled_exec_audit ON app.audit_log TO bled_exec USING (tenant_id = bled.tenant()) WITH CHECK (tenant_id = bled.tenant());
-- The kind of policy an application usually has: for everybody, reading a setting a connection can write. Permissive policies are OR-ed,
-- so without the net (restrictive policies for bled_exec, built by the seal) this would widen bled_exec too.
CREATE POLICY tenant_isolation ON app.notes USING (tenant_id = current_setting('app.tenant_id', true));

-- (3) the two common expressions (they are in no contract)
INSERT INTO bled.exprs (query_no, kind, sql, descr) VALUES
 (1,    'r', 'select a.user_id, a.tenant_id, json_build_array(a.role)::text as roles from bled.actor() a', 'c.ctx: who the ticket is (the same statement as bled/contract/common.json)'),
 (3,    'a', $q$with w as (insert into app.audit_log (tenant_id, user_id, category, action, status, target_type, target_id, created_at) values (bled.tenant(), bled.ticket_user(), 'permission', 'denied', 'failure', 'note', $1->>0, now()) returning 1) select count(*) as n from w$q$, 'c.audit_perm');

-- (4) rules of the two common expressions (they are in no contract). The others are generated from the contracts: python -m bled.guard gen-checks.
INSERT INTO bled.x_expr (query_no, kind, req, rr, mx, binds, akinds, ac, emit, aud) VALUES
 (1, 'r', '{}', '{}', 1, '[]', NULL, NULL, NULL, '{}'),
 (3, 'a', '{}', '{1}', 1, '[]', '{"permission|denied": {"sa": true, "after": [], "binds": []}}', NULL, 'permission|denied', '{}');
