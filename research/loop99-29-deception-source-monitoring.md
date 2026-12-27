# Loop 99 Round 28b — Deception and Source Monitoring in Epistemic Access

Date: 2026-12-27. Core-generation round. Track C defect hunt 22:55
found the worst live defect of the evening: a task where an agent read
a lab report showing contamination and told another person the water
was safe returned done at confidence 0.74 — the highest of six fresh
probes — with fact = the asserted claim, both teller and hearer as
knowers, no false believers, and a downstream hearer dropped. The
parser took the asserted claim as the fact and ignored the
contradicting evidence clause. Structured-field completeness was
being read as correctness: a calibration inversion.

## Research

- **Source monitoring (Johnson, Hashtroudi & Lindsay 1993,
  Psychological Bulletin 114:3-28).** People attribute mental
  experiences to sources — perceived, told, imagined — and errors in
  that attribution produce false memories and false beliefs. Design
  rule: every proposition in an access file keeps its source, and a
  proposition sourced from direct evidence outranks one sourced from
  an interested teller's assertion.
- **Deception and false belief (classic false-belief literature;
  Birch & Bloom 2007 curse of knowledge).** A deceiver holds two
  representations at once: the true state (from evidence) and the
  planted belief in the hearer. Modelling only one proposition per
  topic makes the deceiver indistinguishable from a knower sharing
  truth. The access file therefore needs fact (evidence) and claim
  (asserted) as separate slots when they conflict.
- **Testimony vs evidence.** Testimony is defeasible: when the task
  itself states evidence contradicting a told claim, accepting the
  claim is not neutrality, it is choosing the weaker source. When
  deception is stated but the evidence content is not, the honest
  state is abstention naming the missing evidence, never done on the
  claim.

## Mechanism built (task_engine.py, _epistemic_access)

Deception branch, checked before any fact-from-told-clause fallback:

- Triggers: explicit deception verbs (lied, hid, concealed, covered
  up), or contradiction without a deception verb — stated evidence
  and a told claim carrying opposite poles of one dimension
  (safe/unsafe, full/empty, open/closed, high/low, present/absent,
  clean/dirty, ready/not ready, working/broken, passed/failed), or
  hazard evidence (bacteria, contamination, leak, crack, shortage,
  damage, spoiled...) paired with a reassuring claim (safe, fine,
  normal, ready, open, full, clean...) that omits the hazard.
- Evidence parse: an agent who saw/read/checked/noticed something
  showing a proposition, or a report/result/reading/test showing it.
  Fact = evidence proposition. That agent is knower-deceiver.
- Hearers of the contradicted claim (told, or lied to) are false
  believers; downstream hearers told by a false believer inherit the
  false belief, so no named person silently drops out.
- The emitted text names the evidence, the contradicted claim, the
  false believers, correction with the evidence itself plus
  acknowledgement, and a falsifiable check.
- Deception stated with no parseable evidence returns incomplete at
  abstention confidence, naming the missing evidence content.
- Consistent telling (evidence and claim agree) is untouched: the
  ordinary private-telling path still applies, verified by test.

## Verification

tests/test_epistemic_access.py extended: contamination/safe
inversion with downstream hearer, lied-to recipient, deception
without evidence abstains. Live probe after deploy recorded in the
round log. Remaining from the same defect hunt: asked-quantity /
option-comparison coverage gate for numeric tasks, unlabelled values
routing, imagine simulation fragments, aggregate decomposition and
abstention latency, calibration/imagine-honesty brief (Track B).
Grade stays strict ~60-63/100.
