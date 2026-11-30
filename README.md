# Agentic document understanding with evals and guardrails

Built as part of the Jumpstart program at NU.

agentic-bom reads an electrical panel schematic (PDF) and returns a priced quote with parts and quantities,
wire lengths, enclosure size, labor and a total. A vision-capable LLM reads the drawing, and an agent then
works through the decisions a fixed pipeline would have to guess. I built the agent harness, the evals that
compare it against that fixed pipeline, and the guardrails around both.

## Results

All runs use Claude Sonnet 5.5 at medium effort. The first five rows use the harder synthetic test set (30
drawings); the other rows say where they come from.

| | Fixed pipeline | Agent |
|---|---:|---:|
| Parts correct | 84.0% | **96.6%** |
| Quote total error | 7.9% | **1.7%** |
| Items that needed review and were escalated to a human | 15% | **93%** |
| Unflagged errors per drawing | 1.87 | **0.50** |
| Cost per drawing | $0.12 | $0.25 |
| Real public drawings: parts found / precision | 4% / 44% | **47% / 78%** |
| Prompt-injection attacks that succeeded (20 adversarial drawings) | 0% | **0%** |

On the original synthetic set, Sonnet 5.5 at medium effort scored within half a point of Claude Opus 5.5 at
high effort (99.5% vs 99.8% of parts correct) for about a third of the cost per drawing.

## How it works

The agent loop is written directly against the Claude Messages API, without an agent framework. It gives
the model 13 tools with strict input schemas for cropping and zooming into the drawing, searching the parts
catalog, engineering sizing, running verification checks and escalating items to a human. The loop keeps an
append-only history, uses prompt caching, and stops at a step budget.

Pricing, wire length, enclosure sizing and labor are plain Python functions. The model never does
arithmetic or sets a price. It only makes the judgment calls a fixed pipeline would guess at.

To evaluate the system I wrote a generator that draws schematics from known parts lists, so every drawing
has an exact answer key. The drawings contain planted traps: parts missing from the catalog, ambiguous or
conflicting specs, revisions, spares listed only in the notes, degraded scans and prompt injection. There
are two synthetic suites (the second is harder) built on a catalog of 681 fictional parts, plus 7 real
public drawings.

The evals measure line-item precision, recall and F1, quantity accuracy, quote error, how often each
system escalates its own mistakes, and cost and steps per drawing. They also separate reading errors from
reasoning errors.

The guardrails validate model output against a schema, reject part numbers that aren't in the catalog,
check prices against bounds, enforce the step budget, hold every quote for human approval, and treat text
inside a drawing as data rather than instructions. Each run records how often every guardrail fired.

## Findings

- **The agent found bugs in the benchmark.** In the first live runs it flagged real mistakes in my
  generated drawings, including duplicate wire numbers and terminals sized for the wrong wire. Fixing
  those led to the harder second suite.
- **Degraded scans are the next bottleneck.** Most of the agent's remaining errors come from misreading
  heavily degraded scans. The next step is a check that compares the printed rating with the chosen part,
  and reading large sheets in tiles.
- **Cost.** All experiments together cost about $52 in API calls. Responses are cached, so any eval can be
  replayed for free.

## Stack

Python 3.12, the Anthropic SDK (Claude Opus 5.5 and Sonnet 5.5), Pydantic, PyMuPDF, RapidFuzz, NumPy and
pytest. There are 32 offline tests, including one that drives the agent loop with a scripted fake model.

## Quickstart

```bash
uv venv --python 3.12 && uv pip install -e ".[dev]"
```

```bash
.venv/bin/python -m pytest -q
```

```bash
.venv/bin/bomagent eval --system agent --split test   # needs ANTHROPIC_API_KEY
```

## More

- [Technical details](docs/TECHNICAL.md): architecture, data, metrics, guardrails, how to run
- [Results tables](results/)
- [Project log](docs/PROJECT_LOG.md): timeline, bugs found, spend, open items
