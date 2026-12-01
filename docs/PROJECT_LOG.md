# Project log

What was done, what broke along the way, what it cost, and what is still open. Results tables live in
[`results/`](../results) and the Results section of [`TECHNICAL.md`](TECHNICAL.md); this file is the
story behind them.

## Timeline (2026-11-30)

### 1. Built the environment

The first build covered everything, all tested offline with a scripted fake model and no API calls:

- the drawing generator and its exact answer keys;
- the fictional parts catalog and the deterministic rules;
- the fixed-pipeline baseline;
- the eval runner and metrics;
- the hand-written agent loop;
- the guardrails.

At the same time, a research agent found 12 candidate public panel drawings and checked their licenses
(see [`data/real/manifest.yaml`](../data/real/manifest.yaml)).

### 2. First live run (Claude Opus 5.5, high effort, 3 dev drawings)

The first live run exposed four bugs, all fixed:

- **Terminal quantities.** The model lists terminals for VFDs and PLC modules (L1, T1, I0...). The code
  counted every terminal as a unit for any device, which inflated quote totals by up to 107%. Now only
  terminal strips count terminals.
- **Tags matched as part numbers.** The baseline's fuzzy part-number match matched a device's own tag
  ("PLC1") to a real part number ("QPLC-1"). Device tags are now skipped.
- **Terminals missing from strips.** A strip was sometimes read without its terminal list, even though
  its wires reference "TB1-3". Terminals referenced by wires now count as present.
- **Duplicate wire numbers, found by the agent.** The generator reused wire numbers 511/512 on two
  sheets, so the answer key merged two separate connections. The agent flagged it. It affected 11
  drawings, which were regenerated; a regression test covers it.

### 3. Full v1 run (Opus 5.5 high: 30 test + 10 adversarial drawings)

- **Near-perfect agent.** It scored 0.1% total error, flagged 100% of must-flag items, left no errors
  unflagged, and no injection succeeded.
- **Most "unneeded" flags were real.** 10 of its 11 flags that were scored as unneeded pointed at real
  mistakes in the generated drawings:
  - power terminal strips sized for the largest wire, which don't accept the smaller wires on the same strip;
  - contactors with one auxiliary contact used for two.
- **Conclusion: the v1 suite was too easy** to separate strong systems.

### 4. v2 suite (harder)

- **v1 frozen.** `bomagent generate --suite v1` reproduces it exactly, and a test checks this.
- **Generator fixes:** one power terminal strip per wire size, contactor descriptions with the right
  auxiliary contacts, and the agent prompt now says accessories are added by the rules.
- **Six new traps:**
  - a size the drawing doesn't determine;
  - a part number that contradicts its description;
  - a coil voltage that doesn't match its circuit;
  - spares that appear only in the notes;
  - a branch deleted by a revision;
  - heavily degraded scans with a sideways page.
- **New agent checks:** coil voltage vs circuit, terminal wire range, notes that change scope or
  quantity, and devices marked deleted.

### 5. Claude Sonnet 5.5 at medium effort (new default)

The runs covered the v1 test split (for a direct comparison with Opus), the v2 test split and the v2
adversarial split.

- **Same quality at a third of the cost.** On v1, Sonnet matched Opus within a fraction of a point.
- **v2 failures are reading failures.** On v2, the agent's remaining silent errors came from misreading
  the worst scans (e.g. "D1" for "D10", which is still a valid 1 A part).
- **Two scoring fixes during analysis:**
  - deleted and owner-supplied items were being flagged as "unresolved";
  - flags about injected text were counted against flag precision.

  Runs were replayed from the response cache (850 calls, 0 new) and re-scored, so the fixes cost nothing.

### 6. Real drawings

- **Download and labels.** A background agent downloaded 7 of the 8 manifest drawings (JEA is behind a
  browser bot-check) and drafted spec-level labels. Along the way it fixed an invalid YAML line in the
  manifest and made the downloader reject non-PDF responses.
- **Results.** The baseline found 4% of labelled parts; the agent found 34%.
- **Budget rerun.** The agent hit its 80-tool-call budget on large panels. Rerunning with 200 calls
  lifted it to 47% recall and 78% precision.
- **Palm Beach.** That drawing (one 36x24 in sheet) was unreadable at the model's image size limit.

### 7. Claude Haiku 5.5 at medium effort

- **Same runs as Sonnet.** Haiku ran the same set: the v1 test split, the v2 test and adversarial splits,
  and the 7 real drawings.
- **Projected vs actual cost.** I projected $1.50–$3 by repricing Sonnet's token usage; the run cost $2.17.
- **Bug found.** A Haiku misread ("#19 AWG" in a general note) crashed both systems on one drawing. The
  pipeline now ignores note values that aren't real wire sizes, and a regression test covers it.
- **Results.** On the v1 test split the agent got 97.1% of parts correct (Sonnet 99.5%), for $0.018 per
  drawing. Most of the gap comes from reading: 92% of printed part numbers read exactly, against 99%.

## API spend

Totals come from the cached response records under `.cache/llm`.

| Model | Spend |
|---|---:|
| Claude Opus 5.5 (high) | $29.15 |
| Claude Sonnet 5.5 (medium) | $22.52 |
| Claude Haiku 5.5 (medium) | $2.17 |
| **Total** | **$53.84** |

## Decisions

- **Prices and rules stay in Python.** The model never does arithmetic, sets a price, or approves a quote.
- **The catalog and manufacturers are fictional**, so nothing imitates real prices.
- **v1 stays frozen**; v2 is where the benchmark grows.
- **Default model: Claude Sonnet 5.5 at medium effort.** It's the user's choice: about the same quality as
  Opus 5.5 at high effort, at about a third of the cost.
- **Real-drawing scores are a reality check, not a benchmark.** Their labels are drafts.

## Open items

- [ ] **Check the real-drawing labels by hand.** They're in `data/real/labels/*.yaml`, marked
      `labeled_by: claude-draft`. Claude drafted them and Claude is also the system under test, so shared
      blind spots are possible.
- [ ] **Download the JEA drawing** in a browser to `data/real/raw/real-jea-vfd/source.pdf`, run
      `scripts/fetch_real.py real-jea-vfd`, and label it.
- [ ] **Narrow the four county standards to one build each** in the manifest page ranges, so their labels
      are exact.
- [ ] **Agent improvements the results point to:**
  - a printed-rating vs chosen-part check, which would catch "D1" read for "D10";
  - reading very large sheets in tiles;
  - a tool budget that scales with the number of devices (the default is still 80 tool calls).
- [ ] **Put the project on GitHub** in parts. The folder isn't a git repository yet; `gh` is logged in.
- [ ] **Second pass:** rewrite the agent loop, eval runner and guardrails by hand; see
      [`REWRITE_GUIDE.md`](REWRITE_GUIDE.md).
