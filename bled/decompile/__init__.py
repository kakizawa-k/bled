# -*- coding: utf-8 -*-
"""Decompile: flow -> readable Python -> flow, and a small runtime that runs the Python view.

The flow stays the source of truth. The Python view is a way to read and edit it: after an edit,
to-flow gives a flow again, and the usual chain (emit, admit, seal) decides whether it may run.

    from bled.decompile import to_python, from_python, runtime
    source, meta, stats = to_python.to_python(flow)
    flow_again = from_python.from_python(source, meta)"""
