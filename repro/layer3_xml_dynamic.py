"""Run generated XML selectors with Ruby REXML and PHP DOMXPath."""
import json
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from bled.ingest.observe import Plan
from bled.ingest.xml_dynamic import KINDS, TARGETS, emit
from bled.measure.memcap import guard_input
from layer2 import same
from layer2_reference import ReferenceError, call


@lru_cache(maxsize=2)
def runtime(dest):
    if dest == "ruby":
        command = ["ruby", "-rrexml/document", "-e", 'puts "#{RUBY_DESCRIPTION} / REXML #{REXML::VERSION}"']
    elif dest == "php":
        command = ["php", "-r", 'new DOMXPath(new DOMDocument()); echo "PHP ", PHP_VERSION, " / libxml ", LIBXML_DOTTED_VERSION;']
    else:
        raise ValueError(dest)
    with TemporaryDirectory() as temp:
        return call(command, Path(temp))[0].strip()


def execute(dest, code, kind, inputs):
    if kind not in KINDS or dest not in TARGETS:
        raise ValueError((dest, kind))
    wire = json.dumps(inputs)
    guard_input(wire, 131_072, "XML inputs")
    guard_input(code, 8192, "XML selector source")
    with TemporaryDirectory() as temp:
        work = Path(temp)
        if dest == "ruby":
            (work / "unit.rb").write_text(code, encoding="utf-8")
            check = ("value.is_a?(Array) && value.all? { |s| s.is_a?(String) }"
                     if kind == "nodes" else "value.is_a?(String)")
            harness = ('require "json"; require_relative "unit"; '
                       'values = JSON.parse(STDIN.read).map { |xml| observe(xml) }; '
                       f'values.each {{ |value| raise TypeError, "wrong native XML type" unless {check} }}; '
                       'puts JSON.generate(values)')
            command = ["ruby", "-e", harness]
        else:
            (work / "unit.php").write_text(code, encoding="utf-8")
            check = ("is_array($value) && array_is_list($value) && "
                     "count(array_filter($value, 'is_string')) === count($value)"
                     if kind == "nodes" else "is_string($value)")
            harness = ("require 'unit.php'; $inputs = json_decode(stream_get_contents(STDIN), true, 512, JSON_THROW_ON_ERROR); "
                       "$values = array_map('observe', $inputs); "
                       f"foreach ($values as $value) if (!({check})) throw new TypeError('wrong native XML type'); "
                       "echo json_encode($values, JSON_THROW_ON_ERROR);")
            command = ["php", "-r", harness]
        values = json.loads(call(command, work, wire)[0])
    if type(values) is not list or len(values) != len(inputs):
        raise ValueError(f"{dest}: wrong XML result count")
    for value in values:
        if kind == "nodes":
            valid = type(value) is list and all(type(item) is str for item in value)
        else:
            valid = type(value) is str
        if not valid:
            raise ValueError(f"{dest}: wrong XML result type")
    return values


def controls():
    docs = [
        "<batch xmlns:x='urn:other'><entry units='8'>below</entry><entry units='  009 '> A&amp;<b>B</b><![CDATA[<]]> </entry>"
        "<entry units='10'/><entry units='11'> A&amp;B&lt; </entry><x:entry units='99'>other</x:entry>"
        "<entry x:units='99'>other</entry><group><entry units='99'>nested</entry></group></batch>",
        "<batch xmlns='urn:other'><entry units='99'>other</entry></batch>",
        "<wrong><entry units='99'/></wrong>",
        "<batch><entry units='9'/><entry units='10'>second</entry></batch>",
        "<batch><entry units='-9'>negative</entry><entry>missing</entry></batch>",
    ]
    for kind in KINDS:
        plan = Plan(kind, dict(root="batch", child="entry", field="units", op=">=", n=9))
        expected = [[" A&B< ", "", " A&B< "], [], [], ["", "second"], []]
        if kind == "first-text":
            expected = [items[0] if items else "" for items in expected]
        if not same([plan.execute(xml) for xml in docs], expected):
            raise ValueError(f"unexpected Bled {kind} result")
        for dest in TARGETS:
            program = emit(plan, dest)
            if not same(execute(dest, program, kind, docs), expected):
                raise ValueError(f"{dest}: XML selection or text changed")
            if same(execute(dest, program.replace(" >= 9", " > 9"), kind, docs), expected):
                raise ValueError(f"{dest}: XML boundary comparison mutant went undetected")
            try:
                execute(dest, program, kind, ["<!DOCTYPE batch><batch/>"])
            except ReferenceError as exc:
                if "expected XML without a DTD" not in str(exc):
                    raise
            else:
                raise ValueError(f"{dest}: XML selector accepted a DTD")
    # Both would serialize to strings if only the JSON output were inspected.
    wrong_types = {"ruby": "def observe(xml); :wrong; end",
                   "php": "<?php function observe($xml) { return new class implements JsonSerializable { "
                          "function jsonSerialize(): mixed { return 'wrong'; } }; }"}
    for dest, wrong in wrong_types.items():
        try:
            execute(dest, wrong, "first-text", ["<batch/>"])
        except ReferenceError as exc:
            if "wrong native XML type" not in str(exc):
                raise
        else:
            raise ValueError(f"{dest}: native type changed under JSON serialization")
