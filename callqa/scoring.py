"""Score one call against the checklist. Every verdict carries the turn that justifies it."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .checklist import Item
from .transcript import Call, Turn

DIGITS = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")


def mmss(t: float) -> str:
    t = int(t)
    return f"{t // 60:02d}:{t % 60:02d}"


@dataclass
class ItemResult:
    item_id: str
    passed: bool | None  # None = not scored (e.g. llm item without a judge)
    reason: str = ""
    evidence: Turn | None = None
    needs_review: bool = False

    def to_dict(self) -> dict:
        ev = None
        if self.evidence:
            ev = {"turn": self.evidence.index, "time": mmss(self.evidence.t), "speaker": self.evidence.speaker,
                  "text": self.evidence.text}
        return {"item": self.item_id, "passed": self.passed, "reason": self.reason, "evidence": ev,
                "needs_review": self.needs_review}


@dataclass
class CallScore:
    call_id: str
    agent: str
    score: float
    status: str  # pass / coach / fail
    results: list[ItemResult] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)

    @property
    def missed(self) -> list[str]:
        return [r.item_id for r in self.results if r.passed is False]

    def to_dict(self) -> dict:
        return {"call_id": self.call_id, "agent": self.agent, "score": self.score, "status": self.status,
                "missed": self.missed, "metrics": self.metrics, "results": [r.to_dict() for r in self.results]}


def luhn_ok(number: str) -> bool:
    digits = [int(c) for c in number if c.isdigit()]
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return 13 <= len(digits) <= 19 and total % 10 == 0


def _speaker_ok(item: Item, turn: Turn) -> bool:
    return item.speaker == "any" or turn.speaker == item.speaker


def _matches(item: Item, turn: Turn) -> bool:
    return _speaker_ok(item, turn) and any(r.search(turn.text) for r in item.regexes)


def _phrase(call: Call, item: Item, done: dict[str, ItemResult]) -> ItemResult:
    start = -1
    if item.after:
        ref = done[item.after]
        if ref.evidence is None:
            return ItemResult(item.id, False, f"cannot check order: '{item.after}' was not found")
        start = ref.evidence.index
    hits = [t for t in call.turns if _matches(item, t)]
    if not hits:
        return ItemResult(item.id, False, "not said")
    early = [t for t in hits if t.index <= start]
    if early:  # 'after' means after and never before, e.g. no account talk before verification
        return ItemResult(item.id, False, f"said at {mmss(early[0].t)}, before '{item.after}'", early[0])
    later = hits
    first = later[0]
    if item.within_seconds is not None and first.t > item.within_seconds:
        return ItemResult(item.id, False, f"said at {mmss(first.t)}, expected in the first {item.within_seconds:g}s",
                          first)
    if item.in_last_seconds is not None:
        cutoff = call.duration - item.in_last_seconds
        late = [t for t in later if t.t >= cutoff]
        if not late:
            return ItemResult(item.id, False, f"not said in the last {item.in_last_seconds:g}s", later[-1])
        first = late[-1]
    return ItemResult(item.id, True, f"said at {mmss(first.t)}", first)


def _prohibited(call: Call, item: Item) -> ItemResult:
    for t in call.turns:
        if _matches(item, t):
            return ItemResult(item.id, False, f"prohibited phrase at {mmss(t.t)}", t)
    return ItemResult(item.id, True, "not said")


def _card_number(call: Call, item: Item) -> ItemResult:
    for t in call.turns:
        if not _speaker_ok(item, t):
            continue
        for m in DIGITS.finditer(t.text):
            if luhn_ok(m.group()):
                return ItemResult(item.id, False, f"card number spoken in clear at {mmss(t.t)}; redact the recording",
                                  t)
    return ItemResult(item.id, True, "no card numbers in clear")


def _max_silence(call: Call, item: Item) -> ItemResult:
    worst, at = 0.0, None
    for a, b in zip(call.turns, call.turns[1:]):
        gap = b.t - (a.t + a.words / 2.5)  # ~150 words per minute
        if gap > worst:
            worst, at = gap, b
    if worst > item.seconds:
        return ItemResult(item.id, False, f"{worst:.0f}s of silence before {mmss(at.t)}", at)
    return ItemResult(item.id, True, f"longest silence {worst:.0f}s")


def evaluate(call: Call, items: list[Item], judge=None, pass_mark: float = 80.0) -> CallScore:
    done: dict[str, ItemResult] = {}
    pending = list(items)
    while pending:  # items with 'after' wait for the item they depend on
        progressed = False
        for item in list(pending):
            if item.after and item.after not in done:
                continue
            if item.kind == "phrase":
                done[item.id] = _phrase(call, item, done)
            elif item.kind == "prohibited":
                done[item.id] = _prohibited(call, item)
            elif item.kind == "card_number":
                done[item.id] = _card_number(call, item)
            elif item.kind == "max_silence":
                done[item.id] = _max_silence(call, item)
            elif item.kind == "llm":
                done[item.id] = judge(call, item) if judge else ItemResult(item.id, None, "no judge configured")
            pending.remove(item)
            progressed = True
        if not progressed:
            raise ValueError("circular 'after' references in checklist")
    results = [done[i.id] for i in items]
    weights = {i.id: i.weight for i in items}
    scored = [r for r in results if r.passed is not None]
    total = sum(weights[r.item_id] for r in scored)
    got = sum(weights[r.item_id] for r in scored if r.passed)
    score = round(100 * got / total, 1) if total else 0.0
    critical_miss = any(r.passed is False and i.critical for r, i in zip(results, items))
    status = "fail" if critical_miss else ("pass" if score >= pass_mark else "coach")
    agent_words = sum(t.words for t in call.turns if t.speaker == "agent")
    all_words = sum(t.words for t in call.turns) or 1
    metrics = {"duration": mmss(call.duration), "turns": len(call.turns),
               "agent_talk_share": round(agent_words / all_words, 2),
               "needs_review": sum(r.needs_review for r in results)}
    return CallScore(call.call_id, call.agent, score, status, results, metrics)


class LLMJudge:
    """Ask a model a yes/no question about the call, and only accept a 'yes' it can prove.

    `client` is any callable taking a prompt string and returning the model's text. The model must answer
    JSON {"passed": bool, "turn": int, "quote": str}. A 'yes' whose quote is not in that turn is not trusted:
    it is scored as a miss and flagged for human review.
    """

    def __init__(self, client):
        self.client = client

    @staticmethod
    def prompt(call: Call, item: Item) -> str:
        lines = "\n".join(f"{t.index}. [{mmss(t.t)}] {t.speaker}: {t.text}" for t in call.turns)
        return ("You are a QA reviewer for support calls. Answer only with JSON "
                '{"passed": true|false, "turn": <turn number or null>, "quote": "<exact words from that turn>"}.\n'
                f"Question: {item.question}\n\nTranscript:\n{lines}\n")

    def __call__(self, call: Call, item: Item) -> ItemResult:
        raw = self.client(self.prompt(call, item))
        try:
            ans = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
            passed = bool(ans["passed"])
        except (ValueError, KeyError, TypeError):
            return ItemResult(item.id, False, "model answer was not valid JSON", needs_review=True)
        if not passed:
            return ItemResult(item.id, False, "model: not met")
        turn_no, quote = ans.get("turn"), " ".join(str(ans.get("quote", "")).lower().split())
        if not isinstance(turn_no, int) or not 0 <= turn_no < len(call.turns) or not quote:
            return ItemResult(item.id, False, "model said yes without valid evidence", needs_review=True)
        turn = call.turns[turn_no]
        if quote not in " ".join(turn.text.lower().split()):
            return ItemResult(item.id, False, "model quote not found in the transcript", turn, needs_review=True)
        return ItemResult(item.id, True, f"model: met at {mmss(turn.t)}", turn)
