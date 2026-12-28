import Foundation
import Vision

struct Region: Codable {
    let box: [Double]
    let text: String?
    let confidence: Float?
    init(_ observation: VNRectangleObservation, _ candidate: VNRecognizedText? = nil) {
        let b = observation.boundingBox
        box = [b.minX, 1-b.maxY, b.maxX, 1-b.minY]
        text = candidate?.string
        confidence = candidate?.confidence
    }
}

let args = CommandLine.arguments
let encoder = JSONEncoder()
for input in args.dropFirst() {
    try autoreleasepool {
        let url = URL(fileURLWithPath: input)
        let detect = VNDetectTextRectanglesRequest()
        let read = VNRecognizeTextRequest()
        read.recognitionLevel = .accurate
        read.usesLanguageCorrection = false
        read.recognitionLanguages = ["en-US", "ja-JP"]
        let handler = VNImageRequestHandler(url: url, options: [:])
        try handler.perform([detect, read])
        let rectangles = (detect.results ?? []).map { Region($0) }
        let words = (read.results ?? []).map { Region($0, $0.topCandidates(1).first) }
        let data = try encoder.encode(["rectangles": rectangles, "words": words])
        print(String(decoding: data, as: UTF8.self))
    }
}
