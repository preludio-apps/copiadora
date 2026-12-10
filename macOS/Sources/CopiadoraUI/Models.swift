import AppKit
import Combine
import Foundation

public struct InkCandidate: Codable, Identifiable {
    public let id: String
    public let part: String
    public let measure: Int
    public let pitch: String
    public let quarters: Double
    public let source_x: Double
    public let source_y: Double
    public let box: [Double]?
    public let pencil: Double
    public var decision: String
}

public struct InkReport: Codable {
    public let threshold: Double
    public let candidates: [InkCandidate]
    public let counts: [String: Int]?
    public let source: String?
    public let page: Int?
    public let page_width: Double?
    public let page_height: Double?
    public let staff_indices: [Int]?
}

public final class ReviewModel: ObservableObject {
    @Published public var report: InkReport?
    @Published public var decisions: [String: String] = [:]
    @Published public var pageImage: NSImage?
    @Published public var status: String = "Loading…"
    @Published public var pdfPath: String?
    @Published public var reportPath: String?
    @Published public var decisionsPath: String?
    @Published public var workflowStatus: String = "Ready"
    @Published public var didRun: Bool = false
    @Published public var isImporting: Bool = false
    @Published public var pdfURL: URL?
}
