# Night cycle 5 — live rubric re-measurement

Date: 2026-12-26 (IST, about 04:38-04:55). Branch
`night5/docs-rubric` off main `0245ba1`. Scope: `research/` only.
Target: `https://jagmind.onrender.com`, keyless, no owner/agent key.

## Build verification and method

At first check the live build was `397300c` (the parent merge,
before night cycle 4A specificity). After waiting and re-checking,
`GET /` and `GET /status` both reported build **`0245ba1`**,
exactly local main, and every probe below ran on that build. The
deploy lag is therefore not an explanation for any result here.

Probe: 26 sequential keyless requests, no retries, no 5xx, no
timeouts. Composition: `/`, `/status` (start and end), `/feelings`
(start and end), `/think?seed=river&steps=5`, `/imagine?seed=river`,
`/own-thought`, 4 `POST /agent/ask` (plants/sunlight,
vaccines/immune system, jealous-umbrella nonsense, unknown
"zorblaxian flux capacitor"), 5 `GET /agent/task` (blind library,
village bakery, exam freeze, rate limiter — the night-cycle-2
audit prompts, for comparability — plus the jealous-umbrella
nonsense task), 6 memory-route gate checks (`/episodes`,
`/recall?q=river`, `/tasks`, `/life-story`, `/inner-speech`,
`/agent/log`), `/graph?limit=1`, `/activation`, `/dashboard`.

Weights are the same as the strict rubric whose baseline was
**60.5/100** (pre-final-push live build; see
`final-quality-push.md`) and whose last recorded score was
**61.0/100**. The baseline breakdown file was not present in this
environment, so per-category deltas against baseline cannot be
shown; only the totals are comparable, and this probe set is
smaller than a full rubric pass. Scores below are from this
probe evidence plus the committed stage5 eval record for the
eval category. Raw `new_idea` headlines are scored as presented
(`done` + confidence), with the language-sense seeding value
(evidence, skeletons, perspectives, counterfactuals) credited
inside the task category, not as a finished answer.

## Score

| category | weight | score | evidence in one line |
|---|---:|---:|---|
| non-template | 15 | 8.0 | water/visible-proof frames gone here, but put-to-work, calendar-queue, scale and feelings frames recur |
| chain | 10 | 4.0 | sensible chains + grounding/source labels, honest silence, but 0/3 emitted a thought or idea |
| task | 15 | 6.0 | constraints and slate improved; 0/4 answerable headlines carried a usable mechanism |
| ask | 10 | 5.5 | 1 partly grounded answer admitting its gap; 3 honest low-confidence, wording garbled |
| feelings | 8 | 5.0 | state moves with input and mostly varies; verbatim repeats and a fixed frame remain |
| memory | 8 | 4.5 | relevant activation, but past agent tasks still surface as memories and calibration labels mislead |
| abstention | 8 | 7.0 | nonsense/unknown/thin domains abstain; bakery over-abstains, two non-ideas still `done` |
| latency | 6 | 3.5 | thinking median 4.18 s, max 5.94 s; simple routes 0.24-0.81 s; nothing failed |
| persistence | 5 | 3.5 | counts/thoughts stable, ticks 530 -> 531; status snapshot frozen across the probe, no restart test |
| dashboard | 5 | 4.0 | 200, 50 KB, viewport + canvas/WebGL/sphere/legend markers; not visually rendered in this pass |
| security | 5 | 4.5 | 6/6 memory routes 401 keyless, activation redacted; public graph/activity surfaces remain |
| eval | 5 | 4.0 | stage5 sealed and honestly reported; single rater, shared live memory, no stage6 yet |
| **total** | **100** | **59.5** | baseline 60.5, last 61.0 — no gain claimed on this evidence |

## What improved since the night-cycle-2 audit

- **Bakery no longer echoes at high confidence.** Audit: `done`
  0.740 on a restated task, constraints `["none stated"]`. Now:
  `low_confidence` 0.35 with the reason named (no grounded idea
  named the anchors) and constraints exactly
  `["without spending much money", "cannot deliver",
  "cannot discount"]`. Blind-library constraints also stayed
  exact. This is the specificity gate and constraint parsing
  working — bought partly with over-abstention (below).
- **Nonsense abstains cleanly.** Jealous-umbrella task:
  `low_confidence`, confidence 0.0, empty `new_idea`. The same
  nonsense as an ask, and the unknown-concept ask, also returned
  `low_confidence` with the missing link named. In stage5 the
  umbrella task was `done` at 0.42; that defect did not recur.
- **Chain surfaces stopped emitting telemetry.** `/think`,
  `/imagine` and `/own-thought` all returned empty thought,
  `emitted: false`, a composed `silent_reason`, per-word
  grounding (lived/book/none with support) and
  `source_monitoring`. Audit defect 7 (gate-failed telemetry
  shipped as thought, `idea == thought`) is fixed at the door.
- **Security surface tightened.** All six memory routes 401
  keyless, uniformly. `/activation` now redacts agent/task/idea
  and labels the redaction; keyless `/graph?limit=1` carries
  name/field/visits/connections only.
- **Ask admits its gap.** Plants/sunlight answered `done` via
  plants -> leaf -> photosynthesis, labelled book knowledge over
  2 hops, explicitly saying no held chain joins plants to
  sunlight and that step is the caller's. Vaccines honestly
  abstained instead of inventing a mechanism.

## Defects, ranked

1. **`done` headlines still carry no usable mechanism (task).**
   Blind library `done` 0.40: "Put 'books' to work for
   'reading' ... One idea is the scale it has to work at; inside
   'no smartphone app'." No library mechanism, no main risk —
   the two things asked for. Rate limiter `done` 0.45 is the
   calendar-queue frame hung on money/account ("Users moving
   for users beside account, while the rest stays put, is the
   reading"), constraints `["none stated"]` — the
   many-accounts fairness wall vanished again. Exam freeze
   `done` 0.50 splits 30 minutes across 'play', 'class',
   'teacher' blocks with no recall practice and no test,
   weaker than the audit's recall-prompt headline. The slate
   around the headlines (3-5 skeletons, perspectives,
   counterfactuals, bias flags) is real seeding value; the
   headline the mind endorses is not yet an idea.
2. **Chain surfaces now emit nothing (chain).** 3/3 silent,
   `simulation` and `person_model` explicit-none on all three.
   Chains themselves are sane (river -> water -> fish;
   river -> morning -> night -> sleep; bed -> rest ->
   exercise) and grounding is reported, but an agent polling
   think/imagine/own-thought gets no thought, no imagined
   scene and no simulation — honesty fixed, capability not
   yet shown on the live build.
3. **Template residue is measurable in feelings and frames
   (non-template).** "Curiosity is barely ahead, 2 points over
   X with Y at N close behind both, while Z is running, but
   curiosity keeps turning toward W; curiosity's deepened
   movement ..." recurred across think/imagine/own-thought
   with nouns swapped. One feelings string repeated verbatim
   twice across payloads ("The only shortfall worth naming is
   frustration, 5 points under settled..."), and the three
   low-confidence asks share one skeleton shape. Grammar slips
   ride along ("a 8 points band"). Bench frame shares can be
   low while live feelings still read as a frame.
4. **Past agent tasks still leak into memory and warnings
   (memory).** Blind library activated a stored small-shop
   task gist and warned about the "Fourth JagMind attempt for
   a completely new competition idea" failure marker — the
   same leakage as the audit, now in warnings rather than the
   headline. Exam freeze activated a prior exam task. Probing
   still ingests: `/graph?limit=1` returned a fresh node
   `apologise` (visits 1, connections 0) from the nonsense
   task minutes earlier.
5. **Calibration relevance labels still mislead (memory/task).**
   Rate limiter relevant = money, bank, savings, servant,
   household (bursty irrelevant) — identical failure to the
   audit. Exam freeze lists `remember` irrelevant while its
   own counterfactual shows exams -> remember carrying the
   idea, and a warning admits "ignoring competence
   ('remember')". Noticing still does not repair.
6. **Over-abstention on answerable work (abstention/task).**
   Bakery is answerable and now abstains; vaccines abstains
   on a mainstream mechanism. The gate trades false `done`
   for missed answers. That is the safer direction, but the
   rubric counts both, and stage5 already showed specificity
   bought at a price (mind specificity 4.025 vs alone 4.725).
7. **Latency and payload weight (latency).** Thinking routes
   1.83-5.94 s, median 4.18 s; task payloads 7.6-17.0 KB.
   Simple routes are fast (0.24-0.81 s) and nothing timed
   out, but per-step agent-loop use still pays seconds.
8. **Counts snapshot can look frozen (persistence/dashboard).**
   `/status` counts and `as_of` were identical at probe start
   and end (72,757 nodes, 223,946 edges, 1,190 thoughts)
   while ticks moved 530 -> 531 and `/graph` reported
   224,118 total edges from a later snapshot. Labelled
   snapshots explain this; a dashboard reader still sees
   totals disagree by 172 edges. No restart/persistence test
   was possible keyless in this pass, so persistence is
   scored on stability only, not proven restore.
9. **Ask wording quality (ask).** Even the good answer is
   garbled ("Leaf is linked with plant; and that serves leaf
   is used for photosynthesis"), and one ask payload carried
   a malformed zero-count phrase. Direction is honest;
   surface language is not yet clean.

## Category notes

- **Feelings (5.0/8):** the state genuinely moved across the
  probe (frustration-led at start, caution/frustration/sadness
  bunched at end, threat input named as 'afraid' feeding
  caution) and 15 of 17 feelings strings were unique. The
  frame and verbatim repeats in defect 3 cap the score.
- **Dashboard (4.0/5):** HTTP 200, 50,005 bytes, viewport meta,
  canvas/WebGL and sphere/legend markers present, title
  "JagMind · Live Mind". This pass did not render it in a
  browser, so visual quality and phone layout are unverified
  here and the score is capped accordingly.
- **Eval (4.0/5):** stage5 remains the strongest evidence:
  sealed, zero overlap, mind 10 wins / alone 8 / 22 ties,
  originality +0.78 against specificity -0.70, p = 0.81, all
  deviations stated, and the specificity gate audit caught
  13/26 recorded defect headlines. Single generator/rater and
  shared live memory keep it from full marks; stage5 tasks are
  spent, so the next claim needs a stage6.
- **Security (4.5/5):** gating and redaction behaved exactly
  as documented. Remaining exposure is deliberate-but-public:
  vocabulary graph and activation associates keyless.

## Bottom line

**59.5/100, against baseline 60.5 and last 61.0.** On this
probe the gains are real but defensive — abstention, gating,
grounding labels, constraint capture — while the offensive
surfaces the rubric weights most (task headlines, chain
thought, ask wording) did not improve in the sample, and exam
freeze regressed. The next score-moving work is headline
mechanism quality that survives the specificity gate without
over-abstaining, and chain surfaces that emit a grounded
thought instead of only refusing telemetry. Re-run this same
26-request probe after those land; identical prompts keep the
comparison honest.
