# Loop 99, round 19 — operator depth, scaffold removal, gazetteer gate

Date: 2026-12-27. Core generation still first (owner
16:59 IST); ML permission withdrawn 17:13 IST, no ML
component; template ban and no-LLM-inside ban stand.

## Gaps found live (build 1a28a19, defect hunt 17:45 IST)

- Scaffold prefix in operator headlines: "For the farmer,
  cart, holds in this task: ..." — verb anchors woven as a
  list, garble by the owner's bar.
- Gazetteer false-done returned: a place definition
  ("Stoke Park, Buckinghamshire: Stoke Park is a private
  sporting and leisure estate in Stoke Poges...") headlined
  a shared-pump task as done 0.4; the definitional gate only
  caught enumerated town/city shapes with population words.
- A rate operator advised "reorder" against a stated
  no-second-supply wall and never computed storage
  (2 x 5000 L) against daily use (14000 L/day).
- Only 7 operators: no triage, buffer, pre-commitment,
  checkpoint, shared-rotation or storage-vs-rate move.
- Imagine probes: seed anchor was the stopword "a"/"an",
  chains drifted wholly, ~18 s, empty idea. Not fixed this
  round; recorded as the next core defect.

## Research

- Newell & Simon, means-ends analysis (GPS, 1957-63;
  Human Problem Solving 1972): compare current and goal
  state, select the operator relevant to the most
  important difference, unmet preconditions become
  subgoals. Operator choice is indexed by difference type,
  not by surface nouns — the discipline behind widening
  the operator set by difference class (contention,
  uncertainty, temptation, drift, storage deficit).
  Sources: en.wikipedia.org/wiki/Means-ends_analysis;
  signalpath.in/t/means-ends-analysis (verified by search
  2026-12-27).
- Triage/streaming evidence: systematic review of
  triage-related interventions (Scand J Trauma Resusc
  Emerg Med 2011;19:43, PMC3152510): fast track for less
  severe patients shortens waiting time, length of stay
  and left-without-being-seen, moderately strong evidence
  over 33 studies / 800k+ patients; team triage probably
  similar. Implication: sort by harm-of-waiting at entry
  with re-checks, arrival order only inside a band.
- Triage validity: BMJ Open 2019;9:e026471 (PMC6549628):
  established scales identify high/low urgency with
  moderate-to-good but variable validity — hence the
  operator's observable check counts worsening between
  re-checks, not just wait times.
- Buffer/safety stock and pre-commitment operators follow
  the operator-depth brief (parallel research track,
  2026-12-27): buffer sized from stated rate/range and
  rotated oldest-first; a small stake converts intention
  into a decision (Schelling/Strotz line), sized as a
  fraction of the stated price, never an invented penalty.
- Shared-resource rotation: total work = people x each
  amount; hours needed vs window capacity decides
  feasibility before fairness rules; rotating the starter
  is the anti-starvation mechanism (queueing aging).

## Implementation

- Anchor weaving: noun anchors only (verbs/capacity words
  excluded), at most two, woven as a circumstance clause;
  batch operator names the parsed container. Scaffold
  prefix deleted.
- New operators, each precondition-gated on task text,
  derived numbers only, observable check attached:
  triage-by-severity, hedge-buffer (rate-sized),
  pre-commit (price-fraction stake), checkpoint-feedback
  (window quarters with pre-agreed correction),
  shared-rotation (work/hours/slack arithmetic, rotating
  starter, pay-by-use), storage-vs-rate (cover percent,
  flow-rate (throughput to per-second batch release),
  essential-first blocks, cut order on half-supply days).
- Rate-and-reorder suppressed when the task states no
  second supply / no money / no delivery: reorder advice
  against that wall is physically false.
- Gazetteer gate generalised: proper-name colon prefix
  absent from the task, or copula definition of a
  place/organisation category located in a proper name,
  is encyclopedia filler whatever the category noun;
  genuine where/what-is questions still pass.

## Honest status

Operator count 7 -> 14. Core probes still not passing
overall: imagine seed fidelity (stopword anchor, ~18 s)
and live latency (grounded ~7 s) remain the biggest
losses; FOK 0.94-1.0 on abstentions is monitor dishonesty
not yet fixed. Strict grade unchanged ~60-63/100 until
live evidence moves it. Not 99; loop continues.
