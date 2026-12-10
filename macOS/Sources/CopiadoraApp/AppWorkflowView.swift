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
                    Button("Recognise and review") { runEngine() }
                        .buttonStyle(.borderedProminent)
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
        }
        .onAppear {
            if arguments.count >= 1 { runEngine() }
        }
    }

    private func runEngine(useDecisions: Bool = false) {
        guard let pdf = arguments.first else {
            model.workflowStatus = "Provide a PDF path"
            return
        }
        let page = arguments.count > 1 ? arguments[1] : "0"
        let staves = arguments.count > 2 ? arguments[2] : "0"
        let executable = Bundle.main.executableURL?.path ?? CommandLine.arguments[0]
        var root = (executable as NSString).deletingLastPathComponent
        for _ in 0..<3 { root = (root as NSString).deletingLastPathComponent }
        let engine = ProcessInfo.processInfo.environment["COPIADORA_ENGINE_DIR"]
            ?? root + "/engine"
        let python = ProcessInfo.processInfo.environment["COPIADORA_PY"]
            ?? "/Users/farias/Library/Application Support/PDFtoScore/engines/homr-venv/bin/python"
        let report = "/tmp/copiadora-app-review.json"
        let output = "/tmp/copiadora-app-score.musicxml"
        let decisions = "/tmp/copiadora-app-decisions.json"

        let process = Process()
        process.executableURL = URL(fileURLWithPath: python)
        process.arguments = [
            "-m", "copiadora.cli", "recognise-model", pdf,
            "--page", page, "--staves", staves, "--single",
            "--beats", ProcessInfo.processInfo.environment["COPIADORA_BEATS"] ?? "4",
            "--key", ProcessInfo.processInfo.environment["COPIADORA_KEY"] ?? "0",
            "--out", output,
            "--review-report", report,
        ]
        if let passage = ProcessInfo.processInfo.environment["COPIADORA_PASSAGE"] {
            process.arguments?.append(contentsOf: ["--passage", passage])
        }
        if useDecisions {
            process.arguments?.append(contentsOf: ["--decisions", decisions])
        }
        var environment = ProcessInfo.processInfo.environment
        environment["PYTHONPATH"] = engine
        process.environment = environment

        do {
            try process.run()
            process.waitUntilExit()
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
