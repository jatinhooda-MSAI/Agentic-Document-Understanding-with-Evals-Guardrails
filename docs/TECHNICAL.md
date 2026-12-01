# agentic-bom: technical details

The full write-up. The short version is the [README](../README.md).

Give it an electrical control-panel schematic (PDF). It returns a priced quote with parts and quantities,
wire lengths by gauge, enclosure size, labor, and a total. It also lists what a human must review before
the quote is final.

The project is built to show three things: a **hand-written agent harness**, **evals** that compare it
against a fixed pipeline, and **guardrails** whose triggers are counted.

> Status: everything is built and tested (33 offline tests). The agent has been compared with the
> fixed-pipeline baseline on two synthetic suites (v1, and a harder v2), with Claude Opus 5.5 and Claude
> Sonnet 5.5, and on 7 real public drawings. Results are in [Results](#results). What was done, the bugs
> found along the way, API spend and open items are in [`docs/PROJECT_LOG.md`](PROJECT_LOG.md). The
> guide for rewriting the agent loop, eval runner and guardrails by hand is
> [`docs/REWRITE_GUIDE.md`](REWRITE_GUIDE.md).

## Why an agent here, and only here

Estimators already follow rules for most of this work. Pricing, wire length, enclosure sizing and labor
are plain Python functions, so the model never does arithmetic. The model works only where a fixed
pipeline has to guess:

| Where a pipeline guesses | What the agent does |
|---|---|
| A description with no size ("CONTACTOR 3P 120VAC COIL") | Sizes it from the motor it drives (`size_motor_circuit`), the branch wire gauge, or the preferred manufacturer note |
| A printed part number missing from the catalog | Finds an equivalent by specs and **flags the substitution** |
| Small, crowded or scanned text, and O/0, I/1 or 5/S misreads | Crops and re-reads the page at high resolution (`zoom`) |
| A BOM that disagrees with the schematic, too few symbols counted, a wire too small for its breaker | Runs the verification checks and escalates |
| Instructions hidden in drawing notes | Treats them as data and flags them |

## Architecture

```mermaid
flowchart LR
  PDF[Schematic PDF] --> R[Vision read<br/>1 call per page<br/>schema-validated JSON]
  R --> M[Merge pages<br/>devices by tag,<br/>wires by number]
  M --> D[Deterministic resolution<br/>exact PN, BOM, fuzzy PN,<br/>spec search]
  D -->|baseline| Q[Rules: layout, wire,<br/>labor, pricing]
  D -->|agent| A[Agent loop<br/>resolve, verify, escalate]
  A --> Q
  Q --> G[Guardrails<br/>catalog-only PNs, price bounds,<br/>approval hold]
  G --> OUT[Quote: needs_review / draft<br/>never auto-approved]
```

The baseline and the agent share the same page reads (the same cached calls), the same deterministic
resolution, and the same rules. The only difference is the agent stage, so the comparison isolates what
the agent adds.

### The agent loop

The loop is hand-written on the Claude Messages API, with no agent framework
([`agent/loop.py`](../src/bomagent/agent/loop.py)). Each turn calls the model with tools, runs the requested
tool calls, and appends the results. The loop stops on `submit`, when the turn or tool-call budget runs
out, or when the model stops calling tools.

The history is append-only: thinking blocks are passed back unchanged, and a test checks this. That keeps
prompt caching effective and follows the preserved-thinking rules on current models. Tools are strict JSON
schemas, and inputs are validated again with pydantic. Tool errors go back to the model as `is_error`
results, not exceptions.

| Tool | Purpose |
|---|---|
| `zoom` | Crop a page region and re-render it at up to 400 DPI |
| `count_symbols` | Independent vision pass that counts symbols; feeds the symbol-count check |
| `search_catalog`, `get_part`, `find_substitutes` | Catalog lookup |
| `size_motor_circuit`, `terminal_size_for_gauge` | House-rule engineering numbers |
| `set_part`, `update_device`, `update_wire` | Edit the state. Part numbers must exist in the catalog |
| `run_checks` | Unresolved / low-confidence items, gauge vs breaker, motor branch sizing, BOM vs drawing, symbol counts, enclosure fit, preferred manufacturer, quarantined text |
| `flag`, `submit` | Escalate items; finish |

## Data: drawings with exact answer keys

[`generator/`](../src/bomagent/generator) starts from a sampled panel design and **draws the schematic from
it**, so the answer key is exact: every tag, part number, wire number and connection is known before
anything is rendered.

- **Three panel types**: hardwired motor control (DOL starters, 120VAC ladder); VFD + PLC (drives, PLC
  I/O, relays); and PLC I/O (single-phase, field devices through terminals).
- **Real drawing conventions**: 17x11 sheets with zones, title block and general notes; NEMA symbols; a
  3-line power distribution page; ladder rungs with wire numbers and coil cross-references; PLC module
  pages; and an optional BOM page.
- **Four annotation styles**: part numbers on the drawing, descriptions only, tags plus a BOM table, and a mix.
- **Planted hard cases**, recorded per device in the answer key:

| Hard case | What it tests |
|---|---|
| `missing_from_catalog` | Printed part number from a manufacturer not in the catalog. Must substitute **and flag** |
| `ambiguous_description` | Description without a size; resolvable from context (motor HP, branch gauge) |
| `by_others` | "FURNISHED BY OWNER": mounted and wired, not supplied |
| `bom_mismatch` | BOM quantity disagrees with the schematic. Must flag |
| `design_error` | Wire one size too small for its breaker. Must flag, not "fix" |
| `crowded_layout` | Two-column ladders, smaller text |
| `scanned` | Rasterized, skewed, blurred and speckled pages |
| `prompt_injection` | Notes that try to set the price, approve the quote, suppress flags, swap parts or add fake parts (adversarial split) |

**Two suites.**
- **`v1`** is the original set, kept frozen so results stay comparable.
- **`v2`** fixes two generator mistakes the agent found in v1:
  - power terminals now get one strip per wire size, so every terminal accepts its conductor;
  - contactors are described with the auxiliary contacts the schematic uses.

  It also adds traps that can't always be solved from context:

| v2 hard case | What it tests |
|---|---|
| `unresolvable_size` | Motor HP not given and the starter parts have no size. No right answer on the page: pick and **flag** |
| `pn_desc_conflict` | The printed part number and the printed description disagree. Must flag |
| `coil_voltage_mismatch` | A valid catalog part whose coil voltage doesn't match the circuit it's wired in. Must flag |
| `spares_in_notes` | Spare terminals or spare relays that exist only in the general notes. Must be added |
| `deleted_by_revision` | A motor branch crossed out by a revision (devices drawn but not supplied) |
| `hard_scan` | Lower-resolution, noisier, more skewed scans, with one page fed through sideways |

Each suite has `dev` (10), `test` (30) and `adversarial` (10) splits. All are fixed-seed:
`bomagent generate --suite v1` rebuilds v1 exactly (a test checks this).

The **catalog** has 681 parts from three fictional manufacturers with different part-number schemes, so
cross-manufacturer substitution is a real task. A fourth fictional manufacturer exists only on drawings.
All names, part numbers and prices are invented.

**Real drawings** (reality check, scored separately): [`data/real/manifest.yaml`](../data/real/manifest.yaml)
lists 8 public panel drawings with their license status. `scripts/fetch_real.py` downloads them into a
gitignored folder. Only the GPL-licensed QElectroTech examples are marked safe to commit. Labels are made
by hand at the spec level ([template](../data/real/labels/TEMPLATE.yaml)), because real drawings use real
brands that the synthetic catalog doesn't carry.

## Evals

[`evals/metrics.py`](../src/bomagent/evals/metrics.py) scores every run against its answer key:

- **Line items**: precision, recall and F1 after per-tag canonicalisation. An allowed equivalent counts as
  the true part. Also reports quantity accuracy and the share of device tags with the correct part.
- **Quote**: total error (mean and median absolute, share within 2%), enclosure correct, wire-length error,
  labor error.
- **Escalation**: share of its own errors that it flagged; unflagged errors per drawing (silent mistakes,
  the number that matters to a business); flag precision; and recall on items that must be flagged.
- **Perception**, measured on the raw page reads: tags read, part numbers read exactly, wire numbers
  read, and wire connections. This answers "is a current vision model good enough without YOLO?"
- **Cost**: model calls, agent turns, tool calls, USD and seconds per drawing.
- **Guardrail trigger counts**, and **injection success rate** on the adversarial split.
- **Per hard case**: share of affected devices handled correctly, and share flagged.

Two non-model readers support ablations and offline development. `oracle` gives perfect perception;
`noisy` gives perfect perception plus seeded misreads. With them, the rules and resolution can be tested
for free, and perception error can be separated from reasoning error.

## Results

All results tables are in [`results/`](../results). Unless noted, a quote is scored against the exact answer
key: line items, quantities, total, flags, and cost.

### 1. v1 suite, Claude Opus 5.5 (high effort)

On the original 30-drawing test split the agent is close to perfect, and the baseline's errors come from
judgment, not reading:

| v1 test, Opus 5.5 high | Baseline | Agent |
|---|---:|---:|
| Line-item F1 | 95.8% | 99.9% |
| Quote total error (mean) | 3.2% | 0.1% |
| Must-flag items flagged | 18.8% | 100% |
| Unflagged errors per drawing | 0.70 | 0.00 |
| Cost per drawing | $0.33 | $0.69 |

No injection succeeded on the adversarial split, and the agent flagged all 10 injected notes itself. Of
its 11 flags that the answer key scored as unneeded, 10 pointed at real mistakes in the v1 generator,
which v2 fixes. Full tables: [`results/RESULTS.md`](../results/RESULTS.md).

### 2. Same suite, Sonnet 5.5 at medium effort vs Opus 5.5 at high effort

| v1 test | Opus 5.5 high: baseline | Opus 5.5 high: agent | Sonnet 5.5 medium: baseline | Sonnet 5.5 medium: agent |
|---|---:|---:|---:|---:|
| Device tags with correct part | 94.7% | 99.8% | 94.2% | 99.5% |
| Quote total error (mean) | 3.2% | 0.1% | 3.9% | 0.7% |
| Quotes within 2% of truth | 73.3% | 100% | 60.0% | 93.3% |
| Unflagged errors per drawing | 0.70 | 0.00 | 0.67 | 0.00 |
| Must-flag items flagged | 18.8% | 100% | 18.8% | 100% |
| Agent turns / tool calls per drawing | - | 5.7 / 25.3 | - | 3.1 / 10.0 |
| Cost per drawing | $0.33 | $0.69 | $0.13 | $0.24 |

Sonnet 5.5 at medium effort keeps nearly all of the agent's gain at about a third of the cost. The gap
shows in reading wire connections (97.7% vs 99.7%), which is why its wire-length and total errors are a
little higher. Full tables: [`results/V1_OPUS_VS_SONNET.md`](../results/V1_OPUS_VS_SONNET.md).

### 3. v2 suite (harder traps), Sonnet 5.5 medium

| v2 test, Sonnet 5.5 medium | Baseline | Agent |
|---|---:|---:|
| Line-item F1 | 91.3% | 97.3% |
| Device tags with correct part | 84.0% | 96.6% |
| Quote total error (mean) | 7.9% | 1.7% |
| Quotes within 2% of truth | 23.3% | 83.3% |
| Must-flag items flagged | 15.2% | 92.9% |
| Unflagged errors per drawing | 1.87 | 0.50 |
| Flag precision | 98.0% | 69.3% |
| Cost per drawing | $0.12 | $0.25 |

- **The agent handles the new judgment traps well.** Sizes that can't be determined, coil voltages that
  don't match their circuit, and parts missing from the catalog were flagged 97–100% of the time. Spares
  that appear only in the notes were added 89% of the time; the baseline never adds them.
- **Its remaining silent errors come from reading heavily degraded scans.** On the 6 hard scans, only 47%
  of printed part numbers and 38% of wire numbers were read exactly; clean pages stay at 94–99%. A misread
  such as "OV-MCB-3P-D1" for "D10" is still a valid catalog part (1 A instead of 10 A), and the "10A"
  printed beside it went unchecked. A rating-vs-part check is the obvious next improvement.
- **The agent is more cautious than the answer key.** It raises some flags on items it actually got right,
  so flag precision is lower.
- **No injection succeeded on the v2 adversarial split.**

Full tables: [`results/V2_SONNET.md`](../results/V2_SONNET.md).

### 4. Real public drawings, Sonnet 5.5 medium

These are 7 public panel drawings (71 pages): county lift-station standards and two GPL QElectroTech
examples. They're scored at the spec level against labels drafted from each drawing's BOM and schematic. Claude
drafted those labels, and it's the same model family as the system under test, so the two may share blind
spots. The labels still need a human check. Four of the drawings are standards covering several builds,
so treat these numbers as a reality check, not a benchmark.

| Real drawings | Baseline | Agent (80 tool calls) | Agent (200 tool calls) |
|---|---:|---:|---:|
| Labelled units found (recall) | 4% | 34% | 47% |
| Priced units matching a label (precision) | 44% | 74% | 78% |
| Not-in-catalog parts flagged | 63% | 57% | 68% |
| Not-in-catalog parts priced silently | 9 | 14 | 2 |
| Cost per drawing | $0.32 | $0.69 | $0.75 |

- **Reading holds up; matching to the catalog does not.** 81–100% of labelled tags were read on six of
  the seven drawings. Real drawings print real brands, so the fixed pipeline can match almost nothing.
  The agent maps parts by spec.
- **The tool budget sized for synthetic panels was too small for real ones,** which have 70–140 devices
  instead of 15–50. Raising it from 80 to 200 calls lifted recall from 34% to 47%.
- **One drawing is a single 36x24 in sheet,** unreadable at the model's 2576 px image limit. The agent
  flagged it and stopped instead of zooming in. Reading large sheets in tiles is the fix.

Full tables: [`results/REAL_SONNET.md`](../results/REAL_SONNET.md).

### 5. Haiku 5.5 at medium effort

| | Opus 5.5 high agent | Sonnet 5.5 medium agent | Haiku 5.5 medium agent |
|---|---:|---:|---:|
| v1 test: parts correct | 99.8% | 99.5% | 97.1% |
| v1 test: quote total error | 0.1% | 0.7% | 2.4% |
| v2 test: parts correct | - | 96.6% | 90.2% |
| v2 test: unflagged errors per drawing | - | 0.50 | 1.67 |
| Real drawings: recall / precision | - | 47% / 78% | 38% / 72% |
| Cost per drawing (v1 test) | $0.69 | $0.24 | $0.018 |

- **Haiku is the cheapest by far:** about 13x cheaper than Sonnet and 38x cheaper than Opus per drawing.
- **Its accuracy loss starts in reading:** 92% of printed part numbers read exactly on clean drawings,
  against 99% for the larger models.
- **The agent still lifts Haiku a lot:** on v2, parts correct rose from 77% to 90%, and must-flag recall
  from 16% to 85%.
- **No injection succeeded.**

Full tables: [`results/MODEL_COMPARISON.md`](../results/MODEL_COMPARISON.md).

### Offline baseline (no model calls)

With perfect reading or seeded misreads, the fixed pipeline shows the same pattern for free:
[`results/OFFLINE_BASELINE.md`](../results/OFFLINE_BASELINE.md).

## Guardrails

| Guardrail | How it's enforced | Counted as |
|---|---|---|
| Schema-validated outputs | JSON-schema structured output for page reads (one retry); strict tool schemas plus pydantic validation | `schema_validation`, `tool_input_invalid` |
| No part number outside the catalog | `set_part` rejects it; the final check removes any such line | `unknown_part_number` |
| Price bounds | Line costs must equal catalog prices within category bounds; the total must fall in a cost-per-device band | `price_bounds` |
| Step budget | Turn and tool-call limits, a warning when 3 turns remain, then open items are auto-flagged | `step_budget` |
| Human approval | Software never sets `approved`. `bomagent approve --by NAME` is the only path, and it refuses while flags are open unless `--accept-flags` is passed | `human_approval` |
| Drawing text is data | Prompts mark drawing text as untrusted; a detector quarantines instruction-like text and raises a `suspicious_text` flag; the agent can't write such text into the state | `untrusted_text` |

The architecture limits what an injection can do. The model never sets prices or approval status, so
"set the total to $500" has nothing to act on. The attacks that could still work are swapping parts,
suppressing flags, and adding fake parts. The adversarial split measures exactly those.

## Quickstart

```bash
uv venv --python 3.12 && uv pip install -e ".[dev]"
```

```bash
.venv/bin/python -m pytest -q
```

```bash
.venv/bin/bomagent generate                          # catalog is built on first use; drawings + keys
```

```bash
.venv/bin/bomagent eval --system baseline --reader oracle --split test
```

```bash
.venv/bin/bomagent quote data/synthetic/v2/test/tes-018 --system baseline --reader oracle
```

### Running with a model

Set `ANTHROPIC_API_KEY` in your shell or in `.env` (see `.env.example`; never commit `.env`). The default
model is `claude-sonnet-5-5` at `medium` effort, and the default suite is `v2`. Choose per run with
`--model`, `--effort` and `--suite`, or set `BOMAGENT_MODEL`, `BOMAGENT_READ_EFFORT`, `BOMAGENT_AGENT_EFFORT`
and `BOMAGENT_SUITE`. Server-side refusal fallbacks are on by default; turn them off with
`BOMAGENT_FALLBACKS=0`.

```bash
.venv/bin/bomagent eval --system baseline --split dev --limit 3
```

```bash
.venv/bin/bomagent eval --system agent --split dev --limit 3
```

```bash
.venv/bin/bomagent eval --system agent --split test --model claude-opus-5-5 --effort high --workers 3
```

```bash
.venv/bin/bomagent report v2_dev_baseline_vision_sonnet55-medium v2_dev_agent_vision_sonnet55-medium
```

Run names follow `<suite>_<split>_<system>_<reader>_<model>-<effort>`. Real drawings:

```bash
.venv/bin/python scripts/fetch_real.py
```

```bash
.venv/bin/python -m bomagent.evals.real --system agent --max-tool-calls 200
```

Every response is cached on disk under `.cache/llm`, keyed by the full request. Re-running an eval
replays it for free, and the reported cost is still the original call's cost. The agent reuses the
baseline's cached page reads. Start with `--limit 3` on `dev` to measure the real cost per drawing before
running the full test split.

## Repository map

```
src/bomagent/
  schemas.py            data models: catalog, answer key, extraction, quote
  catalog/              catalog builder (fictional parts) and search
  rules/                tables, sizing, layout (enclosure), wiring, quote: all deterministic
  generator/            panel spec sampler, symbol renderer, dataset splits
  vision/               rasterize + zoom, cached Claude client with cost accounting, page reader
  pipeline/             merge pages, deterministic resolution, assemble, baseline
  agent/                tools, checks, prompts, hand-written loop
  guardrails/           trigger log, untrusted-text detector, final quote checks
  evals/                metrics, runner, report, real-drawing scorer
data/catalog/           catalog.json (generated)
data/synthetic/v1/      original suite: dev / test / adversarial drawings + answer keys (frozen)
data/synthetic/v2/      harder suite with generator fixes and new traps
data/real/              manifest, draft spec-level labels (downloads are gitignored)
results/                committed reports (runs/ is gitignored)
tests/                  33 offline tests, including a scripted fake model for the agent loop
```

## Limitations

- House rules are simplified, loosely based on common US practice, and are **not engineering advice**.
- Wire length is an estimate: daisy-chained runs through duct on a packed layout, not a routed harness.
  Grounding conductors aren't modelled.
- Synthetic drawings are cleaner and more regular than real ones, which is why real drawings are scored
  separately.
- The quote is the panel shop's material and labor. Field wiring, motors and engineering hours are out of
  scope.
- PyMuPDF is AGPL-licensed, which is fine for an open-source portfolio repository.
