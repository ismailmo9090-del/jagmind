# Loop99 round 39 — imagine scene construction

Date: 2026-12-28. Core-generation round (owner priority:
imagination must visibly use the seed and its constraints).
The round-30 honesty layer measured fidelity correctly but
the construction layer underneath it could not bind: seed
anchors were the first four content words in surface order,
walls were parsed as one word with their condition
discarded, a novel seed returned silence, fragment material
came only from the 30 most recent episodes, only the first
anchor steered fragment choice, the detail budget and chain
trim ate fragment internal words, fragments were never
verbalised from their episode evidence, and
`simulation_present` was true whenever the fragments list
was non-empty, including bound coverage 0.0. This round
fixes construction; the fidelity formula and its ceilings
are unchanged. No LLM inside, no new ML component, no
template generation: wording composes from seed-ledger
facts and each fragment episode's own gist window, or the
scene is an honest staged schematic naming what is unbound.

## Literature basis

**Scene construction is binding into a spatial context,
not retrieval (Hassabis, Kumaran, Vann & Maguire 2007).**
"Patients with hippocampal amnesia cannot imagine new
experiences", *PNAS* 104:1726-1731 (verified this round,
PMC1773058): patients imagining from verbal cues produced
fragmented images lacking spatial coherence — elements
retrieved, no holistic setting to bind them into. The
hippocampus provides "the spatial context into which the
disparate elements of an experience can be bound". Design
consequence: the seed ledger (place/entity/objects/time/
walls) is the scaffold, and fragments must be bound into
it role by role; word presence beside the seed is the
amnesic pattern, not the fix.

**Construction precedes elaboration (Addis, Wong &
Schacter 2007).** Event construction (getting a specific
event in mind) and elaboration (filling detail) are
separable phases. JagMind already returned the construction
incumbent; the gap was that construction bound seed words,
not fragment detail. Cut elaboration under latency, never
construction — the pre-pass still returns directly.

**Constructive episodic simulation (Schacter & Addis
2007; Madore & Schacter 2014, verified this round,
PMC4006318).** Future simulation extracts details from
distinct past episodes and recombines them flexibly;
access alone is insufficient, recombination into a coherent
spatiotemporal context is the further step. Two fragments
from one moment restaged is not simulation: the
`simulation_present` gate now requires at least two lived
fragments from distinct episode ids, bound coverage > 0,
at least two ledger roles bound, and a fragment internal
word present in the emitted text.

**Internal vs external detail is the honest metric
(Levine et al. 2002; Addis et al. 2008).** Internal details
are episodic (event/place/time/perceptual specific to the
event); external are semantic/off-event. A schematic scene
is external-only by construction and keeps its 0.45
ceiling; fidelity rises only when internal detail enters
chain and text. Fragment verbalisation uses each episode's
own gist window centred on the role word it binds.

**Event indexing (Zwaan, Langston & Graesser 1995; Zwaan &
Radvansky 1998).** Events cohere along time, space,
protagonist/entity, causation and intentionality, tracked
separately; a break on a dimension is an event boundary.
Fragment selection now scores newly covered ledger roles
first, then shared continuity dimensions, so a fragment
sharing no dimension with the ledger is priced as
juxtaposition however vivid.

**Specificity induction (Madore & Schacter 2014; Madore,
Jing & Schacter 2019).** Brief detailed recollection
selectively raises internal (not external) details in later
memory and imagination. An imagine emission that bound
lived fragments now credits the specificity carryover in
`note_emitted`, like recall/scene; a schematic imagine does
not.

**Source monitoring (Johnson, Hashtroudi & Lindsay 1993).**
Origin is attributed from qualitative characteristics;
externalisation bias is the standing error. Every staged
element carries provenance (`held`, `stated-in-seed`, lived
fragment, book scaffold) in the payload and, where claimed
in text, labelled — stated seed material never reads as
lived memory, and book fragments are labelled read/not
lived and never count toward simulation.

## Mechanism implemented

1. **Seed ledger v2 (`mind.py`).** Wall clauses are parsed
   before word selection: `without/no <noun phrase>`,
   `never <verb phrase>`, `only <prep> <noun phrase>
   (who/that/when clause)`, `only when/if <clause>`. Each
   wall record keeps kind, exact span, head and condition;
   wall span words leave the fidelity denominator as a
   clause. Working anchors are role-chosen (entity + place
   + objects in seed order + time, cap 6), never first-4
   truncation; place is also read from a locative
   preposition phrase, entity from graph field or an
   actor-before-action shape. The denominator stays every
   content word outside wall spans; `dropped_seed` names
   denominator words not anchored. Each anchor carries
   provenance `held` or `stated-in-seed`.
2. **Cue-driven fragment retrieval (`generation.py`).**
   `_imagine_cand` accepts an internal `seed_ledger`; a
   seeded imagine retrieves via `store.recall` over all
   episodes (one ledger cue, at most three per-uncovered-
   role cues), merged and deduped with the recent pool.
   `construction.retrieval` reports cue/recent/none.
   Request-source episodes (agent-task/agent-ask) are
   excluded from fragment material; fragments are tagged
   `source_kind` lived/book/asked; wall-violating fragments
   are excluded at retrieval, including conditional walls
   whose head appears without its condition.
3. **Role-coverage selection.** On the seeded path,
   fragments are chosen greedily: 2.0 per newly covered
   ledger role (role word in the episode, or one held edge
   away) + continuity dimensions + cue diagnosticity
   (recall score where present) + bridge to chosen
   fragments - fatigue - book penalty. Two fragments
   minimum for a simulation claim, up to three while roles
   remain uncovered. `prefer` for fragment words is all
   anchors + shared + role words. Detail budget 3-5 words
   per fragment on the seeded path (temporal distance and
   specificity carryover still scale it); seeded chain cap
   7 with trim protecting bound seed words and fragment
   internal words before need/branch steering words;
   ordering beyond five words is a greedy adjacency walk
   instead of subset search that dropped internals.
   Fragment records gain additive `roles_bound`,
   `internal_words`, `source_kind`, `continuity` and
   `atom` (the episode gist window); `scene_slots` fill
   from roles actually bound.
4. **Staged schematic for novel/stated seeds.** A
   content-bearing seed with no lived fragment binding —
   including a seed the graph does not hold at all — stages
   its ledger in role order with held neighbours of held
   anchors, quotes each wall span, names stated elements
   and unbound elements, and claims no invented detail:
   `form: schematic`, `simulation_present: false`, fidelity
   as measured under the 0.45 ceiling. Silence remains only
   for empty/stopword/non-English seeds.
5. **Verbalisation + flag gate.** Bound fragments are
   verbalised per fragment from their own gist window,
   place-setting first, labelled by source kind and the
   role each supplies; the counterfactual branch and
   unbound elements are stated from measured facts.
   `simulation_present` is gated as above on both the
   construction and elaboration paths, with
   `simulation_missing` naming the missing piece;
   `fidelity_detail` gains additive `roles_bound`,
   `internal_detail_count` and `wall_clauses` (span, head,
   condition, respected). A wall-clause violation caps
   fidelity at 0.35 as word violations did.

## Honest limits

Rich human-like simulation (sensory elaboration beyond
episode gist windows) is not claimed: with no LLM inside,
elaboration is bounded by lived material, and the honest
staged schematic is the floor, now staged instead of
silent. Role assignment for unheld seed words is syntactic
heuristic (locative phrase, actor-before-action), not
understanding. Conditional-wall respect is checked as
head-without-condition in fragment material; the mind does
not evaluate whether a condition holds in the world.
