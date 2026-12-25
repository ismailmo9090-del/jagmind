# JagMind eval: LLM alone vs LLM + JagMind

40 unseen tasks (`tasks.json`): business, study, health, farming,
coding, relationships, local services, creator, money, daily life,
lateral puzzles, cross-domain transfer, Hindi/Hinglish, nonsense.
Fresh memory per task (seed + book corpus, zero lived episodes):
`run_mind.py <label>` copies a fresh base DB per task.

Protocol: generator subagents wrote alone answers before seeing
mind output (reused across stages), then mind answers from the
mind output only. Separate rater subagents blind-rated shuffled
X/Y pairs (`pairs-*.json`, key in `key-*.json`) 1-5 on
correctness, usefulness, originality, specificity. `score.py`.

No server LLM key was configured during eval: B arm is the
agent-as-language-sense mode (subagent = calling LLM following
`language_sense_task`), which is what the server implements when
`JAGMIND_LLM_API_KEY` is absent. Self-rating bias: generators and
raters are the same model family; rater strictness varies between
stages, so compare within a stage (alone vs mind), not absolute
means across stages.

## Scores (within-stage, mean of 4 dims, win = mind wins)

| stage | change | alone | mind | mind wins |
|---|---|---|---|---|
| baseline | build 7d3bb92, verbalize skeleton | 4.51 | 1.93 | 0/40 |
| stage1 | fact memories + structural retrieval + evidence + need fix | 3.89 | 3.87 | 13, tie 14 |
| stage2 | evidence headline, low_confidence, loop A-G instructions | 4.19 | 4.39 | 27/40 |
| stage3 | template removal, security gating, audit fixes | 3.88 | 4.19 | 31/40 |
| stage4 | quality5: dedupe, feelings, sense, corpus v2, gate contract, no templates | 3.925 | 4.25 | 30/40, tie 3 |
| stage5 | live API build 02e1574, sealed tasks, single generator+rater (see research/night-cycle-3-eval5.md) | 4.412 | 4.425 | 10/40, tie 22, alone 8; sign p=0.81 |

Raw tasks, mind outputs, answers, pairs, ratings and scores are
the `*.json` files beside this README, per stage label.

## Stage5 (run 2026-12-26, night cycle 3B)

Seal verified before unsealing: sha256
`c77e9b170a60abfb8762955dcbf7de63841b4f6fa9d529166b7d18e619f530f1`,
40 tasks. Run against the live API (`wait=20`), not fresh-memory
local: build drifted cc2df23 (broken, aborted attempt kept in
`mind-stage5-aborted-cc2df23.json`) to 02e1574 for the scored run.
Alone answers were saved before any successful mind output.
Deviations from `stage5-protocol.md`, stated plainly: one agent
generated both arms and rated the shuffled X/Y pairs (protocol
wanted separate generators and two raters), and live memory is
not fresh per task. Result: mind 10, alone 8, tie 22; means
alone 4.412, mind 4.425; originality 3.0 -> 3.775, specificity
4.725 -> 4.025; sign test on decided tasks p=0.81 (not
significant). Full report: `research/night-cycle-3-eval5.md`.
Raw files: `mind-stage5.json`, `answers-stage5-*.json`,
`pairs-stage5.json`, `key-stage5.json`, `ratings-stage5.json`,
`score-stage5.json`, `stage5-secondary.json`,
`stage5-evidence-notes.json`.
