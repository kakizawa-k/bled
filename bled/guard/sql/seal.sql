-- bled.guard seal (product independent): run last, by the admin role, after the product and the generated rule table are in.
--   1. fix the search path (database and mouth roles)   2. attach the commit-time check to every written table
--   3. build the row-policy net (restrictive policies for bled_exec only)   4. seal: the entrance refuses until the net has no gap.
\set ON_ERROR_STOP on

-- ───── helper functions (definer, owned by bled_owner) ─────
SET ROLE bled_owner;
CREATE FUNCTION bled.mouth_names() RETURNS text[] LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
  SELECT coalesce(array_agg(DISTINCT x COLLATE "C" ORDER BY x COLLATE "C"), ARRAY['bled_port']) FROM (SELECT unnest(string_to_array(c.v, ',')) AS x FROM bled.cfg c WHERE c.k IN ('mouth_in', 'mouth_run')) s
$f$;
CREATE FUNCTION bled.mouth_in_names() RETURNS text[] LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
  SELECT coalesce(string_to_array(max(c.v), ','), ARRAY['bled_port']) FROM bled.cfg c WHERE c.k = 'mouth_in'
$f$;
CREATE FUNCTION bled.mouth_run_names() RETURNS text[] LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
  SELECT coalesce(string_to_array(max(c.v), ','), ARRAY['bled_port']) FROM bled.cfg c WHERE c.k = 'mouth_run'
$f$;
CREATE FUNCTION bled.net_seal() RETURNS text LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
DECLARE v_n int;
BEGIN
  SELECT count(*) INTO v_n FROM bled.net_check();
  IF v_n > 0 THEN
    INSERT INTO bled.cfg VALUES ('net', '0') ON CONFLICT (k) DO UPDATE SET v = '0';
    RETURN 'NOT SEALED: ' || v_n || ' gaps';
  END IF;
  SELECT count(*) INTO v_n FROM bled.mouth_can() c WHERE NOT c.allowed;      -- the mouth roles can do nothing but run the entrance and connect
  IF v_n > 0 THEN
    INSERT INTO bled.cfg VALUES ('net', '0') ON CONFLICT (k) DO UPDATE SET v = '0';
    RETURN 'NOT SEALED: the mouth roles hold ' || v_n || ' privileges besides the entrance and the connection (see bled.mouth_exec_check())';
  END IF;
  IF EXISTS (SELECT 1 FROM bled.cfg c WHERE c.k = 'fp') AND EXISTS (SELECT 1 FROM bled.state_drift()) THEN
    INSERT INTO bled.cfg VALUES ('net', '0') ON CONFLICT (k) DO UPDATE SET v = '0';
    RETURN 'NOT SEALED: the state differs from the baseline in: ' || (SELECT string_agg(part, ', ' ORDER BY part COLLATE "C") FROM bled.state_drift());
  END IF;
  INSERT INTO bled.cfg VALUES ('net', '1') ON CONFLICT (k) DO UPDATE SET v = '1';
  RETURN 'sealed';
END $f$;
-- Any DDL that can change tables, privileges or policies clears the seal; the entrance refuses until the install is run again.
CREATE FUNCTION bled.net_unseal() RETURNS event_trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
BEGIN
  IF session_user::text = ANY (bled.mouth_names()) THEN RETURN; END IF;   -- DDL of the mouth role (its own temp tables) must not stop the entrance; it cannot touch the net
  INSERT INTO bled.cfg VALUES ('net', '0') ON CONFLICT (k) DO UPDATE SET v = '0';
END $f$;
-- What the mouth role can do to itself (ALTER ROLE ... SET ..., PASSWORD): traces the admin can find. 0 rows = none.
-- A changed password is not visible here (compare rolpassword at install time: outside the guard).
CREATE FUNCTION bled.role_check() RETURNS TABLE (item text, detail text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
  SELECT 'role_setting', r.rolname || ' ' || coalesce(d.datname, '(all databases)') || ' ' || s.setconfig::text FROM pg_db_role_setting s JOIN pg_roles r ON r.oid = s.setrole LEFT JOIN pg_database d ON d.oid = s.setdatabase
   WHERE r.rolname = ANY (bled.mouth_names()) AND s.setconfig::text <> '{search_path=public}'
  -- (H24: the mouth roles' attributes are no longer listed here: they are part roles of the fingerprint, taken right after the install reset them)
  UNION ALL SELECT 'owns_object', 'class ' || c.oid::regclass::text FROM pg_class c JOIN pg_roles r ON r.oid = c.relowner WHERE r.rolname = ANY (bled.mouth_names()) AND c.relpersistence <> 't'
  UNION ALL SELECT 'owns_object', 'proc ' || p.oid::regprocedure::text FROM pg_proc p JOIN pg_roles r ON r.oid = p.proowner WHERE r.rolname = ANY (bled.mouth_names())
  UNION ALL SELECT 'owns_object', 'schema ' || n.nspname FROM pg_namespace n JOIN pg_roles r ON r.oid = n.nspowner WHERE r.rolname = ANY (bled.mouth_names()) AND n.nspname NOT LIKE 'pg\_temp%' AND n.nspname NOT LIKE 'pg\_toast_temp%'
  UNION ALL SELECT 'member_of', g.rolname FROM pg_auth_members m JOIN pg_roles g ON g.oid = m.roleid JOIN pg_roles r ON r.oid = m.member WHERE r.rolname = ANY (bled.mouth_names()) AND NOT (r.rolname = ANY (bled.mouth_in_names()) AND g.rolname = ANY (bled.mouth_run_names()))
$f$;
-- Where the guard reads state the mouth can write: definer functions of the schemas bled and api that call current_setting() on anything but the two window values. 0 rows = none.
-- H25: whether the guard's functions read state the mouth can write is a property of the package's code. The bodies, owners and settings of every function outside
-- pg_catalog are part functions of the fingerprint, taken right after the package was installed: a body that differs from the package's is named here (0 rows = none).
CREATE FUNCTION bled.mouth_writable_reads() RETURNS TABLE (fn text, detail text)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
BEGIN
  RETURN QUERY SELECT 'functions'::text, 'a function body, owner or setting differs from the installed package'::text FROM bled.state_drift() d WHERE d.part = 'functions';
END $f$;
-- Everything the mouth roles can do, counted from the catalogs: every object of every kind that carries privileges, every privilege, for every mouth role and every role it can
-- reach by membership (SET ROLE / inheritance). One enumeration: guard check, net_seal and mouth_exec_close all read this function (nothing is listed by name but the allowed rows).
-- Allowed (and only these): EXECUTE on the entrance api.call, USAGE on its schema api and on pg_catalog (the SQL type names), CONNECT on this database, and (split configuration) the entry role's membership in the
-- running role. Each row says who holds it (the reached role) and whether PUBLIC holds it (pub: the close keeps it for the other roles through bled_functions).
-- PostgreSQL itself gives every role, with no catalog row: SET of user-context parameters (checked at the entrance: bled.mouth_settings_ok) and the catalog lookups the server does
-- internally (parsing, type input / output, implicit pg_catalog in the search path: no privilege is checked). The libpq / psql connection start reads no catalog.
CREATE FUNCTION bled.mouth_can() RETURNS TABLE (kind text, obj text, key text, priv text, who text, pub boolean, allowed boolean)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
  WITH m0 AS (SELECT r.oid, r.rolname FROM pg_roles r WHERE r.rolname = ANY (bled.mouth_names())),
  reach AS (SELECT DISTINCT r.oid, r.rolname FROM pg_roles r JOIN m0 ON pg_has_role(m0.oid, r.oid, 'MEMBER')),
  pv AS (SELECT DISTINCT a.privilege_type AS p, x.t FROM (VALUES ('r'), ('s'), ('f'), ('l'), ('L'), ('n'), ('d'), ('t'), ('F'), ('S'), ('T'), ('p')) x(t)
           CROSS JOIN LATERAL aclexplode(acldefault(x.t::"char", 10::oid)) a),       -- the privilege names of each kind, from PostgreSQL's own default ACL (not written here)
  rows AS (
    SELECT 'TABLE' AS kind, format('%I.%I', n.nspname, c.relname) AS obj, c.oid::text AS key, pv.p AS priv, w.rolname AS who,
           has_table_privilege('public', c.oid, pv.p) AS pub, has_table_privilege(w.oid, c.oid, pv.p) AS has
      FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace JOIN pv ON pv.t = 'r' CROSS JOIN reach w WHERE c.relkind IN ('r', 'p', 'v', 'm', 'f') AND n.nspname !~ '^pg_(toast_)?temp_'      -- temporary objects: only their own session reaches them (the mouth has no TEMP: counted under DATABASE)
    UNION ALL
    SELECT 'TABLE', format('%I.%I', n.nspname, c.relname), c.oid::text || '.' || a.attnum, format('%s (%I)', pv.p, a.attname), w.rolname,
           has_column_privilege('public', c.oid, a.attnum, pv.p), has_column_privilege(w.oid, c.oid, a.attnum, pv.p) AND NOT has_table_privilege(w.oid, c.oid, pv.p)
      FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid JOIN pg_namespace n ON n.oid = c.relnamespace CROSS JOIN reach w
      JOIN pv ON pv.t = 'r' AND pv.p IN ('SELECT', 'INSERT', 'UPDATE', 'REFERENCES')
     WHERE a.attacl IS NOT NULL AND NOT a.attisdropped AND a.attnum > 0 AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
    UNION ALL
    SELECT 'SEQUENCE', format('%I.%I', n.nspname, c.relname), c.oid::text, pv.p, w.rolname, has_sequence_privilege('public', c.oid, pv.p), has_sequence_privilege(w.oid, c.oid, pv.p)
      FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace JOIN pv ON pv.t = 's' CROSS JOIN reach w WHERE c.relkind = 'S' AND n.nspname !~ '^pg_(toast_)?temp_'
    UNION ALL
    SELECT 'ROUTINE', format('%I.%I(%s)', n.nspname, p.proname, oidvectortypes(p.proargtypes)), p.oid::text, pv.p, w.rolname,
           has_function_privilege('public', p.oid, pv.p), has_function_privilege(w.oid, p.oid, pv.p)
      FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace JOIN pv ON pv.t = 'f' CROSS JOIN reach w      -- every prokind (f, p, a, w), every schema, every return type
    UNION ALL
    SELECT CASE WHEN t.typtype = 'd' THEN 'DOMAIN' ELSE 'TYPE' END, format('%I.%I', n.nspname, t.typname), t.oid::text, pv.p, w.rolname,
           has_type_privilege('public', t.oid, pv.p), has_type_privilege(w.oid, t.oid, pv.p)
      FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace JOIN pv ON pv.t = 'T' CROSS JOIN reach w
     WHERE NOT (t.typelem <> 0 AND t.typsubscript = 'array_subscript_handler'::regproc) AND n.nspname !~ '^pg_(toast_)?temp_'      -- an array type has no privileges of its own (its element type's are counted)
    UNION ALL
    SELECT 'LANGUAGE', quote_ident(l.lanname), l.oid::text, pv.p, w.rolname, has_language_privilege('public', l.oid, pv.p), has_language_privilege(w.oid, l.oid, pv.p) AND (l.lanpltrusted OR w.oid IN (SELECT x.oid FROM pg_roles x WHERE x.rolsuper))
      FROM pg_language l JOIN pv ON pv.t = 'l' CROSS JOIN reach w      -- an untrusted language (internal, c) is usable by superusers only, whatever its ACL says (and GRANT on it is refused)
    UNION ALL
    SELECT 'SCHEMA', quote_ident(n.nspname), n.oid::text, pv.p, w.rolname, has_schema_privilege('public', n.oid, pv.p), has_schema_privilege(w.oid, n.oid, pv.p)
      FROM pg_namespace n JOIN pv ON pv.t = 'n' CROSS JOIN reach w
    UNION ALL
    SELECT 'DATABASE', quote_ident(d.datname), d.oid::text, pv.p, w.rolname, has_database_privilege('public', d.oid, pv.p), has_database_privilege(w.oid, d.oid, pv.p)
      FROM pg_database d JOIN pv ON pv.t = 'd' CROSS JOIN reach w                                -- every database of the cluster, not only this one
    UNION ALL
    SELECT 'FOREIGN DATA WRAPPER', quote_ident(f.fdwname), f.oid::text, pv.p, w.rolname, has_foreign_data_wrapper_privilege('public', f.oid, pv.p), has_foreign_data_wrapper_privilege(w.oid, f.oid, pv.p)
      FROM pg_foreign_data_wrapper f JOIN pv ON pv.t = 'F' CROSS JOIN reach w
    UNION ALL
    SELECT 'FOREIGN SERVER', quote_ident(s.srvname), s.oid::text, pv.p, w.rolname, has_server_privilege('public', s.oid, pv.p), has_server_privilege(w.oid, s.oid, pv.p)
      FROM pg_foreign_server s JOIN pv ON pv.t = 'S' CROSS JOIN reach w
    UNION ALL
    SELECT 'TABLESPACE', quote_ident(t.spcname), t.oid::text, pv.p, w.rolname, has_tablespace_privilege('public', t.oid, pv.p), has_tablespace_privilege(w.oid, t.oid, pv.p)
      FROM pg_tablespace t JOIN pv ON pv.t = 't' CROSS JOIN reach w      -- @A:tablespace
    UNION ALL      -- large objects: PostgreSQL 16 has no has_largeobject_privilege; the ACL (or the owner's default) is read directly
    SELECT 'LARGE OBJECT', lo.oid::text, lo.oid::text, a.privilege_type, w.rolname, bool_or(a.grantee = 0), true
      FROM pg_largeobject_metadata lo CROSS JOIN LATERAL aclexplode(coalesce(lo.lomacl, acldefault('L', lo.lomowner))) a JOIN reach w ON a.grantee IN (0, w.oid) OR lo.lomowner = w.oid
     GROUP BY lo.oid, a.privilege_type, w.rolname
    UNION ALL
    SELECT 'LARGE OBJECT', '(every one: lo_compat_privileges = on)', 'lo_compat', 'SELECT, UPDATE', w.rolname, true, true FROM reach w WHERE (SELECT s.setting FROM pg_settings s WHERE s.name = 'lo_compat_privileges') = 'on'
    UNION ALL      -- parameters: the grants in pg_parameter_acl (GRANT SET / ALTER SYSTEM ON PARAMETER)
    SELECT 'PARAMETER', pa.parname, pa.parname, a.privilege_type, w.rolname, bool_or(a.grantee = 0), true
      FROM pg_parameter_acl pa CROSS JOIN LATERAL aclexplode(pa.paracl) a JOIN reach w ON a.grantee IN (0, w.oid) GROUP BY pa.parname, a.privilege_type, w.rolname
    UNION ALL      -- memberships: every role a mouth role reaches (the privileges of the reached roles are in the rows above, with who = that role)
    SELECT 'ROLE', quote_ident(g.rolname), g.oid::text, 'MEMBER', m0.rolname, false, true FROM m0 JOIN pg_roles g ON g.oid <> m0.oid AND pg_has_role(m0.oid, g.oid, 'MEMBER')
    UNION ALL      -- explicit grants to a reached role, read from the ACLs themselves and not through has_*_privilege: found even when an administrator replaced those functions
    SELECT x.kind, x.obj, x.key, a.privilege_type, w.rolname, false, true
      FROM (SELECT CASE WHEN c.relkind = 'S' THEN 'SEQUENCE' ELSE 'TABLE' END AS kind, format('%I.%I', n.nspname, c.relname) AS obj, c.oid::text AS key, c.relacl AS acl
              FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE c.relacl IS NOT NULL AND n.nspname !~ '^pg_(toast_)?temp_'
            UNION ALL SELECT 'ROUTINE', format('%I.%I(%s)', n.nspname, p.proname, oidvectortypes(p.proargtypes)), p.oid::text, p.proacl FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE p.proacl IS NOT NULL
            UNION ALL SELECT CASE WHEN t.typtype = 'd' THEN 'DOMAIN' ELSE 'TYPE' END, format('%I.%I', n.nspname, t.typname), t.oid::text, t.typacl FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace WHERE t.typacl IS NOT NULL
            UNION ALL SELECT 'SCHEMA', quote_ident(n.nspname), n.oid::text, n.nspacl FROM pg_namespace n WHERE n.nspacl IS NOT NULL
            UNION ALL SELECT 'LANGUAGE', quote_ident(l.lanname), l.oid::text, l.lanacl FROM pg_language l WHERE l.lanacl IS NOT NULL
            UNION ALL SELECT 'DATABASE', quote_ident(d.datname), d.oid::text, d.datacl FROM pg_database d WHERE d.datacl IS NOT NULL
            UNION ALL SELECT 'FOREIGN DATA WRAPPER', quote_ident(f.fdwname), f.oid::text, f.fdwacl FROM pg_foreign_data_wrapper f WHERE f.fdwacl IS NOT NULL
            UNION ALL SELECT 'TABLESPACE', quote_ident(t.spcname), t.oid::text, t.spcacl FROM pg_tablespace t WHERE t.spcacl IS NOT NULL      -- @A:tablespace_acl
            UNION ALL SELECT 'FOREIGN SERVER', quote_ident(s.srvname), s.oid::text, s.srvacl FROM pg_foreign_server s WHERE s.srvacl IS NOT NULL) x
      CROSS JOIN LATERAL aclexplode(x.acl) a JOIN reach w ON a.grantee = w.oid      -- @A:acl_rows
  )
  SELECT r.kind, r.obj, r.key, r.priv, r.who, r.pub,
         (r.kind = 'ROUTINE' AND r.key = to_regprocedure('api.call(text, integer, jsonb)')::oid::text AND r.priv = 'EXECUTE')
      OR (r.kind = 'SCHEMA' AND r.key = to_regnamespace('api')::oid::text AND r.priv = 'USAGE')
      OR (r.kind = 'SCHEMA' AND r.key = 'pg_catalog'::regnamespace::oid::text AND r.priv = 'USAGE')      -- the parser turns the SQL type names (integer, boolean, varchar ...) into
                                                     -- pg_catalog.int4 etc., and a qualified name needs USAGE on its schema: without it a client's $2::int fails. USAGE is lookup only; what is inside stays closed
      OR (r.kind = 'DATABASE' AND r.key = (SELECT d.oid::text FROM pg_database d WHERE d.datname = current_database()) AND r.priv = 'CONNECT')
      OR (r.kind = 'ROLE' AND r.who = ANY (bled.mouth_in_names()) AND r.obj = ANY (SELECT quote_ident(x) FROM unnest(bled.mouth_run_names()) x) AND NOT (r.who = ANY (bled.mouth_run_names())))
    FROM (SELECT x.kind, min(x.obj) AS obj, x.key, x.priv, x.who, bool_or(x.pub) AS pub FROM rows x WHERE x.has GROUP BY x.kind, x.key, x.priv, x.who) r      -- one row per privilege, whichever way it was read
$f$;
-- Gaps of the net. For every table with row security that bled_exec has a privilege on (column-level too), each command must have the restrictive policy bled_net_<command>;
-- and the mouth roles must hold no table privilege at all.
CREATE FUNCTION bled.net_check() RETURNS TABLE (rel text, cmd text, problem text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
  SELECT cl.oid::regclass::text, c.kw, 'restrictive policy missing'
    FROM pg_class cl JOIN pg_namespace n ON n.oid = cl.relnamespace
    CROSS JOIN (VALUES ('SELECT'), ('INSERT'), ('UPDATE'), ('DELETE')) AS c(kw)
   WHERE n.nspname NOT IN ('pg_catalog', 'information_schema', 'pg_toast') AND cl.relkind IN ('r', 'p') AND cl.relrowsecurity
     AND CASE c.kw WHEN 'DELETE' THEN has_table_privilege('bled_exec', cl.oid, 'DELETE') ELSE has_any_column_privilege('bled_exec', cl.oid, c.kw) END
     AND NOT EXISTS (SELECT 1 FROM pg_policy p WHERE p.polrelid = cl.oid AND NOT p.polpermissive AND p.polname = 'bled_net_' || lower(c.kw) AND p.polroles = ARRAY['bled_exec'::regrole::oid]::oid[])
  UNION ALL
  SELECT DISTINCT c.obj, 'ANY', c.who || ' has table privilege' FROM bled.mouth_can() c WHERE c.kind IN ('TABLE', 'SEQUENCE') AND NOT c.allowed      -- the one enumeration (below)
$f$;
-- Every catalog column that holds privileges (type aclitem[]), read from pg_catalog itself, must be one the guard reads: a new PostgreSQL version that adds a kind of
-- privilege shows here (0 rows = none). The known columns and where each is read: mouth_can (has_*_privilege rows and the explicit-ACL rows) for relacl, attacl, proacl,
-- typacl, nspacl, lanacl, datacl, spcacl, fdwacl, srvacl, lomacl, paracl; the fingerprint (part privileges) for defaclacl (privileges of objects not made yet);
-- initprivs holds the initial privileges of extension objects and is not itself a grant (the effective ACL is in the object's own catalog).
CREATE FUNCTION bled.acl_catalogs_unknown() RETURNS TABLE (acl_column text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
  SELECT c.relname || '.' || a.attname FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid JOIN pg_namespace n ON n.oid = c.relnamespace
   WHERE n.nspname = 'pg_catalog' AND c.relkind = 'r' AND a.atttypid = 'aclitem[]'::regtype AND NOT a.attisdropped
     AND (c.relname || '.' || a.attname) NOT IN ('pg_class.relacl', 'pg_attribute.attacl', 'pg_proc.proacl', 'pg_type.typacl', 'pg_namespace.nspacl', 'pg_language.lanacl',
          'pg_database.datacl', 'pg_tablespace.spcacl', 'pg_foreign_data_wrapper.fdwacl', 'pg_foreign_server.srvacl', 'pg_largeobject_metadata.lomacl', 'pg_parameter_acl.paracl',
          'pg_default_acl.defaclacl', 'pg_init_privs.initprivs')
$f$;
-- The old name, kept for guard check: the rows of mouth_can that are not allowed.
CREATE FUNCTION bled.mouth_exec_check() RETURNS TABLE (kind text, item text, who text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
  SELECT c.kind, c.priv || ' ON ' || c.obj, c.who FROM bled.mouth_can() c WHERE NOT c.allowed
$f$;
RESET ROLE;
REVOKE ALL ON FUNCTION bled.mouth_can(), bled.mouth_exec_check(), bled.acl_catalogs_unknown() FROM PUBLIC;
-- Close: every row of mouth_can that is not allowed. A membership is revoked first (the reached role's privileges then leave the count). A privilege PUBLIC holds is given to the
-- roles that run the work (bled_owner, bled_exec) and to bled_functions (every other login role gets it) before PUBLIC loses it; a privilege held by the mouth role itself is revoked.
-- One statement each; a statement PostgreSQL refuses is left in the count (guard check then names it). Needs a superuser. Returns the number of statements that ran.
CREATE FUNCTION bled.mouth_exec_close() RETURNS int LANGUAGE plpgsql AS $f$
DECLARE r record; v_n int := 0; v_mouth text[] := bled.mouth_names();
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bled_functions') THEN CREATE ROLE bled_functions NOLOGIN; END IF;
  FOR r IN SELECT * FROM bled.mouth_can() c WHERE NOT c.allowed AND c.kind = 'ROLE' LOOP
    BEGIN EXECUTE format('REVOKE %s FROM %I', r.obj, r.who); v_n := v_n + 1; EXCEPTION WHEN OTHERS THEN NULL; END;      -- an indirect membership goes when its direct link goes
  END LOOP;
  -- grouped: one statement per (kind, privilege) with every object in it (about 40 statements instead of about 10 000)
  FOR r IN SELECT c.kind, c.priv, string_agg(DISTINCT c.obj, ', ') AS objs FROM bled.mouth_can() c WHERE NOT c.allowed AND c.kind <> 'ROLE' AND c.key <> 'lo_compat' AND c.pub GROUP BY c.kind, c.priv LOOP
    BEGIN
      EXECUTE format('GRANT %s ON %s %s TO bled_owner, bled_exec, bled_functions', r.priv, r.kind, r.objs);
      EXECUTE format('REVOKE %s ON %s %s FROM PUBLIC', r.priv, r.kind, r.objs);
      v_n := v_n + 1;
    EXCEPTION WHEN OTHERS THEN NULL;      -- one object of the group refused: the group is left for the row-by-row pass below
    END;
  END LOOP;
  FOR r IN SELECT c.kind, c.priv, c.who, string_agg(DISTINCT c.obj, ', ') AS objs FROM bled.mouth_can() c WHERE NOT c.allowed AND c.kind <> 'ROLE' AND c.key <> 'lo_compat' AND c.who = ANY (v_mouth) GROUP BY c.kind, c.priv, c.who LOOP
    BEGIN
      EXECUTE format('REVOKE %s ON %s %s FROM %I', r.priv, r.kind, r.objs, r.who);
      v_n := v_n + 1;
    EXCEPTION WHEN OTHERS THEN NULL;
    END;
  END LOOP;
  -- what is left (a group PostgreSQL refused as a whole): one statement each
  FOR r IN SELECT DISTINCT c.kind, c.obj, c.priv, c.pub, c.who FROM bled.mouth_can() c WHERE NOT c.allowed AND c.kind <> 'ROLE' AND c.key <> 'lo_compat' LOOP
    BEGIN
      IF r.pub THEN
        EXECUTE format('GRANT %s ON %s %s TO bled_owner, bled_exec, bled_functions', r.priv, r.kind, r.obj);      -- first the grant: the event trigger after each command needs the objects
        EXECUTE format('REVOKE %s ON %s %s FROM PUBLIC', r.priv, r.kind, r.obj);
      END IF;
      IF r.who = ANY (v_mouth) THEN EXECUTE format('REVOKE %s ON %s %s FROM %I', r.priv, r.kind, r.obj, r.who); END IF;
      v_n := v_n + 1;
    EXCEPTION WHEN OTHERS THEN NULL;      -- stays in mouth_can: guard check reports it
    END;
  END LOOP;
  FOR r IN SELECT x.rolname FROM pg_roles x WHERE x.rolcanlogin AND NOT x.rolsuper AND x.rolname <> ALL (v_mouth) AND x.rolname NOT LIKE 'pg\_%'
              AND coalesce(shobj_description(x.oid, 'pg_authid'), '') NOT LIKE 'bled.guard: mouth role%' LOOP      -- the mouth roles of the other guarded databases do not get it either
    EXECUTE format('GRANT bled_functions TO %I', r.rolname);      -- the other roles keep what PUBLIC gave them (the mouth roles do not get it)
  END LOOP;
  RETURN v_n;
END $f$;
REVOKE ALL ON FUNCTION bled.mouth_exec_close() FROM PUBLIC;
REVOKE ALL ON FUNCTION bled.net_check(), bled.net_seal(), bled.net_unseal(), bled.role_check(), bled.mouth_writable_reads() FROM PUBLIC;
REVOKE ALL ON FUNCTION bled.mouth_names(), bled.mouth_in_names(), bled.mouth_run_names() FROM PUBLIC;


-- ───── state fingerprint: everything the guard depends on, read from the catalogs ─────
-- One digest per kind of thing (tables with their row-security flags / privileges / inheritance, column privileges, policies, triggers with their enabled state, functions with body and
-- attributes and settings, event triggers, the guard roles with attributes / memberships / settings, schema and database privileges, default privileges, the settings table,
-- the expressions and rules). The baseline is taken by the installer (bled.fp_accept); a later seal, guard check and the entrance's seal compare with it.
-- The rows come from catalog queries, not from a list of names: a new table, trigger or function is part of the next digest.
SET ROLE bled_owner;
CREATE FUNCTION bled.fingerprint() RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
DECLARE o jsonb := '{}'::jsonb; v text;
BEGIN
  SELECT md5(coalesce(string_agg(x, E'\n' ORDER BY x COLLATE "C"), '')) INTO v FROM (
    SELECT jsonb_build_object('s', n.nspname, 'r', c.relname, 'k', c.relkind, 'o', pg_get_userbyid(c.relowner), 'acl', c.relacl::text, 'rls', c.relrowsecurity, 'force', c.relforcerowsecurity,
                              'part', c.relispartition, 'rules', c.relhasrules, 'opt', c.reloptions::text, 'pers', c.relpersistence)::text AS x
      FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname NOT IN ('pg_catalog', 'information_schema', 'pg_toast') AND n.nspname NOT LIKE 'pg\_temp%' AND n.nspname NOT LIKE 'pg\_toast\_temp%') t;
  o := o || jsonb_build_object('tables', v);
  SELECT md5(coalesce(string_agg(x, E'\n' ORDER BY x COLLATE "C"), '')) INTO v FROM (
    SELECT jsonb_build_object('r', a.attrelid::regclass::text, 'a', a.attname, 'acl', a.attacl::text)::text AS x FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid JOIN pg_namespace n ON n.oid = c.relnamespace
     WHERE a.attacl IS NOT NULL AND NOT a.attisdropped AND n.nspname NOT IN ('pg_catalog', 'information_schema', 'pg_toast')) t;
  o := o || jsonb_build_object('column_privileges', v);
  SELECT md5(coalesce(string_agg(x, E'\n' ORDER BY x COLLATE "C"), '')) INTO v FROM (
    SELECT jsonb_build_object('r', p.polrelid::regclass::text, 'n', p.polname, 'cmd', p.polcmd, 'perm', p.polpermissive,
                              'roles', (SELECT coalesce(array_agg(CASE WHEN q = 0 THEN 'public' ELSE pg_get_userbyid(q) END ORDER BY q), '{}') FROM unnest(p.polroles) q)::text,
                              'using', pg_get_expr(p.polqual, p.polrelid), 'check', pg_get_expr(p.polwithcheck, p.polrelid))::text AS x FROM pg_policy p) t;
  o := o || jsonb_build_object('policies', v);
  SELECT md5(coalesce(string_agg(x, E'\n' ORDER BY x COLLATE "C"), '')) INTO v FROM (
    SELECT jsonb_build_object('r', g.tgrelid::regclass::text, 'n', g.tgname, 'en', g.tgenabled, 'fn', g.tgfoid::regprocedure::text, 'type', g.tgtype, 'def', g.tgdeferrable, 'init', g.tginitdeferred,
                              'args', encode(g.tgargs, 'hex'))::text AS x FROM pg_trigger g WHERE NOT g.tgisinternal) t;
  o := o || jsonb_build_object('triggers', v);
  SELECT md5(coalesce(string_agg(x, E'\n' ORDER BY x COLLATE "C"), '')) INTO v FROM (
    SELECT jsonb_build_object('f', p.oid::regprocedure::text, 'o', pg_get_userbyid(p.proowner), 'def', p.prosecdef, 'cfg', p.proconfig::text, 'acl', p.proacl::text, 'src', md5(p.prosrc),
                              'vol', p.provolatile, 'lang', (SELECT l.lanname FROM pg_language l WHERE l.oid = p.prolang), 'leak', p.proleakproof, 'strict', p.proisstrict)::text AS x
      FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname NOT IN ('pg_catalog', 'information_schema', 'pg_toast')) t;
  o := o || jsonb_build_object('functions', v);
  SELECT md5(coalesce(string_agg(x, E'\n' ORDER BY x COLLATE "C"), '')) INTO v FROM (
    SELECT jsonb_build_object('n', e.evtname, 'ev', e.evtevent, 'o', pg_get_userbyid(e.evtowner), 'fn', e.evtfoid::regproc::text, 'en', e.evtenabled, 'tags', e.evttags::text)::text AS x FROM pg_event_trigger e) t;
  o := o || jsonb_build_object('event_triggers', v);
  SELECT md5(coalesce(string_agg(x, E'\n' ORDER BY x COLLATE "C"), '')) INTO v FROM (
    SELECT jsonb_build_object('role', r.rolname, 'super', r.rolsuper, 'inh', r.rolinherit, 'crole', r.rolcreaterole, 'cdb', r.rolcreatedb, 'login', r.rolcanlogin, 'repl', r.rolreplication,
                              'bypass', r.rolbypassrls, 'conn', r.rolconnlimit, 'until', r.rolvaliduntil::text)::text AS x
      FROM pg_roles r WHERE r.rolname = ANY (bled.mouth_names() || ARRAY['bled_owner', 'bled_exec']) ) t;
  o := o || jsonb_build_object('roles', v);
  SELECT md5(coalesce(string_agg(x, E'\n' ORDER BY x COLLATE "C"), '')) INTO v FROM (
    SELECT jsonb_build_object('g', pg_get_userbyid(m.roleid), 'm', pg_get_userbyid(m.member), 'admin', m.admin_option)::text AS x FROM pg_auth_members m
     WHERE pg_get_userbyid(m.member) = ANY (bled.mouth_names() || ARRAY['bled_owner', 'bled_exec']) OR pg_get_userbyid(m.roleid) = ANY (bled.mouth_names() || ARRAY['bled_owner', 'bled_exec'])) t;
  o := o || jsonb_build_object('memberships', v);
  SELECT md5(coalesce(string_agg(x, E'\n' ORDER BY x COLLATE "C"), '')) INTO v FROM (
    SELECT jsonb_build_object('role', CASE WHEN s.setrole = 0 THEN '*' ELSE pg_get_userbyid(s.setrole) END, 'db', CASE WHEN s.setdatabase = 0 THEN '*' ELSE 'this' END, 'cfg', s.setconfig::text)::text AS x
      FROM pg_db_role_setting s WHERE s.setdatabase IN (0, (SELECT d.oid FROM pg_database d WHERE d.datname = current_database()))) t;
  o := o || jsonb_build_object('role_settings', v);
  SELECT md5(coalesce(string_agg(x, E'\n' ORDER BY x COLLATE "C"), '')) INTO v FROM (
    SELECT jsonb_build_object('ns', n.nspname, 'o', pg_get_userbyid(n.nspowner), 'acl', n.nspacl::text)::text AS x FROM pg_namespace n WHERE n.nspname NOT IN ('pg_catalog', 'information_schema', 'pg_toast') AND n.nspname NOT LIKE 'pg\_temp%' AND n.nspname NOT LIKE 'pg\_toast\_temp%'
    UNION ALL SELECT jsonb_build_object('db', d.datname, 'acl', d.datacl::text)::text FROM pg_database d WHERE d.datname = current_database()
    UNION ALL SELECT jsonb_build_object('lang', l.lanname, 'acl', l.lanacl::text)::text FROM pg_language l
    UNION ALL SELECT jsonb_build_object('defacl', a.defaclrole::regrole::text, 'ns', a.defaclnamespace::regnamespace::text, 'type', a.defaclobjtype, 'acl', a.defaclacl::text)::text FROM pg_default_acl a) t;
  o := o || jsonb_build_object('privileges', v);
  SELECT md5(coalesce(string_agg(x, E'\n' ORDER BY x COLLATE "C"), '')) INTO v FROM (
    SELECT jsonb_build_object('child', i.inhrelid::regclass::text, 'parent', i.inhparent::regclass::text, 'seq', i.inhseqno)::text AS x FROM pg_inherits i) t;
  o := o || jsonb_build_object('inheritance', v);
  SELECT md5(coalesce(string_agg(c.k || '=' || c.v, E'\n' ORDER BY c.k COLLATE "C"), '')) INTO v FROM bled.cfg c WHERE c.k NOT IN ('net', 'fp', 'state_hash', 'pw');
  o := o || jsonb_build_object('settings_table', v);
  SELECT md5(coalesce(string_agg(to_jsonb(e)::text, E'\n' ORDER BY e.query_no), '')) INTO v FROM bled.exprs e;
  o := o || jsonb_build_object('expressions', v);
  SELECT md5(coalesce(string_agg(to_jsonb(x)::text, E'\n' ORDER BY x.query_no), '')) INTO v FROM bled.x_expr x;
  o := o || jsonb_build_object('rules', v);
  -- the built-in catalog (outside the guard's world until now): functions of pg_catalog / information_schema with body and attributes, every operator, cast, type input / output,
  -- aggregate and collation, the rules (view bodies) and ACLs of the catalog schemas and their tables, and the server version. A new PostgreSQL version = take the baseline again.
  SELECT md5(coalesce(string_agg(x, E'\n' ORDER BY x COLLATE "C"), '')) INTO v FROM (
    SELECT concat_ws('|', 'f', p.oid, p.proname, p.pronamespace, p.proowner, p.prolang, p.prokind, p.prosecdef, p.proleakproof, p.proisstrict, p.proretset, p.provolatile, p.proparallel,
                     p.prorettype, p.proargtypes::text, p.prosupport, md5(p.prosrc), p.probin, p.proconfig::text, p.proacl::text) AS x
      FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname IN ('pg_catalog', 'information_schema')
    UNION ALL SELECT concat_ws('|', 'o', o.oid, o.oprname, o.oprnamespace, o.oprowner, o.oprkind, o.oprleft, o.oprright, o.oprresult, o.oprcode, o.oprcom, o.oprnegate, o.oprrest, o.oprjoin) FROM pg_operator o
    UNION ALL SELECT concat_ws('|', 'c', c.oid, c.castsource, c.casttarget, c.castfunc, c.castcontext, c.castmethod) FROM pg_cast c
    UNION ALL SELECT concat_ws('|', 't', t.oid, t.typname, t.typnamespace, t.typowner, t.typinput, t.typoutput, t.typreceive, t.typsend, t.typmodin, t.typmodout, t.typanalyze, t.typsubscript, t.typacl::text) FROM pg_type t
    UNION ALL SELECT concat_ws('|', 'a', a.aggfnoid, a.aggkind, a.aggtransfn, a.aggfinalfn, a.aggcombinefn, a.aggserialfn, a.aggdeserialfn, a.aggmtransfn, a.aggminvtransfn, a.aggmfinalfn, a.aggsortop, a.aggtranstype, a.agginitval) FROM pg_aggregate a
    -- The locale column was named colliculocale in PostgreSQL 16.
    UNION ALL SELECT concat_ws('|', 'l', l.oid, l.collname, l.collnamespace, l.collprovider, l.collisdeterministic, l.collencoding, l.collcollate, l.collctype,
                               coalesce(to_jsonb(l)->>'colllocale', to_jsonb(l)->>'colliculocale'), l.collicurules, l.collversion) FROM pg_collation l
    UNION ALL SELECT concat_ws('|', 'r', c.oid, c.relname, c.relnamespace, c.relkind, c.relacl::text, c.relrowsecurity, c.relhasrules, c.relhastriggers) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname IN ('pg_catalog', 'information_schema')
    UNION ALL SELECT concat_ws('|', 'w', w.oid, w.rulename, w.ev_class, w.ev_type, w.ev_enabled, md5(w.ev_action::text)) FROM pg_rewrite w JOIN pg_class c ON c.oid = w.ev_class JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname IN ('pg_catalog', 'information_schema')
    UNION ALL SELECT concat_ws('|', 'n', n.oid, n.nspname, n.nspowner, n.nspacl::text) FROM pg_namespace n WHERE n.nspname IN ('pg_catalog', 'information_schema')
    UNION ALL SELECT concat_ws('|', 'v', version())) t;
  o := o || jsonb_build_object('catalog', v);
  -- the server's settings: every row of pg_settings (the server-wide value with where it came from: always for the settings no session can change, and for the others when a file, the command line or the environment gave it; a session's own value, the client's and the default are not part of the state), and every
  -- line of the configuration files including postgresql.auto.conf (ALTER SYSTEM), applied or not yet (pg_file_settings). Role / database settings are the part role_settings.
  SELECT md5(coalesce(string_agg(x, E'\n' ORDER BY x COLLATE "C"), '')) INTO v FROM (
    SELECT concat_ws('|', 's', s.name, s.context, s.vartype, s.boot_val,      -- not pending_restart: reading pg_file_settings sets it inside the session
                     CASE WHEN s.context IN ('internal', 'postmaster', 'sighup') OR s.source IN ('configuration file', 'command line', 'environment variable') THEN s.source || '=' || coalesce(s.setting, '') ELSE '(default or per session)' END) AS x FROM pg_settings s
    UNION ALL SELECT concat_ws('|', 'file', f.sourcefile, f.sourceline, f.seqno, f.name, f.setting, f.applied, f.error) FROM pg_file_settings f) t;
  o := o || jsonb_build_object('server_settings', v);
  RETURN o;
END $f$;
-- Take the current state as the baseline (run by the installer, or by an administrator who has looked at the change).
CREATE FUNCTION bled.fp_accept() RETURNS text LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
BEGIN
  INSERT INTO bled.cfg VALUES ('fp', bled.fingerprint()::text) ON CONFLICT (k) DO UPDATE SET v = EXCLUDED.v;
  INSERT INTO bled.cfg VALUES ('state_hash', bled.state_hash()) ON CONFLICT (k) DO UPDATE SET v = EXCLUDED.v;
  RETURN 'baseline taken';
END $f$;
-- Which kinds of things differ from the baseline (no row = none; 'baseline missing' when none was taken).
CREATE FUNCTION bled.state_drift() RETURNS TABLE (part text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
  SELECT coalesce(n.key, b.key) FROM jsonb_each_text(bled.fingerprint()) n FULL JOIN jsonb_each_text(coalesce((SELECT c.v::jsonb FROM bled.cfg c WHERE c.k = 'fp'), '{}'::jsonb)) b ON b.key = n.key
   WHERE n.value IS DISTINCT FROM b.value
  UNION ALL SELECT 'baseline missing' WHERE NOT EXISTS (SELECT 1 FROM bled.cfg c WHERE c.k = 'fp')
$f$;
RESET ROLE;
REVOKE ALL ON FUNCTION bled.fingerprint(), bled.fp_accept(), bled.state_drift() FROM PUBLIC;
-- the fingerprint reads every setting and the configuration files: the owner of the guard's functions may read them (nothing else)
GRANT pg_read_all_settings TO bled_owner;
GRANT SELECT ON pg_catalog.pg_file_settings TO bled_owner;
GRANT EXECUTE ON FUNCTION pg_catalog.pg_show_all_file_settings() TO bled_owner;


-- The part of the state that no event trigger sees (roles are shared objects) and that the entrance can read cheaply: the guard roles' attributes / settings, their memberships,
-- the settings rows of those roles, and the event triggers. state_ok() is read in every open; the baseline is taken together with the fingerprint.
SET ROLE bled_owner;
CREATE FUNCTION bled.state_hash() RETURNS text LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
DECLARE v_n text[]; v_o oid[]; a text; b text; c text; d text; e text;
BEGIN   -- plpgsql: the plans are kept for the connection; several small queries, the role names read once
  SELECT string_to_array(string_agg(k.v, ',' ORDER BY k.k COLLATE "C"), ',') || ARRAY['bled_owner', 'bled_exec'] INTO v_n FROM bled.cfg k WHERE k.k IN ('mouth_in', 'mouth_run');
  SELECT array_agg(r.oid), string_agg(r.rolname || r.rolsuper::text || r.rolinherit::text || r.rolcreaterole::text || r.rolcreatedb::text || r.rolcanlogin::text || r.rolreplication::text || r.rolbypassrls::text || r.rolconnlimit::text || coalesce(r.rolvaliduntil::text, ''), ',' ORDER BY r.rolname COLLATE "C")
    INTO v_o, a FROM pg_roles r WHERE r.rolname = ANY (v_n);
  SELECT string_agg(m.roleid::text || ':' || m.member::text || ':' || m.admin_option::text, ',' ORDER BY m.roleid, m.member) INTO b FROM pg_auth_members m WHERE m.member = ANY (v_o) OR m.roleid = ANY (v_o);
  SELECT string_agg((s.setdatabase <> 0)::text || ':' || s.setrole::text || ':' || s.setconfig::text, ',' ORDER BY s.setrole, s.setdatabase) INTO c FROM pg_db_role_setting s WHERE s.setrole = ANY (v_o)
    AND s.setdatabase IN (0, (SELECT x.oid FROM pg_database x WHERE x.datname = current_database()));      -- a setting for another database does not reach this one (another guarded database in the cluster adds its own)
  SELECT string_agg(g.evtname || g.evtenabled::text || g.evtfoid::text, ',' ORDER BY g.evtname COLLATE "C") INTO d FROM pg_event_trigger g;
  SELECT x.datacl::text INTO e FROM pg_database x WHERE x.datname = current_database();
  RETURN md5(coalesce(a, '') || '|' || coalesce(b, '') || '|' || coalesce(c, '') || '|' || coalesce(d, '') || '|' || coalesce(e, ''));
END $f$;
-- The same five parts as state_hash, one digest each (for finding which part a change touched).
CREATE FUNCTION bled.state_parts() RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
DECLARE v_n text[]; v_o oid[]; a text; b text; c text; d text; e text;
BEGIN
  SELECT string_to_array(string_agg(k.v, ',' ORDER BY k.k COLLATE "C"), ',') || ARRAY['bled_owner', 'bled_exec'] INTO v_n FROM bled.cfg k WHERE k.k IN ('mouth_in', 'mouth_run');
  SELECT array_agg(r.oid), string_agg(r.rolname || r.rolsuper::text || r.rolinherit::text || r.rolcreaterole::text || r.rolcreatedb::text || r.rolcanlogin::text || r.rolreplication::text || r.rolbypassrls::text || r.rolconnlimit::text || coalesce(r.rolvaliduntil::text, ''), ',' ORDER BY r.rolname COLLATE "C")
    INTO v_o, a FROM pg_roles r WHERE r.rolname = ANY (v_n);
  SELECT string_agg(m.roleid::text || ':' || m.member::text || ':' || m.admin_option::text, ',' ORDER BY m.roleid, m.member) INTO b FROM pg_auth_members m WHERE m.member = ANY (v_o) OR m.roleid = ANY (v_o);
  SELECT string_agg((s.setdatabase <> 0)::text || ':' || s.setrole::text || ':' || s.setconfig::text, ',' ORDER BY s.setrole, s.setdatabase) INTO c FROM pg_db_role_setting s WHERE s.setrole = ANY (v_o)
    AND s.setdatabase IN (0, (SELECT x.oid FROM pg_database x WHERE x.datname = current_database()));      -- a setting for another database does not reach this one (another guarded database in the cluster adds its own)
  SELECT string_agg(g.evtname || g.evtenabled::text || g.evtfoid::text, ',' ORDER BY g.evtname COLLATE "C") INTO d FROM pg_event_trigger g;
  SELECT x.datacl::text INTO e FROM pg_database x WHERE x.datname = current_database();
  RETURN jsonb_build_object('roles', md5(coalesce(a, '')), 'memberships', md5(coalesce(b, '')), 'role_settings', md5(coalesce(c, '')), 'event_triggers', md5(coalesce(d, '')), 'database_acl', md5(coalesce(e, '')),
                            'role_settings_text', coalesce(c, ''));
END $f$;
REVOKE ALL ON FUNCTION bled.state_parts() FROM PUBLIC;
CREATE FUNCTION bled.state_ok() RETURNS boolean LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
BEGIN
  RETURN coalesce(bled.state_hash() = (SELECT c.v FROM bled.cfg c WHERE c.k = 'state_hash'), false);
END $f$;
-- A write to one of the guard's own tables (settings, expressions, rules, key) clears the seal, like a DDL command does. (The seal's own keys are left alone.)
CREATE FUNCTION bled.dml_unseal() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
BEGIN
  IF TG_TABLE_NAME = 'cfg' THEN
    IF TG_OP = 'DELETE' THEN
      IF OLD.k IN ('net', 'fp', 'state_hash', 'pw') THEN RETURN NULL; END IF;
    ELSIF NEW.k IN ('net', 'fp', 'state_hash', 'pw') THEN RETURN NULL; END IF;
  END IF;
  UPDATE bled.cfg SET v = '0' WHERE k = 'net' AND v <> '0';
  RETURN NULL;
END $f$;
CREATE TRIGGER zz_dml_unseal AFTER INSERT OR UPDATE OR DELETE ON bled.cfg FOR EACH ROW EXECUTE FUNCTION bled.dml_unseal();
CREATE TRIGGER zz_dml_unseal AFTER INSERT OR UPDATE OR DELETE ON bled.exprs FOR EACH ROW EXECUTE FUNCTION bled.dml_unseal();
CREATE TRIGGER zz_dml_unseal AFTER INSERT OR UPDATE OR DELETE ON bled.x_expr FOR EACH ROW EXECUTE FUNCTION bled.dml_unseal();
CREATE TRIGGER zz_dml_unseal AFTER INSERT OR UPDATE OR DELETE ON bled.keys FOR EACH ROW EXECUTE FUNCTION bled.dml_unseal();
ALTER TABLE bled.cfg ENABLE ALWAYS TRIGGER zz_dml_unseal; ALTER TABLE bled.exprs ENABLE ALWAYS TRIGGER zz_dml_unseal; ALTER TABLE bled.x_expr ENABLE ALWAYS TRIGGER zz_dml_unseal; ALTER TABLE bled.keys ENABLE ALWAYS TRIGGER zz_dml_unseal;
RESET ROLE;
REVOKE ALL ON FUNCTION bled.state_hash(), bled.dml_unseal() FROM PUBLIC;

-- The tables the commit-time check must watch: every table bled_exec can write, and every inheritance descendant of one (a delete on the parent reaches the children; their own rows fire only their own triggers).
SET ROLE bled_owner;
CREATE FUNCTION bled.guarded_tables() RETURNS TABLE (oid oid) LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $f$
  WITH RECURSIVE w AS (
    SELECT c.oid FROM pg_class c JOIN pg_namespace ns ON ns.oid = c.relnamespace WHERE c.relkind IN ('r', 'p') AND ns.nspname NOT IN ('pg_catalog', 'information_schema', 'pg_toast')
       AND (has_table_privilege('bled_exec', c.oid, 'INSERT') OR has_table_privilege('bled_exec', c.oid, 'DELETE') OR has_any_column_privilege('bled_exec', c.oid, 'UPDATE') OR has_any_column_privilege('bled_exec', c.oid, 'INSERT'))
    UNION SELECT i.inhrelid FROM pg_inherits i JOIN w ON w.oid = i.inhparent)
  SELECT w.oid FROM w JOIN pg_class c ON c.oid = w.oid WHERE c.relkind IN ('r', 'p') AND NOT c.relispartition
$f$;
RESET ROLE;
REVOKE ALL ON FUNCTION bled.guarded_tables() FROM PUBLIC;

-- ───── 2. commit-time check on every written table (not the audit table) ─────
CREATE FUNCTION bled.attach_audit_triggers() RETURNS int LANGUAGE plpgsql AS $f$
DECLARE r record; v_aud oid; v_n int := 0; v_cfg text;
BEGIN
  SELECT c.v INTO v_cfg FROM bled.cfg c WHERE c.k = 'audit_table';
  IF v_cfg IS NULL OR to_regclass(v_cfg) IS NULL THEN RAISE EXCEPTION 'bled: cfg audit_table is not set to an existing table'; END IF;
  v_aud := to_regclass(v_cfg);
  -- cfg audit_exempt = comma separated tables the product declares as not needing an audit row (queue plumbing); everything else that bled_exec writes does.
  FOR r IN SELECT c.oid::regclass AS rel FROM bled.guarded_tables() g JOIN pg_class c ON c.oid = g.oid
           WHERE c.oid <> v_aud
             AND c.oid NOT IN (SELECT to_regclass(btrim(x)) FROM bled.cfg k, unnest(string_to_array(k.v, ',')) x WHERE k.k = 'audit_exempt' AND to_regclass(btrim(x)) IS NOT NULL)
  LOOP
    EXECUTE format('DROP TRIGGER IF EXISTS zz_bled_audit ON %s', r.rel);
    EXECUTE format('CREATE CONSTRAINT TRIGGER zz_bled_audit AFTER INSERT OR UPDATE OR DELETE ON %s DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION bled.chk_audit()', r.rel);
    EXECUTE format('ALTER TABLE %s ENABLE ALWAYS TRIGGER zz_bled_audit', r.rel);      -- also under session_replication_role = replica
    v_n := v_n + 1;
  END LOOP;
  RETURN v_n;
END $f$;
REVOKE ALL ON FUNCTION bled.attach_audit_triggers() FROM PUBLIC;

-- ───── 3. the net ─────
-- A product's own row policies are usually permissive for everyone and read a setting the mouth can write; permissive policies are OR-ed, so they would also widen bled_exec.
-- For every table with row security that bled_exec has a privilege on, and every command it may use, add a RESTRICTIVE policy for bled_exec only whose condition is the OR of
-- the policies written for bled_exec alone. A command without such a policy gets false (no net, no access). The product's policies and tables are not changed.
CREATE FUNCTION bled.net_build() RETURNS int LANGUAGE plpgsql AS $f$
DECLARE t record; c record; v_using text; v_check text; v_priv boolean; v_exec oid := 'bled_exec'::regrole::oid; v_sql text; v_n int := 0;
BEGIN
  FOR t IN SELECT cl.oid, cl.oid::regclass AS rel FROM pg_class cl JOIN pg_namespace n ON n.oid = cl.relnamespace
           WHERE n.nspname NOT IN ('pg_catalog', 'information_schema', 'pg_toast') AND cl.relkind IN ('r', 'p') AND cl.relrowsecurity
             AND (has_any_column_privilege('bled_exec', cl.oid, 'SELECT') OR has_any_column_privilege('bled_exec', cl.oid, 'INSERT') OR has_any_column_privilege('bled_exec', cl.oid, 'UPDATE') OR has_table_privilege('bled_exec', cl.oid, 'DELETE'))
  LOOP
    FOR c IN SELECT * FROM (VALUES ('r', 'SELECT'), ('a', 'INSERT'), ('w', 'UPDATE'), ('d', 'DELETE')) AS v(code, kw) LOOP
      v_priv := CASE c.kw WHEN 'DELETE' THEN has_table_privilege('bled_exec', t.oid, 'DELETE') ELSE has_any_column_privilege('bled_exec', t.oid, c.kw) END;
      CONTINUE WHEN NOT v_priv;
      SELECT string_agg('(' || pg_get_expr(p.polqual, p.polrelid) || ')', ' OR ' ORDER BY p.polname COLLATE "C") FILTER (WHERE p.polqual IS NOT NULL),
             string_agg('(' || coalesce(pg_get_expr(p.polwithcheck, p.polrelid), pg_get_expr(p.polqual, p.polrelid)) || ')', ' OR ' ORDER BY p.polname COLLATE "C") FILTER (WHERE p.polwithcheck IS NOT NULL OR p.polqual IS NOT NULL)
        INTO v_using, v_check
        FROM pg_policy p WHERE p.polrelid = t.oid AND p.polpermissive AND p.polroles = ARRAY[v_exec]::oid[] AND p.polcmd IN (c.code::"char", '*'::"char") AND p.polname NOT LIKE 'bled_net%';
      v_using := coalesce(v_using, 'false');
      v_check := coalesce(v_check, 'false');
      EXECUTE format('DROP POLICY IF EXISTS %I ON %s', 'bled_net_' || lower(c.kw), t.rel);
      v_sql := CASE c.kw
        WHEN 'SELECT' THEN format('CREATE POLICY %I ON %s AS RESTRICTIVE FOR SELECT TO bled_exec USING (%s)', 'bled_net_select', t.rel, v_using)
        WHEN 'DELETE' THEN format('CREATE POLICY %I ON %s AS RESTRICTIVE FOR DELETE TO bled_exec USING (%s)', 'bled_net_delete', t.rel, v_using)
        WHEN 'INSERT' THEN format('CREATE POLICY %I ON %s AS RESTRICTIVE FOR INSERT TO bled_exec WITH CHECK (%s)', 'bled_net_insert', t.rel, v_check)
        ELSE format('CREATE POLICY %I ON %s AS RESTRICTIVE FOR UPDATE TO bled_exec USING (%s) WITH CHECK (%s)', 'bled_net_update', t.rel, v_using, v_check) END;
      EXECUTE v_sql;
      v_n := v_n + 1;
    END LOOP;
  END LOOP;
  RETURN v_n;
END $f$;
REVOKE ALL ON FUNCTION bled.net_build() FROM PUBLIC;

DROP EVENT TRIGGER IF EXISTS bled_net_unseal;
CREATE EVENT TRIGGER bled_net_unseal ON ddl_command_end
  EXECUTE FUNCTION bled.net_unseal();
ALTER EVENT TRIGGER bled_net_unseal ENABLE ALWAYS;

-- ───── run the seal ─────
ALTER DATABASE :"dbname" SET search_path = public;
DO $$ DECLARE r text; BEGIN
  FOR r IN SELECT unnest(bled.mouth_names()) LOOP
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN EXECUTE format('ALTER ROLE %I IN DATABASE %I SET search_path = public', r, current_database()); END IF;
  END LOOP;
END $$;
ALTER ROLE bled_exec IN DATABASE :"dbname" SET search_path = public;
-- the cluster-wide mark of a mouth role (pg_shdescription is shared): the close of another guarded database leaves it out of bled_functions
DO $$ DECLARE r text; BEGIN
  FOR r IN SELECT unnest(bled.mouth_names()) LOOP
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN EXECUTE format('COMMENT ON ROLE %I IS %L', r, 'bled.guard: mouth role of database ' || current_database()); END IF;
  END LOOP;
END $$;
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA bled FROM PUBLIC;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA bled TO bled_exec;
REVOKE EXECUTE ON FUNCTION bled.sweep_req(), bled.mouth_can(), bled.mouth_exec_check(), bled.mouth_exec_close(), bled.fingerprint(), bled.fp_accept(), bled.state_drift(), bled.guarded_tables(), bled.state_hash(), bled.state_parts(), bled.dml_unseal(), bled.net_check(), bled.net_seal(), bled.net_unseal(), bled.role_check(), bled.mouth_writable_reads(), bled.net_build(), bled.attach_audit_triggers(),
  bled.mouth_names(), bled.mouth_in_names(), bled.mouth_run_names() FROM bled_exec;
GRANT EXECUTE ON FUNCTION bled.mouth_names(), bled.mouth_in_names(), bled.mouth_run_names() TO bled_exec;   -- read by definer functions running with bled_exec privileges (api.call -> _open etc.)
GRANT EXECUTE ON FUNCTION bled.chk_audit() TO PUBLIC;
SELECT 'mouth role: functions and views closed: ' || bled.mouth_exec_close();
SELECT 'audit triggers attached: ' || bled.attach_audit_triggers();
SELECT 'net policies built: ' || bled.net_build();
SELECT bled.fp_accept();
SELECT bled.net_seal();
