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

Raw tasks, mind outputs, answers, pairs, ratings and scores are
the `*.json` files beside this README, per stage label.

## Stage5 (sealed, not run)

40 new unseen tasks in `tasks-stage5.json`, sealed by SHA-256
in `stage5-manifest.json`; protocol, blind rubric and
unsealing checklist in `stage5-protocol.md`. Verify with
`python3 eval/seal_stage5.py`. Prepared in night cycle 1C
(measurement only); no system change was tuned to these tasks,
and they have not been run.
