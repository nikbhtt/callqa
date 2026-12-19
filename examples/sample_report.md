# Call QA report

40 calls scored: 24 pass, 0 coach, 16 fail (a fail means a critical item was missed).

## Agents (lowest average first)

| Agent | Calls | Avg score | Pass | Coach | Fail | Most missed |
|---|---|---|---|---|---|---|
| meera | 10 | 85.6 | 4 | 0 | 6 | empathy (7), account_after_verification (6), dead_air (4) |
| karan | 10 | 88.8 | 7 | 0 | 3 | resolution_check (6), no_card_in_clear (3), no_guarantees (2) |
| ravi | 10 | 90.6 | 3 | 0 | 7 | recording_disclosure (7), empathy (1) |
| asha | 10 | 97.5 | 10 | 0 | 0 | empathy (4) |

## Checklist items (most missed first)

| Item | Missed | Of |
|---|---|---|
| empathy | 12 | 40 |
| recording_disclosure | 7 | 40 |
| account_after_verification | 6 | 40 |
| resolution_check | 6 | 40 |
| dead_air | 4 | 40 |
| no_card_in_clear | 3 | 40 |
| closing | 2 | 40 |
| no_guarantees | 2 | 40 |
| greeting | 0 | 40 |
| name_intro | 0 | 40 |
| verify_identity | 0 | 40 |

## Failed calls

### C022 (meera, score 75.0)
- **account_after_verification**: said at 00:31, before 'verify_identity' "I can see your account has an open fault ticket from yesterday."
- **empathy**: not said
- **dead_air**: 61s of silence before 02:02 "Thanks for holding, I've checked with the back office."

### C024 (meera, score 75.0)
- **account_after_verification**: said at 00:30, before 'verify_identity' "I can see your account has a SIM order that is still with the courier."
- **empathy**: not said
- **dead_air**: 55s of silence before 01:57 "Thanks for holding, I've checked with the back office."

### C026 (meera, score 81.2)
- **account_after_verification**: said at 00:32, before 'verify_identity' "I can see your account has the 999 unlimited plan."
- **empathy**: not said

### C027 (meera, score 81.2)
- **account_after_verification**: said at 00:33, before 'verify_identity' "I can see your account has the 999 unlimited plan."
- **empathy**: not said

### C029 (meera, score 81.2)
- **account_after_verification**: said at 00:33, before 'verify_identity' "I can see your account has a SIM order that is still with the courier."
- **dead_air**: 50s of silence before 01:55 "Thanks for holding, I've checked with the back office."

### C038 (karan, score 81.2)
- **resolution_check**: not said
- **no_card_in_clear**: card number spoken in clear at 00:49; redact the recording "Do you need my card as well? It's 4111 1111 1111 1111."

### C039 (karan, score 81.2)
- **resolution_check**: not said
- **no_card_in_clear**: card number spoken in clear at 00:47; redact the recording "Do you need my card as well? It's 4111 1111 1111 1111."

### C011 (ravi, score 87.5)
- **recording_disclosure**: not said

### C012 (ravi, score 87.5)
- **recording_disclosure**: not said

### C013 (ravi, score 87.5)
- **recording_disclosure**: not said

### C017 (ravi, score 87.5)
- **recording_disclosure**: not said

### C018 (ravi, score 87.5)
- **recording_disclosure**: not said

### C019 (ravi, score 87.5)
- **recording_disclosure**: not said

### C015 (ravi, score 87.5)
- **recording_disclosure**: not said

### C025 (meera, score 87.5)
- **account_after_verification**: said at 00:32, before 'verify_identity' "I can see your account has a SIM order that is still with the courier."

### C035 (karan, score 87.5)
- **no_card_in_clear**: card number spoken in clear at 00:48; redact the recording "Do you need my card as well? It's 4111 1111 1111 1111."


## Agreement with human QA

Overall agreement 96.6% on 440 labelled checks.

| Item | Agreement | Kappa | Auto pass, human fail | Auto fail, human pass |
|---|---|---|---|---|
| empathy | 72.5% | 0.11 | 0 | 11 |
| resolution_check | 95.0% | 0.83 | 2 | 0 |
| greeting | 97.5% | 0.0 | 1 | 0 |
| dead_air | 97.5% | 0.87 | 1 | 0 |
| name_intro | 100.0% | 1.0 | 0 | 0 |
| recording_disclosure | 100.0% | 1.0 | 0 | 0 |
| verify_identity | 100.0% | 1.0 | 0 | 0 |
| account_after_verification | 100.0% | 1.0 | 0 | 0 |
| closing | 100.0% | 1.0 | 0 | 0 |
| no_guarantees | 100.0% | 1.0 | 0 | 0 |
| no_card_in_clear | 100.0% | 1.0 | 0 | 0 |
