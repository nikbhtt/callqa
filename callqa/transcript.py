"""Load call transcripts from JSON or plain text ("[mm:ss] Agent: text")."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

LINE = re.compile(r"^\[(?:(\d+):)?(\d{1,2}):(\d{2})\]\s*([A-Za-z ]+?)\s*:\s*(.*)$")
SPEAKERS = {"agent": "agent", "rep": "agent", "advisor": "agent", "customer": "customer", "caller": "customer",
            "client": "customer"}


@dataclass(frozen=True)
class Turn:
    index: int
    t: float  # seconds from call start
    speaker: str  # "agent" or "customer"
    text: str

    @property
    def words(self) -> int:
        return len(self.text.split())


@dataclass
class Call:
    call_id: str
    agent: str
    turns: list[Turn]
    meta: dict = field(default_factory=dict)

    @property
    def duration(self) -> float:
        if not self.turns:
            return 0.0
        last = self.turns[-1]
        return last.t + last.words / 2.5


def _speaker(raw: str) -> str:
    key = raw.strip().lower()
    if key not in SPEAKERS:
        raise ValueError(f"unknown speaker {raw!r}; use Agent or Customer")
    return SPEAKERS[key]


def parse_text(text: str, call_id: str, agent: str = "unknown") -> Call:
    turns: list[Turn] = []
    header: dict = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):  # "# agent: priya" style headers
            k, _, v = line[1:].partition(":")
            header[k.strip().lower()] = v.strip()
            continue
        m = LINE.match(line)
        if not m:
            if turns:  # continuation of the previous turn
                prev = turns[-1]
                turns[-1] = Turn(prev.index, prev.t, prev.speaker, prev.text + " " + line)
                continue
            raise ValueError(f"{call_id}: cannot parse line {line!r}")
        h, mnt, s, who, said = m.groups()
        t = int(h or 0) * 3600 + int(mnt) * 60 + int(s)
        turns.append(Turn(len(turns), float(t), _speaker(who), said.strip()))
    return Call(header.get("call_id", call_id), header.get("agent", agent), turns, header)


def from_dict(d: dict) -> Call:
    turns = [Turn(i, float(x["t"]), _speaker(x["speaker"]), x["text"]) for i, x in enumerate(d["turns"])]
    meta = {k: v for k, v in d.items() if k not in {"call_id", "agent", "turns"}}
    return Call(str(d["call_id"]), d.get("agent", "unknown"), turns, meta)


def load_calls(paths) -> list[Call]:
    calls: list[Call] = []
    for p in map(Path, paths):
        files = sorted(x for x in p.rglob("*") if x.is_file()) if p.is_dir() else [p]
        for f in files:
            if f.suffix == ".json":
                data = json.loads(f.read_text(encoding="utf-8"))
                calls.extend(from_dict(d) for d in (data if isinstance(data, list) else [data]))
            elif f.suffix == ".txt":
                calls.append(parse_text(f.read_text(encoding="utf-8"), f.stem))
    ids = [c.call_id for c in calls]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ValueError(f"duplicate call ids: {sorted(dupes)}")
    return calls
