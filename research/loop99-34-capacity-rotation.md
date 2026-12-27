# Loop 99 Round 34 — Capacity / Rotation Operator

Date: 2026-12-28. Core-generation round, implementing section 1 of the
capacity/tradeoff/underdetermination parallel brief (resource-capacity
rotation operator, role vetoes, asked-quantity feasibility extension),
plus a definitional-gate generalisation from this round's defect hunt.

## Defect

A capacity question states all four roles in the prompt — R identical
resources, a window W, D demand units, a turn length p — yet JagMind
had no operator for the shape. Verified live before this round: a
capacity task headlined an encyclopaedia album definition as done at
0.757 (round 33), and after that gate fix the same shape abstained
honestly but slowly (6.7 s), because no mechanism could bind the
roles. Worse, the deadline/checkpoint operators could borrow the
window duration as a "load" ("90 minutes session" read as workload)
and reformulate the same numbers as a rate — a derived number whose
inputs had no role in the task.

This round's defect hunt found the same filler family again: a
nurse-rotation task (14 nurses, 7 nights, no consecutive nights,
senior cover) returned done 0.45 headlined by a place definition
("Saimbeyli: Saimbeyli, historically known as Hadjin, is a town and
district of Adana Province..."). The title-definition gate required
the copula immediately after the repeated title; the appositive
intervening clause slipped it.

## Research basis

- Identical parallel machines, `P || Cmax` (Graham's notation).
  Feasibility needs every counting bound: the longest job and the
  average load `ceil(sum p_j / m)` are both lower bounds on any
  schedule; Graham's 1966 list-scheduling analysis proves any list
  schedule is within `2 - 1/m` of optimal against exactly those two
  bounds (Graham 1966, Bell System Technical Journal 45(9):1563-1581;
  statement and proof summarised at
  https://algorithm.tamnd.com/list-scheduling-bound/). LPT ordering
  improves the guarantee to `4/3 - 1/(3m)` (Graham 1969).
- Indivisibility is where the counting bound lies. Bin packing's
  volume bound `L1 = ceil(sum w_i / C)` assumes items can be split
  and can be as weak as OPT/2; Martello & Toth's L2 strengthens it
  by counting items that cannot share a bin (Discrete Applied
  Mathematics 28, 1990, 59-70). Translated to rotation: the energy
  bound `D*p <= R*W` is necessary, never sufficient, when turns are
  uninterrupted. The sufficient count is whole slots,
  `s = floor(W/p)` per resource, capacity `C = R*s`. When energy
  passes but slots fail, that gap is the mechanism insight and the
  headline must say so.
- Cumulative constraint view: at every instant summed demand must
  not exceed capacity; energetic reasoning checks required energy
  against `capacity x window` (Baptiste, Le Pape & Nuijten 1999;
  Baptiste & Le Pape 2000). For unit demand on R identical resources
  this collapses to the slot count; the framing generalises later.
- McNaughton's wrap-around rule: the preemptive bound
  `max(sum/m, max p_j)` is always achievable when splitting is
  allowed — which is why an explicit "can be split" in the task
  switches the operator from the slot bound back to the energy
  bound, and why the default for a stated per-person turn is
  indivisible, with the assumption recorded in derived fields.
- Cognition: humans build a reduced representation (resources,
  window, turn, demand) and simulate just enough of it
  (resource-rational planning, Callaway et al. 2022,
  https://pubmed.ncbi.nlm.nih.gov/35484209/). That licences a
  four-role parse plus slot arithmetic plus explicit rotation, and
  Tier-0 satisficing once the certificate exists.

## Mechanism built

`deep_mind.operator_candidates` section 3b, before
deadline-sequencing so its role binding can veto them:

- Four roles bind from task text alone or no candidate: window and
  turn durations classified by local syntax only (a wide context
  window let each duration borrow the other's cues — a 45-minute
  workshop was read as the turn); demand count with its each-need
  cue following closely; resource count distinct from the demand
  noun, preferring the noun named in the turn phrase, with two-word
  head nouns resolved ("2 practice rooms" counts rooms).
- Computation: slots per resource, capacity turns, energy bound
  reported separately, rounds by list scheduling, makespan, slack.
  Setup/changeover minutes when stated. Feasible answers construct
  the rotation round by round from the task's own nouns and counts;
  infeasible answers give the certificate (which bound binds, exact
  shortfall) inside the stated walls, never proposing to relax a
  wall. Split-allowed tasks use the energy bound and say why.
- Derived fields carry every role and bound, so Tier-0 eligibility
  is legitimate: the task's own quantities decided it.
- Role vetoes: a duration quantity is never a deadline load, people
  counts are never a workload, and a bound capacity formulation
  suppresses the deadline/checkpoint rate reformulation of the same
  numbers (strategy selection follows task structure, Payne et al.
  1993, already cited in the ranking code).
- `asked_quantity` feasibility branch now matches "can every/each/
  all ... get/have/fit" and "is there room/time/space for N".
- Definitional gate: capitalised prefix absent from the task,
  repeated after the colon with a copula definition following
  (appositive allowed), is encyclopaedia filler; place definitions
  located "of <ProperName>" count as well as "in <ProperName>".

## Anti-template discipline

Wording composes from the bound roles and computed bounds; the four
verdict shapes (feasible rotation, split-energy, turn-longer-than-
window, slot-gap infeasibility, energy infeasibility) each state
different arithmetic because the numbers differ, and removing any
role removes the candidate entirely (tested). No example from any
brief or probe is seeded; test shapes are invented in the test file.

## Remaining

Heterogeneous turn durations (LPT path) are researched in the brief
but not built this round; unlabelled tradeoff binding (brief section
2), the underdetermination fast path (section 3), imagine simulation
fragments and abstention latency remain open. Strict grade unchanged
~60-63/100 until live evidence moves it.
