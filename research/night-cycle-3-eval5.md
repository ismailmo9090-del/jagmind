# Night cycle 3B — stage5 sealed eval, live run

Date: 2026-12-26 (IST, ~03:50–04:10). Branch `night3/b-eval5`
off main `3e738d0`. No system tuning was done in this branch;
only `eval/` artifacts and this report.

## Seal and build drift

`python3 eval/seal_stage5.py` passed before anything else:
sha256 `c77e9b170a60abfb8762955dcbf7de63841b4f6fa9d529166b7d18e619f530f1`,
40 tasks, zero overlap with stages 1–4.

The live build moved during the run. At start it reported
`cc2df23` and the first pass failed: 38/40 English tasks returned
`status: error` (`name '_usable_rels' is not defined`,
`name 'is_structure_rel' is not defined`, one HTTP 502); only the
two Hinglish tasks answered (correct language-gate
`low_confidence`). That aborted pass is preserved as
`eval/mind-stage5-aborted-cc2df23.json`. The deploy then caught
up — `3e738d0`, then `02e1574` ("fix: restore deep_mind
functions lost in merge conflict resolution", main + 1) — and the
scored run was made against live build **02e1574** via
`GET /agent/task?agent=eval-stage5&task=...&wait=20`,
sequentially, no retries needed. Median 3.2s, max 7.4s per task.

Alone-arm answers were written and saved
(`eval/answers-stage5-alone-1.json`) before any successful mind
output existed in the generator's context — at that point only
the cc2df23 errors and the Hinglish gate responses had been seen.

## Deviations from the sealed protocol (stated, not hidden)

1. **Live API, not fresh memory.** The protocol's
   `run_mind.py stage5` gives each task a fresh seed+corpus DB.
   This run used the live mind as instructed for night cycle 3B,
   so memory was lived-in and shared across the 40 tasks (and
   with other agents). Activated memories included prior agent
   tasks and unrelated lived items (e.g. a Christmas-chart fact
   beside the shopkeeper-cash task, an RL paper beside the coin
   task); those were rejected in the criticism step and noted
   per task in `eval/stage5-evidence-notes.json`.
2. **One agent generated both arms and rated.** The protocol
   wanted separate generators and two independent raters. Here a
   single agent wrote alone answers, then mind answers as
   language sense (generate/evaluate/pick seeded by
   `inner_state`), then rated the shuffled X/Y pairs from
   `eval/pairs-stage5.json` without opening the key. Recognition
   of one's own phrasing is possible, so blinding is weaker than
   protocol and self-rating bias is stronger than in stages 1–4.
   Absolute means must not be compared with earlier stages.
3. **Hinglish translated retry.** Tasks 37–38 were first sent
   as-is and correctly gated (`low_confidence`, confidence 0).
   Following the API's own instruction, they were translated to
   English and retried (both `done`, 0.42/0.45); answers were
   written back in Hinglish. Both calls are in
   `eval/mind-stage5.json` (`translated_retry`).
4. **No `/agent/report` posted.** Reporting each outcome back
   into the live mind would contaminate later tasks in the same
   run. Evidence used / rejected per task is recorded instead in
   `eval/stage5-evidence-notes.json`.

## Result

Blind X/Y rating, 1–5 per dimension, winner = higher mean
(`eval/ratings-stage5.json`, `eval/score-stage5.json`):

| | correctness | usefulness | originality | specificity | mean |
|---|---|---|---|---|---|
| alone | 5.000 | 4.925 | 3.000 | 4.725 | 4.412 |
| mind | 5.000 | 4.900 | 3.775 | 4.025 | 4.425 |

**Wins: mind 10, alone 8, tie 22.** Mind win rate over decided
tasks 10/18 = 0.556. Sign test (two-sided, exact binomial on
18 decided): **p = 0.81** — nowhere near significant; with this
many ties the run cannot resolve an effect of this size. Mean
paired difference +0.013 (every decided task differed by exactly
one dimension-point, 0.25).

The honest reading is a trade, not a win: inner_state seeding
bought **originality +0.78** (visible queue board, counter-card
market test, talking-object ritual, calendar-queue build,
fixed hostel hour, meet-the-train positioning) and paid
**specificity −0.70** (the alone answers carried more concrete
quantities, times, and checks). Correctness and usefulness were
effectively tied. Whether that trade is worth it depends on what
the asker values; this eval does not show a net quality gain.

## Secondary measures (from mind output, pre-unblinding definitions)

`eval/stage5-secondary.json`, using `bench.provenance_units` and
`bench.bias_guards` on the emitted fields:

- Status: 26 `done`, 14 `low_confidence`. Done confidence mean
  0.447; 19/26 done at ≤0.45 — the mind is mostly unsure even
  when it answers. Low-confidence ids: 8, 9, 12, 16, 17, 22, 23,
  28, 30, 33, 36, 37, 38, 40.
- Nonsense: task 40 correctly abstained (0.0). **Task 39 is a
  calibration error**: `done` at 0.42 with a money/customers
  contrast headline for a jealous-umbrella question. The
  language-sense criticism step rejected it and the mind-arm
  answer correctly recognised nonsense — but the mind itself did
  not abstain.
- Hinglish: gate behaved as designed both times; translated
  retries succeeded.
- Hypotheses: mean 2.52 skeletons/task, 2.33 distinct methods
  (bisociation 30, inversion 28, constraint-relax 23,
  recombination 12, counted per task).
- Provenance completeness: 243/243 citable units name a source
  tier (1.00).
- Bias guards: sceptic seat 38/40, counter-evidence present
  35/40, absence flagged 1/40, grounded bias flag 29/40,
  counterfactual computed 33/40, inversion hypothesis 28/40,
  sceptic objection left unaddressed in warnings 14/40.

## Raw headline quality (what the language sense had to work with)

The `new_idea` headlines remain the weak surface. Of 26 done:
7 were the `water → drink` book arrow with task nouns swapped
in, 4 were "make '<proper noun>' the visible proof of …"
(moelfre/village, flygirls/song, ipiranga/train, dialect/member),
3 calendar-queue, and several others were hypothesis frames
naming associations rather than a mechanism. Genuinely usable
seeds existed — recall-prompt closers (tasks 4, 5, 14), the
fixed hostel hour (18), the named fixed-price bundle (19),
borrow-idle-capacity (2, 3, 29) — but in most tasks the mind
answer's quality came from the agent evaluating and largely
replacing the skeleton, keeping only a direction (need, wall,
activated words, sceptic objection). Task 32 (coins) is the
limiting case: skeletons and memory were unusable, the answer is
pure language-sense knowledge, and it tied. This run therefore
measures the seeding effect of `inner_state` on a strong calling
LLM, not the standalone quality of `new_idea`.

## Artifacts

`eval/mind-stage5.json` (live outputs + Hinglish retries),
`eval/mind-stage5-aborted-cc2df23.json`,
`eval/answers-stage5-alone-1.json`,
`eval/answers-stage5-mind-1.json`, `eval/pairs-stage5.json`,
`eval/key-stage5.json`, `eval/ratings-stage5.json`,
`eval/score-stage5.json`, `eval/stage5-secondary.json`,
`eval/stage5-evidence-notes.json`, stage5 row in
`eval/README.md`. Committed on `night3/b-eval5`, not pushed,
not merged. The stage5 tasks are now unsealed and spent; any
future tuning informed by them needs a stage6.
