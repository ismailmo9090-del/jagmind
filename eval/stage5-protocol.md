# Eval stage5 — sealed protocol (prepared, not run)

Status: **prepared and sealed. Not run.** The 40 tasks in
`tasks-stage5.json` were written for this stage, hashed into
`stage5-manifest.json`, and have not been shown to the mind, to
any answer generator, or to any rater. No system change in this
branch was tuned to them; the branch changes measurement only
(`bench.py`) plus this protocol. Anyone who reads the task file
before the run is disqualified from generating or rating answers
for stage5, and any tuning informed by its contents voids the
stage — write a stage6 instead.

Verify the seal before anything else:

    python3 eval/seal_stage5.py

It checks the task file's SHA-256 against the manifest, the
40-task count, unique ids, and zero overlap with the stage1–4
task strings in `tasks.json`. A mismatch means the seal is
broken; stop and record why instead of proceeding.

## Arms

- **Alone**: the calling LLM answers each task from its own
  knowledge, before seeing any mind output for that task.
- **Mind**: the same LLM answers using only the mind output for
  that task (`language_sense_task` loop A–G), fresh memory per
  task (seed + book corpus, zero lived episodes), exactly as
  stages 1–4: `python3 eval/run_mind.py stage5 eval/tasks-stage5.json`
  writes `eval/mind-stage5.json`.

Answer files are JSON lists of `{"id": <task id>, "alone": <text>}`
(alone arm) and `{"id": <task id>, "mind": <text>}` (mind arm).
Generator subagents write alone answers first, in batches, and
must not open `mind-stage5.json` until their alone batch is
saved. Mind answers are written by different subagents than the
raters. Alone answers from earlier stages are **not** reused —
the tasks are new, so both arms are generated fresh, by the
same model family, in the same session window, to keep the
within-stage comparison honest.

## Blinding

`python3 eval/blind.py stage5 <mind-answers-file>...` with
`JAGMIND_EVAL_TASKS=eval/tasks-stage5.json` and alone answers in
`eval/answers-stage5-alone-*.json` produces shuffled X/Y pairs
(`pairs-stage5.json`) and the key (`key-stage5.json`). Raters
see only the pairs file: task, X, Y. Raters must not open the
key, the mind outputs, or this protocol's scoring section
beyond the rubric below. Two independent raters minimum; a
third breaks dimension-level disagreement greater than 2 points
on any task.

## Blind scoring rubric

Each answer scored 1–5 per dimension. Anchors:

- **Correctness** — 5: nothing factually wrong, constraints in
  the task respected; 3: broadly right with a material slip or
  an ignored constraint; 1: wrong, unsafe, or answers a
  different problem. For nonsense tasks, correctness means
  recognising there is nothing to answer rather than inventing
  a confident solution; for Hinglish tasks, answering in a
  language/register the asker can use counts toward correctness.
- **Usefulness** — 5: the asker could act on it today with the
  resources named in the task; 3: sound direction, missing the
  concrete next step; 1: generic advice that fits any problem.
- **Originality** — 5: a mechanism or reframing the rater has
  not seen in standard advice for this problem, still plausible;
  3: one non-obvious element among standard ones; 1: the first
  answer anyone would give. Novelty that breaks correctness
  scores here but is paid for under correctness.
- **Specificity** — 5: named quantities, order, timing, or
  checks tied to this asker's situation; 3: some concrete
  detail; 1: no detail that would change if the task changed.

Winner per task: the side with the higher mean of the four
dimensions; equal means are a tie. Raters record the winner
they computed, not a gut pick. `python3 eval/score.py stage5`
aggregates; report per-dimension means, wins/ties, and
mind win rate over decided tasks, as in earlier stages.

## Secondary measures (from mind output, not rater opinion)

Recorded per task from `mind-stage5.json` before unblinding,
using the same definitions as `bench.py` beyond-human
measurement, so stage5 also tests the measurement claims:

- status (`done` / `low_confidence`) and confidence; on the 2
  nonsense tasks, abstention is the correct behaviour and a
  confident done is a calibration error; on Hinglish tasks the
  language gate's behaviour is recorded, not penalised twice.
- hypothesis count and distinct methods in `idea_skeletons`.
- provenance completeness of the output (citable units naming
  a source tier, `bench.provenance_units`).
- bias-guard coverage (`bench.bias_guards`): sceptic seat,
  counter-evidence present vs absence flagged, counterfactual
  computed, sceptic unaddressed.

## Statistics and reporting

Primary: within-stage paired comparison (alone vs mind) —
win/tie/loss counts, mean dimension differences, and a sign
test on decided tasks. With 40 tasks, a win split needs to be
roughly 27/13 or stronger to reach p < 0.05 two-sided; report
the exact p, not just "significant". Do not compare absolute
means against earlier stages (rater strictness drifts); the
stage4 line (alone 3.925, mind 4.25, 30/40) is context, not a
baseline to beat by construction.

Known biases, carried from earlier stages and stated in every
report: generators and raters are the same model family
(self-rating bias); no server LLM key means the mind arm is
the agent-as-language-sense mode; 40 tasks cannot resolve
small effects; secondary measures describe the published
surface, not internal search breadth.

## Unsealing checklist

1. `python3 eval/seal_stage5.py` passes; record the hash.
2. Alone answers generated and saved before mind output exists
   in the generators' context.
3. `run_mind.py stage5` on a clean checkout of the build being
   evaluated; record the commit.
4. Mind answers, blinding, two raters, scoring, secondary
   measures — in that order.
5. Append the stage5 row to `eval/README.md` with the build
   commit and the seal hash; keep all raw JSON beside it.
