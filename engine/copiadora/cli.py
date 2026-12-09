"""Command-line entry point for the Copiadora engine.

Phase 1 only exposes the benchmark scorer. Recognition subcommands are added as
the pipeline stages appear; empty stubs are deliberately not provided.
"""

from __future__ import annotations

import argparse
import json
import sys

from . import layout
from .benchmark import score_files


def _cmd_score(args: argparse.Namespace) -> int:
    report = score_files(args.reference, args.result)
    if args.json:
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    else:
        print("reference: %s" % args.reference)
        print("result:    %s" % args.result)
        print()
        print(report.summary())
    return 0


def _cmd_staffs(args: argparse.Namespace) -> int:
    staves = layout.detect_staves(
        args.document, page=args.page, scale=args.scale, coverage=args.coverage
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="copiadora")
    sub = parser.add_subparsers(dest="command", required=True)

    score = sub.add_parser("score", help="compare an engine result with a reference transcription")
    score.add_argument("reference", help="ground-truth MusicXML")
    score.add_argument("result", help="MusicXML produced by the engine")
    score.add_argument("--json", action="store_true", help="emit machine-readable metrics")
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
    staffs.add_argument("--annotate", help="save an image with detected lines drawn in red")
    staffs.add_argument("--json", action="store_true", help="emit machine-readable geometry")
    staffs.set_defaults(func=_cmd_staffs)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
