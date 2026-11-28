"""Update the four figures of a project from its complete set of contracts."""
import json
import os
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from bled.figures import pair, wf_form, whole
from bled.i18n import t


def _render(name, form, expected, figure):
    """Keep the author's ordering, annotations and provenance for unchanged values."""
    old = {}
    for el in figure["elements"]:
        key = pair.element_key(el["type"], el["keys"])
        if key in old:
            raise ValueError("duplicate figure element: %s" % key)
        old[key] = el
    elements = []
    for key in [k for k in old if k in expected] + sorted(expected.keys() - old.keys()):
        typ, eid = key.split(" ", 1)
        row = expected[key]
        el = old.get(key, {"type": typ, "id": eid, "keys": row["keys"], "fields": {}})
        fields = dict(el["fields"])
        for field in form["figures"][name]["elements"][typ]["fields"]:
            value = row["fields"].get(field)
            prev = fields.get(field)
            if prev is not None and (field not in row["fields"] or
                    json.dumps(pair._v(prev), sort_keys=True) == json.dumps(value, sort_keys=True)):
                continue
            fresh = ({"src": "empty", "why": "nodata", "v": None} if value is None else
                     {"src": "declared", "rule": "contract", "v": value})
            if prev and "note" in prev:
                fresh["note"] = prev["note"]
            fields[field] = fresh
        elements.append(dict(el, fields=fields))
    return dict(figure, elements=elements)


def _update(directory, contracts):
    world, error = whole.load_world(directory)
    if world is None:
        raise ValueError(error or "missing world.json")
    form = wf_form.load_form(whole.HERE / "whole_form.json")
    expected = pair.generate(contracts, world, form)
    files = {"world.json": pair.world_bytes(world)}
    changes = {}
    for name in whole.FIG_NAMES:
        path = directory / (name + ".json")
        before = path.read_bytes() if path.exists() else None
        figure = (json.loads(before.decode("utf-8")) if before is not None else
                  {"form": form["form"], "figure": name, "elements": []})
        if figure["form"] != form["form"] or figure["figure"] != name or not isinstance(figure["elements"], list):
            raise ValueError("invalid figure: %s" % path)
        rendered = _render(name, form, expected[name], figure)
        data = pair.world_bytes(rendered)
        if before is None or json.dumps(rendered, sort_keys=True) != json.dumps(figure, sort_keys=True):
            changes[path] = before
        files[path.name] = data
    status, lines = whole.check_dir(directory, contracts, files=files)
    if status != "ok":
        return status, lines
    with TemporaryDirectory(dir=directory) as tmp:
        stage = Path(tmp)
        written = []
        for path, before in changes.items():
            (stage / path.name).write_bytes(files[path.name])
            if before is not None:
                (stage / (path.name + ".orig")).write_bytes(before)
        try:
            for path in changes:
                (stage / path.name).replace(path)
                written.append(path)
        except OSError:
            for path in reversed(written):
                if changes[path] is None:
                    path.unlink()
                else:
                    (stage / (path.name + ".orig")).replace(path)
            raise
    return "ok", [t("Updated %d figure(s).", "図を %d 件更新しました。") % len(changes)]


@contextmanager
def _writer_lock(directory):
    """Release ownership when the process exits, including an interrupted CLI run."""
    if os.name == "nt":
        flags = os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_TEMPORARY
        try:
            fd = os.open(directory / ".bled-figures-emit.lock", flags)
        except FileExistsError:
            raise ValueError("another figures emit is updating %s" % directory) from None
    else:
        import fcntl
        fd = os.open(directory, os.O_RDONLY)
    try:
        if os.name != "nt":
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError("another figures emit is updating %s" % directory) from None
        yield
    finally:
        os.close(fd)


def update(project, validate):
    project = Path(project)
    directory = project / "figures"
    with _writer_lock(directory):
        contracts = []
        ids, routes = set(), set()
        for path in sorted(project.glob("*.contract.json")):
            c = json.loads(path.read_text(encoding="utf-8"))
            errors = validate(c)
            if errors:
                return "ng", ["NG %s %s %s: %s" % (path.name, *e) for e in errors]
            tr = c.get("trigger", {})
            route = (tr.get("method"), tr.get("path"))
            if c["id"] in ids or (all(route) and route in routes):
                return "ng", ["NG %s: duplicate operation id or route" % path.name]
            ids.add(c["id"])
            routes.add(route)
            contracts.append(c)
        if not contracts:
            raise ValueError("no *.contract.json in %s" % project)
        return _update(directory, contracts)
