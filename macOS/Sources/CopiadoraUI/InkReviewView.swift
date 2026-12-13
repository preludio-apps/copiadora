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

    private var candidates: [InkCandidate] {
        (model.report?.candidates ?? []).filter { $0.page ?? 1 == model.currentPage }
    }

    public var body: some View {
        VStack(spacing: 0) {
            toolbar
            Divider()
            if let error = model.errorMessage {
                Text(error)
                    .font(.caption)
                    .foregroundColor(.red)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.horizontal, 12)
            }
            HSplitView {
                pagePane.frame(minWidth: 420)
                listPane.frame(minWidth: 360, idealWidth: 420)
            }
        }
        .onAppear(perform: load)
        .onChange(of: model.currentPage) { pageChanged($0) }
    }

    private var toolbar: some View {
        HStack {
            Label("Handwritten ink review", systemImage: "pencil.and.outline")
                .font(.headline)
            Spacer()
            if let pages = model.report?.pages, pages.count > 1 {
                Picker("Page", selection: $model.currentPage) {
                    ForEach(pages, id: \.page) { page in
                        Text("Page \(page.page)").tag(page.page)
                    }
                }
                .pickerStyle(.segmented)
                .frame(width: 240)
            }
            Text(model.status)
                .font(.caption)
                .foregroundColor(.secondary)
                .lineLimit(1)
        }
        .padding(12)
    }

    private var pagePane: some View {
        GeometryReader { geometry in
            let pageInfo = model.report?.pages?.first { $0.page == model.currentPage }
            let pageWidth = pageInfo?.width ?? model.report?.page_width ?? 1787
            let pageHeight = pageInfo?.height ?? model.report?.page_height ?? 2230
            let width = geometry.size.width
            let height = width * pageHeight / pageWidth
            let scaleX = width / pageWidth
            let scaleY = height / pageHeight

            ScrollView {
                ZStack(alignment: .topLeading) {
                    if let image = model.pageImage {
                        Image(nsImage: image)
                            .resizable()
                            .frame(width: width, height: height)
                    } else {
                        ProgressView("Rendering page…")
                            .frame(width: width, height: height)
                    }
                    ForEach(candidates) { candidate in
                        if let box = candidate.box, box.count == 4 {
                            let color = color(for: model.decisions[candidate.id] ?? candidate.decision)
                            Rectangle()
                                .fill(color.opacity(0.16))
                                .border(color, width: 2)
                                .frame(
                                    width: max(10, (box[2] - box[0]) * scaleX),
                                    height: max(10, (box[3] - box[1]) * scaleY)
                                )
                                .position(
                                    x: (box[0] + (box[2] - box[0]) / 2) * scaleX,
                                    y: (box[1] + (box[3] - box[1]) / 2) * scaleY
                                )
                        }
                    }
                }
                .frame(width: width, height: height)
            }
        }
    }

    private var listPane: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("Pencilled notes").font(.headline)
            Text("Unapproved notes are left out of the score. Choose what to do with each.")
                .font(.caption)
                .foregroundColor(.secondary)

            HStack(spacing: 8) {
                ForEach(["pending", "include", "ignore", "annotate"], id: \.self) { decision in
                    let count = candidates.filter {
                        (model.decisions[$0.id] ?? $0.decision) == decision
                    }.count
                    Text("\(decision) \(count)")
                        .font(.caption2)
                        .padding(.horizontal, 6)
                        .background(color(for: decision).opacity(0.18))
                        .cornerRadius(4)
                }
            }

            List {
                ForEach(candidates) { candidate in
                    VStack(alignment: .leading, spacing: 6) {
                        Text("\(candidate.pitch) · measure \(candidate.measure) · ink \(String(format: "%.2f", candidate.pencil))")
                            .font(.system(.body, design: .monospaced))
                        HStack(spacing: 6) {
                            ForEach(["include", "ignore", "annotate"], id: \.self) { option in
                                Button(option) { model.decisions[candidate.id] = option }
                                .buttonStyle(
                                    .borderedProminent
                                )
                                .tint(
                                    (model.decisions[candidate.id] ?? candidate.decision) == option
                                        ? color(for: option)
                                        : Color.gray.opacity(0.25)
                                )
                            }
                        }
                    }
                    .padding(.vertical, 3)
                }
            }

            HStack {
                Button("Ignore all pending") {
                    for candidate in candidates where (model.decisions[candidate.id] ?? "pending") == "pending" {
                        model.decisions[candidate.id] = "ignore"
                    }
                }
                .buttonStyle(.bordered)
                Button("Save decisions") { saveDecisions() }
                    .buttonStyle(.borderedProminent)
                Spacer()
            }
            .padding(.bottom, 12)
        }
        .padding(12)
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
            model.errorMessage = "Choose a PDF and recognise it first."
            return
        }
        do {
            let report = try JSONDecoder().decode(InkReport.self, from: Data(contentsOf: URL(fileURLWithPath: reportPath)))
            model.report = report
            for candidate in report.candidates where model.decisions[candidate.id] == nil {
                model.decisions[candidate.id] = candidate.decision
            }
            model.currentPage = 1
            let info = report.pages?.first { $0.page == model.currentPage }
            model.pageImage = try renderPage(
                pdf, page: model.currentPage,
                width: info?.width ?? report.page_width ?? 1787,
                height: info?.height ?? report.page_height ?? 2230
            )
            model.status = "\(report.candidates.count) flagged on this page"
            model.errorMessage = nil
        } catch {
            model.errorMessage = error.localizedDescription
        }
    }

    private func pageChanged(_ page: Int) {
        guard let pdf = model.pdfPath ?? (arguments.count >= 1 ? arguments[0] : nil),
              let report = model.report else { return }
        let info = report.pages?.first { $0.page == page }
        model.pageImage = try? renderPage(
            pdf, page: page,
            width: info?.width ?? report.page_width ?? 1787,
            height: info?.height ?? report.page_height ?? 2230
        )
    }

    private func renderPage(_ path: String, page: Int, width: Double, height: Double) throws -> NSImage? {
        guard let document = PDFDocument(url: URL(fileURLWithPath: path)),
              let pdfPage = document.page(at: page - 1) else { return nil }
        let width = CGFloat(width)
        let height = CGFloat(height)
        let image = NSImage(size: NSSize(width: width, height: height))
        image.lockFocus()
        NSColor.white.setFill()
        NSRect(x: 0, y: 0, width: width, height: height).fill()
        let bounds = pdfPage.bounds(for: .mediaBox)
        let scale = min(width / bounds.width, height / bounds.height)
        if let context = NSGraphicsContext.current?.cgContext {
            context.saveGState()
            context.translateBy(x: 0, y: height)
            context.scaleBy(x: 1, y: -1)
            context.scaleBy(x: scale, y: scale)
            pdfPage.draw(with: .mediaBox, to: context)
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
            model.status = "Saved \(model.decisions.count) decisions"
        } catch {
            model.errorMessage = error.localizedDescription
        }
    }
}
