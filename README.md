# callqa

Score support call transcripts against your QA checklist, with the quote behind every verdict, and measure
how far the scorer agrees with your human QA team before anyone relies on it.

[![CI](https://github.com/nikbhtt/callqa/actions/workflows/ci.yml/badge.svg)](https://github.com/nikbhtt/callqa/actions/workflows/ci.yml)

Most support teams can only QA 2 to 5% of calls by hand, so compliance misses (no recording notice, account
details given before the caller is verified, a card number read out on a recorded line) go unnoticed until a
complaint or an audit. Speech-to-text is cheap now; what is missing is a checker you can trust. `callqa` reads
transcripts, applies a checklist you write in JSON, and gives every call a score, a pass / coach / fail status
and the exact turn that justifies each verdict. Then it compares itself with a sample your QA team already
labelled, so you can see which rules to fix before you use it on every call.

Standard library only. Runs offline. An optional LLM judge handles the questions rules cannot, and it is only
believed when it quotes the transcript.

## What a checklist can check

| Kind | Example | How it is checked |
|---|---|---|
| `phrase` | greeting in the first 20 s, recording notice in the first 60 s, "anything else" in the last 90 s | regex patterns, speaker, time window |
| `phrase` + `after` | account details only after identity verification | fails if the phrase appears before the other item's evidence |
| `prohibited` | "I guarantee", "you will definitely be refunded" | any match fails |
| `card_number` | a card number spoken on the recording | 13 to 19 digit runs that pass the Luhn checksum, so order IDs and phone numbers don't trigger it |
| `max_silence` | no dead air over 30 s | gaps between turns, allowing for speaking time |
| `llm` | "If the caller complained, did the agent give a reference number?" | your model via a callable; a "yes" must quote a real turn or it is flagged for review |

Items have a `weight`, and `critical: true` items fail the call whatever the score (recording notice,
verification, card numbers). See [examples/checklist.json](examples/checklist.json).

## Quick start

```bash
pip install git+https://github.com/nikbhtt/callqa
python examples/make_examples.py     # 40 synthetic calls for a made-up telecom, 4 agents, plus human QA labels
callqa score examples/calls --checklist examples/checklist.json --labels examples/human_labels.csv --out qa-out
```

```
40 calls: 24 pass, 0 coach, 16 fail
  meera      avg  85.6  fail 6  misses: empathy (7), account_after_verification (6), dead_air (4)
  karan      avg  88.8  fail 3  misses: resolution_check (6), no_card_in_clear (3), no_guarantees (2)
  ravi       avg  90.6  fail 7  misses: recording_disclosure (7), empathy (1)
  asha       avg  97.5  fail 0  misses: empathy (4)
agreement with human QA: 96.6% on 440 checks (15 disagreements in disagreements.csv)
```

Each synthetic agent has a habit (Ravi skips the recording notice, Meera talks about the account before
verifying and leaves long holds, Karan over-promises and forgets to close), and the scorer finds each one.
`qa-out/` gets `report.md` (agent table, most-missed items, every failed call with quotes, agreement table),
`calls.csv`, `agents.csv`, `scores.json` and `disagreements.csv`.

## Calibrating against your QA team

The agreement table is the point of the tool. On the example data it shows one weak rule straight away:

| Item | Agreement | Kappa | Auto pass, human fail | Auto fail, human pass |
|---|---|---|---|---|
| empathy | 72.5% | 0.11 | 0 | 11 |
| resolution_check | 95.0% | 0.83 | 2 | 0 |

The empathy patterns miss "that must be really frustrating", which human raters count as empathy. Adding that
one pattern lifts empathy to 100% and overall agreement from 96.6% to 99.1%; the few remaining disagreements
are rater slips, and `disagreements.csv` lists each one with the evidence so a reviewer can settle it.
Do this with 50 to 100 calls your team has already scored before trusting the scorer on the rest.

## Transcript formats

Plain text, as most transcription tools export it (`Agent`/`Rep`/`Advisor` and `Customer`/`Caller`/`Client`
are recognised; unknown speakers are an error, not a guess):

```
# call_id: C001
# agent: asha
[00:00] Agent: Thank you for calling Northwind Telecom, my name is Asha.
[00:10] Agent: Before we start, please note this call may be recorded for quality and training.
[00:17] Customer: My internet has been down since yesterday.
```

or JSON: `{"call_id": "...", "agent": "...", "turns": [{"t": 0, "speaker": "agent", "text": "..."}]}`
(one object or a list).

## Using an LLM judge

```python
from callqa.checklist import load_checklist
from callqa.scoring import LLMJudge, evaluate
from callqa.transcript import load_calls

def ask(prompt: str) -> str:          # wrap any model: OpenAI, Azure OpenAI, a local model...
    return my_client.complete(prompt)

judge = LLMJudge(ask)
scores = [evaluate(c, load_checklist("checklist.json"), judge=judge) for c in load_calls(["calls/"])]
```

The model must answer `{"passed": true, "turn": 7, "quote": "..."}`. A "yes" whose quote is not in that turn,
or an answer that is not JSON, is scored as a miss and marked `needs_review`. Without a judge, `llm` items are
left out of the score instead of guessed.

## Limits

* Rules match words, not meaning: calibrate before use, as above.
* Silence is estimated from turn start times at about 150 words a minute.
* The example calls and labels are synthetic.

## Development

```bash
pip install -e ".[dev]"
pytest -q        # 13 tests
```

MIT licence.
