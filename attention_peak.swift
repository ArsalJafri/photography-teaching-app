import Foundation
import Vision

// Retain the attention map before Vision's rectangle extraction.
for file in CommandLine.arguments.dropFirst() {
    let url = URL(fileURLWithPath: file)
    let request = VNGenerateAttentionBasedSaliencyImageRequest()
    try VNImageRequestHandler(url: url).perform([request])
    guard let map = request.results?.first?.pixelBuffer,
          CVPixelBufferGetPixelFormatType(map) == kCVPixelFormatType_OneComponent32Float,
          CVPixelBufferLockBaseAddress(map, .readOnly) == kCVReturnSuccess else {
        throw CocoaError(.fileReadCorruptFile)
    }
    defer { CVPixelBufferUnlockBaseAddress(map, .readOnly) }
    guard let bytes = CVPixelBufferGetBaseAddress(map) else {
        throw CocoaError(.fileReadCorruptFile)
    }
    let width = CVPixelBufferGetWidth(map)
    let height = CVPixelBufferGetHeight(map)
    let stride = CVPixelBufferGetBytesPerRow(map)
    var data = Data("\(width) \(height)\n".utf8)
    for y in 0..<height {
        data.append(bytes.advanced(by: y * stride).assumingMemoryBound(to: UInt8.self),
                    count: width * MemoryLayout<Float>.size)
    }
    try data.write(to: url.appendingPathExtension("attention"), options: .withoutOverwriting)
}
