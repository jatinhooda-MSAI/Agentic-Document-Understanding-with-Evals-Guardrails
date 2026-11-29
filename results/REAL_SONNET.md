# Real drawings: baseline vs agent (Claude Sonnet 5.5, medium effort)

7 public panel drawings (71 pages). Labels are drafts made from each drawing's BOM and schematic and still
need a human check; four of the drawings are county standards that cover several builds, so their labels
are approximate. Scored at the spec level: a priced part counts when its category and listed specs match.

## Overall

| | Baseline | Agent, 80 tool calls | Agent, 200 tool calls |
|---|---:|---:|---:|
| Labelled units found (recall) | 4% | 34% | 47% |
| Priced units that match a label (precision) | 44% | 74% | 78% |
| Label items found at all | 15% | 47% | 50% |
| Label items with exact quantity | 12% | 41% | 43% |
| Not-in-catalog parts flagged | 63% | 57% | 68% |
| Not-in-catalog parts priced silently | 9 | 14 | 2 |
| Out-of-scope items priced | 0 | 4 | 4 |
| Cost per drawing | $0.32 | $0.69 | $0.75 |

## Per drawing (recall / precision)

| Drawing | Baseline | Agent, 80 tool calls | Agent, 200 tool calls |
|---|---:|---:|---:|
| real-charlotte-triplex | 10% / 86% | 24% / 78% | 24% / 78% |
| real-cocopah-panel | 7% / 41% | 44% / 81% | 44% / 81% |
| real-hillsborough-duplex | 6% / 55% | 24% / 71% | 51% / 82% |
| real-palmbeach-e2 | 0% / - | 0% / - | 0% / - |
| real-qet-affuteuse | 1% / 20% | 79% / 67% | 79% / 67% |
| real-qet-industrial | 4% / 64% | 23% / 76% | 86% / 91% |
| real-sarasota-duplex | 0% / 0% | 46% / 69% | 46% / 69% |

Palm Beach E-2 is one 36x24 in sheet; at the model's 2576 px image limit its text is unreadable, so
almost nothing was transcribed. The agent noticed, flagged it, and submitted without zooming in.
