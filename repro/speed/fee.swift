import Foundation
@@SOURCE@@
let text = try String(contentsOfFile: "inputs.txt", encoding: .utf8)
let xs = text.split(whereSeparator: { $0.isWhitespace }).map { Int($0)! }
for _ in 0..<10 {
    var sum = 0
    let start = DispatchTime.now().uptimeNanoseconds
    for (i, x) in xs.enumerated() where free(x) { sum += 1 + i % 127 }
    print("B", DispatchTime.now().uptimeNanoseconds - start, sum)
}
