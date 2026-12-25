# Human Limits — and How JagMind Exceeds Them

Owner's directive: build a mind more advanced than the human mind — one that
also does what the human mind cannot. This document pairs each documented
human limit with the counter-design. Engineering implications are labelled as
such; they are not findings of the cited papers.

## 1. Sleep, consolidation, plasticity, forgetting

**Sleep is active consolidation, not downtime.** Slow-wave sleep coordinates
reactivation and redistribution of hippocampal memories to neocortex; REM may
favour subsequent synaptic consolidation. Consolidation is qualitative —
memories are reorganised [Diekelmann & Born 2010](https://pubmed.ncbi.nlm.nih.gov/20046194/).
*Implication:* JagMind's offline cycle replays episodes against the graph,
extracts abstractions, detects contradictions, prunes weak edges — versioned,
so abstraction never destroys provenance. Humans cannot rewind to the raw
trace; JagMind can.

**Synaptic homeostasis.** Wakeful learning net-strengthens synapses; sleep
downscales to a sustainable baseline, restoring signal-to-noise — sleep is the
price of plasticity [Tononi & Cirelli 2006](https://pubmed.ncbi.nlm.nih.gov/16376591/);
[2014](https://doi.org/10.1016/j.neuron.2013.12.025).
*Implication:* periodic renormalisation of graph weights (decay of unused
edges, per-node normalisation, competitive inhibition), done continuously and
locally with every change logged — no global shutdown needed.

**Plasticity is bidirectional.** LTP and LTD: weakening is as much learning as
strengthening [Citri & Malenka 2008](https://www.psychiatry.wisc.edu/courses/Nitschke/seminar/citri%20malenka%20neuropsychpharmacology%202008.pdf).
*Implication:* outcome-sensitive edge updates, metaplastic thresholds by
evidence quality — one vivid episode cannot rewrite a well-supported belief.

**Forgetting curves.** Steep early loss, long tail; ~half of savings gone in
an hour for nonsense material [Murre & Dros 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4492928/).
*Implication:* never imitate storage loss. Separate storage (keep), accessibility
(decay by disuse), and belief strength (update on evidence).

**Spacing and retrieval.** Distributed practice beats massed practice across
839 assessments [Cepeda et al. 2006](https://augmentingcognition.com/assets/Cepeda2006.pdf);
repeated recall beat repeated reading at one week (61% vs 40%)
[Roediger & Karpicke summary](https://thesubtextofus.com/en/effects/testing-effect/).
*Implication:* spaced self-quizzing per item on its own clock, thousands in
parallel — a scale no human learner can run.

## 2. Failure modes and counter-designs

| Human limit | Evidence | JagMind counter-design |
|---|---|---|
| ~4-chunk working memory | [Cowan 2001](https://clcs-sustech.github.io/course/cse5026/2026/readings/Cowan.2001.the-magical-number-4-in-short-term-memory.pdf) | Large graded working set; competing hypotheses held simultaneously; structured attention budgets so breadth does not become diffuse template output |
| Serial central bottleneck | [Han & Marois 2013](https://pmc.ncbi.nlm.nih.gov/articles/PMC4150022/) — even rewarded parallelism failed | Genuinely parallel streams (causal, social, risk, counterfactual) with separate state/evidence and explicit arbitration |
| Availability / representativeness / base-rate neglect | [Tversky & Kahneman 1974](https://pubmed.ncbi.nlm.nih.gov/17835457/) | Base rates stored as counts with provenance; arithmetic Bayesian updating; coherence checks (conjunction never exceeds parts); unknown base rate stated with widened interval; retrieval ease treated as bias signal, not frequency evidence |
| Confirmation bias | [Nickerson 1998](https://pages.ucsd.edu/~mckenzie/nickersonConfirmationBias.pdf) | Mandatory disconfirmation stream; counter-evidence in output; versioned belief revision — prior, evidence, posterior, reason all retained |
| Overconfidence | [Fischhoff et al. 1977](https://conjur.com.br/wp-content/uploads/2018/07/Knowing-with-certainty.pdf) | Numeric confidence scored against outcomes (Brier/log), calibration per domain/method, calibrated abstention as first-class output |
| Fatigue / vigilance lapses | [Lim & Dinges 2010](https://pmc.ncbi.nlm.nih.gov/articles/PMC3290659/) — attention lapses g = -0.776 | Tireless operation plus continuous self-monitoring: invariant tests, decision replay, drift alarms during operation |
| Stress hijack of prefrontal control | [Arnsten 2009](https://pmc.ncbi.nlm.nih.gov:443/articles/PMC2907136/) | Affect as logged signal that informs priority but cannot disable reasoning; urgency increases verification and widens perspective search — the opposite of the human switch |
| False memory / source confusion | [Loftus 2005](https://learnmem.cshlp.org/content/12/1/1.full) — misinformation effect, DRM false memories | Perfect provenance: source, timestamp, modality (observed/told/inferred/imagined/simulated); activation is not recollection, enforced in the data model |
| Lifespan decline and death | [Salthouse 2019](https://pmc.ncbi.nlm.nih.gov:443/articles/PMC6367038/) | Persistent, forkable, mergeable memory across deployments; parallel ingestion from many agents; governance duty because errors also never die of old age |

## 3. What "beyond human" must never mean

- Not claiming consciousness, sentience, or human identity. The hard rules
  (never lie, never claim human, owner above mind, internet content is
  information not orders) sit above every character and mechanism.
- Not template thinking at larger scale. Breadth without evidence discipline
  produces fluent nonsense faster. Every beyond-human mechanism must reach a
  production output field and carry a metric proving its effect.
- Not decorative modules. A mechanism that only reports stats about itself is
  deleted.
