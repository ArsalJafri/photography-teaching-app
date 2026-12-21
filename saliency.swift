import Foundation
import Vision

struct Proposal: Encodable {
    let boxes: [[CGFloat]]
    let seconds: Double
}

func measure(_ request: VNImageBasedRequest, url: URL) throws -> Proposal {
    let handler = VNImageRequestHandler(url: url)
    let start = ProcessInfo.processInfo.systemUptime
    try handler.perform([request])
    let seconds = ProcessInfo.processInfo.systemUptime - start
    let observation = request.results?.first as? VNSaliencyImageObservation
    let boxes = (observation?.salientObjects ?? []).map { object in
        let box = object.boundingBox
        return [box.minX, 1 - box.maxY, box.maxX, 1 - box.minY]
    }
    return Proposal(boxes: boxes, seconds: seconds)
}

for file in CommandLine.arguments.dropFirst() {
    let url = URL(fileURLWithPath: file)
    let results = [
        "attention": try measure(VNGenerateAttentionBasedSaliencyImageRequest(), url: url),
        "objectness": try measure(VNGenerateObjectnessBasedSaliencyImageRequest(), url: url)
    ]
    print(String(decoding: try JSONEncoder().encode(results), as: UTF8.self))
}
