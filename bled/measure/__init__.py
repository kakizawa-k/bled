"""bled.measure -- tools for measuring honestly: lines fixed before the result, a re-run by someone else, faults put into the
checks, groups nobody looked at, frozen tools, capped child processes. Standard library only.

    python -m bled.measure init <name> --dir <where>    a new measurement dir from the templates
    python -m bled.measure freeze <dir> [--check]       hash the tools / list what changed since
    python -m bled.measure holdout <items.txt> --seed N --out split.json
    python -m bled.measure mutants --source F --cmd "python check.py --subject {file}"
    python -m bled.measure memwatch [--once]
    python -m bled.measure selftest

See docs/playbook.md.
"""
