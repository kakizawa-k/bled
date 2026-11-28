"""Independent references for source declarations, RDF, machine moves and a compute kernel."""
import json
from speed_scopes import ACTIVE, native_samples, observe


def dom(kind, source, data, work, call):
    if ACTIVE.get() is not None:
        from pathlib import Path
        script = Path(__file__).with_name("speed") / "dom.cjs"
        reply = call(["node", "--max-old-space-size=128", script], work, json.dumps([kind, source, data]))[0]
        return native_samples(json.loads(reply))
    driver = """
const {JSDOM} = require('jsdom');
const fs = require('node:fs');
const [kind,source,inputs] = JSON.parse(fs.readFileSync(0,'utf8'));
const values = inputs.map(input => {
    if (kind === 'cell') {
        const doc = new JSDOM(source).window.document;
        const cell = doc.querySelector('table').rows[input[0]]?.cells[input[1]];
        return cell ? [cell.colSpan,cell.textContent] : null;
    }
    const window = new JSDOM('<style>div {margin:'+input.base+'px}</style><style>'+source+'</style><div></div>').window;
    const element = window.document.querySelector('div');
    element.className = input.classes.join(' ');
    if (input.inline !== undefined) element.style.margin = input.inline+'px';
    const margin = window.getComputedStyle(element).marginLeft;
    if (!margin.endsWith('px') || !Number.isFinite(Number(margin.slice(0, -2)))) {
        throw new Error('expected a CSS pixel length: '+margin);
    }
    return Number(margin.slice(0, -2));
});
console.log(JSON.stringify(values));
"""
    return observe(lambda: json.loads(call(["node", "--max-old-space-size=128", "-e", driver], work,
                                            json.dumps([kind, source, data]))[0]))


def move(source, data):
    from pygcode import Machine, Line
    blocks = [[Line(cmd).block for cmd in ("G90 G21 G94", f"G0 X{row['x']} Y{row['y']}", row["mode"], source)]
              for row in data]
    def reset_and_move():
        result = []
        for program in blocks:
            machine = Machine()
            for block in program:
                machine.process_block(block)
            coords = [machine.pos.X, machine.pos.Y, machine.mode.feed_rate.word.value]
            result.append([int(v) if v == int(v) else v for v in coords])
        return result
    return observe(reset_and_move)


def bindings(source, data):
    from rdflib import Graph, Literal, URIRef
    from rdflib.plugins.sparql import prepareQuery
    query = prepareQuery(source)
    result = []
    for triples in data:
        graph = Graph()
        for subject, predicate, value in triples:
            graph.add((URIRef(subject), URIRef(predicate), Literal(value)))
        result.append(observe(lambda: sorted(str(row[0]) for row in graph.query(query))))
    return result


def opencl_device():
    import pyopencl as cl
    return next((d for p in cl.get_platforms() for d in p.get_devices()
                 if d.type & cl.device_type.CPU), None)


def store(source, data):
    import numpy as np
    import pyopencl as cl
    ctx = cl.Context([opencl_device()])
    queue = cl.CommandQueue(ctx)
    kernel = cl.Program(ctx, source).build(options=["-cl-std=CL1.2"]).scale
    def dispatch_and_read():
        result = []
        for row in data:
            array = np.array(row["buffer"], dtype=np.int32)
            buf = cl.Buffer(ctx, cl.mem_flags.READ_WRITE | cl.mem_flags.COPY_HOST_PTR, hostbuf=array)
            kernel(queue, (row["count"],), None, buf, global_offset=(row["offset"],)).wait()
            cl.enqueue_copy(queue, array, buf).wait()
            result.append(array.tolist())
        return result
    return observe(dispatch_and_read)
