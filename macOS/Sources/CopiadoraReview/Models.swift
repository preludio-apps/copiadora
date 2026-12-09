import AppKit
import Combine
import Foundation

struct InkCandidate: Codable, Identifiable {
    let id: String
    let part: String
    let measure: Int
    let pitch: String
    let quarters: Double
    let source_x: Double
    let source_y: Double
    let box: [Double]?
    let pencil: Double
    var decision: String
}

struct InkReport: Codable {
    let threshold: Double
    let candidates: [InkCandidate]
    let counts: [String: Int]?
    let source: String?
    let page: Int?
    let page_width: Double?
    let page_height: Double?
    let staff_indices: [Int]?
}

final class ReviewModel: ObservableObject {
    @Published var report: InkReport?
    @Published var decisions: [String: String] = [:]
    @Published var pageImage: NSImage?
    @Published var status: String = "Loading…"
}
