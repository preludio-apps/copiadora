import AppKit
import Combine
import Foundation

public struct PageInfo: Codable, Identifiable {
    public var id: Int { page }
    public let page: Int
    public let staves: Int?
    public let notes: Int?
    public let width: Double?
    public let height: Double?
}

public struct InkCandidate: Codable, Identifiable {
    public let id: String
    public let part: String
    public let measure: Int
    public let pitch: String
    public let quarters: Double
    public let page: Int?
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
    public let pages: [PageInfo]?
}

public struct FlaggedMeasure: Codable, Identifiable, Hashable {
    public var id: String { "\(part)-\(measure)" }
    public let part: Int
    public let part_name: String
    public let measure: Int
    public let beats: Double
    public let expected: Double
}

public struct MeasureNote: Codable, Identifiable, Hashable {
    public var id: Int { note }
    public let note: Int
    public let pitch: String
    public let quarters: Double
    public let type: String
}

public struct NoteCorrection: Codable, Identifiable, Equatable {
    public var id = UUID()
    public let part: Int
    public let measure: Int
    public let note: Int
    public let pitch: String?
    public let quarters: Double?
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
    @Published public var isBusy: Bool = false
    @Published public var errorMessage: String?
    @Published public var currentPage: Int = 1
    @Published public var outputURL: URL?
    @Published public var isImporting: Bool = false
    @Published public var pdfURL: URL?
    @Published public var flags: [FlaggedMeasure] = []
    @Published public var corrections: [NoteCorrection] = []
    @Published public var selectedFlag: FlaggedMeasure?
    @Published public var selectedNotes: [MeasureNote] = []
    @Published public var draftNote: Int?
    @Published public var draftPitch: String = ""
    @Published public var draftQuarters: Double = 0
    @Published public var scorePath: String?
    @Published public var baseScorePath: String?
    @Published public var reviewPane: Int = 0
    @Published public var beats: String = "auto"
    @Published public var keyFifths: String = "auto"
}
