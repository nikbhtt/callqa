"""Agent scorecards and reports."""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from .scoring import CallScore


def agent_scorecards(scores: list[CallScore]) -> list[dict]:
    by_agent: dict[str, list[CallScore]] = defaultdict(list)
    for s in scores:
        by_agent[s.agent].append(s)
    cards = []
    for agent, rows in by_agent.items():
        missed = Counter(m for r in rows for m in r.missed)
        cards.append({
            "agent": agent,
            "calls": len(rows),
            "avg_score": round(sum(r.score for r in rows) / len(rows), 1),
            "pass": sum(r.status == "pass" for r in rows),
            "coach": sum(r.status == "coach" for r in rows),
            "fail": sum(r.status == "fail" for r in rows),
            "top_misses": [f"{k} ({v})" for k, v in missed.most_common(3)],
        })
    return sorted(cards, key=lambda c: (c["avg_score"], c["agent"]))


def item_miss_rates(scores: list[CallScore]) -> list[tuple[str, int, int]]:
    counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for s in scores:
        for r in s.results:
            if r.passed is not None:
                counts[r.item_id][1] += 1
                counts[r.item_id][0] += r.passed is False
    return sorted(((k, v[0], v[1]) for k, v in counts.items()), key=lambda x: -x[1] / x[2])


def to_markdown(scores: list[CallScore], labels: dict | None = None) -> str:
    out = ["# Call QA report", "",
           f"{len(scores)} calls scored: {sum(s.status == 'pass' for s in scores)} pass, "
           f"{sum(s.status == 'coach' for s in scores)} coach, {sum(s.status == 'fail' for s in scores)} fail "
           "(a fail means a critical item was missed).", "",
           "## Agents (lowest average first)", "",
           "| Agent | Calls | Avg score | Pass | Coach | Fail | Most missed |", "|---|---|---|---|---|---|---|"]
    for c in agent_scorecards(scores):
        out.append(f"| {c['agent']} | {c['calls']} | {c['avg_score']} | {c['pass']} | {c['coach']} | {c['fail']} | "
                   f"{', '.join(c['top_misses']) or '-'} |")
    out += ["", "## Checklist items (most missed first)", "", "| Item | Missed | Of |", "|---|---|---|"]
    for item, miss, n in item_miss_rates(scores):
        out.append(f"| {item} | {miss} | {n} |")
    fails = [s for s in scores if s.status == "fail"]
    if fails:
        out += ["", "## Failed calls", ""]
        for s in sorted(fails, key=lambda s: s.score):
            out.append(f"### {s.call_id} ({s.agent}, score {s.score})")
            for r in s.results:
                if r.passed is False:
                    quote = f' "{r.evidence.text}"' if r.evidence else ""
                    out.append(f"- **{r.item_id}**: {r.reason}{quote}")
            out.append("")
    if labels:
        out += ["", "## Agreement with human QA", "",
                f"Overall agreement {labels['overall_agreement']}% on {labels['pairs']} labelled checks.", "",
                "| Item | Agreement | Kappa | Auto pass, human fail | Auto fail, human pass |", "|---|---|---|---|---|"]
        for row in labels["items"]:
            out.append(f"| {row['item']} | {row['agreement']}% | {row['kappa']} | {row['false_pass']} | "
                       f"{row['false_fail']} |")
    return "\n".join(out).rstrip() + "\n"


def write_outputs(scores: list[CallScore], out_dir: str | Path, labels: dict | None = None) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "scores.json").write_text(json.dumps([s.to_dict() for s in scores], indent=2), encoding="utf-8")
    with open(out / "calls.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["call_id", "agent", "score", "status", "missed", "duration", "agent_talk_share", "needs_review"])
        for s in scores:
            w.writerow([s.call_id, s.agent, s.score, s.status, ";".join(s.missed), s.metrics["duration"],
                        s.metrics["agent_talk_share"], s.metrics["needs_review"]])
    with open(out / "agents.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, ["agent", "calls", "avg_score", "pass", "coach", "fail", "top_misses"])
        w.writeheader()
        for c in agent_scorecards(scores):
            w.writerow({**c, "top_misses": "; ".join(c["top_misses"])})
    (out / "report.md").write_text(to_markdown(scores, labels), encoding="utf-8")
    return out
