# Loop 99 Round 35 — Unlabelled Two-Course Tradeoff Binding

Date: 2026-12-28. Core-generation round, implementing section 2 of the
capacity/tradeoff/underdetermination parallel brief (unlabelled
two-course tradeoff binding + conditional candidate). Capacity
(section 1) landed in round 34; underdetermination (section 3) is
still queued.

## Defect

The values-tradeoff decision core (round 26) was label-gated: it
bound only when the task literally wrote "option X" twice, and it
emitted only with a mandatory winner (sole survivor, dominance,
lexicographic priority, or stated-weight MAUT). A decision stated
in ordinary prose — one course does this, the other does that,
which should she take — bound nothing. This round's defect hunt
verified the cost live: an unlabelled tradeoff task returned done
at 0.45 headlined by an off-question rotating-buffer operator,
with no course chosen and no flip condition; the done gate never
checked that the headline answered the asked decision. Two
discourse traps compounded it: "one option is to..." and "which
option should..." were parsed as option labels named "is" and
"should", starving any fallback binding.

## Research basis

Verified on the web this round (sources below):

- **Dominance first, weights last.** Multi-attribute utility
  theory (Keeney & Raiffa 1976) decides without numbers when one
  option is at least as good on every attribute and better on
  one; only when neither dominates do weights matter, and weights
  are the decider's, never invented.
- **Elimination by aspects.** Tversky (1972) models choice as
  sequential elimination on aspects; minimally acceptable
  thresholds eliminate and strengths elsewhere do not compensate.
  That is the right treatment for a stated wall: a course that
  needs the banned means is out, whatever its gains.
- **Strategy adapts to task structure.** Payne, Bettman &
  Johnson (1993): two options invite compensatory comparison,
  many options invite elimination. Two unlabelled courses is
  exactly the compensatory case — compare, do not abstain.
- **A conditional recommendation is a complete answer.** Pauker
  & Kassirer (1980, NEJM 302:1109-1117, the threshold approach)
  express the recommendation as a function of the deciding
  probability, with indifference at p* = H/(H+B). Sensitivity
  analysis asks how far an input must move before the preferred
  option switches; stated qualitatively when numbers are absent,
  that switch point is the honest headline.
- **Value of information names the flip fact.** Howard (1966,
  Information Value Theory): information is valuable only insofar
  as it could change the action; EVPI = EV(best with perfect
  information) − EV(best now) needs probabilities and payoffs.
  Without them EVPI must not be fabricated — but the qualitative
  core survives: name the uncertain quantities whose resolution
  could switch the recommendation. A fact that cannot flip the
  choice has zero value however uncertain it is.
- **Regret / recoverability under a hard wall.** When
  probabilities are unstated and one course's downside is
  unrecoverable inside a stated wall (reserve spent + cannot
  borrow), minimax-regret reasoning favours the course whose
  worst case is survivable — as a named rule whose precondition
  is the stated wall itself, so the caller can override it with
  real weights or probabilities. If both downsides are
  recoverable or symmetric, no default is claimed.

## Mechanism

In `operator_candidates` (deep_mind.py, section 13b), when fewer
than two labelled options bind:

1. **Decision frame required.** A choice question ("which …
   should", "what should … choose/do/pick", "should … or …?",
   "which … is better") must be present; a narrative mentioning
   two events is not a tradeoff.
2. **Discourse binding.** Pair markers in order: "one
   course/option/way/choice/plan/path … the other …", "the first
   … the second …", "either … or …". Each segment is one
   alternative, named from its own first clause (head action),
   never "option A/B" the task did not give. Question sentences
   are trimmed from segment tails. Discourse words (is, should,
   to, the, or, and, that, this, would, could) are no longer
   parsed as option labels — but "a" stays a label, since
   "option a" is real.
3. **Gain/risk slots per alternative**, keeping the task's own
   phrases: gain clauses (keeps/ensures/lasts/saves/protects/
   covers/completely/will/should…), risk clauses
   (may/might/could, leaving nothing, no reserve, nothing left),
   a three-level certainty ordinal read off modal verbs (stated-
   certain / probable / possible — an ordinal, not a
   probability), a reserve slot (preserved / spent / unstated),
   ordinal criterion comparisons via the existing comparative
   map, and wall-break detection by means family (borrow family:
   borrow/credit/loan; hire). An unstated slot is said unstated;
   nothing is filled from commonsense. Binding requires both
   segments to carry at least one gain or risk clause, else no
   candidate and abstention stays honest.
4. **Decision ladder**, first rung that decides wins, rule named:
   wall elimination (sole survivor, failed wall not compensated)
   → dominance on attributes stated for both sides only
   (unstated is unknown, never a zero; guard attributes
   certainty/reserve can veto dominance but never create it
   alone — gain content differs in kind, so a shared stated
   criterion must separate the courses) → conditional
   recommendation (minimax-regret default only when exactly one
   downside is terminal inside the stated wall and the other
   keeps a reserve; otherwise no default, flip facts = the
   stated risk clauses) → gain/risk only (both courses' slots
   plus the exact missing comparison piece). Derived fields
   carry rule, alternative names, options/gain_slots/risk_slots
   counts (honest completeness measures, Tier-0 eligible),
   flip_facts, default-or-None, asked_rule "course_tradeoff".
5. **asked_quantity** now registers "which course/option/way/
   choice/plan … should" as a choice unknown, so the coverage
   gate can judge the candidate against the asked decision.

Wording composes from the extracted slots and the rung that
fired; wall naming uses the cannot-X form so the wall gate reads
it as naming the wall, not proposing the banned means. No
probabilities, weights, or defaults are invented; a conditional
default is never presented as certain.

## Tests

tests/test_unlabelled_tradeoff.py: conditional with minimax-
regret default (reserve-keeping course), dominance in prose
(cheaper/faster/safer), wall elimination via credit under a
cannot-borrow wall, conditional without default (symmetric
risks, flip facts named), two non-tradeoff controls (narrative,
markers without decision frame), labelled tradeoff regression
(lexicographic winner unchanged). Full test_mind and bench200
results in the round log.

## Sources

- Pauker SG, Kassirer JP. The threshold approach to clinical
  decision making. N Engl J Med. 1980;302(20):1109-1117.
  https://pubmed.ncbi.nlm.nih.gov/7366635/
- Howard RA. Information value theory. IEEE Trans Syst Sci
  Cybern. 1966. Exposition:
  https://agilebrandguide.com/wiki/models/howards-value-of-information-voi/
- Tversky A. Elimination by aspects. Psychol Rev. 1972.
  https://psycnet.apa.org/doi/10.1037/h0032955
- Keeney RL, Raiffa H. Decisions with Multiple Objectives.
  Wiley, 1976 (round-26 basis, already in code).
- Payne JW, Bettman JR, Johnson EJ. The Adaptive Decision
  Maker. Cambridge, 1993.
