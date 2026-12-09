"""Command-line entry point for the Copiadora engine.

Phase 1 only exposes the benchmark scorer. Recognition subcommands are added as
the pipeline stages appear; empty stubs are deliberately not provided.
"""

from __future__ import annotations

import argparse
import json
import sys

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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="copiadora")
    sub = parser.add_subparsers(dest="command", required=True)

    score = sub.add_parser("score", help="compare an engine result with a reference transcription")
    score.add_argument("reference", help="ground-truth MusicXML")
    score.add_argument("result", help="MusicXML produced by the engine")
    score.add_argument("--json", action="store_true", help="emit machine-readable metrics")
    score.set_defaults(func=_cmd_score)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
