import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples"))

from make_examples import main as make_examples  # noqa: E402
from callqa.calibrate import agreement, disagreements, kappa, read_labels  # noqa: E402
from callqa.checklist import Item, load_checklist  # noqa: E402
from callqa.cli import main as cli  # noqa: E402
from callqa.scoring import LLMJudge, evaluate, luhn_ok  # noqa: E402
from callqa.transcript import load_calls, parse_text  # noqa: E402

CHECKLIST = ROOT / "examples" / "checklist.json"


def call(text, call_id="T1"):
    return parse_text(text, call_id, agent="test")


def one(c, **item):
    item.setdefault("id", "x")
    item.setdefault("label", "x")
    return evaluate(c, [Item(**item)]).results[0]


GOOD = """# agent: asha
[00:00] Agent: Good morning, thank you for calling, my name is Asha.
[00:06] Agent: This call may be recorded for quality.
[00:12] Caller: My bill is wrong.
[00:15] Rep: I'm sorry to hear that. Can you confirm your date of birth?
[00:22] Customer: 1 January 1990.
[00:26] Agent: Thanks. I can see your account has a duplicate charge,
which I have now reversed.
[00:40] Agent: Is there anything else? Have a great day.
"""


def test_parse_text_headers_aliases_and_continuations():
    c = call(GOOD)
    assert c.agent == "asha" and len(c.turns) == 7
    assert [t.speaker for t in c.turns][:4] == ["agent", "agent", "customer", "agent"]
    assert c.turns[5].text.endswith("which I have now reversed.")
    assert c.turns[-1].t == 40.0
    with pytest.raises(ValueError, match="unknown speaker"):
        call("[00:01] Manager: hi")


def test_load_calls_mixed_formats_and_duplicate_ids(tmp_path):
    (tmp_path / "a.txt").write_text("# call_id: A1\n[00:00] Agent: hi\n")
    (tmp_path / "b.json").write_text(json.dumps([{"call_id": "B1", "agent": "z", "turns": [
        {"t": 0, "speaker": "agent", "text": "hello"}]}]))
    assert sorted(c.call_id for c in load_calls([tmp_path])) == ["A1", "B1"]
    (tmp_path / "c.txt").write_text("# call_id: A1\n[00:00] Agent: hi again\n")
    with pytest.raises(ValueError, match="duplicate call ids"):
        load_calls([tmp_path])


def test_checklist_validation():
    with pytest.raises(ValueError, match="unknown kind"):
        load_checklist([{"id": "a", "label": "a", "kind": "vibes"}])
    with pytest.raises(ValueError, match="needs patterns"):
        load_checklist([{"id": "a", "label": "a"}])
    with pytest.raises(ValueError, match="unknown item"):
        load_checklist([{"id": "a", "label": "a", "patterns": ["x"], "after": "nope"}])
    with pytest.raises(ValueError, match="duplicate"):
        load_checklist([{"id": "a", "label": "a", "patterns": ["x"]}] * 2)
    assert len(load_checklist(CHECKLIST)) == 12


def test_time_windows():
    c = call(GOOD)
    assert one(c, patterns=["recorded"], within_seconds=10).passed
    late = one(c, patterns=["recorded"], within_seconds=5)
    assert not late.passed and "00:06" in late.reason
    assert one(c, patterns=["anything else"], in_last_seconds=15).passed
    assert not one(c, patterns=["sorry"], in_last_seconds=15).passed


def test_after_means_not_before():
    items = [Item("verify", "v", patterns=["date of birth"]),
             Item("acct", "a", patterns=["your account"], after="verify")]
    assert evaluate(call(GOOD), items).results[1].passed
    early = call("[00:00] Agent: I can see your account is overdue.\n[00:10] Agent: What is your date of birth?\n"
                 "[00:20] Agent: Right, your account is overdue.")
    r = evaluate(early, items).results[1]
    assert not r.passed and "before 'verify'" in r.reason and r.evidence.index == 0
    r = evaluate(call("[00:00] Agent: your account is overdue."), items).results[1]
    assert not r.passed and "was not found" in r.reason


def test_card_numbers_need_a_valid_checksum():
    assert luhn_ok("4111 1111 1111 1111") and not luhn_ok("4111 1111 1111 1112")
    bad = call("[00:00] Customer: my card is 4111-1111-1111-1111")
    ok = call("[00:00] Customer: order 1234 5678 9012 3456, phone 9876543210")
    assert not one(bad, kind="card_number", speaker="any").passed
    assert one(ok, kind="card_number", speaker="any").passed


def test_prohibited_and_silence():
    c = call("[00:00] Agent: I guarantee a refund.\n[01:30] Agent: Sorry for the wait.")
    r = one(c, kind="prohibited", patterns=[r"\bguarantee"])
    assert not r.passed and r.evidence.index == 0
    s = one(c, kind="max_silence", seconds=30)
    assert not s.passed and "01:30" in s.reason
    assert one(call(GOOD), kind="max_silence", seconds=30).passed


def test_critical_miss_fails_the_call_regardless_of_score():
    items = [Item("a", "a", patterns=["thank you"], weight=9), Item("rec", "r", patterns=["nope"], critical=True)]
    s = evaluate(call(GOOD), items)
    assert s.score == 90.0 and s.status == "fail" and s.missed == ["rec"]
    items[1].critical = False
    assert evaluate(call(GOOD), items).status == "pass"
    assert evaluate(call(GOOD), items, pass_mark=95).status == "coach"


def test_llm_items_are_skipped_without_a_judge_and_quotes_are_verified():
    item = Item("ref", "r", kind="llm", question="Was a reference given?")
    c = call(GOOD)
    s = evaluate(c, [item, Item("g", "g", patterns=["thank you"])])
    assert s.results[0].passed is None and s.score == 100.0
    good = LLMJudge(lambda p: 'Sure: {"passed": true, "turn": 5, "quote": "now reversed"}')
    assert good(c, item).passed
    liar = LLMJudge(lambda p: '{"passed": true, "turn": 5, "quote": "reference CMP-1"}')
    r = liar(c, item)
    assert not r.passed and r.needs_review
    junk = LLMJudge(lambda p: "I think so!")
    assert junk(c, item).needs_review
    assert "5. [00:26] agent:" in LLMJudge.prompt(c, item)


def test_kappa_values():
    assert kappa([(True, True), (False, False)] * 5) == 1.0
    assert kappa([(True, False), (False, True)] * 5) == -1.0
    assert kappa([]) is None


@pytest.fixture(scope="module")
def ex(tmp_path_factory):
    d = tmp_path_factory.mktemp("ex")
    make_examples(d)
    return d


def test_examples_find_each_agents_habit(ex):
    scores = [evaluate(c, load_checklist(CHECKLIST)) for c in load_calls([ex / "calls"])]
    assert len(scores) == 40
    by = {a: [s for s in scores if s.agent == a] for a in ("asha", "ravi", "meera", "karan")}
    assert all(s.status != "fail" for s in by["asha"])
    assert sum("recording_disclosure" in s.missed for s in by["ravi"]) >= 5
    assert sum("account_after_verification" in s.missed for s in by["meera"]) >= 3
    assert any("no_card_in_clear" in s.missed for s in by["karan"])


def test_calibration_finds_the_empathy_blind_spot_and_a_fix(ex):
    labels = read_labels(ex / "human_labels.csv")
    items = load_checklist(CHECKLIST)
    calls = load_calls([ex / "calls"])
    before = agreement([evaluate(c, items) for c in calls], labels)
    assert before["items"][0]["item"] == "empathy" and before["items"][0]["false_fail"] >= 8
    rows = disagreements([evaluate(c, items) for c in calls], labels)
    assert any("frustrating" in r["evidence"] or r["item"] == "empathy" for r in rows)
    raw = json.loads(CHECKLIST.read_text())
    for it in raw["items"]:
        if it["id"] == "empathy":
            it["patterns"].append("must be (really )?frustrating")
    after = agreement([evaluate(c, load_checklist(raw)) for c in calls], labels)
    emp = {r["item"]: r for r in after["items"]}["empathy"]
    assert emp["agreement"] >= 95 and after["overall_agreement"] > before["overall_agreement"]


def test_cli_outputs_and_exit_code(ex, tmp_path, capsys):
    out = tmp_path / "out"
    args = ["score", str(ex / "calls"), "--checklist", str(CHECKLIST), "--out", str(out)]
    assert cli(args) == 0
    assert cli(args + ["--fail-on-critical", "--labels", str(ex / "human_labels.csv")]) == 1
    for f in ("report.md", "calls.csv", "agents.csv", "scores.json", "disagreements.csv"):
        assert (out / f).exists()
    assert "Agreement with human QA" in (out / "report.md").read_text()
    assert "agreement with human QA" in capsys.readouterr().out
