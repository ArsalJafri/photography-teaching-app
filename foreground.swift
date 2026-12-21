import Foundation
import Vision

// Preserve integer instance IDs. Zero denotes background.
for file in CommandLine.arguments.dropFirst() {
    let input = URL(fileURLWithPath: file)
    let request = VNGenerateForegroundInstanceMaskRequest()
    let handler = VNImageRequestHandler(url: input)
    try handler.perform([request])
    guard let mask = request.results?.first?.instanceMask else {
        // No detected instances: the entire image belongs to label zero.
        try Data("P5\n1 1\n255\n\0".utf8).write(
            to: input.deletingPathExtension().appendingPathExtension("pgm"), options: .atomic)
        continue
    }
    guard
          CVPixelBufferGetPixelFormatType(mask) == kCVPixelFormatType_OneComponent8,
          CVPixelBufferLockBaseAddress(mask, .readOnly) == kCVReturnSuccess else {
        throw CocoaError(.fileReadCorruptFile)
    }
    defer { CVPixelBufferUnlockBaseAddress(mask, .readOnly) }
    guard let base = CVPixelBufferGetBaseAddress(mask) else {
        throw CocoaError(.fileReadCorruptFile)
    }
    let width = CVPixelBufferGetWidth(mask)
    let height = CVPixelBufferGetHeight(mask)
    let stride = CVPixelBufferGetBytesPerRow(mask)
    var data = Data("P5\n\(width) \(height)\n255\n".utf8)
    for row in 0..<height {
        let start = base.advanced(by: row * stride).assumingMemoryBound(to: UInt8.self)
        data.append(start, count: width)
    }
    try data.write(to: input.deletingPathExtension().appendingPathExtension("pgm"), options: .atomic)
}
