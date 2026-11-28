import Foundation
import Metal

struct Launch: Decodable {
    let buffer: [Int32]
    let lanes: Int
    let groups: Int
}

guard let device = MTLCreateSystemDefaultDevice() else {
    print("NO_DEVICE")
    exit(2)
}
if CommandLine.arguments.count == 1 {
    print(device.name)
    exit(0)
}
let source = try String(contentsOfFile: CommandLine.arguments[1], encoding: .utf8)
let launches = try JSONDecoder().decode([Launch].self, from: FileHandle.standardInput.readDataToEndOfFile())
let library = try device.makeLibrary(source: "#include <metal_stdlib>\nusing namespace metal;\n" + source, options: nil)
let pipeline = try device.makeComputePipelineState(function: library.makeFunction(name: "scale")!)
let queue = device.makeCommandQueue()!
var result = [[Int32]]()
for launch in launches {
    let buffer = launch.buffer.withUnsafeBytes {
        device.makeBuffer(bytes: $0.baseAddress!, length: $0.count, options: .storageModeShared)!
    }
    let command = queue.makeCommandBuffer()!
    let encoder = command.makeComputeCommandEncoder()!
    encoder.setComputePipelineState(pipeline)
    encoder.setBuffer(buffer, offset: 0, index: 0)
    encoder.dispatchThreadgroups(MTLSize(width: launch.groups, height: 1, depth: 1),
                                 threadsPerThreadgroup: MTLSize(width: launch.lanes, height: 1, depth: 1))
    encoder.endEncoding()
    command.commit()
    command.waitUntilCompleted()
    if let error = command.error { throw error }
    let count = launch.buffer.count
    let words = buffer.contents().bindMemory(to: Int32.self, capacity: count)
    result.append(Array(UnsafeBufferPointer(start: words, count: count)))
}
FileHandle.standardOutput.write(try JSONEncoder().encode(result))

