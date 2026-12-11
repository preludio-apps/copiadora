import AppKit
import CopiadoraUI
import Foundation
import SwiftUI

struct AppWorkflowView: View {
    private let arguments = Array(CommandLine.arguments.dropFirst())
    @ObservedObject private var model: ReviewModel

    init() { self.model = sharedReviewModel }

    var body: some View {
        VStack(spacing: 0) {
            header
            Divider()
            if let error = model.errorMessage {
                HStack {
                    Image(systemName: "exclamationmark.triangle")
                    Text(error).font(.caption)
                    Spacer()
                    Button("Dismiss") { model.errorMessage = nil }
                        .buttonStyle(.borderless)
                }
                .padding(.horizontal, 14)
                .padding(.vertical, 6)
                .background(Color.red.opacity(0.12))
            }
            content
        }
        .frame(minWidth: 980, minHeight: 680)
        .fileImporter(isPresented: $model.isImporting, allowedContentTypes: [.pdf]) { result in
            if case .success(let url) = result {
                model.pdfURL = url
                model.errorMessage = nil
            }
        }
        .onAppear {
            if arguments.count >= 1 {
                model.pdfURL = URL(fileURLWithPath: arguments[0])
                runEngine()
            }
        }
    }

    private var header: some View {
        HStack {
            Image(nsImage: NSImage(named: "AppIcon") ?? NSApp.applicationIconImage ?? NSImage())
                .resizable()
                .frame(width: 28, height: 28)
            VStack(alignment: .leading) {
                Text("Copiadora").font(.headline)
                Text("Offline sheet music to editable score").font(.caption2)
                    .foregroundColor(.secondary)
            }
            Spacer()
            if model.isBusy {
                ProgressView().controlSize(.small)
                Text(model.workflowStatus).font(.caption).foregroundColor(.secondary)
            }
        }
        .padding(12)
    }

    @ViewBuilder
    private var content: some View {
        if model.didRun {
            VStack(spacing: 0) {
                HStack {
                    Button("Recognise again") { runEngine() }
                        .buttonStyle(.bordered)
                        .disabled(model.isBusy)
                    Button("Finalise score") { finalise() }
                        .buttonStyle(.borderedProminent)
                        .disabled(model.isBusy)
                    Spacer()
                    if let output = model.outputURL {
                        Text("Saved: \(output.lastPathComponent)")
                            .font(.caption)
                            .foregroundColor(.green)
                    }
                }
                .padding(10)
                Divider()
                InkReviewView(model: model)
            }
        } else {
            VStack(spacing: 18) {
                Image(systemName: "doc.text.magnifyingglass")
                    .font(.system(size: 56))
                    .foregroundColor(.orange)
                Text("Choose a sheet-music PDF").font(.title2)
                Text("Everything runs on your Mac. Nothing is uploaded.")
                    .font(.caption)
                    .foregroundColor(.secondary)
                HStack {
                    Button("Choose PDF") { model.isImporting = true }
                        .buttonStyle(.borderedProminent)
                        .disabled(model.isBusy)
                    Button("Recognise and review") { runEngine() }
                        .buttonStyle(.bordered)
                        .disabled(model.isBusy || model.pdfURL == nil && arguments.isEmpty)
                }
                Text(model.pdfURL?.lastPathComponent ?? (arguments.first as NSString?).map { $0.lastPathComponent } ?? "No PDF chosen")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }

    private func enginePaths() -> (String, String, String) {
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
        let fallbackPython = fm.fileExists(atPath: devPython) ? devPython : "/usr/bin/python3"
        let python = ProcessInfo.processInfo.environment["COPIADORA_PY"]
            ?? (fm.fileExists(atPath: bundledPython) ? bundledPython : fallbackPython)
        let prefix = "/tmp/copiadora-\(ProcessInfo.processInfo.processIdentifier)"
        return (engine, python, prefix + "-review.json")
    }

    private func runEngine(useDecisions: Bool = false, completion: (() -> Void)? = nil) {
        guard let pdf = model.pdfURL?.path ?? arguments.first else {
            model.isImporting = true
            return
        }
        let (engine, python, report) = enginePaths()
        let prefix = "/tmp/copiadora-\(ProcessInfo.processInfo.processIdentifier)"
        let output = prefix + "-score.musicxml"
        let decisions = prefix + "-decisions.json"
        model.pdfPath = pdf
        model.reportPath = report
        model.decisionsPath = decisions
        model.isBusy = true
        model.didRun = false
        model.workflowStatus = "Recognising all pages…"
        model.errorMessage = nil

        DispatchQueue.global(qos: .userInitiated).async {
            let process = Process()
            process.executableURL = URL(fileURLWithPath: python)
            var args = [
                "-m", "copiadora.cli", "convert", pdf,
                "--beats", ProcessInfo.processInfo.environment["COPIADORA_BEATS"] ?? "4",
                "--key", ProcessInfo.processInfo.environment["COPIADORA_KEY"] ?? "0",
                "--out", output,
                "--review-report", report,
            ]
            if useDecisions { args += ["--decisions", decisions] }
            process.arguments = args
            var environment = ProcessInfo.processInfo.environment
            environment["PYTHONPATH"] = engine
            process.environment = environment
            do {
                try process.run()
                process.waitUntilExit()
                let status = process.terminationStatus
                let message = status == 0 ? "Review ready" : "Recognition failed (\(status))"
                DispatchQueue.main.async {
                    model.isBusy = false
                    model.workflowStatus = message
                    model.didRun = status == 0
                    if status != 0 {
                        model.errorMessage = "The engine could not read this PDF. Try a different file."
                    }
                    if status == 0 { completion?() }
                }
            } catch {
                DispatchQueue.main.async {
                    model.isBusy = false
                    model.errorMessage = error.localizedDescription
                }
            }
        }
    }

    private func finalise() {
        let prefix = "/tmp/copiadora-\(ProcessInfo.processInfo.processIdentifier)"
        let decisions = prefix + "-decisions.json"
        do {
            let data = try JSONSerialization.data(withJSONObject: model.decisions, options: [.prettyPrinted])
            try data.write(to: URL(fileURLWithPath: decisions))
        } catch {
            model.errorMessage = error.localizedDescription
            return
        }
        runEngine(useDecisions: true) { [self] in
            let panel = NSSavePanel()
            panel.title = "Save MusicXML"
            panel.nameFieldStringValue = "score.musicxml"
            panel.allowedContentTypes = [.init(filenameExtension: "musicxml")!]
            panel.begin { response in
                guard response == .OK, let url = panel.url else { return }
                do {
                    try FileManager.default.copyItem(
                        at: URL(fileURLWithPath: prefix + "-score.musicxml"),
                        to: url
                    )
                    DispatchQueue.main.async { model.outputURL = url }
                } catch {
                    DispatchQueue.main.async { model.errorMessage = error.localizedDescription }
                }
            }
        }
    }
}
