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

public struct UnreadRest: Codable, Identifiable, Hashable {
    public var id: String {
        "page-\(page)-\(box?.map { String(Int($0)) }.joined(separator: ",") ?? "0")"
    }
    public let page: Int
    public let box: [Double]?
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
    public let time_beats: Double?
    public let time_beat_type: Int?
    public let key_fifths: Int?
    public let unreadable_multi_rests: [UnreadRest]?

    enum CodingKeys: String, CodingKey {
        case threshold, candidates, counts, source, page, page_width, page_height, staff_indices, pages
        case time_beats, time_beat_type, key_fifths, unreadable_multi_rests
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        threshold = try c.decode(Double.self, forKey: .threshold)
        candidates = try c.decode([InkCandidate].self, forKey: .candidates)
        counts = try c.decodeIfPresent([String: Int].self, forKey: .counts)
        source = try c.decodeIfPresent(String.self, forKey: .source)
        page = try c.decodeIfPresent(Int.self, forKey: .page)
        page_width = try c.decodeIfPresent(Double.self, forKey: .page_width)
        page_height = try c.decodeIfPresent(Double.self, forKey: .page_height)
        staff_indices = try c.decodeIfPresent([Int].self, forKey: .staff_indices)
        pages = try c.decodeIfPresent([PageInfo].self, forKey: .pages)
        time_beats = try c.decodeIfPresent(Double.self, forKey: .time_beats)
        time_beat_type = try c.decodeIfPresent(Int.self, forKey: .time_beat_type)
        key_fifths = try c.decodeIfPresent(Int.self, forKey: .key_fifths)
        unreadable_multi_rests = try c.decodeIfPresent([UnreadRest].self, forKey: .unreadable_multi_rests)
    }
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
    @Published public var beats: String = "4"
    @Published public var keyFifths: String = "0"
}
