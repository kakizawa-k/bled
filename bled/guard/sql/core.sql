-- bled.guard core (product independent): the database side of the guard.
-- The mouth role (bled_port) may run exactly one function: api.call(ticket, expression_no, args).
-- Three working roles: bled_owner owns the guard's tables and the request-state functions; bled_call owns api.call and is the only role that may run the state functions;
-- bled_exec runs the expressions and the product's hooks (through bled._run / bled._x_gate / bled._x_has_role, which it owns) and may run only the functions named below.
-- Everything that decides is inside the database and reads only state that the mouth role cannot write:
--   ticket check (HMAC)  ->  gate  ->  per-request "path" row (bled.req, built by open = a small compile)  ->  contract checks
--   ->  prepared statement check  ->  record  ->  commit-time check ("a write without an audit row cannot commit").
-- What a product supplies (nothing below names a product table, role or gate):
--   bled.gate()             replace the closed default: '' = pass, any other text = a closed-gate mark returned in column 1
--   bled.cfg 'audit_table'  the audit table (schema-qualified); it carries no commit trigger, every other written table does
--   bled.exprs              the expressions (one SQL statement each, $1 = jsonb array of the arguments)
--   bled.x_expr             the per-expression rules, generated from the contracts (python -m bled.guard gen-checks)
--   table privileges, row policies and the facts functions it needs, for the role bled_exec
-- Install order: core.sql -> product (world + product.sql) -> generated checks -> seal.sql.
\set ON_ERROR_STOP on
REVOKE ALL ON DATABASE :"dbname" FROM PUBLIC;
REVOKE USAGE ON LANGUAGE plpgsql, sql FROM PUBLIC;
GRANT USAGE ON LANGUAGE plpgsql, sql TO bled_owner, bled_exec, bled_call;
REVOKE ALL ON FUNCTION public.hmac(bytea, bytea, text), public.digest(bytea, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.hmac(bytea, bytea, text), public.digest(bytea, text) TO bled_owner;
GRANT USAGE ON SCHEMA public TO bled_owner, bled_exec;
GRANT CREATE ON DATABASE :"dbname" TO bled_owner;   -- only while the schemas are created; removed at the end

SET ROLE bled_owner;
CREATE SCHEMA bled;    -- trust tables, expression table, request path
CREATE SCHEMA api;     -- what the mouth sees
CREATE TABLE bled.keys (id int PRIMARY KEY, k bytea NOT NULL);
-- expression table: query_no -> one SQL statement. kind: r = read / w = write / a = writes an audit row (first column = rows written) / wa = write + audit.
-- gate_exempt = may run without a valid ticket. Neither the mouth role nor the executing role can read this table.
CREATE TABLE bled.exprs (
  query_no int PRIMARY KEY CHECK (query_no BETWEEN 1 AND 65535), kind text NOT NULL CHECK (kind IN ('r', 'w', 'a', 'wa')),
  gate_exempt boolean NOT NULL DEFAULT false, sql text NOT NULL, descr text NOT NULL DEFAULT '',
  ver int NOT NULL DEFAULT 1, pname text NOT NULL DEFAULT '', prep text NOT NULL DEFAULT '');
-- settings. pm = prepared statements (v = verify name, origin and text / o = never use) ; ck = contract checks (1/0).
-- mouth_in = roles that connect (session_user) ; mouth_run = roles whose privileges run (same as mouth_in when not split).
-- mouth_set_ok = the one per-role-per-database setting the mouth role may carry (written by the installer).
CREATE TABLE bled.cfg (k text PRIMARY KEY, v text NOT NULL);
INSERT INTO bled.cfg VALUES ('pm', 'v'), ('ck', '1'), ('ptag', substr(md5(random()::text || clock_timestamp()::text), 1, 12)),
  ('mouth_in', 'bled_port'), ('mouth_run', 'bled_port'), ('mouth_set_ok', '{search_path=public}');
-- prepared statement name: bx<no>_<ver>_<tag>. The name is not trusted (the mouth can read pg_prepared_statements).
-- What is trusted is prep (the full PREPARE text): api.call runs a statement only when the name matches, it was made by SQL and its text equals prep.
CREATE FUNCTION bled._exprs_pname() RETURNS trigger LANGUAGE plpgsql AS $f$
BEGIN
  IF TG_OP = 'UPDATE' AND NEW.sql IS DISTINCT FROM OLD.sql THEN NEW.ver := OLD.ver + 1; END IF;
  NEW.pname := 'bx' || NEW.query_no || '_' || NEW.ver || '_' || (SELECT c.v FROM bled.cfg c WHERE c.k = 'ptag');
  NEW.prep := 'PREPARE ' || quote_ident(NEW.pname) || ' (jsonb) AS ' || NEW.sql;
  RETURN NEW;
END $f$;
CREATE TRIGGER exprs_pname BEFORE INSERT OR UPDATE ON bled.exprs FOR EACH ROW EXECUTE FUNCTION bled._exprs_pname();
-- rule table (generated from the contracts; never written by hand). One row per expression.
--  req = expressions that must have been called · rr = expressions that must have returned a row · mx = calls allowed per transaction
--  binds = [[arg position, source, expression no, position, constant], ...]  source: a = argument of an earlier expression / c = column (0-based) of an earlier result row / u = ticket user / t = ticket tenant / k = constant
--  akinds = audit kinds an audit expression may write {"category|action": {sa: may stand alone, after: [{e} | {e,c,v}], binds}} · ac = positions of category and action in the arguments · emit = fixed kind
--  aud = audit kinds a write expression owes · sac = result column (1-based) by which a wa expression shows it wrote its audit · keep_a keep_c = keep arguments / result row for later binds
CREATE TABLE bled.x_expr (query_no int PRIMARY KEY, kind text NOT NULL, req int[] NOT NULL DEFAULT '{}', rr int[] NOT NULL DEFAULT '{}', mx int NOT NULL DEFAULT 1,
  binds jsonb NOT NULL DEFAULT '[]', akinds jsonb, ac int[], emit text, aud text[] NOT NULL DEFAULT '{}', sac int, keep_a boolean NOT NULL DEFAULT false, keep_c boolean NOT NULL DEFAULT false,
  max_rows int, idem text, roles text[] NOT NULL DEFAULT '{}',
  req_eq jsonb NOT NULL DEFAULT '[]', req_any jsonb NOT NULL DEFAULT '[]');   -- max_rows / idem / roles: from the contract; req_eq = [[expr_no, col_idx, val], ...]; req_any = [{e, r} | {e, c, v}, ...]
-- request path (bled.req): one row per connection (pid). Neither the mouth role nor the executing role has any privilege on it (only definer functions touch it).
-- The row is made by open for that transaction (xid). A row of another transaction, an aborted one or another connection fails the xid / pid match and is unusable.
-- UNLOGGED: after a crash it is empty = "not opened" = refuse.
CREATE UNLOGGED TABLE bled.req (
  pid int PRIMARY KEY, xid xid8 NOT NULL, opt text NOT NULL,
  tk text NOT NULL DEFAULT '', gate text,
  st jsonb NOT NULL DEFAULT '{}'::jsonb, kinds text NOT NULL DEFAULT ';', audited boolean NOT NULL DEFAULT false, fin boolean NOT NULL DEFAULT false, busy boolean NOT NULL DEFAULT false,
  gw boolean NOT NULL DEFAULT false)      -- gw = the product's gate is being asked (between open / bind and _gate_set): the second window in which tenant() / ticket_user() answer
  WITH (fillfactor = 50, autovacuum_vacuum_threshold = 1, autovacuum_vacuum_scale_factor = 0, autovacuum_vacuum_cost_delay = 0);
REVOKE ALL ON bled.req FROM PUBLIC;
RESET ROLE;

-- ───── ticket: <tenant>.<user>.<expiry>:<HMAC-SHA256 hex> ─────
SET ROLE bled_owner;
-- Returns {tenant, user, expiry} or NULL. A missing or short key row refuses (hmac would return NULL and a NULL comparison would pass).
CREATE FUNCTION bled._claims(t text) RETURNS text[]
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
#variable_conflict error
DECLARE kk bytea; body text; mac text; parts text[];
BEGIN
  IF t IS NULL OR t !~ '^[a-z0-9_]{1,64}[.][a-z0-9_]{1,64}[.][0-9]{1,12}:[0-9a-f]{64}$' THEN RETURN NULL; END IF;
  body := split_part(t, ':', 1);
  mac := split_part(t, ':', 2);
  SELECT x.k INTO kk FROM bled.keys x WHERE x.id = 1;
  IF kk IS NULL OR octet_length(kk) < 16 THEN RETURN NULL; END IF;   -- @M:key_missing
  IF NOT coalesce(public.digest(public.hmac(convert_to(body, 'UTF8'), kk, 'sha256'), 'sha256') = public.digest(decode(mac, 'hex'), 'sha256'), false) THEN RETURN NULL; END IF;   -- @M:signature
  parts := string_to_array(body, '.');
  IF parts[3]::bigint < extract(epoch FROM clock_timestamp())::bigint THEN RETURN NULL; END IF;
  RETURN ARRAY[parts[1], parts[2], parts[3]];
END $$;
-- "window" values: the tenant and the user of this request, read from this transaction's row of bled.req (made by open from a verified ticket; neither the mouth role nor the executing role
-- can read or write that table). They answer only while an expression of the entrance is running (busy) or while the product's gate is asked (gw), and only for a live ticket; anything else = NULL.
-- No setting is read: a role that writes bled.tn / app.* settings, or that was given the executing role, sees no tenant outside the entrance.
CREATE FUNCTION bled._win(p_part int) RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
  SELECT CASE WHEN r.tk ~ '^[a-z0-9_]{1,64}[.][a-z0-9_]{1,64}[.][0-9]{1,12}:' THEN
           CASE WHEN split_part(split_part(r.tk, ':', 1), '.', 3)::bigint >= extract(epoch FROM clock_timestamp())::bigint THEN nullif(split_part(split_part(r.tk, ':', 1), '.', p_part), '') END END
    FROM bled.req r WHERE r.pid = pg_backend_pid() AND r.xid = pg_current_xact_id() AND (r.busy OR r.gw) $$;
CREATE FUNCTION bled.tenant() RETURNS text LANGUAGE sql STABLE AS $$ SELECT bled._win(1) $$;
CREATE FUNCTION bled.ticket_user() RETURNS text LANGUAGE sql STABLE AS $$ SELECT bled._win(2) $$;
CREATE FUNCTION bled._sql(p_no int) RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS
$$ SELECT e.sql FROM bled.exprs e WHERE e.query_no = p_no $$;
-- Product hook: the gate that runs once per request, inside open. '' = pass. The default is closed.
-- bled.has_role(roles) is generated from the contracts with the rules (gen_checks.HAS_ROLE_SQL, from the product's bled.actor()); it is not defined here.
CREATE FUNCTION bled.gate() RETURNS text LANGUAGE sql STABLE AS $$ SELECT 'A'::text $$;

-- ───── small compile: open builds the path of this request into one row ─────
-- true when no setting is attached to the mouth roles other than the one allowed (a role may rewrite its own settings; PostgreSQL cannot forbid it, the entrance can refuse).
CREATE FUNCTION bled.mouth_settings_ok() RETURNS boolean LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
BEGIN   -- starts from the settings catalog (normally almost empty), looks the role name up by oid (no pg_roles view), plpgsql keeps the plan for the connection
  PERFORM 1 FROM pg_db_role_setting s
   WHERE s.setrole <> 0
     AND s.setdatabase IN (0, (SELECT d.oid FROM pg_database d WHERE d.datname = current_database()))
     AND pg_get_userbyid(s.setrole) IN (SELECT unnest(string_to_array(c.v, ',')) FROM bled.cfg c WHERE c.k IN ('mouth_in', 'mouth_run'))
     AND NOT (s.setdatabase <> 0 AND s.setconfig::text = coalesce((SELECT c.v FROM bled.cfg c WHERE c.k = 'mouth_set_ok'), '{search_path=public}'));
  RETURN NOT FOUND;
END $$;
-- The connection is put back to a fixed state before anything of the guard runs (api.call calls this first, on every call): the settings the session wrote go back to the
-- values the connection started with (RESET ALL: the client's connect-time values and the role / database settings stay, they are the start), cursors are closed, LISTEN
-- channels and advisory locks are released. Nothing is read and compared: whatever the mouth changed does not reach the gate, the checks or the expression.
-- (This function's own SET clause restores search_path / row_security to api.call's values when it returns. Prepared statements are not dropped: the entrance runs only its
-- own, verified by name, origin and full text. session_authorization and role cannot be changed by the mouth role: it is a member of no role, which the state hash checks.)
CREATE FUNCTION bled._reset_state() RETURNS void LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp SET row_security = on AS $$
BEGIN
  RESET ALL;
  EXECUTE 'CLOSE ALL';      -- (PL/pgSQL's own CLOSE takes a cursor variable)
  UNLISTEN *;
  PERFORM pg_advisory_unlock_all();
END $$;
CREATE FUNCTION bled._open(p_tk text, p_cl text[], p_gate text) RETURNS TABLE (o_rid text, o_ts text)
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
#variable_conflict error
DECLARE v_me int := pg_backend_pid(); v_x xid8 := pg_current_xact_id(); v_o text; v_n int; v_rid text; v_ts text; v_net text; v_sh text;
BEGIN
  SELECT max(c.v) FILTER (WHERE c.k = 'net'), max(c.v) FILTER (WHERE c.k = 'state_hash') INTO v_net, v_sh FROM bled.cfg c;      -- seal mark: placed by bled.net_seal(), cleared by any DDL. Missing = refuse.
  IF coalesce(v_net, '0') <> '1' THEN RAISE EXCEPTION 'bled: net guard not sealed (run bled.net_seal after install)' USING ERRCODE = 'P0001'; END IF;   -- @M:seal
  IF NOT bled.mouth_settings_ok() THEN RAISE EXCEPTION 'bled: mouth role settings present' USING ERRCODE = 'P0001'; END IF;   -- @M:mouth_settings
  IF current_setting('session_replication_role') <> 'origin' THEN RAISE EXCEPTION 'bled: session_replication_role is not origin (the guard triggers must run)' USING ERRCODE = 'P0001'; END IF;   -- @M:replica
  IF bled.state_hash() IS DISTINCT FROM v_sh THEN RAISE EXCEPTION 'bled: the guard roles / memberships / settings / event trigger differ from the baseline (run guard check)' USING ERRCODE = 'P0001'; END IF;   -- @M:state_ok
  SELECT coalesce(max(c.v) FILTER (WHERE c.k = 'pm'), 'v') || coalesce(max(c.v) FILTER (WHERE c.k = 'ck'), '1') INTO v_o FROM bled.cfg c;
  v_rid := replace(gen_random_uuid()::text, '-', '');
  v_ts := to_char(clock_timestamp() AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US') || '+00:00';
  INSERT INTO bled.req AS q (pid, xid, opt, tk, gate, gw)
  VALUES (v_me, v_x, v_o, CASE WHEN p_cl IS NULL THEN '' ELSE p_tk END, CASE WHEN p_cl IS NULL THEN NULL ELSE p_gate END, p_cl IS NOT NULL AND p_gate IS NULL)
  ON CONFLICT (pid) DO UPDATE SET xid = EXCLUDED.xid, opt = EXCLUDED.opt, tk = EXCLUDED.tk, gate = EXCLUDED.gate, gw = EXCLUDED.gw,
    st = '{}'::jsonb, kinds = ';', audited = false, fin = false, busy = false
  WHERE q.xid <> EXCLUDED.xid;
  GET DIAGNOSTICS v_n = ROW_COUNT;
  IF v_n = 0 THEN RAISE EXCEPTION 'bled: already opened' USING ERRCODE = 'P0001'; END IF;   -- one open per transaction   -- @M:open_once
  RETURN QUERY SELECT v_rid, v_ts;
END $$;
-- Cleanup of rows whose connection is gone; run by the admin role, not on the request path.
CREATE FUNCTION bled.sweep_req() RETURNS bigint LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS
$$ WITH d AS (DELETE FROM bled.req r WHERE NOT EXISTS (SELECT 1 FROM pg_stat_activity a WHERE a.pid = r.pid) RETURNING 1) SELECT count(*) FROM d $$;
REVOKE ALL ON FUNCTION bled.sweep_req() FROM PUBLIC;
-- A ticket that arrives after open (open had none or an invalid one) is bound once, to a row that is still unbound.
CREATE FUNCTION bled._bind(p_tk text, p_cl text[], p_gate text) RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
#variable_conflict error
BEGIN
  UPDATE bled.req r SET tk = p_tk, gate = p_gate, gw = p_gate IS NULL WHERE r.pid = pg_backend_pid() AND r.xid = pg_current_xact_id() AND r.tk = '';
  IF NOT FOUND THEN RAISE EXCEPTION 'bled: transaction not opened' USING ERRCODE = 'P0001'; END IF;
END $$;
-- The product's gate was asked inside the gate window (the row's tenant and user answered): store its mark and close the window. Once per open / bind.
CREATE FUNCTION bled._gate_set(p_gate text) RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
#variable_conflict error
BEGIN
  UPDATE bled.req r SET gate = p_gate, gw = false WHERE r.pid = pg_backend_pid() AND r.xid = pg_current_xact_id() AND r.gw;
  IF NOT FOUND THEN RAISE EXCEPTION 'bled: gate window not open' USING ERRCODE = 'P0001'; END IF;   -- @M:gate_window
END $$;
CREATE FUNCTION bled._opened() RETURNS boolean LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS
$$ SELECT EXISTS (SELECT 1 FROM bled.req r WHERE r.pid = pg_backend_pid() AND r.xid = pg_current_xact_id()) $$;
-- Before an expression: follow this request's row; check ticket, expiry, gate and the contract (order, counts, binds, audit kinds); return what to run only when allowed.
-- code: P = run / G = gate closed (o_g = mark) / B = a ticket arrived for an unbound row (caller verifies, binds, calls again). p_invalid = caller verified the ticket and it was invalid.
CREATE FUNCTION bled._enter(p_tk text, p_no int, p_args jsonb, p_invalid boolean DEFAULT false)
RETURNS TABLE (o_roles text[], o_code text, o_g text, o_tn text, o_tu text, o_pname text, o_prep text, o_kind text, o_keep_a boolean, o_keep_c boolean, o_sac int, o_aud text[], o_ck boolean, o_pm text, o_kk text, o_n int)
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
#variable_conflict error
DECLARE
  v_me int := pg_backend_pid(); v_x xid8 := pg_current_xact_id();
  q record; ex record; st jsonb; live boolean; v_cl text[]; gg text; ki jsonb; allb jsonb; bad text; found_ok boolean; qq int;
BEGIN
  SELECT r.tk, r.gate, r.opt, r.st INTO q FROM bled.req r WHERE r.pid = v_me AND r.xid = v_x;
  IF NOT FOUND THEN RAISE EXCEPTION 'bled: transaction not opened' USING ERRCODE = 'P0001'; END IF;   -- @M:not_opened
  IF q.tk <> '' AND p_tk <> q.tk THEN RAISE EXCEPTION 'bled: ticket changed within a request' USING ERRCODE = 'P0001'; END IF;   -- @M:ticket_changed
  IF q.tk = '' AND p_tk <> '' AND NOT p_invalid THEN o_code := 'B'; RETURN NEXT; RETURN; END IF;
  IF q.tk <> '' THEN
    v_cl := string_to_array(split_part(q.tk, ':', 1), '.');      -- verified at open (or at bind): tenant, user, expiry
    live := v_cl[3]::bigint >= extract(epoch FROM clock_timestamp())::bigint;
  ELSE
    live := false;
  END IF;
  o_tn := CASE WHEN live THEN v_cl[1] ELSE '' END;
  o_tu := CASE WHEN live THEN v_cl[2] ELSE '' END;
  o_ck := substr(q.opt, 2, 1) = '1';
  o_pm := substr(q.opt, 1, 1);
  SELECT e.kind AS k, e.gate_exempt AS gx, e.pname AS pn, e.prep AS pp, (x.query_no IS NOT NULL) AS hx, x.req AS xr, x.rr AS xrr, x.mx AS xmx, x.binds AS xb, x.akinds AS xak, x.ac AS xac, x.emit AS xem,
         x.aud AS xaud, x.sac AS xsac, x.keep_a AS xka, x.keep_c AS xkc, x.roles AS xroles, x.req_eq AS xreq_eq, x.req_any AS xreq_any
    INTO ex FROM bled.exprs e LEFT JOIN bled.x_expr x ON x.query_no = e.query_no WHERE e.query_no = p_no;
  IF NOT FOUND THEN RAISE EXCEPTION 'bled: unknown expression' USING ERRCODE = '42704'; END IF;
  IF o_ck THEN
    IF NOT ex.hx THEN RAISE EXCEPTION 'bled: expression % has no contract', p_no USING ERRCODE = 'P0001'; END IF;
    st := q.st;
    o_n := coalesce((st -> p_no::text ->> 'n')::int, 0) + 1;
  END IF;
  IF NOT ex.gx THEN   -- @M:gate
    IF live THEN gg := coalesce(q.gate, 'A'); ELSE gg := 'A'; END IF;
    IF gg <> '' THEN
      IF o_ck THEN
        UPDATE bled.req r SET st = r.st || jsonb_build_object(p_no::text, jsonb_build_object('n', o_n, 'r', 0)) WHERE r.pid = v_me AND r.xid = v_x;
      END IF;
      o_code := 'G'; o_g := gg; RETURN NEXT; RETURN;
    END IF;
  END IF;
  IF o_ck THEN
    IF o_n > ex.xmx THEN RAISE EXCEPTION 'bled: max_calls exceeded (expr %)', p_no USING ERRCODE = 'P0001'; END IF;   -- @M:max_calls
    FOREACH qq IN ARRAY ex.xr LOOP
      IF NOT (st ? qq::text) THEN RAISE EXCEPTION 'bled: requires violated (expr % needs % first)', p_no, qq USING ERRCODE = 'P0001'; END IF;   -- @M:requires
    END LOOP;
    FOREACH qq IN ARRAY ex.xrr LOOP
      IF coalesce((st -> qq::text ->> 'r')::int, 0) < 1 THEN RAISE EXCEPTION 'bled: requires_rows violated (expr % needs a row from %)', p_no, qq USING ERRCODE = 'P0001'; END IF;   -- @M:requires_rows
    END LOOP;
    IF coalesce(ex.xreq_eq, '[]'::jsonb) <> '[]'::jsonb THEN
      found_ok := NULL;
      SELECT true INTO found_ok FROM jsonb_array_elements(ex.xreq_eq) a(x)
       WHERE (st -> (a.x ->> 0) -> 'c' ->> (a.x ->> 1)::int) IS DISTINCT FROM (a.x ->> 2) LIMIT 1;
      IF found_ok IS TRUE THEN RAISE EXCEPTION 'bled: requires_col violated (expr %)', p_no USING ERRCODE = 'P0001'; END IF;   -- @M:requires_col
    END IF;
    IF coalesce(ex.xreq_any, '[]'::jsonb) <> '[]'::jsonb THEN
      found_ok := NULL;
      SELECT true INTO found_ok FROM jsonb_array_elements(ex.xreq_any) a(x)
       WHERE CASE
         WHEN a.x ? 'c' THEN (st -> (a.x ->> 'e') -> 'c' ->> (a.x ->> 'c')::int) IS NOT DISTINCT FROM (a.x ->> 'v')
         WHEN coalesce((a.x ->> 'r')::boolean, false) THEN coalesce((st -> (a.x ->> 'e') ->> 'r')::int, 0) >= 1
         ELSE st ? (a.x ->> 'e') END LIMIT 1;
      IF found_ok IS NOT TRUE THEN RAISE EXCEPTION 'bled: requires_any violated (expr %)', p_no USING ERRCODE = 'P0001'; END IF;   -- @M:requires_any
    END IF;
    allb := ex.xb;
    IF ex.k IN ('a', 'wa') AND octet_length(coalesce(p_args::text, '')) > 2048 THEN RAISE EXCEPTION 'bled: audit arguments larger than 2048 bytes (expr %)', p_no USING ERRCODE = 'P0001'; END IF;   -- @M:audit_size
    IF ex.k = 'a' THEN
      IF ex.xac IS NOT NULL THEN o_kk := (p_args ->> ex.xac[1]) || '|' || (p_args ->> ex.xac[2]); ELSE o_kk := ex.xem; END IF;
      ki := ex.xak -> o_kk;
      IF ki IS NULL THEN RAISE EXCEPTION 'bled: audit kind not allowed (expr %, %)', p_no, o_kk USING ERRCODE = 'P0001'; END IF;
      IF NOT coalesce((ki ->> 'sa')::boolean, false) THEN
        SELECT true INTO found_ok FROM jsonb_array_elements(ki -> 'after') a(x)
         WHERE CASE WHEN a.x ? 'c' THEN (st -> (a.x ->> 'e') -> 'c' ->> (a.x ->> 'c')::int) IS NOT DISTINCT FROM (a.x ->> 'v')
                    ELSE coalesce((st -> (a.x ->> 'e') ->> 'r')::int, 0) >= 1 END LIMIT 1;
        IF found_ok IS NOT TRUE THEN RAISE EXCEPTION 'bled: audit without cause (expr %, %)', p_no, o_kk USING ERRCODE = 'P0001'; END IF;   -- @M:audit_cause
      END IF;
      allb := allb || coalesce(ki -> 'binds', '[]'::jsonb);
    END IF;
    IF allb <> '[]'::jsonb THEN
      SELECT (b.x ->> 0) INTO bad FROM jsonb_array_elements(allb) b(x)
       WHERE (p_args ->> (b.x ->> 0)::int) IS DISTINCT FROM
             CASE b.x ->> 1 WHEN 'a' THEN st -> (b.x ->> 2) -> 'a' ->> (b.x ->> 3)::int WHEN 'c' THEN st -> (b.x ->> 2) -> 'c' ->> (b.x ->> 3)::int
                            WHEN 'u' THEN nullif(o_tu, '') WHEN 't' THEN nullif(o_tn, '') WHEN 'k' THEN b.x ->> 4 END LIMIT 1;
      IF bad IS NOT NULL THEN RAISE EXCEPTION 'bled: binds violated (expr % arg %)', p_no, bad USING ERRCODE = 'P0001'; END IF;   -- @M:binds
    END IF;
  END IF;
  -- "an expression is running": the commit-time check must not run while a write of this expression is still unrecorded (SET CONSTRAINTS ALL IMMEDIATE would make it run then).
  UPDATE bled.req r SET busy = true WHERE r.pid = v_me AND r.xid = v_x;
  o_roles := ex.xroles;
  o_code := 'P'; o_pname := ex.pn; o_prep := ex.pp; o_kind := ex.k; o_keep_a := ex.xka; o_keep_c := ex.xkc; o_sac := ex.xsac; o_aud := ex.xaud;
  RETURN NEXT;
END $$;
-- After an expression: record the result in this request's row (calls, rows, arguments, result row, audit kinds written, audit mark).
CREATE FUNCTION bled._record(p_no int, p_n int, p_args jsonb, p_v text[], p_kind text, p_keep_a boolean, p_keep_c boolean, p_sac int, p_aud text[], p_kk text, p_ck boolean) RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
#variable_conflict error
DECLARE v_nrow int; v_ent jsonb; v_add text := ''; v_aud boolean;
BEGIN
  v_aud := p_kind IN ('a', 'wa') AND coalesce(p_v[1], '0')::int >= 1;
  IF p_ck THEN
    IF p_kind = 'r' THEN v_nrow := 1; ELSE v_nrow := coalesce(p_v[1], '0')::int; END IF;
    v_ent := jsonb_build_object('n', p_n, 'r', v_nrow);
    IF p_keep_a THEN v_ent := v_ent || jsonb_build_object('a', p_args); END IF;
    IF p_keep_c THEN v_ent := v_ent || jsonb_build_object('c', to_jsonb(p_v)); END IF;
    IF p_kind = 'a' AND v_nrow >= 1 THEN v_add := p_kk || ';';
    ELSIF p_kind = 'wa' AND p_sac IS NOT NULL AND coalesce(p_v[p_sac], '0')::int >= 1 THEN v_add := array_to_string(p_aud, ';') || ';'; END IF;
  END IF;
  UPDATE bled.req r SET busy = false, audited = r.audited OR v_aud, st = CASE WHEN p_ck THEN r.st || jsonb_build_object(p_no::text, v_ent) ELSE r.st END, kinds = r.kinds || v_add,
          fin = false      -- every expression cancels "commit check done" (SET CONSTRAINTS ALL IMMEDIATE cannot be used to skip the check of a later write)
   WHERE r.pid = pg_backend_pid() AND r.xid = pg_current_xact_id();
  IF NOT FOUND THEN RAISE EXCEPTION 'bled: transaction not opened' USING ERRCODE = 'P0001'; END IF;
END $$;
-- Before commit: every audit kind a write expression declared must have been written when that expression wrote a row.
CREATE FUNCTION bled._finish(p_opt text, p_st jsonb, p_kinds text) RETURNS void LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
#variable_conflict error
DECLARE x record;
BEGIN
  IF substr(coalesce(p_opt, ''), 2, 1) <> '1' THEN RETURN; END IF;
  IF p_st IS NULL OR p_st = '{}'::jsonb THEN RETURN; END IF;
  FOR x IN SELECT e.query_no, k.kind FROM jsonb_each(p_st) j JOIN bled.x_expr e ON e.query_no = j.key::int CROSS JOIN LATERAL unnest(e.aud) AS k(kind)
           WHERE e.kind IN ('w', 'wa') AND (j.value ->> 'r')::int >= 1
  LOOP
    IF position(';' || x.kind || ';' IN coalesce(p_kinds, '')) = 0 THEN
      RAISE EXCEPTION 'bled: declared audit not written (expr %, %)', x.query_no, x.kind USING ERRCODE = 'P0001';
    END IF;
  END LOOP;
END $$;

-- Commit-time check, attached to every written table by bled.attach_audit_triggers() (deferred constraint trigger, one call per row).
-- Whether this is a guarded transaction, whether an audit row was written and whether the check ran are all read from this transaction's row of bled.req.
CREATE FUNCTION bled.chk_audit() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
#variable_conflict error
DECLARE q record; v_me int := pg_backend_pid(); v_x xid8 := pg_current_xact_id();
BEGIN
  SELECT r.audited, r.fin, r.opt, r.st, r.kinds, r.busy INTO q FROM bled.req r WHERE r.pid = v_me AND r.xid = v_x;
  IF NOT FOUND THEN
    -- No row does not mean "outside the guard": a write from a connection of the mouth role (session_user cannot be changed by the mouth, even inside definer functions) without a row is refused.
    -- Writes of the product itself (other roles) are left alone.
    IF EXISTS (SELECT 1 FROM bled.cfg c WHERE c.k = 'mouth_in' AND session_user::text = ANY (string_to_array(c.v, ','))) THEN RAISE EXCEPTION 'bled: write without request row' USING ERRCODE = 'P0001'; END IF;
    RETURN NULL;
  END IF;
  IF q.busy THEN
    RAISE EXCEPTION 'bled: the commit-time check ran while an expression was running (constraints must stay deferred)' USING ERRCODE = 'P0001';   -- @M:busy
  END IF;
  IF NOT q.audited THEN
    RAISE EXCEPTION 'bled: write without audit' USING ERRCODE = 'P0001';   -- @M:audit
  END IF;
  IF NOT q.fin THEN
    UPDATE bled.req r SET fin = true WHERE r.pid = v_me AND r.xid = v_x;
    PERFORM bled._finish(q.opt, q.st, q.kinds);
  END IF;
  RETURN NULL;
END $$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION bled.chk_audit() TO PUBLIC;

-- ───── entrance: api.call (the only thing the mouth role can run) ─────
-- Returns 16 columns: c1 = gate mark ('' = ran), c2..c16 = the expression's result columns. Number 0 = open.
-- A closed gate returns c1 only (no exception). A contract violation is RAISE EXCEPTION 'bled: <kind> ...' = the transaction is aborted (it cannot be caught and committed).
-- What runs with bled_exec's privileges (the product's tables and row policies are given to bled_exec): the product's hooks and the expression. These three are owned by bled_exec and
-- only bled_call may run them; bled_exec itself cannot run any state function, so an expression (or a session that holds bled_exec) cannot open, bind, record or read a request row.
SET ROLE bled_owner; GRANT USAGE, CREATE ON SCHEMA bled TO bled_exec; GRANT USAGE ON SCHEMA bled TO bled_call; GRANT CREATE ON SCHEMA api TO bled_call; RESET ROLE;
SET ROLE bled_exec;
CREATE FUNCTION bled._x_gate() RETURNS text LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp SET row_security = on AS $$
BEGIN RETURN bled.gate(); END $$;
CREATE FUNCTION bled._x_has_role(p_roles text[]) RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp SET row_security = on AS $$
BEGIN RETURN bled.has_role(p_roles); END $$;
-- p_sql: the expression's text (pm = o) ; p_pname / p_prep: the prepared statement (pm = v). Returns the result row as text[].
CREATE FUNCTION bled._run(p_pm text, p_sql text, p_pname text, p_prep text, p_args jsonb) RETURNS text[]
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp SET row_security = on AS $$
#variable_conflict error
DECLARE r record;
BEGIN
  IF p_pm = 'o' THEN
    EXECUTE p_sql INTO STRICT r USING p_args;
  ELSE
    -- A prepared statement belongs to the session, so the mouth can replace one of the same name. The name is not trusted:
    -- only a statement whose name matches, that was made by SQL and whose full text equals prep is run; anything else is dropped and rebuilt.
    IF NOT EXISTS (SELECT 1 FROM pg_prepared_statements s WHERE s.name = p_pname AND s.from_sql AND s.statement = p_prep) THEN   -- @M:prepared
      IF EXISTS (SELECT 1 FROM pg_prepared_statements s WHERE s.name = p_pname) THEN EXECUTE 'DEALLOCATE ' || quote_ident(p_pname); END IF;
      EXECUTE p_prep;
    END IF;
    EXECUTE 'EXECUTE ' || quote_ident(p_pname) || '(' || quote_literal(p_args::text) || ')' INTO STRICT r;   -- utility statement: no USING, the value goes in as a literal
  END IF;
  RETURN ARRAY(SELECT x.value FROM json_each_text(row_to_json(r)) AS x);
END $$;
REVOKE ALL ON FUNCTION bled._x_gate(), bled._x_has_role(text[]), bled._run(text, text, text, text, jsonb) FROM PUBLIC;
RESET ROLE;
SET ROLE bled_owner; REVOKE CREATE ON SCHEMA bled FROM bled_exec; RESET ROLE;
SET ROLE bled_call;
CREATE FUNCTION api.call(p_ticket text, p_query_no int, p_args jsonb DEFAULT '[]'::jsonb)
RETURNS TABLE (c1 text, c2 text, c3 text, c4 text, c5 text, c6 text, c7 text, c8 text, c9 text, c10 text, c11 text, c12 text, c13 text, c14 text, c15 text, c16 text)
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp SET row_security = on AS $$
#variable_conflict error
DECLARE tk text; cl text[]; g text; op record; e record; v text[];
BEGIN
  PERFORM bled._reset_state();   -- @M:reset
  tk := coalesce(p_ticket, '');
  IF p_query_no = 0 THEN
    -- open: verify the ticket once, build this request's path (one row of bled.req), then evaluate the gate while busy=true and clear busy.
    cl := bled._claims(tk);
    SELECT * INTO op FROM bled._open(tk, cl, NULL);      -- the row first: the gate reads the tenant and the user from it (gate window)
    IF cl IS NOT NULL THEN
      g := bled._x_gate();
      PERFORM bled._gate_set(g);
    END IF;
    RETURN QUERY SELECT ''::text, op.o_rid, op.o_ts,
      NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text;
    RETURN;
  END IF;
  SELECT * INTO e FROM bled._enter(tk, p_query_no, p_args);
  IF e.o_code = 'B' THEN
    cl := bled._claims(tk);
    IF cl IS NULL THEN
      SELECT * INTO e FROM bled._enter(tk, p_query_no, p_args, true);
    ELSE
      PERFORM bled._bind(tk, cl, NULL);      -- binds the ticket and opens the gate window
      g := bled._x_gate();
      PERFORM bled._gate_set(g);
      SELECT * INTO e FROM bled._enter(tk, p_query_no, p_args);
    END IF;
  END IF;
  IF e.o_code = 'G' THEN
    RETURN QUERY SELECT e.o_g, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text, NULL::text;
    RETURN;
  END IF;
  IF e.o_ck AND cardinality(e.o_roles) > 0 THEN   -- the roles the contract gives this expression: the ticket's user must have one of them (bled.has_role is the product's hook; the default is closed)
    IF NOT bled._x_has_role(e.o_roles) THEN RAISE EXCEPTION 'bled: role not allowed for expression %', p_query_no USING ERRCODE = 'P0001'; END IF;   -- @M:roles
  END IF;
  v := bled._run(e.o_pm, CASE WHEN e.o_pm = 'o' THEN bled._sql(p_query_no) END, e.o_pname, e.o_prep, p_args);   -- with bled_exec's privileges
  IF array_length(v, 1) > 15 THEN RAISE EXCEPTION 'bled: too many columns' USING ERRCODE = 'P0001'; END IF;
  PERFORM bled._record(p_query_no, e.o_n, p_args, v, e.o_kind, e.o_keep_a, e.o_keep_c, e.o_sac, e.o_aud, e.o_kk, e.o_ck);
  RETURN QUERY SELECT ''::text, v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8], v[9], v[10], v[11], v[12], v[13], v[14], v[15];
END $$;
RESET ROLE;
SET ROLE bled_owner; REVOKE CREATE ON SCHEMA api FROM bled_call; GRANT USAGE ON SCHEMA api TO bled_exec, bled_call; RESET ROLE;
REVOKE ALL ON FUNCTION api.call(text, int, jsonb) FROM PUBLIC;
GRANT USAGE ON SCHEMA api TO bled_port;
GRANT CONNECT ON DATABASE :"dbname" TO bled_port;
GRANT EXECUTE ON FUNCTION api.call(text, int, jsonb) TO bled_port;
GRANT USAGE ON SCHEMA bled TO bled_exec, bled_call;
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA bled FROM PUBLIC;
-- Named, never ALL FUNCTIONS. bled_call (api.call): the request-state functions and the three bled_exec-owned functions it runs the work through.
GRANT EXECUTE ON FUNCTION bled._reset_state(), bled._claims(text), bled._open(text, text[], text), bled._bind(text, text[], text), bled._gate_set(text),
  bled._enter(text, int, jsonb, boolean), bled._record(int, int, jsonb, text[], text, boolean, boolean, int, text[], text, boolean), bled._sql(int),
  bled._x_gate(), bled._x_has_role(text[]), bled._run(text, text, text, text, jsonb) TO bled_call;
-- bled_exec (expressions and the product's hooks): only the window values and the gate hook. The state functions (_open, _bind, _gate_set, _enter, _record, _finish, _claims, _sql,
-- _reset_state, _opened, sweep_req) are not given: they are owned by bled_owner and run by bled_call. The product grants its own facts functions to bled_exec by name.
GRANT EXECUTE ON FUNCTION bled.tenant(), bled.ticket_user(), bled._win(int), bled.gate() TO bled_exec;
GRANT EXECUTE ON FUNCTION bled.chk_audit() TO PUBLIC;
REVOKE CREATE ON DATABASE :"dbname" FROM bled_owner;

-- ───── the guard's tables and a session that holds the owner's role ─────
-- The owner of a table is not bound by its row policies unless FORCE is set. A session whose user holds bled_owner (the mouth role given it by mistake: an administrator-side change that
-- no event trigger sees) would read the key and rewrite the rules directly. With FORCE and this policy such a session sees no row of the guard's tables, through the guard's functions too,
-- so the entrance refuses (not opened) and nothing is read. Superusers bypass row security; the normal path (the mouth does not hold bled_owner) is unchanged. No setting is read.
SET ROLE bled_owner;
CREATE FUNCTION bled._owner_ok() RETURNS boolean LANGUAGE sql STABLE SET search_path = pg_catalog, pg_temp AS $$
  SELECT NOT pg_has_role(session_user, 'bled_owner', 'USAGE') OR coalesce((SELECT r.rolsuper FROM pg_roles r WHERE r.rolname = session_user), false) $$;
REVOKE ALL ON FUNCTION bled._owner_ok() FROM PUBLIC;
DO $$ DECLARE t text; BEGIN      -- every table of the guard's schema (read from the catalog, not named)
  FOR t IN SELECT c.oid::regclass::text FROM pg_class c WHERE c.relnamespace = 'bled'::regnamespace AND c.relkind IN ('r', 'p') LOOP
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY bled_own ON %s USING (bled._owner_ok()) WITH CHECK (bled._owner_ok())', t);
  END LOOP;
END $$;
RESET ROLE;
