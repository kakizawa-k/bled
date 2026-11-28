"""Replay alternate source examples against already executed target programs."""

import re

from bled import ingest
from bled.ingest.export import export_unit
from bled.ingest.observe import Unsupported, lower
from layer1 import cases
from layer2 import same
from layer2_inputs import vectors
from layer3_evidence import digest, input_digest, variants


SHA256 = re.compile(r"[0-9a-f]{64}")

# Pin the independent target fixtures in fee order (7, 8). A writer or
# reader change alone must not silently establish a new unexecuted program.
NET_TARGET_HASHES = {
    "rpg": ("fb0696cdc93162c48f12f45e7471928b89c018110c5b2f332a6d82a1ccf0757c",
            "a48626a8f61edc1856b042159744431872d0ef9acc1eef1008698b200ab0343e"),
    "pli": ("e2be335042fc6b4014fb298b52dd08e9f7cfd03041a07120fb11bd04379845c8",
            "34265c0e7bc5bbad5c2989d6a993ff22d191b51fcb42353b32613baa9eda08c5"),
    "sas": ("7c3d08def17d68c45a7ddb1accc30e6b6052501a20938ea2d7c4f0cfb51ba96f",
            "d0a1cd8c7d60561e98132f768573379cf068645816181bfe0fbbce5ab16f6dce"),
}


def _digest_pair(hashes, label):
    if (type(hashes) is not list or len(hashes) != 2
            or any(type(value) is not str or not SHA256.fullmatch(value) for value in hashes)
            or hashes[0] == hashes[1]):
        raise ValueError(f"{label}: expected two distinct variant hashes")
    return tuple(hashes)


def _has_runtime(value):
    return isinstance(value, str) and bool(value.strip())


def _target_evidence(primary_records, domain_records, pattern_receipts):
    """Normalize the three target receipt schemas to one exact program-pair key."""
    groups = (
        ([rec for rec in primary_records if rec["source_status"] == "PASS"],
         "id", "output", "output_runtime", "output_values"),
        (domain_records, "target", "output", "runtime", "values"),
        (pattern_receipts, "target", "outputs", "runtime", "values"),
    )
    index = {}
    for records, target_key, hashes_key, runtime_key, values_key in groups:
        for record in records:
            target, kind = record.get(target_key), record.get("kind")
            if type(target) is not str or not target or type(kind) is not str or not kind:
                raise ValueError("target receipt needs a destination and observation kind")
            label = f"{target}/{kind} target receipt"
            if target_key == "id" and record.get("method") != "separate-run":
                raise ValueError(f"{label}: expected an independent diagonal target run")
            hashes = _digest_pair(record.get(hashes_key), label)
            inputs = record.get("inputs_sha256")
            values = record.get(values_key)
            if (type(inputs) is not str or not SHA256.fullmatch(inputs)
                    or not _has_runtime(record.get(runtime_key)) or type(values) is not list or len(values) != 2):
                raise ValueError(f"{label}: missing inputs, runtime, or output observations")
            key = (target, kind, inputs, hashes)
            if key in index and not same(index[key], values):
                raise ValueError(f"{label}: conflicting observations for identical target programs")
            index[key] = values
    return index


def _source_key(record, hashes):
    language, kind = record.get("language"), record.get("kind")
    if type(language) is not str or not language or type(kind) is not str or not kind:
        raise ValueError("alternate source needs a language and observation kind")
    return language, kind, hashes


def _fixture_key(fixture, languages):
    language, kind, sources = fixture.get("language"), fixture.get("kind"), fixture.get("sources")
    if type(language) is not str or language not in languages or type(kind) is not str or not kind:
        raise ValueError("alternate source fixture needs an inventory language and primary observation kind")
    if (type(sources) is not list or len(sources) != 2
            or any(type(source) is not str or not source.strip() for source in sources)
            or sources[0] == sources[1]):
        raise ValueError(f"{language}/{kind}: expected two distinct concrete source variants")
    return _source_key(fixture, tuple(map(digest, sources)))


def _native_evidence(fixtures_by_key, receipts):
    indexed = {}
    for record in receipts:
        label = f'{record.get("language")}/{record.get("kind")} source receipt'
        key = _source_key(record, _digest_pair(record.get("source_sha256"), label))
        if key not in fixtures_by_key or key in indexed:
            raise ValueError(f"{label}: unreferenced or duplicate alternate source receipt")
        indexed[key] = record
    if indexed.keys() != fixtures_by_key.keys():
        raise ValueError("missing alternate source execution receipts")
    return indexed


def _bled_observations(fixture):
    language, kind = fixture["language"], fixture["kind"]
    units = [ingest.read(language, source) for source in fixture["sources"]]
    plans = [lower(unit) for unit in units]
    try:
        inputs, expected = vectors(kind)
    except KeyError as exc:
        raise ValueError(f"{language}/{kind}: no fixed primary input vectors") from exc
    if any(plan.kind != kind for plan in plans):
        raise ValueError(f"{language}/{kind}: alternate source lowered to a different observation")
    actual = [[plan.execute(value) for value in inputs] for plan in plans]
    if not same(actual, expected) or same(actual[0], actual[1]):
        raise ValueError(f"{language}/{kind}: Bled observations disagree with the two oracle variants")
    return units, input_digest(inputs), expected


def _observations(fixture, record):
    units, input_hash, expected = _bled_observations(fixture)
    if (record.get("unit_sha256") != list(map(input_digest, units)) or record.get("inputs_sha256") != input_hash
            or not _has_runtime(record.get("source_runtime"))
            or not same(record.get("source_values"), expected)):
        raise ValueError(f"{fixture['language']}/{fixture['kind']}: alternate source unit, inputs, runtime, or observations disagree")
    return units, input_hash, expected


def _outputs(units, dest, label):
    generated = []
    for unit in units:
        try:
            generated.append(export_unit(unit, dest))
        except Unsupported:
            generated.append(None)
    if generated == [None, None]:
        return None
    if None in generated or generated[0] == generated[1]:
        raise ValueError(f"{label} -> {dest}: expected two distinct generated variants")
    return tuple(map(digest, generated))


def _inventory_and_fixtures(cells, fixtures):
    inventory = [row["id"] for row in cases()]
    languages = set(inventory)
    if cells.keys() != languages or any(row.keys() != languages for row in cells.values()):
        raise ValueError("alternate sources require the complete 82-by-82 language matrix")
    fixtures_by_key = {_fixture_key(fixture, languages): fixture for fixture in fixtures}
    if len(fixtures_by_key) != len(fixtures):
        raise ValueError("duplicate alternate source fixture")
    return inventory, fixtures_by_key


def _source_unavailable(record):
    return (record["source_status"] in ("ENV", "NO_REFERENCE", "REFUSED")
            and isinstance(record.get("reason"), str) and bool(record["reason"].strip()))


def unavailable_net_target_keys(primary_records):
    """Reimport exact output bytes into Bled. These keys never represent native executions."""
    from layer3_sas_net_input import examples as sas_examples
    from layer3_vendor_net_inputs import examples as bank_examples

    records = [r for r in primary_records if r["id"] in NET_TARGET_HASHES]
    if (len(records) != len(NET_TARGET_HASHES) or {r["id"] for r in records} != NET_TARGET_HASHES.keys()
            or not all(_source_unavailable(r) for r in records)):
        raise ValueError("net targets require one unavailable runtime diagnostic each for RPG, PL/I and SAS")
    inputs, expected = vectors("subtract")
    input_hash = input_digest(inputs)
    reference = next(row for row in cases() if row["id"] == "plsql")
    units = [ingest.read("plsql", text) for text in variants(reference)]
    keys = set()
    for fixture in bank_examples() + sas_examples():
        dest = fixture["language"]
        if (fixture["kind"] != "subtract" or dest not in NET_TARGET_HASHES
                or tuple(map(digest, fixture["sources"])) != NET_TARGET_HASHES[dest]):
            raise ValueError(f"{dest}: subtraction target fixture differs from pinned bytes")
        for fee, unit, source, wanted in zip((7, 8), units, fixture["sources"], expected, strict=True):
            generated = export_unit(unit, dest)
            if generated != source:
                raise ValueError(f"{dest}: generated subtraction differs from its target fixture")
            plan = lower(ingest.read(dest, generated))
            if plan.kind != "subtract" or not same(plan.args, {"n": fee}) or not same(
                    [plan.execute(value) for value in inputs], wanted):
                raise ValueError(f"{dest}: reimported subtraction operands or observations disagree")
        keys.add((dest, "subtract", input_hash, NET_TARGET_HASHES[dest]))
    if len(keys) != len(NET_TARGET_HASHES):
        raise ValueError("incomplete subtraction target fixtures")
    return frozenset(keys)


def _unavailable_targets(primary_records, roundtrip_targets=()):
    unavailable = {(r["id"], r["kind"], r["inputs_sha256"], _digest_pair(r["output"], r["id"]))
                   for r in primary_records if _source_unavailable(r)}
    if roundtrip_targets:
        # Never accept arbitrary output hashes or a diagnosis from another run.
        if not set(roundtrip_targets) <= unavailable_net_target_keys(primary_records):
            raise ValueError("unexpected unmeasured round-trip target key")
        unavailable.update(roundtrip_targets)
    return unavailable


def apply(cells, fixtures, receipts, primary_records, domain_records, pattern_receipts, roundtrip_targets=()):
    """Return a new matrix and a per-fixture summary without crediting unmeasured output."""
    inventory, fixtures_by_key = _inventory_and_fixtures(cells, fixtures)
    native = _native_evidence(fixtures_by_key, receipts)
    targets = _target_evidence(primary_records, domain_records, pattern_receipts)

    # An unavailable primary runtime still pins both generated programs. Keep
    # that exact pair visible as T and fail closed on every other missing run.
    unavailable = _unavailable_targets(primary_records, roundtrip_targets)
    updated = {language: dict(row) for language, row in cells.items()}
    summary = []
    for key, fixture in fixtures_by_key.items():
        language, kind, _ = key
        label = f"{language}/{kind}"
        units, inputs, expected = _observations(fixture, native[key])
        matched, novel, overlaps, unsupported = [], [], [], []
        unmeasured = []
        for dest in inventory:
            hashes = _outputs(units, dest, label)
            if hashes is None:
                unsupported.append(dest)
                continue
            target_key = (dest, kind, inputs, hashes)
            if target_key not in targets and target_key in unavailable:
                unmeasured.append(dest)
                if updated[language][dest] in ("–", "B"):
                    updated[language][dest] = "T"
                continue
            if target_key not in targets:
                raise ValueError(f"{label} -> {dest}: generated variants lack exact target execution evidence")
            if not same(targets[target_key], expected):
                raise ValueError(f"{label} -> {dest}: target observations disagree with the source and Bled")
            matched.append(dest)
            if updated[language][dest] == "✓":
                overlaps.append(dest)
            else:
                novel.append(dest)
                updated[language][dest] = "✓"
        summary.append(dict(language=language, kind=kind, source_runtime=native[key]["source_runtime"],
                            attempted=len(inventory), emitted=len(matched) + len(unmeasured), unmeasured_targets=unmeasured,
                            matched=len(matched),
                            new=len(novel), overlaps=len(overlaps), matched_targets=matched,
                            new_targets=novel, overlap_targets=overlaps, unsupported_targets=unsupported))
    return updated, summary


def apply_pending(cells, fixtures, primary_records, domain_records, pattern_receipts, roundtrip_targets=()):
    """Observe generated outputs for fixtures whose native source runtime is unavailable."""
    inventory, fixtures_by_key = _inventory_and_fixtures(cells, fixtures)
    primary = {record["id"]: record for record in primary_records}
    if len(primary) != len(primary_records) or primary.keys() != cells.keys():
        raise ValueError("pending fixtures require one primary runtime record per inventory language")
    unavailable = _unavailable_targets(primary_records, roundtrip_targets)
    missing_runtimes = {target for target, _, _, _ in unavailable}
    targets = _target_evidence(primary_records, domain_records, pattern_receipts)
    updated = {language: dict(row) for language, row in cells.items()}
    summary = []
    for (language, kind, source_hashes), fixture in fixtures_by_key.items():
        if language not in missing_runtimes:
            raise ValueError(f"{language}/{kind}: pending fixture requires an unavailable source runtime and reason")
        units, inputs, expected = _bled_observations(fixture)
        observed, unmeasured, emitted, new_observed = [], [], [], []
        for dest in inventory:
            hashes = _outputs(units, dest, f"{language}/{kind}")
            if hashes is None:
                continue
            key = (dest, kind, inputs, hashes)
            emitted.append(dest)
            prior = updated[language][dest]
            if key in targets:
                if not same(targets[key], expected):
                    raise ValueError(f"{language}/{kind} -> {dest}: target observations disagree with Bled and oracle")
                observed.append(dest)
                if prior in ("–", "B"):
                    updated[language][dest] = "S"
                    new_observed.append(dest)
            elif key in unavailable:
                unmeasured.append(dest)
                if prior == "–":
                    updated[language][dest] = "B"
            else:
                raise ValueError(f"{language}/{kind} -> {dest}: missing execution record for generated target pair")
        summary.append(dict(language=language, kind=kind, source_status=primary[language]["source_status"],
                            reason=primary[language]["reason"], source_sha256=list(source_hashes),
                            unit_sha256=list(map(input_digest, units)), inputs_sha256=inputs,
                            emitted_targets=emitted, observed_targets=observed, new_observed_targets=new_observed,
                            unmeasured_targets=unmeasured))
    return updated, summary
