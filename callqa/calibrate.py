"""Compare automatic verdicts with a human QA team's labels before trusting the scorer."""
from __future__ import annotations

import csv
from collections import defaultdict

from .scoring import CallScore

TRUE = {"1", "true", "yes", "y", "pass", "met"}
FALSE = {"0", "false", "no", "n", "fail", "missed"}


def read_labels(path) -> dict[tuple[str, str], bool]:
    labels = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            v = row["passed"].strip().lower()
            if v not in TRUE | FALSE:
                raise ValueError(f"bad label {row['passed']!r} for {row['call_id']}/{row['item']}")
            labels[(row["call_id"].strip(), row["item"].strip())] = v in TRUE
    return labels


def kappa(pairs: list[tuple[bool, bool]]) -> float | None:
    n = len(pairs)
    if not n:
        return None
    po = sum(a == b for a, b in pairs) / n
    pa, pb = sum(a for a, _ in pairs) / n, sum(b for _, b in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    if pe == 1:
        return 1.0 if po == 1 else 0.0
    return round((po - pe) / (1 - pe), 2)


def agreement(scores: list[CallScore], labels: dict[tuple[str, str], bool]) -> dict:
    per_item: dict[str, list[tuple[bool, bool]]] = defaultdict(list)
    for s in scores:
        for r in s.results:
            human = labels.get((s.call_id, r.item_id))
            if human is not None and r.passed is not None:
                per_item[r.item_id].append((r.passed, human))
    items = []
    for item, pairs in per_item.items():
        items.append({"item": item, "n": len(pairs),
                      "agreement": round(100 * sum(a == b for a, b in pairs) / len(pairs), 1),
                      "kappa": kappa(pairs),
                      "false_pass": sum(a and not b for a, b in pairs),
                      "false_fail": sum(b and not a for a, b in pairs)})
    items.sort(key=lambda x: x["agreement"])
    allpairs = [p for v in per_item.values() for p in v]
    overall = round(100 * sum(a == b for a, b in allpairs) / len(allpairs), 1) if allpairs else 0.0
    return {"pairs": len(allpairs), "overall_agreement": overall, "items": items}


def disagreements(scores: list[CallScore], labels: dict[tuple[str, str], bool]) -> list[dict]:
    """Every check where the scorer and the human differ, with the evidence, for a reviewer to settle."""
    rows = []
    for s in scores:
        for r in s.results:
            human = labels.get((s.call_id, r.item_id))
            if human is not None and r.passed is not None and human != r.passed:
                rows.append({"call_id": s.call_id, "agent": s.agent, "item": r.item_id,
                             "auto": "pass" if r.passed else "fail", "human": "pass" if human else "fail",
                             "auto_reason": r.reason, "evidence": r.evidence.text if r.evidence else ""})
    return rows
