import CopiadoraUI
import Foundation
import SwiftUI

struct AppWorkflowView: View {
    private let arguments = Array(CommandLine.arguments.dropFirst())
    @ObservedObject private var model: ReviewModel

    init() { self.model = sharedReviewModel }

    var body: some View {
        VStack(spacing: 0) {
            HStack {
                Text("Copiadora").font(.headline)
                Spacer()
                Text(model.workflowStatus).font(.caption).foregroundColor(.secondary)
            }
            .padding(10)
            Divider()
            if model.didRun {
                VStack(spacing: 0) {
                    HStack {
                        Button("Finalise score") { runEngine(useDecisions: true) }
                            .buttonStyle(.bordered)
                        Spacer()
                    }
                    .padding(8)
                    Divider()
                    InkReviewView(model: sharedReviewModel)
                }
            } else {
                VStack(spacing: 12) {
                    Text("Launch with: CopiadoraApp <pdf> [page] [staves]")
                        .font(.caption)
                        .foregroundColor(.secondary)
                    Button("Choose PDF") { model.isImporting = true }
                        .buttonStyle(.bordered)
                    Button("Recognise and review") { runEngine() }
                        .buttonStyle(.borderedProminent)
                    Text(model.pdfURL?.lastPathComponent ?? "No PDF chosen")
                        .font(.caption)
                        .foregroundColor(.secondary)
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
        }
        .fileImporter(isPresented: $model.isImporting, allowedContentTypes: [.pdf]) { result in
            if case .success(let url) = result { model.pdfURL = url }
        }
        .onAppear {
            if arguments.count >= 1 {
                model.pdfURL = URL(fileURLWithPath: arguments[0])
                runEngine()
            }
        }
    }

    private func runEngine(useDecisions: Bool = false) {
        guard let pdf = model.pdfURL?.path ?? arguments.first else {
            model.isImporting = true
            model.workflowStatus = "Choose a PDF"
            return
        }
        let selectedURL = model.pdfURL
        let scoped = selectedURL?.startAccessingSecurityScopedResource() ?? false
        let executable = Bundle.main.executableURL?.path ?? CommandLine.arguments[0]
        let exeDir = (executable as NSString).deletingLastPathComponent
        let resources = (exeDir as NSString).lastPathComponent == "MacOS"
            ? (exeDir as NSString).deletingLastPathComponent + "/Resources"
            : ((exeDir as NSString).deletingLastPathComponent as NSString).deletingLastPathComponent
        let fm = FileManager.default
        let bundledEngine = resources + "/engine"
        let devEngine = resources + "/../engine"
        let engine = ProcessInfo.processInfo.environment["COPIADORA_ENGINE_DIR"]
            ?? (fm.fileExists(atPath: bundledEngine + "/copiadora") ? bundledEngine : devEngine)
        let bundledPython = resources + "/runtime/venv/bin/python"
        let devPython = "/Users/farias/Library/Application Support/PDFtoScore/engines/homr-venv/bin/python"
        let python = ProcessInfo.processInfo.environment["COPIADORA_PY"]
            ?? (fm.fileExists(atPath: bundledPython) ? bundledPython : devPython)
        let report = "/tmp/copiadora-app-review.json"
        let output = "/tmp/copiadora-app-score.musicxml"
        let decisions = "/tmp/copiadora-app-decisions.json"

        let process = Process()
        process.executableURL = URL(fileURLWithPath: python)
        process.arguments = [
            "-m", "copiadora.cli", "convert", pdf,
            "--beats", ProcessInfo.processInfo.environment["COPIADORA_BEATS"] ?? "4",
            "--key", ProcessInfo.processInfo.environment["COPIADORA_KEY"] ?? "0",
            "--out", output,
            "--review-report", report,
        ]
        if useDecisions {
            process.arguments?.append(contentsOf: ["--decisions", decisions])
        }
        var environment = ProcessInfo.processInfo.environment
        environment["PYTHONPATH"] = engine
        process.environment = environment

        do {
            try process.run()
            process.waitUntilExit()
            if scoped { selectedURL?.stopAccessingSecurityScopedResource() }
            model.workflowStatus = process.terminationStatus == 0 ? "Review ready" : "Engine failed"
            model.didRun = process.terminationStatus == 0
            if model.didRun {
                sharedReviewModel.pdfPath = pdf
                sharedReviewModel.reportPath = report
                sharedReviewModel.decisionsPath = decisions
                // The review panel reads these paths from the app's arguments.
                FileManager.default.createFile(
                    atPath: decisions,
                    contents: "{}".data(using: .utf8)
                )
            }
        } catch {
            model.workflowStatus = error.localizedDescription
        }
    }
}
