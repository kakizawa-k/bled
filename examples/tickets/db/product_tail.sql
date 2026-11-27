-- (4) rules of the two common expressions (they are in no contract). The others are generated from the contracts: python -m bled.guard gen-checks.
INSERT INTO bled.x_expr (query_no, kind, req, rr, mx, binds, akinds, ac, emit, aud) VALUES
 (1, 'r', '{}', '{}', 1, '[]', NULL, NULL, NULL, '{}'),
 (3, 'a', '{}', '{1}', 1, '[]', '{"permission|denied": {"sa": true, "after": [], "binds": []}}', NULL, 'permission|denied', '{}');
