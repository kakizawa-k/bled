"""Verify a separately recorded vendor-host run against the same fixtures and CI vectors."""
from hashlib import sha256
import json

IDS = {"rpg", "pli", "apex", "vba", "sas", "dax", "cuda"}


def source_hashes(row):
    return [sha256(row["source"].replace("~", row[k]).encode("utf-8")).hexdigest() for k in ("old", "changed")]


def check(host, hosted, fixtures):
    def equal(a, b):
        return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)

    refs = {r["id"]: r for r in hosted["cases"]}
    if [r["id"] for r in host["cases"]] != [r["id"] for r in fixtures if r["id"] in IDS]:
        raise ValueError("vendor-host evidence must cover its seven profiles in inventory order")
    for row in host["cases"]:
        key = row["id"]
        base = refs[key]
        fixture = next(f for f in fixtures if f["id"] == key)
        if row["source_sha256"] != source_hashes(fixture):
            raise ValueError(f"{key}: source changed since the vendor-host measurement")
        if not all(equal(row[k], base[k]) for k in ("kind", "plans", "bled")):
            raise ValueError(f"{key}: hosted and local Bled observations differ")
        kind = row["kind"]
        vectors = host["observations"][kind]
        if not equal(vectors, hosted["observations"][kind]) or not equal(row["bled"], vectors["expected"]):
            raise ValueError(f"{key}: input or oracle changed")
        if row["status"] == "PASS":
            if (not row.get("version") or not equal(row["reference"], row["bled"])
                    or equal(row["reference"][0], row["bled"][1])):
                raise ValueError(f"{key}: invalid native output or undetected variant exchange")
        elif row["status"] not in ("NO_REFERENCE", "ENV", "REFUSED") or not row.get("reason"):
            raise ValueError(f"{key}: unexpected or unexplained native result")
        elif row["status"] == "REFUSED" and len(row.get("refusals", [])) != 2:
            raise ValueError(f"{key}: missing native refusal for one variant")
