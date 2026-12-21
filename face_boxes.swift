import Foundation
import Vision

struct Detection: Encodable {
    let boxes: [[CGFloat]]
    let seconds: Double
}

for file in CommandLine.arguments.dropFirst() {
    let request = VNDetectFaceRectanglesRequest()
    let handler = VNImageRequestHandler(url: URL(fileURLWithPath: file))
    let start = ProcessInfo.processInfo.systemUptime
    try handler.perform([request])
    let elapsed = ProcessInfo.processInfo.systemUptime - start
    let boxes = (request.results ?? []).map { observation in
        let box = observation.boundingBox
        return [box.minX, 1 - box.maxY, box.maxX, 1 - box.minY]
    }
    let result = Detection(boxes: boxes, seconds: elapsed)
    print(String(decoding: try JSONEncoder().encode(result), as: UTF8.self))
}
