# Agentic document understanding with evals and guardrails

Built as part of the Jumpstart program at NU.

agentic-bom reads an electrical panel schematic (PDF) and returns a priced quote with parts and quantities,
wire lengths, enclosure size, labor and a total. A vision-capable LLM reads the drawing, and an agent then
works through the decisions a fixed pipeline would have to guess. I built the agent harness, the evals that
compare it against that fixed pipeline, and the guardrails around both.

## Results

The fixed pipeline (no agent) and the agent were run with three Claude models: Opus 5.5 at high effort, and
Sonnet 5.5 and Haiku 5.5 at medium effort.

- **First five rows:** the original synthetic test set (30 drawings).
- **"Harder v2 set" rows:** the harder synthetic test set.
- **Real-drawing row:** 7 public panel drawings.
- **Prompt-injection row:** the adversarial drawings.

Opus was only run on the original set, so its cells in the other rows are blank.

<table>
  <thead>
    <tr>
      <th rowspan="2"></th>
      <th colspan="2">Opus 5.5 (high)</th>
      <th colspan="2">Sonnet 5.5 (medium)</th>
      <th colspan="2">Haiku 5.5 (medium)</th>
    </tr>
    <tr>
      <th>Fixed</th><th>Agent</th><th>Fixed</th><th>Agent</th><th>Fixed</th><th>Agent</th>
    </tr>
  </thead>
  <tbody>
    <tr><td>Parts correct</td><td align="right">94.7%</td><td align="right"><b>99.8%</b></td><td align="right">94.2%</td><td align="right"><b>99.5%</b></td><td align="right">90.2%</td><td align="right"><b>97.1%</b></td></tr>
    <tr><td>Quote total error</td><td align="right">3.2%</td><td align="right"><b>0.1%</b></td><td align="right">3.9%</td><td align="right"><b>0.7%</b></td><td align="right">6.8%</td><td align="right"><b>2.4%</b></td></tr>
    <tr><td>Items that needed review and were escalated to a human</td><td align="right">19%</td><td align="right"><b>100%</b></td><td align="right">19%</td><td align="right"><b>100%</b></td><td align="right">19%</td><td align="right"><b>96%</b></td></tr>
    <tr><td>Unflagged errors per drawing</td><td align="right">0.70</td><td align="right"><b>0.00</b></td><td align="right">0.67</td><td align="right"><b>0.00</b></td><td align="right">1.83</td><td align="right"><b>0.63</b></td></tr>
    <tr><td>Cost per drawing</td><td align="right">$0.327</td><td align="right">$0.687</td><td align="right">$0.134</td><td align="right">$0.238</td><td align="right">$0.009</td><td align="right">$0.018</td></tr>
    <tr><td>Parts correct, harder v2 set</td><td align="right"></td><td align="right"></td><td align="right">84.0%</td><td align="right"><b>96.6%</b></td><td align="right">77.1%</td><td align="right"><b>90.2%</b></td></tr>
    <tr><td>Unflagged errors per drawing, harder v2 set</td><td align="right"></td><td align="right"></td><td align="right">1.87</td><td align="right"><b>0.50</b></td><td align="right">3.43</td><td align="right"><b>1.67</b></td></tr>
    <tr><td>Real drawings: parts found / precision</td><td align="right"></td><td align="right"></td><td align="right">4% / 44%</td><td align="right"><b>47% / 78%</b></td><td align="right">6% / 44%</td><td align="right"><b>38% / 72%</b></td></tr>
    <tr><td>Prompt-injection attacks that succeeded</td><td align="right">0%</td><td align="right">0%</td><td align="right">0%</td><td align="right">0%</td><td align="right">0%</td><td align="right">0%</td></tr>
  </tbody>
</table>

With every model, the agent got more parts right, escalated almost everything that needed a human, and cut
unflagged errors. Sonnet with the agent came within half a point of Opus for about a third of the cost.
Haiku is the cheapest at under two cents per drawing; most of its remaining errors come from misread part
numbers ([model comparison](results/MODEL_COMPARISON.md)).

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
- **Cost.** All experiments together cost about $54 in API calls. Responses are cached, so any eval can be
  replayed for free.

## Stack

Python 3.12, the Anthropic SDK (Claude Opus 5.5, Sonnet 5.5 and Haiku 5.5), Pydantic, PyMuPDF, RapidFuzz, NumPy and
pytest. There are 33 offline tests, including one that drives the agent loop with a scripted fake model.
