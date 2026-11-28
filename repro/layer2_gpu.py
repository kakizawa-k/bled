"""Observe compiled shaders on the CI runner's Mesa software device."""

import struct
from speed_scopes import observe as sample


def context():
    import moderngl

    return moderngl.create_standalone_context(backend="egl", require=450)


def observe(lang, source, data, work, call):
    if lang == "wgsl":
        import wgpu

        adapter = wgpu.gpu.request_adapter_sync(power_preference="low-power")
        device = adapter.request_device_sync()
        # Keep the original entry and its size attribute. Count entries by
        # inserting one atomic increment in its empty body.
        head, tail = source.rsplit("{", 1)
        if tail.strip() != "}":
            raise ValueError("expected an empty compute entry")
        original = device.create_compute_pipeline(
            layout="auto", compute={"module": device.create_shader_module(code=source), "entry_point": "main"}
        )
        counted = (
            "@group(0) @binding(0) var<storage,read_write> hits:atomic<u32>;\n"
            + head
            + "{ atomicAdd(&hits,1u); }"
        )
        pipeline = device.create_compute_pipeline(
            layout="auto",
            compute={"module": device.create_shader_module(code=counted), "entry_point": "main"},
        )
        def dispatch_and_read():
            result = []
            for groups in data:
                buf = device.create_buffer(size=4, usage=wgpu.BufferUsage.STORAGE | wgpu.BufferUsage.COPY_SRC)
                bind = device.create_bind_group(
                    layout=pipeline.get_bind_group_layout(0),
                    entries=[{"binding": 0, "resource": {"buffer": buf, "size": 4}}],
                )
                encoder = device.create_command_encoder()
                unmodified = encoder.begin_compute_pass()
                unmodified.set_pipeline(original)
                unmodified.dispatch_workgroups(groups)
                unmodified.end()
                run = encoder.begin_compute_pass()
                run.set_pipeline(pipeline)
                run.set_bind_group(0, bind)
                run.dispatch_workgroups(groups)
                run.end()
                device.queue.submit([encoder.finish()])
                result.append(struct.unpack("<I", device.queue.read_buffer(buf))[0])
            return result
        return sample(dispatch_and_read)
    import moderngl as gl

    ctx = context()
    if lang == "glsl":
        program = ctx.program(vertex_shader="#version 450\n" + source, varyings=["gl_Position"])
        ctx.simple_framebuffer((2, 2)).use()
    else:
        (work / "fee.frag.hlsl").write_text(source)
        call(
            ["glslangValidator", "-D", "-V", "-S", "frag", "-e", "main", "fee.frag.hlsl", "-o", "fee.spv"],
            work,
        )
        frag = call(["spirv-cross", "fee.spv", "--version", "450"], work)[0]
        vert = (
            "#version 450\nconst vec2 p[3]=vec2[](vec2(-1,-1),vec2(3,-1),vec2(-1,3));"
            "void main(){gl_Position=vec4(p[gl_VertexID],0,1);}"
        )
        program = ctx.program(vertex_shader=vert, fragment_shader=frag)
    vao = ctx.vertex_array(program, [])
    def draw_and_read():
        result = []
        for count in data:
            if lang == "glsl":
                dest = ctx.buffer(reserve=16 * count)
                vao.transform(dest, mode=gl.POINTS, vertices=count)
                raw = dest.read()
            else:
                target = ctx.simple_framebuffer((count, 1), components=4, dtype="f4")
                target.use()
                target.clear()
                vao.render(mode=gl.TRIANGLES, vertices=3)
                raw = target.read(components=4, dtype="f4")
            result.append([list(v) for v in struct.iter_unpack("=4f", raw)])
        return result
    result = sample(draw_and_read)
    ctx.release()
    return result


def cuda(source, data, work, call):
    # This kernel uses threadIdx, so only a single block is race-free.
    result = []
    for row in data:
        if row["groups"] != 1:
            raise ValueError("expected one CUDA block")
        buf = row["buffer"]
        code = "#include <cuda_runtime.h>\n#include <stdio.h>\n" + source
        code += "\nint main(){int h[]={" + ",".join(map(str, buf)) + "}, *p;"
        code += "if(cudaMalloc(&p,sizeof h) || cudaMemcpy(p,h,sizeof h,cudaMemcpyHostToDevice))return 1;"
        code += f"scale<<<1,{row['lanes']}>>>(p);"
        code += "if(cudaDeviceSynchronize() || cudaMemcpy(h,p,sizeof h,cudaMemcpyDeviceToHost))return 2;"
        code += 'for(int x:h)printf("%d\\n",x);cudaFree(p);}'
        (work / "scale.cu").write_text(code)
        call(["nvcc", "scale.cu", "-o", "probe"], work)
        result.append([int(s) for s in call([work / "probe"], work)[0].splitlines()])
    return result
