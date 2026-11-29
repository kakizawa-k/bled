"""SQLite JSON queries for bounded graph nodes, RDF triples, and dataset rows."""


KINDS = ("graph-nodes", "bindings", "filter-rows")


def emit(plan, target):
    """Bind UTF-8 JSON to :records and read one SQLite row per observation."""
    kind, args = plan.kind, plan.args
    if target != "sql" or kind not in KINDS or args.keys() != {"op", "n"}:
        return None
    operator, threshold = args["op"], args["n"]
    if operator not in (">", ">=") or type(threshold) is not int or not 0 <= threshold < 2**31:
        return None

    if kind == "bindings":
        return (
            "WITH triples AS (\n"
            "    SELECT DISTINCT json_extract(value, '$[0]') COLLATE BINARY AS subject,\n"
            "                    json_extract(value, '$[1]') COLLATE BINARY AS predicate,\n"
            "                    json_extract(value, '$[2]') AS amount\n"
            "    FROM json_each(:records)\n"
            "    WHERE json_type(value, '$[2]') = 'integer'\n"
            ")\n"
            "SELECT subject FROM triples\n"
            f"WHERE predicate = 'urn:amount' AND amount {operator} {threshold}\n"
            "ORDER BY subject COLLATE BINARY;\n"
        )
    projection, order = ("id", "id COLLATE BINARY") if kind == "graph-nodes" else ("original", "ordinal")
    return (
        "WITH records AS (\n"
        "    SELECT key AS ordinal, value AS original,\n"
        "           json_extract(value, '$.id') AS id,\n"
        "           json_extract(value, '$.amount') AS amount\n"
        "    FROM json_each(:records)\n"
        "    WHERE json_type(value, '$.amount') = 'integer'\n"
        ")\n"
        f"SELECT {projection} FROM records\n"
        f"WHERE amount {operator} {threshold}\n"
        f"ORDER BY {order};\n"
    )
