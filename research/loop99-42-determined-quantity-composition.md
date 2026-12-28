# Loop99 round 42 — Determined-quantity composition chains

## Defects (Track B brief, defect hunt 2026-12-28, build 53a9755)
Four determined shapes abstained after seconds of association
although every operand was stated: people minus unavailable
times a per-person cap against demand; enumerated parts,
fraction reserve, equal split; feasible interval from lower
and upper bounds with an incumbent value; sequential yield
stages. The ledger dispatched to three hard-coded shapes, so
a derived value from one shape could never feed another, and
unrecognised ask forms (can the roster cover N, what range
works) disabled the ledger before parsing began.

## Research basis (verified this round)
- Situation model before operations: Kintsch & Greeno (1985)
  model word-problem solving as a text base plus a situation
  model whose set schemas carry object/quantity/role slots;
  operations are chosen against that model.
  https://psycnet.apa.org/record/1985-14055-001
- Direct translation is the failure mode: Hegarty, Mayer &
  Monk (1995) — unsuccessful solvers select numbers and
  keywords; successful solvers build a model of the situation
  and plan from it.
  https://psycnet.apa.org/doi/10.1037/0022-0663.87.1.18
- Multiplicative structures are one conceptual field:
  Vergnaud (1983) — "it would be misleading to separate
  studies on multiplication, division, fraction, ratio,
  rational number ... dimensional analysis"; they are
  interconnected, not independent skills. Capacity against
  demand, reserve-then-split and sequential yield are one
  typed product/quotient field: each step's output sort must
  match the next step's input sort. Verified at the author's
  own text this round.
  https://www.gerard-vergnaud.org/texts/gvergnaud_1983_multiplicative-structures_acquisition-mathematics.pdf
- Sequential percentages compound on a changing base; adding
  them is the documented error (Chen & Rao 2007): percentages
  on different bases cannot be directly combined, so each
  stage node carries its base reference (survivors, or the
  original when the task says so) and composition multiplies
  factors. http://assets.csom.umn.edu/assets/93678.pdf
- Feasible interval is intersection of possibility sets:
  mental-models theory envisages the possibilities consistent
  with the premises (Johnson-Laird 2010); interval constraint
  propagation (Hyvonen 1989) gives the machine form — each
  bound an interval, consistency a non-empty intersection,
  over-constrained situations still yielding necessary
  conditions instead of halting.
  https://ijcai.org/proceedings/1989/0191.pdf
- Means-ends relevance (Newell & Simon): a composition only
  headlines if its derived sort is the asked sort. Choice
  asks never enter the ledger (round-40 suppression supreme).

## Mechanisms implemented (deep_mind.stated_quantity_ledger)
1. Asked forms: can cover/meet/handle/staff N (with target),
   are/will ... enough, feasible-interval forms (what range
   works, who has to move, how far must ... move) as
   kind=feasibility, form=interval — additive only.
2. New typed nodes parsed clause-scoped: per_person_cap
   (at_most vs exactly kept apart), people_total, unavailable,
   part (enumerated same-noun numerals, only in reserve/split
   chain context so rival totals keep conflict treatment),
   reserve_fraction (fraction word, one-in-N, percent — the
   governing reserve verb decides the role), split_groups,
   yield_stage (factor, verb, base_ref, base explicit or
   defaulted-and-stated), base_count, bound_low/bound_high
   (sort discipline: a numeral claimed by a per-person cap is
   not a bound), incumbent.
3. Composition rules over the nodes, wording rendered from
   the fired chain in dependency order:
   - available = people - unavailable; ceiling = available x
     cap; compare with demand. A ceiling below demand proves
     infeasibility; at or above, feasibility headlines only
     with the fungibility check stated, and a stated per-day
     limit blocks the fungible headline (day distribution
     named missing instead).
   - part_sum -> after_reserve -> per_group_split, with
     non-divisible discrete splits naming the remainder and
     partial composition (no split count) naming the derived
     sum/reserve plus the missing group count.
   - interval_intersect = [max lowers, min uppers]; empty
     names the binding gap and smallest changes both ways;
     incumbent outside names the side that moves and the exact
     distance; inside names both slacks, nobody moves.
   - yield_chain multiplies stage factors in stated order,
     each stage's base named in the derivation; a stage of
     the original subtracts its loss from the original base;
     no base count abstains naming the starting count.
4. Numeral-coverage gate on every new done headline: every
   stated numeral must be assigned to a node or the asked
   target; an unassigned numeral blocks done and is named.
   This is the anti-direct-translation gate — no silently
   ignored operand.
5. Additive ledger fields only: derived available_people,
   supply_ceiling, part_total, reserve_amount, after_reserve,
   per_group, survivors, stage_bases, feasible_interval,
   incumbent_distance; relations carry rule/operands/value.

## Tests
tests/test_determined_quantity_coverage.py: paired controls
for all four chains (unavailable flip, exact-ceiling,
per-day block; percent reserve, remainder, missing split;
incumbent inside, empty interval, bounds only; original-base
flip, survival phrasing, missing base), coverage honesty,
choice-shape guard. Existing ledger/netflow/asked/under-
determined/operator suites unchanged and green.

## Honest limits
Composition is still rule-based over parsed node types, not a
general fixpoint over arbitrary sort algebra; shapes outside
the node table still fall through to the pipeline. Epistemic
access-fact layer (brief slice 7) and wave gates remain.
Strict grade stays ~60-63/100 until live evidence moves it.
