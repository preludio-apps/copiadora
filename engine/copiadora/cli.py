"""Command-line entry point for the Copiadora engine.

Engine command line: recognition, detection, benchmarking and benchmark asset
preparation. The desktop application lives in `macOS/`.
"""

from __future__ import annotations

import argparse
import json
import sys

import numpy as np
from pathlib import Path
from PIL import Image

from . import export, interpret, layout, symbols
from .benchmark import score_files
from .importing import render_page


def _cmd_score(args: argparse.Namespace) -> int:
    report = score_files(
        args.reference, args.result, flattened=args.flatten, notes_only=args.notes_only
    )
    if args.json:
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    else:
        print("reference: %s" % args.reference)
        print("result:    %s" % args.result)
        print()
        print(report.summary())
    return 0


def _cmd_staffs(args: argparse.Namespace) -> int:
    staves = (
        layout.detect_staves(
            args.document, page=args.page, scale=args.scale, coverage=args.coverage
        )
        if args.projection
        else layout.detect_staves_scan(args.document, page=args.page, scale=args.scale)
    )
    if args.json:
        print(
            __import__("json").dumps(
                {"page": args.page, "staves": [s.to_dict() for s in staves]}, indent=2
            )
        )
    else:
        print("%s  page %d" % (args.document, args.page + 1))
        print("staves: %d" % len(staves))
        for staff in staves:
            print(
                "  %2d  y %7.1f..%7.1f  spacing %5.2f  lines %s"
                % (
                    staff.index,
                    staff.top,
                    staff.bottom,
                    staff.spacing,
                    ", ".join("%.1f" % y for y in staff.lines),
                )
            )
    if args.annotate:
        layout.annotate(
            args.document, staves, args.annotate, page=args.page, scale=args.scale
        )
        print("annotated: %s" % args.annotate)
    return 0


def _cmd_recognise(args: argparse.Namespace) -> int:
    staves, detections = symbols.detect_page(
        args.document,
        page=args.page,
        scale=args.scale,
        clef=args.clef,
        fifths=args.key,
        robust=args.robust,
    )
    indices = [int(value) for value in args.staves.split(",")] if args.staves else list(range(len(staves)))
    if any(index < 0 or index >= len(staves) for index in indices):
        raise SystemExit("stave index out of range; page has %d staves" % len(staves))
    beats = 4.0 if str(args.beats) == "auto" else float(args.beats)
    if args.single:
        score = interpret.build_single_part_score(
            detections, indices, "Part 1", beats=beats
        )
    else:
        score = interpret.build_score(
            detections, indices, ["Part 1", "Part 2"], title=args.title, beats=beats
        )
    from .review import apply_decisions, load_decisions

    score, ink_report = apply_decisions(
        score, load_decisions(args.decisions), args.ink_threshold
    )
    score.title = args.title
    score.key_fifths = args.key
    for part in score.parts:
        part.transpose_fifths = args.transpose_fifths
        part.transpose_octave = args.transpose_octave
    export.write_musicxml(score, args.out)
    if args.review_report:
        with open(args.review_report, "w", encoding="utf-8") as handle:
            json.dump(ink_report, handle, indent=2)
    print("staves: %d  selected: %s" % (len(staves), indices))
    print("ink candidates: %d  decisions: %s" % (len(ink_report["candidates"]), ink_report["counts"] or "none"))
    for part in score.parts:
        notes = sum(len(measure.notes) for measure in part.measures)
        print("  %s: %d measures, %d notes" % (part.name, len(part.measures), notes))
    print("wrote %s" % args.out)
    print("limitations: treble clef assumed; no rests, accidentals, beams, ties or lyrics")
    return 0


def _cmd_recognise_model(args: argparse.Namespace) -> int:
    from . import detector, model_bridge

    gray = np.asarray(
        render_page(args.document, page=args.page, scale=args.scale).convert("L")
    )
    staves = layout.detect_staves_robust(gray, scale=1)
    spacing = float(np.median([staff.spacing for staff in staves])) if staves else None
    detections = detector.Detector().detect_page(gray, staff_space=spacing)
    if args.x_range:
        low, high = [float(value) for value in args.x_range.split(":")]
        detections = [
            item
            for item in detections
            if low <= (item.xyxy[0] + item.xyxy[2]) / 2.0 <= high
        ]
    if args.auto_parts:
        systems = layout.group_systems(staves)
        indices = systems[0] if systems else []
        single = len(indices) == 1
    else:
        indices = [int(value) for value in args.staves.split(",")] if args.staves else list(range(len(staves)))
        single = args.single
    key = (
        model_bridge.infer_key(detections)
        if str(args.key) == "auto"
        else int(args.key)
    )
    clef = (
        model_bridge.infer_clef(detections)
        if args.clef == "auto"
        else args.clef
    )
    meter = model_bridge.infer_meter(detections)
    beats_arg = None if str(args.beats) == "auto" else float(args.beats)
    if beats_arg is None and meter:
        time_beats, time_beat_type = float(meter[0]), int(meter[1])
        capacity = time_beats * 4.0 / time_beat_type
    elif beats_arg is None:
        time_beats, time_beat_type, capacity = 4.0, 4, 4.0
    else:
        time_beats, time_beat_type, capacity = float(beats_arg), 4, float(beats_arg)
    if single:
        score = interpret.build_single_part_score(
            model_bridge.to_detections(
                detections, staves, gray, clef, key, include_rests=args.rests
            ),
            indices,
            "Part 1",
            beats=capacity,
        )
    else:
        score = model_bridge.recognise_model(
            detections, staves, gray, indices, ["Part 1", "Part 2"],
            clef=clef, fifths=key, include_rests=args.rests, beats=capacity,
        )
    score.time_beats = time_beats
    score.time_beat_type = time_beat_type
    from .review import apply_decisions, load_decisions

    score, ink_report = apply_decisions(
        score, load_decisions(args.decisions), args.ink_threshold
    )
    ink_report.update(
        {
            "source": args.document,
            "page": args.page + 1,
            "page_width": gray.shape[1],
            "page_height": gray.shape[0],
            "staff_indices": indices,
        }
    )
    score.title = args.title
    score.key_fifths = key
    for part in score.parts:
        part.transpose_fifths = args.transpose_fifths
        part.transpose_octave = args.transpose_octave
    export.write_musicxml(score, args.out)
    if args.review_report:
        with open(args.review_report, "w", encoding="utf-8") as handle:
            json.dump(ink_report, handle, indent=2)
    if args.json:
        summary = {
            "staves": len(staves),
            "detections": len(detections),
            "selected": indices,
            "ink": ink_report["counts"],
            "parts": [
                {
                    "name": part.name,
                    "measures": len(part.measures),
                    "notes": sum(len(measure.notes) for measure in part.measures),
                }
                for part in score.parts
            ],
            "out": args.out,
        }
        print(json.dumps(summary, indent=2))
        return 0
    print("staves: %d  detections: %d  selected: %s" % (len(staves), len(detections), indices))
    print("ink candidates: %d  decisions: %s" % (len(ink_report["candidates"]), ink_report["counts"] or "none"))
    for part in score.parts:
        notes = sum(len(measure.notes) for measure in part.measures)
        print("  %s: %d measures, %d notes" % (part.name, len(part.measures), notes))
    print("wrote %s" % args.out)
    return 0


def _cmd_detect(args: argparse.Namespace) -> int:
    from . import detector

    gray = np.asarray(render_page(args.document, page=args.page, scale=args.scale).convert("L"))
    staff_space = args.staff_space
    if staff_space is None:
        from .layout import detect_staves_robust

        staves = detect_staves_robust(gray, scale=1)
        if staves:
            staff_space = float(np.median([staff.spacing for staff in staves]))
    from .ink import pencil_confidence

    detections = detector.Detector().detect_page(gray, staff_space=staff_space)
    notes = [item for item in detections if item.cls.startswith("note_")]
    pencil = [pencil_confidence(gray, item.xyxy) for item in detections]
    if args.json:
        records = []
        for item, score in zip(detections, pencil):
            record = item.to_dict()
            record["pencil"] = round(score, 2)
            records.append(record)
        print(json.dumps(records, indent=2))
    else:
        print("%s page %d" % (args.document, args.page + 1))
        print("detections: %d   note-like: %d   staff space: %s" % (
            len(detections), len(notes), "auto" if args.staff_space is None else args.staff_space
        ))
        flagged = [
            item
            for item, score in zip(detections, pencil)
            if item.cls.startswith("note_") and score >= 0.45
        ]
        print(
            "note detections flagged as possibly handwritten: %d/%d "
            "(flag only; no decision applied)" % (len(flagged), len(notes))
        )
        counts: dict = {}
        for item in detections:
            counts[item.cls] = counts.get(item.cls, 0) + 1
        for cls, count in sorted(counts.items(), key=lambda pair: -pair[1])[:15]:
            print("  %-28s %d" % (cls, count))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump([item.to_dict() for item in detections], handle, indent=2)
        print("wrote %s" % args.out)
    return 0


def _cmd_benchmark(args: argparse.Namespace) -> int:
    import tempfile

    from . import detector, model_bridge, review

    cases_path = Path(args.cases)
    base = cases_path.parent.parent

    def resolve(path: str) -> Path:
        candidate = Path(path)
        return candidate if candidate.is_absolute() else base / candidate

    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    results = {}
    for case in cases:
        name = case["name"]
        if not resolve(case["source"]).exists():
            results[name] = {"skipped": "source missing"}
            continue
        if case.get("whole_document"):
            from .document import recognise_document

            try:
                clef_map = case.get("clef_map")
                if case.get("digital"):
                    from .vector_pdf import score_from_pdf

                    score = score_from_pdf(
                        str(resolve(case["source"])),
                        beats=case["beats"],
                        fifths=None if case.get("key", 0) == "auto" else case.get("key", 0),
                    )
                    report = {"pages": [{"page": 1}], "parts": len(score.parts)}
                else:
                    score, report = recognise_document(
                        str(resolve(case["source"])),
                        beats=case["beats"],
                        fifths=case.get("key", 0),
                        clef_map=clef_map,
                    )
                with tempfile.TemporaryDirectory() as folder:
                    result_path = str(Path(folder) / "result.musicxml")
                    export.write_musicxml(score, result_path)
                    metrics = score_files(
                        str(resolve(case["reference"])),
                        result_path,
                        flattened=case.get("flatten", False),
                        notes_only=case.get("notes_only", False),
                    ).to_dict()["summary"]
                    from .benchmark import aligned_accuracy
                    from .musicxml import parse as parse_xml

                    metrics.update(
                        aligned_accuracy(
                            parse_xml(str(resolve(case["reference"]))),
                            parse_xml(result_path),
                        )
                    )
                results[name] = {
                    "metrics": metrics,
                    "pages": len(report["pages"]),
                    "parts": report["parts"],
                }
            except Exception as exc:  # noqa: BLE001
                results[name] = {"error": str(exc)}
            continue
        try:
            gray = np.asarray(
                render_page(str(resolve(case["source"])), page=case.get("page", 0), scale=case.get("scale", 3)).convert("L")
            )
            if case.get("staff_lines"):
                from .layout import Staff

                staves = [Staff(0, [float(value) for value in case["staff_lines"]])]
            else:
                staves = layout.detect_staves_robust(gray, scale=1)
            spacing = float(np.median([staff.spacing for staff in staves])) if staves else None
            detections = detector.Detector().detect_page(gray, staff_space=spacing)
            if case.get("passage"):
                low, high = [float(value) for value in case["passage"].split(":")]
                detections = [
                    item
                    for item in detections
                    if low <= (item.xyxy[0] + item.xyxy[2]) / 2.0 <= high
                ]
            key = (
                model_bridge.infer_key(detections)
                if str(case.get("key", 0)) == "auto"
                else int(case.get("key", 0))
            )
            clef = (
                model_bridge.infer_clef(detections)
                if case.get("clef", "G") == "auto"
                else case.get("clef", "G")
            )
            converted = model_bridge.to_detections(detections, staves, gray, clef, key)
            if case.get("auto_parts"):
                systems = layout.group_systems(staves)
                indices = systems[0] if systems else []
                single = len(indices) == 1
            else:
                indices = case["staves"]
                single = case.get("single", False)
            if single:
                score = interpret.build_single_part_score(
                    converted, indices, "Part 1", beats=case["beats"]
                )
            else:
                score = interpret.build_score(
                    converted, indices, ["Part 1", "Part 2"], beats=case["beats"]
                )
            score, ink = review.apply_decisions(
                score,
                review.load_decisions(str(resolve(case["decisions"])) if case.get("decisions") else None),
                case.get("ink_threshold", 0.45),
            )
            with tempfile.TemporaryDirectory() as folder:
                result_path = str(Path(folder) / "result.musicxml")
                export.write_musicxml(score, result_path)
                metrics = score_files(
                    str(resolve(case["reference"])), result_path, flattened=case.get("flatten", False),
                    notes_only=case.get("notes_only", False),
                ).to_dict()["summary"]
            results[name] = {
                "metrics": metrics,
                "ink": ink["counts"],
                "staves": len(staves),
                "detections": len(detections),
            }
        except Exception as exc:  # noqa: BLE001
            results[name] = {"error": str(exc)}

    output = json.dumps(results, indent=2)
    print(output)
    if args.out:
        Path(args.out).write_text(output + "\n", encoding="utf-8")
    if args.check:
        for case in cases:
            result = results.get(case["name"], {})
            accuracy = result.get("metrics", {}).get("note_accuracy", 0.0)
            if accuracy < case.get("min_note_accuracy", 0.0):
                print("FAIL %s: %.3f" % (case["name"], accuracy))
                return 1
        print("OK")
    return 0


def _cmd_prepare_control(args: argparse.Namespace) -> int:
    import os
    import subprocess

    import pypdfium2 as pdfium

    score = Path(args.score)
    pdf = Path(args.pdf)
    png = Path(args.png)
    mscore = os.environ.get(
        "MUSESCORE_CLI", "/Applications/MuseScore 4.app/Contents/MacOS/mscore"
    )
    if not Path(mscore).exists():
        raise SystemExit("MuseScore CLI not found: %s" % mscore)
    pdf.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([mscore, "-o", str(pdf), str(score)], check=True)
    document = pdfium.PdfDocument(str(pdf))
    image = document[0].render(scale=args.scale).to_pil()
    image.save(png)
    print("wrote %s (%dx)" % (png, args.scale))

    import cv2

    degraded_image = document[0].render(scale=args.degraded_scale).to_pil()
    gray = np.asarray(degraded_image.convert("L")).astype(np.float32)
    height, width = gray.shape
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), 1.5, 1.0)
    gray = cv2.warpAffine(gray, matrix, (width, height), borderValue=255)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    gray = np.clip(gray + np.random.default_rng(7).normal(0, 8, gray.shape), 0, 255)
    degraded = Path(args.degraded)
    degraded.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(gray.astype(np.uint8)).save(degraded)
    print("wrote %s (skew, blur, noise)" % degraded)
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    import importlib.util
    import os

    from .detector import MODEL_DIR

    checks = {
        "models": (MODEL_DIR / "copista-2m-trunk.onnx").exists()
        and (MODEL_DIR / "copista-meta.json").exists(),
        "musescore_cli": os.environ.get("MUSESCORE_CLI", "/Applications/MuseScore 4.app/Contents/MacOS/mscore") is not None,
        "onnxruntime": importlib.util.find_spec("onnxruntime") is not None,
        "opencv": importlib.util.find_spec("cv2") is not None,
        "pypdfium2": importlib.util.find_spec("pypdfium2") is not None,
        "pillow": importlib.util.find_spec("PIL") is not None,
        "numpy": importlib.util.find_spec("numpy") is not None,
    }
    mscore = os.environ.get("MUSESCORE_CLI", "/Applications/MuseScore 4.app/Contents/MacOS/mscore")
    checks["musescore_cli"] = Path(mscore).exists()
    for name, ok in checks.items():
        print("%-14s %s" % (name, "OK" if ok else "MISSING"))
    return 0 if all(checks.values()) else 1


def _cmd_convert(args: argparse.Namespace) -> int:
    import json

    from . import document, export, review

    score, report = document.recognise_document(
        args.document,
        beats=args.beats,
        clef=args.clef,
        fifths=args.key,
        decisions=review.load_decisions(args.decisions),
        pages=args.pages,
        ink_threshold=args.ink_threshold,
        clef_map=json.loads(args.clef_map) if args.clef_map else None,
    )
    export.write_musicxml(score, args.out)
    if args.review_report:
        import json as _json

        Path(args.review_report).write_text(_json.dumps(report, indent=2), encoding="utf-8")
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("pages: %d  parts: %d  notes: %d" % (
            len(report["pages"]), report["parts"], report["notes"]
        ))
        for page in report["pages"]:
            print("  page %d: staves %d" % (page["page"], page["staves"]))
        print("wrote %s" % args.out)
    return 0


def build_parser() -> argparse.ArgumentParser:
    from . import __version__

    parser = argparse.ArgumentParser(prog="copiadora")
    parser.add_argument("--version", action="version", version="copiadora " + __version__)
    sub = parser.add_subparsers(dest="command", required=True)

    score = sub.add_parser("score", help="compare an engine result with a reference transcription")
    score.add_argument("reference", help="ground-truth MusicXML")
    score.add_argument("result", help="MusicXML produced by the engine")
    score.add_argument("--json", action="store_true", help="emit machine-readable metrics")
    score.add_argument(
        "--flatten", action="store_true", help="compare notes in order, ignoring measure numbers"
    )
    score.add_argument(
        "--notes-only", action="store_true", help="ignore rests when comparing"
    )
    score.set_defaults(func=_cmd_score)

    staffs = sub.add_parser("staffs", help="detect staff lines in a PDF page or image")
    staffs.add_argument("document", help="PDF, PNG or JPEG")
    staffs.add_argument("--page", type=int, default=0, help="zero-based PDF page (default 0)")
    staffs.add_argument("--scale", type=float, default=3.0, help="PDF render scale (default 3)")
    staffs.add_argument(
        "--coverage",
        type=float,
        default=0.5,
        help="fraction of page width a staff line must span (default 0.5)",
    )
    staffs.add_argument(
        "--projection",
        action="store_true",
        help="use the older projection detector (clean digital pages only)",
    )
    staffs.add_argument("--annotate", help="save an image with detected lines drawn in red")
    staffs.add_argument("--json", action="store_true", help="emit machine-readable geometry")
    staffs.set_defaults(func=_cmd_staffs)

    recognise = sub.add_parser("recognise", help="recognise a passage into MusicXML")
    recognise.add_argument("document", help="PDF, PNG or JPEG")
    recognise.add_argument("--page", type=int, default=0, help="zero-based PDF page")
    recognise.add_argument("--scale", type=float, default=3.0)
    recognise.add_argument(
        "--clef", default="G", choices=["G", "F", "C"], help="clef of all staves (default G)"
    )
    recognise.add_argument(
        "--robust", action="store_true", help="use Hough-based staff detection for scans"
    )
    recognise.add_argument(
        "--staves",
        help="comma-separated staff indices, upper/lower pairs (default: all)",
    )
    recognise.add_argument("--title", default="")
    recognise.add_argument("--single", action="store_true", help="build a one-part score")
    recognise.add_argument("--beats", default="4", help="beats per measure, or auto")
    recognise.add_argument("--key", type=int, default=0, help="key signature fifths")
    recognise.add_argument("--decisions", help="JSON map of ink note id to decision")
    recognise.add_argument("--review-report", help="JSON path for pending ink candidates")
    recognise.add_argument("--ink-threshold", type=float, default=0.45)
    recognise.add_argument("--transpose-fifths", type=int, default=0)
    recognise.add_argument("--transpose-octave", type=int, default=0)
    recognise.add_argument("--out", required=True, help="output MusicXML path")
    recognise.set_defaults(func=_cmd_recognise)

    model_rec = sub.add_parser(
        "recognise-model", help="recognise a passage using the Copista ONNX detector"
    )
    model_rec.add_argument("document")
    model_rec.add_argument("--page", type=int, default=0)
    model_rec.add_argument("--scale", type=float, default=3.0)
    model_rec.add_argument("--clef", default="G", choices=["G", "F", "C", "auto"])
    model_rec.add_argument("--staves", help="comma-separated upper/lower staff indices")
    model_rec.add_argument("--title", default="")
    model_rec.add_argument("--single", action="store_true", help="build a one-part score")
    model_rec.add_argument("--auto-parts", action="store_true", help="use the first detected system")
    model_rec.add_argument("--beats", default="auto", help="beats per measure, or auto")
    model_rec.add_argument("--key", default="0", help="key fifths or auto")
    model_rec.add_argument(
        "--passage", "--x-range", dest="x_range",
        help="restrict detections to MIN:MAX horizontal pixels",
    )
    model_rec.add_argument("--decisions", help="JSON map of ink note id to decision")
    model_rec.add_argument("--review-report", help="JSON path for pending ink candidates")
    model_rec.add_argument("--ink-threshold", type=float, default=0.45)
    model_rec.add_argument("--rests", action="store_true", help="include detected rests")
    model_rec.add_argument("--json", action="store_true", help="emit a machine-readable summary")
    model_rec.add_argument("--transpose-fifths", type=int, default=0)
    model_rec.add_argument("--transpose-octave", type=int, default=0)
    model_rec.add_argument("--out", required=True)
    model_rec.set_defaults(func=_cmd_recognise_model)

    control = sub.add_parser(
        "prepare-control", help="engrave the control score and render its PNG"
    )
    control.add_argument(
        "--score",
        default=str(Path(__file__).parents[2] / "tests" / "scores" / "control_engraved.musicxml"),
    )
    control.add_argument(
        "--pdf",
        default=str(
            Path(__file__).parents[2] / "tests" / "source-pdfs" / "_render" / "control.pdf"
        ),
    )
    control.add_argument(
        "--png",
        default=str(
            Path(__file__).parents[2] / "tests" / "source-pdfs" / "_render" / "control_hi.png"
        ),
    )
    control.add_argument("--scale", type=float, default=5.0)
    control.add_argument("--degraded-scale", type=float, default=3.0)
    control.add_argument(
        "--degraded",
        default=str(
            Path(__file__).parents[2] / "tests" / "source-pdfs" / "_render" / "control_degraded.png"
        ),
    )
    control.set_defaults(func=_cmd_prepare_control)

    convert = sub.add_parser("convert", help="recognise a whole PDF into one MusicXML")
    convert.add_argument("document")
    convert.add_argument("--out", required=True)
    convert.add_argument("--beats", default="auto", help="beats per measure, or auto")
    convert.add_argument("--key", default="0", help="key fifths or auto")
    convert.add_argument("--clef", default="G", choices=["G", "F", "C", "auto"])
    convert.add_argument("--pages", help="e.g. 1-3 or 1,3")
    convert.add_argument("--decisions")
    convert.add_argument("--ink-threshold", type=float, default=0.45)
    convert.add_argument("--json", action="store_true")
    convert.add_argument("--review-report")
    convert.add_argument("--clef-map", help="JSON slot to clef/octave map")
    convert.set_defaults(func=_cmd_convert)

    flag = sub.add_parser("flag", help="list measures whose durations do not fill the time signature")
    flag.add_argument("musicxml")
    flag.set_defaults(func=_cmd_flag)

    notes = sub.add_parser("notes", help="list the notes of one measure, in correction order")
    notes.add_argument("musicxml")
    notes.add_argument("--part", type=int, required=True)
    notes.add_argument("--measure", type=int, required=True)
    notes.set_defaults(func=_cmd_notes)

    correct = sub.add_parser("correct", help="apply explicit note corrections to a MusicXML file")
    correct.add_argument("musicxml")
    correct.add_argument("corrections", help="JSON list or {\"corrections\": [...]}")
    correct.add_argument("--out", required=True)
    correct.set_defaults(func=_cmd_correct)

    doctor = sub.add_parser("doctor", help="check local model and tool availability")
    doctor.set_defaults(func=_cmd_doctor)

    bench = sub.add_parser("benchmark", help="run all configured benchmark cases")
    bench.add_argument("--cases", default=str(Path(__file__).with_name("benchmark_cases.json")))
    bench.add_argument("--out", help="write results JSON")
    bench.add_argument("--check", action="store_true", help="fail if a case falls below its threshold")
    bench.set_defaults(func=_cmd_benchmark)

    detect = sub.add_parser("detect", help="run the Copista ONNX symbol detector")
    detect.add_argument("document", help="PDF, PNG or JPEG")
    detect.add_argument("--page", type=int, default=0)
    detect.add_argument("--scale", type=float, default=3.0)
    detect.add_argument("--staff-space", type=float, help="staff line spacing in rendered pixels")
    detect.add_argument("--json", action="store_true", help="emit all detections as JSON")
    detect.add_argument("--out", help="save detections as JSON")
    detect.set_defaults(func=_cmd_detect)
    return parser


def _cmd_flag(args) -> int:
    from .correct import flag_measures

    print(json.dumps(flag_measures(args.musicxml), indent=2))
    return 0


def _cmd_notes(args) -> int:
    from .correct import list_measure_notes

    print(json.dumps(list_measure_notes(args.musicxml, args.part, args.measure), indent=2))
    return 0


def _cmd_correct(args) -> int:
    from .correct import apply_corrections, load_corrections

    result = apply_corrections(args.musicxml, load_corrections(args.corrections), args.out)
    print(json.dumps(result, indent=2))
    return 0 if not result["errors"] else 1


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
