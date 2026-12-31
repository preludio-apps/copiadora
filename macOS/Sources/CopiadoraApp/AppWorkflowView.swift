import AppKit
import CopiadoraUI
import Foundation
import SwiftUI

struct AppWorkflowView: View {
    private let arguments = Array(CommandLine.arguments.dropFirst())
    @ObservedObject private var model: ReviewModel

    init() {
        self.model = sharedReviewModel
        let environment = ProcessInfo.processInfo.environment
        if let beats = environment["COPIADORA_BEATS"] { model.beats = beats }
        if let key = environment["COPIADORA_KEY"] { model.keyFifths = key }
    }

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
            if !unreadRests.isEmpty {
                HStack {
                    Image(systemName: "exclamationmark.triangle")
                    Text(unreadRestWarning).font(.caption)
                    Spacer()
                }
                .padding(.horizontal, 14)
                .padding(.vertical, 6)
                .background(Color.orange.opacity(0.14))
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

    private var unreadRests: [UnreadRest] {
        model.report?.unreadable_multi_rests ?? []
    }

    private var unreadRestWarning: String {
        let pages = Array(Set(unreadRests.map { $0.page })).sorted()
        let label = pages.count == 1 ? "page \(pages[0])" : "pages \(pages.map(String.init).joined(separator: ", "))"
        return "Could not read \(unreadRests.count) multi-bar rest number(s) on \(label). "
            + "Check the rest length: those bars are left as single measures, so later bar numbers may be wrong."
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
                    Picker("View", selection: $model.reviewPane) {
                        Text("Corrections").tag(0)
                        Text("Ink review").tag(1)
                    }
                    .pickerStyle(.segmented)
                    .frame(width: 230)
                    .labelsHidden()
                    Spacer()
                    if let output = model.outputURL {
                        Text("Saved: \(output.lastPathComponent)")
                            .font(.caption)
                            .foregroundColor(.green)
                    }
                }
                .padding(10)
                Divider()
                if model.reviewPane == 0 {
                    CorrectionsView(
                        model: model,
                        onSelect: selectFlag,
                        onApply: applyCorrections
                    )
                } else {
                    InkReviewView(model: model)
                }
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
                HStack(spacing: 8) {
                    Text("Beats per measure").font(.caption)
                    TextField("auto/4", text: $model.beats)
                        .textFieldStyle(.roundedBorder)
                        .frame(width: 56)
                    Text("Key fifths").font(.caption)
                    TextField("auto/0", text: $model.keyFifths)
                        .textFieldStyle(.roundedBorder)
                        .frame(width: 56)
                }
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

    private func tempPrefix() -> String {
        "/tmp/copiadora-\(ProcessInfo.processInfo.processIdentifier)"
    }

    private func engineError(_ fallback: String, _ message: String) -> String {
        let trimmed = message.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return fallback }
        return fallback + "\n" + String(trimmed.suffix(400))
    }

    private func runEngineProcess(_ arguments: [String], completion: @escaping (Int32, Data, String) -> Void) {
        let (engine, python, _) = enginePaths()
        DispatchQueue.global(qos: .userInitiated).async {
            let process = Process()
            process.executableURL = URL(fileURLWithPath: python)
            process.arguments = arguments
            var environment = ProcessInfo.processInfo.environment
            environment["PYTHONPATH"] = engine
            process.environment = environment

            let token = UUID().uuidString
            let stdoutURL = URL(fileURLWithPath: NSTemporaryDirectory() + "copiadora-\(token).out")
            let stderrURL = URL(fileURLWithPath: NSTemporaryDirectory() + "copiadora-\(token).err")
            let fm = FileManager.default
            fm.createFile(atPath: stdoutURL.path, contents: nil)
            fm.createFile(atPath: stderrURL.path, contents: nil)
            defer {
                try? fm.removeItem(at: stdoutURL)
                try? fm.removeItem(at: stderrURL)
            }
            guard let stdout = try? FileHandle(forWritingTo: stdoutURL),
                  let stderr = try? FileHandle(forWritingTo: stderrURL) else {
                DispatchQueue.main.async {
                    self.model.errorMessage = "Could not create a temporary file for the engine."
                    completion(-1, Data(), "")
                }
                return
            }
            process.standardOutput = stdout
            process.standardError = stderr
            do {
                try process.run()
                process.waitUntilExit()
                try? stdout.close()
                try? stderr.close()
                let out = (try? Data(contentsOf: stdoutURL)) ?? Data()
                let err = (try? Data(contentsOf: stderrURL)) ?? Data()
                let message = String(data: err, encoding: .utf8) ?? ""
                let status = process.terminationStatus
                DispatchQueue.main.async { completion(status, out, message) }
            } catch {
                try? stdout.close()
                try? stderr.close()
                DispatchQueue.main.async {
                    self.model.errorMessage = error.localizedDescription
                    completion(-1, Data(), "")
                }
            }
        }
    }

    private func runEngine(useDecisions: Bool = false, resetCorrections: Bool = true, completion: (() -> Void)? = nil) {
        guard let pdf = model.pdfURL?.path ?? arguments.first else {
            model.isImporting = true
            return
        }
        let (_, _, report) = enginePaths()
        let prefix = tempPrefix()
        let output = prefix + "-score.musicxml"
        let decisions = prefix + "-decisions.json"
        model.pdfPath = pdf
        model.reportPath = report
        model.decisionsPath = decisions
        if resetCorrections {
            model.corrections = []
            model.flags = []
            model.selectedFlag = nil
            model.selectedNotes = []
            model.scorePath = nil
            model.baseScorePath = nil
            model.outputURL = nil
            model.draftNote = nil
            model.draftPitch = ""
            model.draftQuarters = 0
            model.report = nil
            model.decisions = [:]
            model.status = "Loading…"
        }
        model.isBusy = true
        model.didRun = false
        model.workflowStatus = "Recognising all pages…"
        model.errorMessage = nil

        var args = [
            "-m", "copiadora.cli", "convert", pdf,
            "--beats", model.beats.isEmpty ? "4" : model.beats,
            "--key", model.keyFifths.isEmpty ? "0" : model.keyFifths,
            "--out", output,
            "--review-report", report,
        ]
        if useDecisions { args += ["--decisions", decisions] }
        runEngineProcess(args) { [self] status, _, message in
            model.isBusy = false
            model.workflowStatus = status == 0 ? "Review ready" : "Recognition failed (\(status))"
            model.didRun = status == 0
            if status == 0 {
                model.baseScorePath = output
                model.scorePath = output
                loadReport(resetDecisions: resetCorrections)
                if resetCorrections {
                    model.reviewPane = (model.report?.candidates.isEmpty == false) ? 1 : 0
                }
                loadFlags()
                completion?()
            } else {
                model.errorMessage = engineError(
                    "The engine could not read this PDF. Try a different file.", message
                )
            }
        }
    }

    private func loadReport(resetDecisions: Bool) {
        guard let path = model.reportPath else { return }
        do {
            let report = try JSONDecoder().decode(
                InkReport.self, from: Data(contentsOf: URL(fileURLWithPath: path))
            )
            model.report = report
            if let beats = report.time_beats {
                model.beats = beats.rounded() == beats ? String(Int(beats)) : String(beats)
            }
            if let fifths = report.key_fifths {
                model.keyFifths = String(fifths)
            }
            if resetDecisions {
                for candidate in report.candidates {
                    model.decisions[candidate.id] = "pending"
                }
            }
            let pending = report.candidates.filter {
                (model.decisions[$0.id] ?? $0.decision) == "pending"
            }.count
            let base = pending == 0
                ? "No handwritten notes to approve"
                : "\(pending) handwritten note(s) need approval"
            if report.time_beats != nil || report.key_fifths != nil {
                model.status = base + " · meter/key: \(model.beats), \(model.keyFifths)"
            } else {
                model.status = base
            }
        } catch {
            model.errorMessage = "Could not read the handwritten-ink report."
        }
    }

    private func loadFlags() {
        guard let score = model.scorePath else { return }
        runEngineProcess(["-m", "copiadora.cli", "flag", score]) { [self] status, data, message in
            guard status == 0 else {
                model.errorMessage = engineError("Could not check measure lengths.", message)
                return
            }
            do {
                let flags = try JSONDecoder().decode([FlaggedMeasure].self, from: data)
                model.flags = flags
                if let selected = model.selectedFlag, !flags.contains(selected) {
                    model.selectedFlag = nil
                    model.selectedNotes = []
                }
            } catch {
                model.errorMessage = "Could not read the measure check result."
            }
        }
    }

    private func selectFlag(_ flag: FlaggedMeasure) {
        model.selectedFlag = flag
        model.selectedNotes = []
        model.draftNote = nil
        model.draftPitch = ""
        model.draftQuarters = 0
        guard let score = model.scorePath else { return }
        runEngineProcess([
            "-m", "copiadora.cli", "notes", score,
            "--part", String(flag.part),
            "--measure", String(flag.measure),
        ]) { [self] status, data, message in
            guard model.selectedFlag == flag else { return }
            guard status == 0 else {
                model.errorMessage = engineError("Could not list the notes of this measure.", message)
                return
            }
            do {
                model.selectedNotes = try JSONDecoder().decode([MeasureNote].self, from: data)
            } catch {
                model.errorMessage = "Could not read the notes of this measure."
            }
        }
    }

    private func writeCorrections(to path: String) throws {
        let data = try JSONEncoder().encode(model.corrections)
        try data.write(to: URL(fileURLWithPath: path))
    }

    private func applyCorrections() {
        guard let base = model.baseScorePath, !model.corrections.isEmpty else { return }
        let corrections = tempPrefix() + "-corrections.json"
        do {
            try writeCorrections(to: corrections)
        } catch {
            model.errorMessage = error.localizedDescription
            return
        }
        let out = tempPrefix() + "-corrected.musicxml"
        model.isBusy = true
        model.workflowStatus = "Applying corrections…"
        runEngineProcess([
            "-m", "copiadora.cli", "correct", base, corrections, "--out", out,
        ]) { [self] status, _, message in
            model.isBusy = false
            if status == 0 {
                model.scorePath = out
                model.outputURL = nil
                model.workflowStatus = "Corrections applied"
                loadFlags()
            } else {
                model.workflowStatus = "Corrections failed"
                model.errorMessage = engineError("The corrections could not be applied.", message)
            }
        }
    }

    private func finalise() {
        let pending = (model.report?.candidates ?? []).filter {
            (model.decisions[$0.id] ?? $0.decision) == "pending"
        }.count
        if pending > 0 {
            model.reviewPane = 1
            model.errorMessage = "\(pending) handwritten note(s) still need a decision. Pending notes are withheld from the score."
            return
        }
        let prefix = tempPrefix()
        let decisions = prefix + "-decisions.json"
        do {
            let data = try JSONSerialization.data(withJSONObject: model.decisions, options: [.prettyPrinted])
            try data.write(to: URL(fileURLWithPath: decisions))
        } catch {
            model.errorMessage = error.localizedDescription
            return
        }
        runEngine(useDecisions: true, resetCorrections: false) { [self] in
            guard let base = model.baseScorePath else { return }
            if model.corrections.isEmpty {
                saveScore(base)
                return
            }
            let corrections = prefix + "-corrections.json"
            do {
                try writeCorrections(to: corrections)
            } catch {
                model.errorMessage = error.localizedDescription
                return
            }
            let out = prefix + "-final.musicxml"
            model.isBusy = true
            model.workflowStatus = "Applying corrections…"
            runEngineProcess([
                "-m", "copiadora.cli", "correct", base, corrections, "--out", out,
            ]) { [self] status, _, message in
                model.isBusy = false
                if status == 0 {
                    model.scorePath = out
                    saveScore(out)
                } else {
                    model.workflowStatus = "Export failed"
                    model.errorMessage = engineError("The corrections could not be applied.", message)
                }
            }
        }
    }

    private func saveScore(_ source: String) {
        let panel = NSSavePanel()
        panel.title = "Save MusicXML"
        panel.nameFieldStringValue = "score.musicxml"
        panel.allowedContentTypes = [.init(filenameExtension: "musicxml")!]
        panel.begin { [self] response in
            guard response == .OK, let url = panel.url else { return }
            do {
                if FileManager.default.fileExists(atPath: url.path) {
                    try FileManager.default.removeItem(at: url)
                }
                try FileManager.default.copyItem(at: URL(fileURLWithPath: source), to: url)
                DispatchQueue.main.async {
                    model.outputURL = url
                    model.workflowStatus = "Saved"
                }
            } catch {
                DispatchQueue.main.async { model.errorMessage = error.localizedDescription }
            }
        }
    }
}
