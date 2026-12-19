"""Generate synthetic support calls for a made-up telecom ("Northwind Telecom") plus human QA labels.

Each agent has habits (one skips the recording notice, one talks about the account before verifying,
one forgets to close and over-promises). The human labels come from what was actually injected, with a
little rater noise, so the calibration report has something real to measure.
Run: python examples/make_examples.py
"""
from __future__ import annotations

import csv
import json
import random
from pathlib import Path

AGENTS = {
    "asha": {},
    "ravi": {"no_recording": 0.6, "no_empathy": 0.3},
    "meera": {"account_first": 0.4, "dead_air": 0.5, "soft_empathy": 0.6},
    "karan": {"no_resolution_check": 0.5, "no_closing": 0.5, "guarantee": 0.4, "card": 0.3},
}
ISSUES = [
    ("billing", "I was charged twice for my broadband bill this month.", "two charges of 799 rupees this month",
     "I've reversed the duplicate charge. The refund should reach you in 5 to 7 working days."),
    ("delay", "My new SIM was supposed to arrive on Monday and it still hasn't come.", "a SIM order that is still with the courier",
     "I've escalated the delivery; you should get an SMS with the new date within 24 hours."),
    ("plan", "I want to move to a cheaper plan, the data is more than I use.", "the 999 unlimited plan",
     "I've moved you to the 599 plan from your next billing date."),
    ("outage", "My internet has been down since yesterday and nobody has fixed it.", "an open fault ticket from yesterday",
     "An engineer visit is booked for tomorrow between 10 and 1."),
]


def build_call(i: int, agent: str, rng: random.Random):
    habits = AGENTS[agent]
    hit = {k: rng.random() < p for k, p in habits.items()}
    if agent == "asha":
        hit["soft_empathy"] = rng.random() < 0.3
    kind, problem, account, fix = rng.choice(ISSUES)
    complaint = kind in {"billing", "outage"}
    gives_ref = complaint and rng.random() < 0.7
    lines: list[tuple[str, str, float]] = []  # speaker, text, extra pause before

    def say(who, text, pause=None):
        lines.append((who, text, rng.uniform(1, 4) if pause is None else pause))

    name = agent.capitalize()
    say("Agent", f"Thank you for calling Northwind Telecom, my name is {name}. How can I help you today?", 0)
    if not hit.get("no_recording"):
        say("Agent", "Before we start, please note this call may be recorded for quality and training.")
    say("Customer", problem)
    if not hit.get("no_empathy"):
        say("Agent", "That must be really frustrating, let me sort it out." if hit.get("soft_empathy")
            else "I'm sorry to hear that, let me look into it right away.")
    if hit.get("account_first"):
        say("Agent", f"I can see your account has {account}.")
    say("Agent", "Can you confirm your date of birth and the last four digits of your registered mobile number?")
    say("Customer", "It's the 12th of March 1990, and the last four digits are 4417.")
    if hit.get("card"):
        say("Customer", "Do you need my card as well? It's 4111 1111 1111 1111.")
        say("Agent", "No need, please don't share card details on the call.")
    say("Agent", f"Thank you. I can see your account has {account}.")
    if hit.get("dead_air"):
        say("Agent", "Thanks for holding, I've checked with the back office.", rng.uniform(40, 70))
    say("Agent", ("I guarantee you will definitely be refunded by Friday. " if hit.get("guarantee") else "") + fix)
    if complaint:
        say("Customer", "This is the second time this has happened, I want to make a complaint.")
        say("Agent", "I've registered your complaint, the reference number is CMP-" + str(48000 + i) + "."
            if gives_ref else "Okay, I've noted that down.")
    if not hit.get("no_resolution_check"):
        say("Agent", "Is there anything else I can help you with today?")
    say("Customer", "No, that's all, thanks.")
    if not hit.get("no_closing"):
        say("Agent", "Thank you for calling Northwind, have a great day.")

    t, turns = 0.0, []
    for who, text, pause in lines:
        t += pause
        turns.append((round(t), who, text))
        t += len(text.split()) / 2.5
    truth = {
        "greeting": True, "name_intro": True,
        "recording_disclosure": not hit.get("no_recording"),
        "verify_identity": True,
        "account_after_verification": not hit.get("account_first"),
        "empathy": not hit.get("no_empathy"),  # a human counts "that must be frustrating" as empathy
        "resolution_check": not hit.get("no_resolution_check"),
        "closing": not hit.get("no_closing"),
        "no_guarantees": not hit.get("guarantee"),
        "no_card_in_clear": not hit.get("card"),
        "dead_air": not hit.get("dead_air"),
        "complaint_reference": (not complaint) or gives_ref,
    }
    return turns, truth


def main(dest: str | Path = Path(__file__).parent, n_per_agent: int = 10, seed: int = 11) -> None:
    dest = Path(dest)
    rng = random.Random(seed)
    calls_dir = dest / "calls"
    calls_dir.mkdir(parents=True, exist_ok=True)
    json_calls, labels = [], []
    i = 0
    for agent in AGENTS:
        for _ in range(n_per_agent):
            i += 1
            call_id = f"C{i:03d}"
            turns, truth = build_call(i, agent, rng)
            if i % 5 == 0:  # some calls come as JSON from the dialler, the rest as text exports
                json_calls.append({"call_id": call_id, "agent": agent,
                                   "turns": [{"t": t, "speaker": w.lower(), "text": x} for t, w, x in turns]})
            else:
                body = [f"# call_id: {call_id}", f"# agent: {agent}"]
                body += [f"[{t // 60:02d}:{t % 60:02d}] {w}: {x}" for t, w, x in turns]
                (calls_dir / f"{call_id}.txt").write_text("\n".join(body) + "\n", encoding="utf-8")
            for item, ok in truth.items():
                if rng.random() < 0.015:  # human raters make the odd mistake too
                    ok = not ok
                labels.append((call_id, item, int(ok)))
    (calls_dir / "dialler_export.json").write_text(json.dumps(json_calls, indent=1), encoding="utf-8")
    with open(dest / "human_labels.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["call_id", "item", "passed"])
        w.writerows(labels)


if __name__ == "__main__":
    main()
