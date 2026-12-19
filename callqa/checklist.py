"""QA checklist: what a good call must (and must not) contain."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

KINDS = {"phrase", "prohibited", "card_number", "max_silence", "llm"}


@dataclass
class Item:
    id: str
    label: str
    kind: str = "phrase"
    speaker: str = "agent"
    patterns: list[str] = field(default_factory=list)
    within_seconds: float | None = None  # must happen in the first N seconds
    in_last_seconds: float | None = None  # must happen in the last N seconds
    after: str | None = None  # must come after the evidence of another item
    seconds: float = 30.0  # for max_silence
    weight: float = 1.0
    critical: bool = False  # missing it fails the call
    question: str = ""  # for llm items

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"item {self.id}: unknown kind {self.kind!r}")
        if self.kind in {"phrase", "prohibited"} and not self.patterns:
            raise ValueError(f"item {self.id}: needs patterns")
        if self.kind == "llm" and not self.question:
            raise ValueError(f"item {self.id}: llm items need a question")
        self.regexes = [re.compile(p, re.I) for p in self.patterns]


def load_checklist(source) -> list[Item]:
    data = source if isinstance(source, (list, dict)) else json.loads(Path(source).read_text(encoding="utf-8"))
    raw = data["items"] if isinstance(data, dict) else data
    items = [Item(**x) for x in raw]
    ids = [i.id for i in items]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate item ids in checklist")
    for i in items:
        if i.after and i.after not in ids:
            raise ValueError(f"item {i.id}: 'after' refers to unknown item {i.after}")
    return items
