# Night cycle 1C — beyond-human measurement

Measurement only. This cycle changed no thinking mechanism: it
added instruments (`bench.py` `beyond` section), a sealed eval
stage5 (`eval/stage5-protocol.md`), and this document. The point
is to state exactly which "beyond human" claims the emitted
output supports today, and which it does not, before anyone
builds more mechanism on top of an unmeasured claim.

Numbers below are from two `bench.py 200` runs on this branch
(bench mind: 10 lived samples + ticks, offline). Run-to-run
variation exists because store SQL `RANDOM()` is unseeded; where
the two runs differ, both values are given as a range. This is
not the corpus-loaded production mind, and n is small
(20 surface tasks, 12 labelled calibration tasks). Treat every
number as an instrument reading, not a capability proof.

## 1. Many hypotheses vs working-memory limits

Human reference: the focus of attention holds roughly 3–5
meaningful chunks in young adults when rehearsal and recoding
are blocked — Cowan's "magical number 4" reconsideration
([Cowan 2010 summary](https://pmc.ncbi.nlm.nih.gov/articles/PMC2864034/)).
Central response selection also behaves as a serial bottleneck:
even when parallel processing was more efficient and financially
rewarded, participants still failed to process two response
selections in parallel
([Han & Marois 2013](https://pmc.ncbi.nlm.nih.gov/articles/PMC4150022/)).

Instrument: per task, count emitted `idea_skeletons`
(hypotheses), their distinct methods, method-mix entropy, and
mean pairwise Jaccard distance of content words
(`bench.hypothesis_diversity`). Also a composite working set
(hypotheses + perspective seats + counterfactuals) and the
association slate size/fields.

Readings (20 tasks, 11 done):

| measure | value |
|---|---|
| hypotheses per task, mean / max | 2.05–2.10 / 3–4 |
| hypotheses per done task, mean | 3.0–3.09 |
| share of tasks with >4 hypotheses | **0.00** |
| distinct methods per done task | 3.0–3.09 (all of them) |
| method entropy (done) | 1.00 |
| pairwise Jaccard distance (done) | 0.76–0.78 |
| associations per task / fields | 8.0 / 3.55–3.75 |
| working set mean / max | 6.7–6.8 / 8 |
| share of tasks working set >4 | 0.95 |

Honest reading: the published surface never holds more than
4 hypotheses at once, so a many-hypothesis claim is **not
supported** at the surface an agent actually receives. What is
supported: the hypotheses it does emit are method-diverse
(every done task's skeletons use distinct methods, entropy
1.0) and lexically non-redundant (Jaccard distance ~0.77, not
one idea relabelled). The working-set composite (6.7 mean)
exceeds 4 on 95% of tasks, but seats and counterfactuals are
not chunks in Cowan's sense and the comparison must not be
sold as one; it shows breadth of simultaneous structure, not
a working-memory measurement. Internal search may consider
more candidates than it emits — this instrument cannot see
that, and no claim is made from it.

## 2. Calibration, Brier/ECE, and the feedback loop

Human reference: superforecasters in the Good Judgment
tournaments maintained accuracy across hundreds of questions
over years, scored by Brier score, with training, teaming and
tracking as performance boosters
([Mellers et al. 2015](https://pubmed.ncbi.nlm.nih.gov/25987508/));
a decade on, elite forecasters still updated more often and in
smaller steps than the open crowd (~11 forecasts per question,
mean step 0.036, vs 2.8 and 0.059)
([Good Judgment](https://goodjudgment.substack.com/p/superforecasters-a-decade-of-stochastic)).
The Brier score is a strictly proper scoring rule — honest
probabilities uniquely minimise the expected score
(Gneiting & Raftery 2007, DOI 10.1198/016214506000001437,
[reference](https://github.com/joshspeagle/cd_sbi/blob/HEAD/references/GneitingRaftery2007.md)).
ECE is the bin-weighted gap between mean confidence and
outcome rate; it depends on binning and is noisy in small bins
([Guo et al. 2017](http://proceedings.mlr.press/v70/guo17a/guo17a.pdf)
use 15 bins on thousands of predictions — our 5 bins on 12
tasks is a coarse instrument by comparison).

Instruments: existing ECE/Brier/coverage-risk on the 12
labelled tasks, now extended with log loss, AUC, sharpness,
distinct confidence values and reliability bins
(`bench._calibration_scores`); `bench.feedback_loop_scores`
over scored feedback records (ECE/Brier/log loss/AUC/
sharpness/base rate/confidence gap/chronological split-half);
and a closed-loop probe: score the labelled set, report the
known outcome for every done prediction through
`mind.feedback`, re-run the same tasks, re-score.

Readings:

| measure | value |
|---|---|
| labelled set ECE / Brier / log loss | 0.073–0.076 / 0.063 / 0.20 |
| labelled set AUC / sharpness | 0.97 / 0.36 |
| distinct confidence values (12 tasks) | 8 |
| mean confidence: known / unknown / nonsense / wrong-sense | 0.76 / 0.05 / 0.00 / 0.24 |
| abstention: known / unknown / nonsense / wrong-sense | 0 / 1.0 / 1.0 / 0.5 |
| feedback given in loop probe | 6–7 done predictions |
| Brier before → after feedback | 0.044–0.059 → 0.037–0.048 |
| ECE before → after | 0.124–0.159 → 0.115–0.146 |
| mean confidence delta: known / wrong-sense | +0.013 / −0.020…−0.042 |
| feedback records n / Brier / gap | 6–7 / 0.083–0.096 / −0.04…+0.03 |

Honest reading: on this small labelled set the mind separates
held from unheld material well (AUC 0.97–1.0 in the loop
probe) and abstains completely on unknown/nonsense classes.
The feedback loop moves in the right direction — confidence
rises slightly where outcomes worked and falls where they did
not, Brier and ECE both improve after one round — but with
6–7 feedback records and labels true by construction, this
shows the loop is wired and sign-correct, not that it
calibrates against the real world. Nothing here is comparable
to superforecaster numbers: different task type (groundedness
of own answer vs geopolitical events), n=12 vs hundreds of
questions, and no longitudinal tracking. The superforecasting
lesson actually imported is procedural: score every stated
confidence against its outcome, update in small steps, keep
the record — which is what `feedback_records` now measures.
Sharpness is reported beside ECE so a calibrated constant
forecast (ECE 0, sharpness 0, AUC 0.5) can never read as skill.

## 3. Provenance completeness vs source monitoring

Human reference: people do not store a source tag with a
memory; source is attributed at retrieval from the memory's
qualities, and misattribution is routine when sources feel
alike (Johnson, Hashtroudi & Lindsay 1993,
[Source monitoring](https://psycnet.apa.org:443/doi/10.1037/0033-2909.114.1.3)).
A system that stores provenance at write time can, in
principle, do what human memory cannot — if the stored
provenance actually reaches the output.

Instrument: every citable unit of a task output (headline,
each skeleton, each relation, each activated memory, each
evidence case, each book fact, the provenance row) counts as
cited only if it names a classifiable source tier — lived /
book / request / prior (`bench.provenance_units`,
`bench.source_tier`). Observer labels are not tiers; a
headline tier without cited words counts as uncited; a
`book_facts` entry whose source reads `relation` is counted
lived, because that is what it claims.

Readings: provenance completeness **1.00** (155/155 units) in
the second run; 0.949 (148/156) in the first, before
`association` and joined `a+b` structure sources were
classified as the prior/mixed tiers they honestly are. Tier
mix is the informative part once completeness saturates:
skeletons 29 lived / 12 prior; headlines 8 lived / 1 request /
2 prior of 11; relations 15 lived / 1 request; book facts
14 lived / 1 request / 0 book on this bench mind.

Honest reading: supported — every citable unit on these tasks
names its tier, including the unflattering ones (prior-only
headlines are labelled prior, not dressed as memory). Not
supported: completeness of *citation* is not correctness of
*citation*. This instrument does not verify that a cited lived
source actually entails the claim built on it, and the bench
mind has almost no book tier to test book provenance against.
The next instrument worth building is entailment spot-checks
on cited units, not a higher completeness percentage.

## 4. Bias guards vs consider-the-opposite

Human reference: considering a plausible alternative outcome
— not only the opposite — debiases likelihood judgments, by
making people spontaneously consider further alternatives;
the alternative must seem plausible to work (Hirt & Markman
1995, [Multiple explanation](https://psycnet.apa.org/record/1996-13589-001)).

Instrument: per-guard coverage over the 20 tasks
(`bench.bias_guards`), each guard judged from emitted fields:
sceptic seat with objection + evidence words; counter-evidence
present; absence of counter-evidence explicitly flagged;
any grounded bias flag; computed counterfactual; inversion
hypothesis; sceptic objection left unaddressed.

Readings:

| guard | coverage |
|---|---|
| sceptic seat | 1.00 |
| grounded bias flag | 0.95 |
| counterfactual computed | 0.95 |
| inversion hypothesis | 0.65–0.70 |
| counter-evidence present | 0.15–0.20 |
| absence of counter-evidence flagged | 0.35 |
| either counter guard | 0.55 |
| sceptic objection unaddressed | **0.80** |

Flag mix: `unstated_constraint` 18, `one_sided_evidence` 7,
no other flag types fired on these tasks.

Honest reading: the seats and flags exist on nearly every
task, and an inversion (consider-the-opposite as a generated
hypothesis) appears on about two-thirds. But the guard that
matters most in the human literature — actually holding the
opposing evidence and answering the objection — is the
weakest: counter-evidence is present on only 15–20% of tasks,
45% have neither counter-evidence nor a flag naming its
absence, and the sceptic objection is left unaddressed on
80%. A seat nobody answers is decoration; by that standard
the bias-guard claim is **not yet supported**, and this
instrument now makes the gap a number that must move.

## 5. Eval stage5 (sealed)

40 new unseen tasks (`eval/tasks-stage5.json`, SHA-256
`c77e9b170a60abfb8762955dcbf7de63841b4f6fa9d529166b7d18e619f530f1`),
protocol and blind rubric in `eval/stage5-protocol.md`, seal
verified by `eval/seal_stage5.py`. Not run; nothing in this
branch was tuned to the tasks. Stage5 also records the
secondary measures above per task, so the next build is
judged on answer quality and on these instruments together.

## Claims ledger

Supported by this measurement, at bench scale:

- Emitted hypotheses are method-diverse and non-redundant
  (distinct methods = count, Jaccard distance ~0.77).
- Simultaneous emitted structure (hypotheses + seats +
  counterfactual) exceeds 4 items on 95% of tasks.
- Confidence separates held from unheld material (AUC ~0.97)
  with complete abstention on unknown/nonsense classes.
- The feedback loop is closed and sign-correct over one round.
- Every citable output unit names a source tier, priors
  labelled as priors.

Not supported, and not claimed:

- Many-hypothesis breadth beyond human working memory:
  emitted hypotheses never exceeded 4 per task.
- Superforecaster-grade calibration: n=12, labels by
  construction, no longitudinal record yet.
- Citation correctness/entailment: completeness measured,
  entailment not.
- Effective bias guarding: counter-evidence usually absent,
  sceptic objection unaddressed on 80% of tasks.
- Anything about the corpus-loaded production mind or real
  user tasks: bench mind, 20+12 tasks, offline.

## Sources

- Cowan, working-memory capacity 3–5 chunks:
  https://pmc.ncbi.nlm.nih.gov/articles/PMC2864034/
- Han & Marois 2013, serial bottleneck despite reward:
  https://pmc.ncbi.nlm.nih.gov/articles/PMC4150022/
- Johnson, Hashtroudi & Lindsay 1993, source monitoring:
  https://psycnet.apa.org:443/doi/10.1037/0033-2909.114.1.3
- Hirt & Markman 1995, multiple explanation debiasing:
  https://psycnet.apa.org/record/1996-13589-001
- Gneiting & Raftery 2007, strictly proper scoring rules,
  DOI 10.1198/016214506000001437:
  https://github.com/joshspeagle/cd_sbi/blob/HEAD/references/GneitingRaftery2007.md
- Guo et al. 2017, ECE and calibration:
  http://proceedings.mlr.press/v70/guo17a/guo17a.pdf
- Mellers et al. 2015, superforecasters:
  https://pubmed.ncbi.nlm.nih.gov/25987508/
- Good Judgment, superforecasters a decade on:
  https://goodjudgment.substack.com/p/superforecasters-a-decade-of-stochastic
