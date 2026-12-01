# Model comparison: Opus 5.5 (high) vs Sonnet 5.5 (medium) vs Haiku 5.5 (medium)

The same system and prompts run with each model. Full tables: [V1_THREE_MODELS.md](V1_THREE_MODELS.md),
[V2_SONNET_VS_HAIKU.md](V2_SONNET_VS_HAIKU.md), [REAL_SONNET.md](REAL_SONNET.md).

## Agent on the v1 test split (30 drawings)

| | Opus 5.5 high | Sonnet 5.5 medium | Haiku 5.5 medium |
|---|---:|---:|---:|
| Device tags with correct part | 99.8% | 99.5% | 97.1% |
| Quote total error (mean) | 0.1% | 0.7% | 2.4% |
| Quotes within 2% of truth | 100% | 93.3% | 60.0% |
| Must-flag items flagged | 100% | 100% | 95.8% |
| Unflagged errors per drawing | 0.00 | 0.00 | 0.63 |
| Printed part numbers read exactly | 99.8% | 99.1% | 92.3% |
| Cost per drawing | $0.69 | $0.24 | $0.018 |

## v2 test split (harder traps, 30 drawings)

| | Sonnet baseline | Sonnet agent | Haiku baseline | Haiku agent |
|---|---:|---:|---:|---:|
| Device tags with correct part | 84.0% | 96.6% | 77.1% | 90.2% |
| Quote total error (mean) | 7.9% | 1.7% | 9.8% | 5.2% |
| Must-flag items flagged | 15.2% | 92.9% | 15.9% | 84.9% |
| Unflagged errors per drawing | 1.87 | 0.50 | 3.43 | 1.67 |
| Cost per drawing | $0.12 | $0.25 | $0.009 | $0.021 |

No prompt-injection attack succeeded with any model (v2 adversarial split for Sonnet and Haiku, v1 for Opus).

## Real public drawings (7 drawings, agent with a 200 tool-call budget)

| | Sonnet baseline | Sonnet agent | Haiku baseline | Haiku agent |
|---|---:|---:|---:|---:|
| Labelled units found (recall) | 4% | 47% | 6% | 38% |
| Priced units matching a label (precision) | 44% | 78% | 44% | 72% |
| Not-in-catalog parts flagged | 63% | 68% | 68% | 78% |
| Not-in-catalog parts priced silently | 9 | 2 | 9 | 0 |
| Out-of-scope items priced | 0 | 4 | 6 | 9 |
| Cost per drawing | $0.32 | $0.75 | $0.03 | $0.12 |

## Reading it

- Haiku 5.5 is roughly 13x cheaper than Sonnet 5.5 and 38x cheaper than Opus 5.5 per drawing. Most of its
  accuracy loss starts in reading: it read 92% of printed part numbers exactly on clean v1 drawings, against
  99% for the larger models, and the misreads flow through to wrong parts and quote error.
- The agent still adds a lot on top of Haiku: on v2 it raised correct parts from 77% to 90% and must-flag
  recall from 16% to 85%.
- Haiku escalated more cautiously on real drawings (flagged more parts it couldn't map) but also priced more
  out-of-scope items.
- A misread from Haiku ("#19 AWG" in a general note) crashed both systems on one drawing. The pipeline now
  ignores note values that aren't real wire sizes; a regression test covers it.
