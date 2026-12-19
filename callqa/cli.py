"""callqa score TRANSCRIPTS --checklist checklist.json [--labels human.csv] [--out out/]"""
from __future__ import annotations

import argparse
import csv

from . import __version__
from .calibrate import agreement, disagreements, read_labels
from .checklist import load_checklist
from .report import agent_scorecards, write_outputs
from .scoring import evaluate
from .transcript import load_calls


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="callqa", description="Score support call transcripts against a QA checklist.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("score", help="score transcripts (.json or .txt files, or folders)")
    s.add_argument("paths", nargs="+")
    s.add_argument("--checklist", required=True)
    s.add_argument("--labels", help="CSV of human QA verdicts (call_id,item,passed) to measure agreement")
    s.add_argument("--out", default="qa-out")
    s.add_argument("--pass-mark", type=float, default=80.0)
    s.add_argument("--fail-on-critical", action="store_true", help="exit 1 if any call misses a critical item")
    a = p.parse_args(argv)

    items = load_checklist(a.checklist)
    calls = load_calls(a.paths)
    scores = [evaluate(c, items, pass_mark=a.pass_mark) for c in calls]
    human = read_labels(a.labels) if a.labels else None
    labels = agreement(scores, human) if human else None
    out = write_outputs(scores, a.out, labels)
    if human:
        rows = disagreements(scores, human)
        with open(out / "disagreements.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, ["call_id", "agent", "item", "auto", "human", "auto_reason", "evidence"])
            w.writeheader()
            w.writerows(rows)
    n_fail = sum(s.status == "fail" for s in scores)
    print(f"{len(scores)} calls: {sum(s.status == 'pass' for s in scores)} pass, "
          f"{sum(s.status == 'coach' for s in scores)} coach, {n_fail} fail")
    for c in agent_scorecards(scores):
        print(f"  {c['agent']:<10} avg {c['avg_score']:>5}  fail {c['fail']}  misses: {', '.join(c['top_misses']) or '-'}")
    if labels:
        print(f"agreement with human QA: {labels['overall_agreement']}% on {labels['pairs']} checks "
              f"({len(rows)} disagreements in disagreements.csv)")
    print(f"wrote {out}/report.md, calls.csv, agents.csv, scores.json")
    return 1 if a.fail_on_critical and n_fail else 0
