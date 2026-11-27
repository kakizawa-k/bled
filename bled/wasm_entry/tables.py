"""Machine-readable tables: the accepted input profile and the declared ports."""

# One row per feature of the binary format. decision is "accept" or "reject";
# code is the reason reported when an input is rejected.
PROFILE = [
    {"feature": "core instructions (172 of the first version)", "decision": "accept", "code": "", "note": "each one has a translation rule"},
    {"feature": "sign extension instructions", "decision": "accept", "code": "", "note": "5 instructions"},
    {"feature": "saturating float to integer conversions", "decision": "accept", "code": "", "note": "8 instructions"},
    {"feature": "bulk memory: memory.copy, memory.fill", "decision": "accept", "code": "", "note": "2 instructions"},
    {"feature": "bulk memory: memory.init, data.drop, passive segments, table instructions", "decision": "reject", "code": "op.unsupported / segment.passive", "note": ""},
    {"feature": "typed select", "decision": "accept", "code": "", "note": "numeric types only"},
    {"feature": "multiple results and block types by index", "decision": "accept", "code": "", "note": "read by the decoder; not exercised by the checks"},
    {"feature": "reference types (more than one table, ref instructions)", "decision": "reject", "code": "ext.reference_types / op.unsupported", "note": ""},
    {"feature": "exception handling (tag section, try, catch, throw)", "decision": "reject", "code": "ext.exceptions / op.unsupported", "note": "postponed"},
    {"feature": "threads (shared memory, atomic instructions)", "decision": "reject", "code": "ext.threads", "note": ""},
    {"feature": "vector instructions", "decision": "reject", "code": "ext.simd", "note": ""},
    {"feature": "managed objects", "decision": "reject", "code": "ext.gc", "note": ""},
    {"feature": "tail calls", "decision": "reject", "code": "op.unsupported", "note": ""},
    {"feature": "64-bit memory", "decision": "reject", "code": "ext.memory64", "note": ""},
    {"feature": "more than one memory, or no memory", "decision": "reject", "code": "ext.multi_memory / memory.none", "note": ""},
    {"feature": "start section", "decision": "reject", "code": "section.start", "note": ""},
    {"feature": "unknown section id", "decision": "reject", "code": "section.unknown", "note": ""},
    {"feature": "custom sections", "decision": "accept", "code": "", "note": "ignored"},
    {"feature": "imports other than functions", "decision": "reject", "code": "import.kind", "note": ""},
    {"feature": "function imports not in the port table", "decision": "reject", "code": "import.undeclared / import.signature", "note": "default is reject"},
    {"feature": "globals of float type, or initialised from another global", "decision": "reject", "code": "global.kind", "note": ""},
    {"feature": "malformed input (magic, version, truncated, over-long integer)", "decision": "reject", "code": "malformed.*", "note": ""},
]

# Function imports that a unit may declare. Anything else is rejected at translation.
# maps_to names the embedder-side facility; a port that the embedder does not grant stops the run.
PORTS = {
    "wasi_snapshot_preview1.fd_write": {"params": ("i32", "i32", "i32", "i32"), "results": ("i32",), "maps_to": "declared output stream"},
    "wasi_snapshot_preview1.fd_read": {"params": ("i32", "i32", "i32", "i32"), "results": ("i32",), "maps_to": "declared input stream"},
    "wasi_snapshot_preview1.fd_close": {"params": ("i32",), "results": ("i32",), "maps_to": "declared stream (close)"},
    "wasi_snapshot_preview1.fd_seek": {"params": ("i32", "i64", "i32", "i32"), "results": ("i32",), "maps_to": "declared stream (no position; reports not seekable)"},
    "wasi_snapshot_preview1.fd_fdstat_get": {"params": ("i32", "i32"), "results": ("i32",), "maps_to": "declared stream (kind)"},
    "wasi_snapshot_preview1.clock_time_get": {"params": ("i32", "i64", "i32"), "results": ("i32",), "maps_to": "declared clock value"},
    "wasi_snapshot_preview1.proc_exit": {"params": ("i32",), "results": (), "maps_to": "end of run with a code"},
}

# Upper bounds for the count fields of a unit. The translator and the verifier read this one table
# (core.check_limits), so a unit read from a file is held to the same bounds as one made from a module.
LIMITS = {
    "frame_slots": 256,         # locals plus scratch slots of one procedure (the translator, the reference machine, the verifier and the frame size all follow this)
    "params": 256,              # parameters of one type
    "results": 256,             # results of one type
    "types": 65535,
    "procs": 1000000,
    "table": 10000000,          # entries of the indirect-call table
    "ports": 4096,
    "globals": 65536,
    "exports": 1000000,
    "globals_area": 1 << 24,    # bytes in front of the linear memory
    "pages": 65536,             # memory pages (minimum and maximum)
    "run_pages": 8192,          # memory pages one run may use; a unit may declare a larger maximum, growth stops here
    "depth": 1000000,           # call depth bound carried by the unit
    "code": 1 << 30,            # bytes of instructions
}
