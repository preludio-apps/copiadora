import AppKit
import PDFKit
import SwiftUI

public let sharedReviewModel = ReviewModel()

public struct InkReviewView: View {
    @ObservedObject public var model: ReviewModel

    public init(model: ReviewModel) { self.model = model }

    private var arguments: [String] {
        Array(CommandLine.arguments.dropFirst())
    }

    public var body: some View {
        VStack(spacing: 0) {
            HStack {
                Text("Copiadora — handwritten ink review")
                    .font(.headline)
                Spacer()
                Text(model.status)
                    .font(.caption)
                    .foregroundColor(.secondary)
            }
            .padding(10)

            Divider()

            HSplitView {
                pagePane
                    .frame(minWidth: 420)
                candidatePane
                    .frame(minWidth: 360, idealWidth: 420)
            }
        }
        .onAppear(perform: load)
    }

    private var pagePane: some View {
        GeometryReader { geometry in
            let pageWidth = model.report?.page_width ?? 1787
            let pageHeight = model.report?.page_height ?? 2230
            let width = geometry.size.width
            let height = width * pageHeight / pageWidth
            let scaleX = width / pageWidth
            let scaleY = height / pageHeight

            ZStack(alignment: .topLeading) {
                if let image = model.pageImage {
                    Image(nsImage: image)
                        .resizable()
                        .frame(width: width, height: height)
                } else {
                    Rectangle().fill(Color(NSColor.windowBackgroundColor))
                }

                ForEach(model.report?.candidates ?? []) { candidate in
                    if let box = candidate.box, box.count == 4 {
                        let boxWidth = max(8, (box[2] - box[0]) * scaleX)
                        let boxHeight = max(8, (box[3] - box[1]) * scaleY)
                        let centerX = (box[0] + (box[2] - box[0]) / 2) * scaleX
                        let centerY = (box[1] + (box[3] - box[1]) / 2) * scaleY
                        let color = color(for: model.decisions[candidate.id] ?? candidate.decision)
                        Rectangle()
                            .fill(color.opacity(0.14))
                            .border(color, width: 2)
                            .frame(width: boxWidth, height: boxHeight)
                            .position(x: centerX, y: centerY)
                    }
                }
            }
            .frame(width: width, height: height)
        }
    }

    private var candidatePane: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Pencilled notes requiring approval").font(.headline)
            Text("Unapproved notes are withheld from MusicXML.")
                .font(.caption)
                .foregroundColor(.secondary)

            List {
                ForEach(model.report?.candidates ?? []) { candidate in
                    VStack(alignment: .leading, spacing: 4) {
                        Text("\(candidate.pitch) · measure \(candidate.measure) · pencil \(String(format: "%.2f", candidate.pencil))")
                            .font(.system(.body, design: .monospaced))
                        HStack(spacing: 6) {
                            ForEach(["include", "ignore", "annotate"], id: \.self) { option in
                                Button(option) {
                                    model.decisions[candidate.id] = option
                                }
                                .buttonStyle(.bordered)
                                .background(
                                    color(for: option).opacity(
                                        (model.decisions[candidate.id] ?? candidate.decision) == option ? 0.25 : 0
                                    )
                                )
                                .cornerRadius(4)
                            }
                        }
                    }
                    .padding(.vertical, 4)
                }
            }

            HStack {
                Button("Save decisions") { saveDecisions() }
                    .buttonStyle(.borderedProminent)
                Spacer()
            }
            .padding(.bottom, 10)
        }
        .padding(10)
    }

    private func color(for decision: String) -> Color {
        switch decision {
        case "include": return .green
        case "ignore": return .gray
        case "annotate": return .orange
        default: return .red
        }
    }

    private func load() {
        let pdf = model.pdfPath ?? (arguments.count >= 1 ? arguments[0] : "")
        let reportPath = model.reportPath ?? (arguments.count >= 2 ? arguments[1] : "")
        guard !pdf.isEmpty && !reportPath.isEmpty else {
            model.status = "Usage: CopiadoraReview <pdf> <review.json> [decisions-out.json]"
            return
        }
        do {
            let reportURL = URL(fileURLWithPath: reportPath)
            model.report = try JSONDecoder().decode(InkReport.self, from: Data(contentsOf: reportURL))
            model.decisions = Dictionary(uniqueKeysWithValues: (model.report?.candidates ?? []).map { ($0.id, $0.decision) })
            model.pageImage = try renderPage(pdf, report: model.report!)
            model.status = "\(model.report?.candidates.count ?? 0) pencilled notes"
        } catch {
            model.status = "Error: \(error.localizedDescription)"
        }
    }

    private func renderPage(_ path: String, report: InkReport) throws -> NSImage? {
        guard let document = PDFDocument(url: URL(fileURLWithPath: path)),
              let page = document.page(at: max(0, (report.page ?? 1) - 1)) else {
            return nil
        }
        let width = CGFloat(report.page_width ?? 1787)
        let height = CGFloat(report.page_height ?? 2230)
        let image = NSImage(size: NSSize(width: width, height: height))
        image.lockFocus()
        NSColor.white.setFill()
        NSRect(x: 0, y: 0, width: width, height: height).fill()
        let bounds = page.bounds(for: .mediaBox)
        let scale = min(width / bounds.width, height / bounds.height)
        if let context = NSGraphicsContext.current?.cgContext {
            context.saveGState()
            context.translateBy(x: 0, y: height)
            context.scaleBy(x: 1, y: -1)
            context.scaleBy(x: scale, y: scale)
            page.draw(with: .mediaBox, to: context)
            context.restoreGState()
        }
        image.unlockFocus()
        return image
    }

    private func saveDecisions() {
        let output = model.decisionsPath
            ?? (arguments.count >= 3
                ? arguments[2]
                : NSString(string: "~/Desktop/copiadora-decisions.json").expandingTildeInPath)
        do {
            let data = try JSONSerialization.data(withJSONObject: model.decisions, options: [.prettyPrinted])
            try data.write(to: URL(fileURLWithPath: output))
            model.status = "Saved \(model.decisions.count) decisions to \(output)"
        } catch {
            model.status = "Error saving: \(error.localizedDescription)"
        }
    }
}
