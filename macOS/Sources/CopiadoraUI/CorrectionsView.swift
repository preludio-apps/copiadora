import Foundation
import SwiftUI

public struct CorrectionsView: View {
    @ObservedObject var model: ReviewModel
    public var onSelect: (FlaggedMeasure) -> Void
    public var onApply: () -> Void

    private let durations: [Double] = [0, 0.125, 0.25, 0.5, 0.75, 1, 1.5, 2, 3, 4]

    public init(model: ReviewModel, onSelect: @escaping (FlaggedMeasure) -> Void, onApply: @escaping () -> Void) {
        self.model = model
        self.onSelect = onSelect
        self.onApply = onApply
    }

    public var body: some View {
        HStack(alignment: .top, spacing: 0) {
            VStack(alignment: .leading) {
                Text("Measures to check").font(.headline).padding(8)
                if model.isBusy {
                    ProgressView().controlSize(.small).padding(8)
                } else if model.flags.isEmpty {
                    Text("No measure lengths disagree with the time signature.")
                        .font(.caption).foregroundColor(.secondary).padding(8)
                }
                List(model.flags) { flag in
                    Button {
                        onSelect(flag)
                    } label: {
                        HStack {
                            Text("\(flag.part_name) · m.\(flag.measure)")
                            Spacer()
                            Text(String(format: "%.2g / %.2g", flag.beats, flag.expected))
                                .foregroundColor(.orange)
                                .font(.caption.monospacedDigit())
                        }
                    }
                    .buttonStyle(.plain)
                    .background(model.selectedFlag == flag ? Color.accentColor.opacity(0.15) : Color.clear)
                }
            }
            .frame(width: 280)
            Divider()
            VStack(alignment: .leading, spacing: 10) {
                if let flag = model.selectedFlag {
                    Text("\(flag.part_name) · measure \(flag.measure)").font(.headline)
                    List(model.selectedNotes) { note in
                        Button {
                            model.draftNote = note.note
                            model.draftPitch = note.pitch == "REST" ? "" : note.pitch
                            model.draftQuarters = note.quarters
                        } label: {
                            HStack {
                                Text("#\(note.note)").font(.caption.monospacedDigit()).frame(width: 40, alignment: .leading)
                                Text(note.pitch).frame(width: 60, alignment: .leading)
                                Text(String(format: "%.3g beats", note.quarters)).foregroundColor(.secondary)
                                Spacer()
                            }
                        }
                        .buttonStyle(.plain)
                        .background(model.draftNote == note.note ? Color.accentColor.opacity(0.15) : Color.clear)
                    }
                    .frame(minHeight: 160)
                    HStack {
                        TextField("Pitch, e.g. D#4 (blank = unchanged)", text: $model.draftPitch)
                            .textFieldStyle(.roundedBorder)
                        Picker("Length", selection: $model.draftQuarters) {
                            ForEach(durations, id: \.self) { value in
                                Text(value == 0 ? "Unchanged" : String(format: "%g beats", value)).tag(value)
                            }
                        }
                        .frame(width: 180)
                        Button("Add correction") { addCorrection(flag) }
                            .disabled(model.draftNote == nil || (model.draftPitch.isEmpty && model.draftQuarters == 0))
                    }
                } else {
                    Text("Choose a measure on the left to see its notes.")
                        .foregroundColor(.secondary)
                }
                Divider()
                Text("Corrections (\(model.corrections.count))").font(.headline)
                List {
                    ForEach(model.corrections) { correction in
                        HStack {
                            Text("\(correction.part) · m.\(correction.measure) · #\(correction.note)")
                                .font(.caption.monospacedDigit())
                            if let pitch = correction.pitch { Text("pitch \(pitch)") }
                            if let q = correction.quarters { Text(String(format: "length %g", q)) }
                            Spacer()
                            Button("Remove") {
                                model.corrections.removeAll { $0.id == correction.id }
                            }
                            .buttonStyle(.borderless)
                        }
                    }
                }
                .frame(minHeight: 80)
                Text("Corrections are only applied when you click Apply; handwritten ink still needs the ink review.")
                    .font(.caption2)
                    .foregroundColor(.secondary)
                HStack {
                    Spacer()
                    Button("Apply corrections") { onApply() }
                        .buttonStyle(.borderedProminent)
                        .disabled(model.corrections.isEmpty || model.isBusy)
                }
            }
            .padding(10)
            .frame(maxWidth: .infinity, alignment: .topLeading)
        }
    }

    private func addCorrection(_ flag: FlaggedMeasure) {
        guard let note = model.draftNote else { return }
        let trimmed = model.draftPitch.trimmingCharacters(in: .whitespaces)
        model.corrections.append(
            NoteCorrection(
                part: flag.part,
                measure: flag.measure,
                note: note,
                pitch: trimmed.isEmpty ? nil : trimmed,
                quarters: model.draftQuarters == 0 ? nil : model.draftQuarters
            )
        )
        model.draftNote = nil
        model.draftPitch = ""
        model.draftQuarters = 0
    }
}
