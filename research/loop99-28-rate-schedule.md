# Loop 99 Round 28 — Rate/Schedule Construction Operator

Date: 2026-12-27. Core-generation round (owner priority override in
force). Track B brief: rate-schedule-brief.md (parallel-briefs).
Live defect that motivated it (defect hunts 21:55 and 22:35): a
two-mode oven task (4 units/hour baking, 1/hour idling, exactly 5
baking hours in a 9-hour shift, blocks at least 2 hours, 26 units of
gas, no refill) returned done via checkpoint-feedback dividing the
26-unit gas *budget* by the 5-hour baking subset — "5.2 unit expected
by then" — no schedule, no gas total, block wall unchecked. Root
cause: quantities had no roles, so stock, flow, budget, duration and
capacity were indistinguishable to the parser.

## Research

- **Means-ends analysis (Newell & Simon, GPS).** Compare current vs
  goal state, pick the most important difference, select an operator
  whose effect reduces it, recurse on unmet preconditions as subgoals.
  For rate tasks the difference is exact: remaining work / remaining
  window minus current rate. An unmet precondition (rate above
  capacity, budget insufficient, block too short) becomes the named
  conflict, never a silently relaxed wall.
  Sources: signalpath.in/t/means-ends-analysis;
  abstractopedia.org/domain-specific/means_end_analysis/concise/
- **Planning fallacy, unpacking, outside view (Buehler, Griffin &
  Ross 1994, JPSP 67:366-381; Kahneman & Lovallo 1993; Kruger &
  Evans 2004).** Inside-view estimates neglect distributional
  information; unpacking a task into component steps gives longer,
  more accurate predictions. Design consequence: a constructed
  schedule is unpacked into cumulative subtotals at named checkpoints
  so drift is observable early; a single average rate is exactly the
  inside-view artefact.
  Sources: deskhours.malate.org/articles/planning-fallacy-research/;
  caiatasklab.com/guides/planning-fallacy;
  behavioraleconomicslab.com/biases/planning-fallacy
- **Slack and buffer pooling (Kelley & Walker 1959 CPM; Goldratt,
  Critical Chain 1997; Parkinson's law; Bryan & Locke 1967).**
  Utilisation U = required rate / capacity rate; U <= 1 feasible,
  slack = (1-U) x window. Safety margin hidden inside each task is
  spent before work starts; the remedy is honest per-block rates and
  one visible pooled buffer before the deadline. Slack is reported
  once at the end, never smeared into a slower required rate, and
  never invented.
  Sources: zyntrainsight.com/operations-research/critical-path-method-and-scheduling;
  peerdom.com/blog/student-syndrome
- **Implementation intentions and prospective memory (Gollwitzer
  1999; Gollwitzer & Sheeran 2006, d=0.65 over 94 tests; Sheeran,
  Listrom & Gollwitzer 2025, d=0.36 over 642 tests).** If-then plans
  delegate control to a preselected cue. The cumulative checkpoint
  table is the cue schedule; the operator's check names the first
  checkpoint reading and what falling behind it proves.
  Sources: mdpi.com/2076-328X/16/12/2359; ekenor.com/en/concepts/prospective-memory/
- **Earliest-deadline-first (Jackson's rule)** gives an exact
  impossibility proof shape for multi-job tasks; recorded for the
  next sub-shape, not built this round.

## Mechanism built (deep_mind.py, operator_candidates block 0)

Typed quantity parse local to the operator family: total work
(finish/make/... N noun), window (shift hours, in/within N hours,
days x hours-per-day), capacity rate (same-unit per-hour rate with
no mode), mode rates (N unit per hour while/when <verb-ing>, or
<verb-ing> uses N), budget (only/just N unit, N unit left), exact
mode duration, minimum block wall. Unit discipline: a budget unit
can never be the work load of a required-rate division.

- **Sub-shape B, mode/budget block schedule:** two mode rates over
  one window are solved exactly. Exact mode hours fix both durations;
  with only a budget, the expensive mode's time is capped by the
  budget arithmetic itself. Durations split into blocks honouring
  the minimum-block wall, interleaved, with running resource totals.
  Resource total is compared against the budget; infeasible returns
  done with exact impossibility arithmetic (minimum forced resource
  and the exact excess), never abstention and never a relaxed wall.
- **Sub-shape A, required-rate construction:** total work plus
  window gives the required rate, cumulative checkpoint subtotals
  (per day or per quarter-window), per-worker split when workers are
  stated, and utilisation/slack against a stated capacity with the
  slack held as one end buffer. Required above capacity returns the
  exact shortfall in work units and extra hours at capacity.
- **Suppression (defect fix):** deadline-sequencing,
  checkpoint-feedback, rate-and-reorder and flow-rate no longer fire
  when mode rates parse or the rate-schedule operator fires, so the
  budget-divided-by-window artefact class is impossible, not merely
  outranked.
- **Plural honesty:** irregular plurals composed from the stated
  noun (loaves, never "loave"; gas keeps its final s).

Wording is composed from this task's derived table: block sequence,
cumulative subtotals, slack placement and the verdict branch (slack /
tight / infeasible / budget-capped) each change the sentence
structure. Tests assert the numbers, checkpoints and verdict all move
when the stated totals move, and that removing exact hours switches
the mechanism to budget-capping.

## Verification

tests/test_rate_schedule.py (new) plus operator and epistemic suites
pass locally; test_mind and live probes recorded in the round log.
Not built yet: multi-job EDF sequencing, lead-time reorder point,
epistemic-action generation, calibration/imagine-honesty brief
(Track B this round). Grade stays strict ~60-63/100 until live
evidence across fresh shapes moves it.
