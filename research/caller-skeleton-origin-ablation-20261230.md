# Caller Skeleton Seed, Origin Contract and Placebo Ablation — 2026-12-30

Owner order: "aur better karo, baad me live kar denge".
No deploy; Render remains suspended. Pushed only.
Calling LLM powers JagMind; no server key; gates never
bypassed; caller never writes memory.

Blind 7 state entering the round: mechanism 11/24,
generation 9/16, false-done 4 (all own promotions),
corrections 0/2 applied, JagMind-originated 0/11,
grade 62/100. Round-3 structure counts rose but content
was clause echoes and boilerplate slots; own-headline
demotion regressed on checkpoint, pooled-artefact,
diagnostic-template and bare-correction shapes; final
gates false-killed coherent mechanisms and an applied
correction total.

## What landed

1. **Mechanism skeleton seed (Kabir/Zoya/Ayaan).**
   Every issued caller structure now carries
   `mechanism_skeleton`: parts derived from JagMind's
   graph and memory — precedent relations, graph
   relations, corrected values, computed values
   (load-bearing: content the caller cannot read off
   the task alone), plus constraint walls, goal roles
   and open precedent roles. No part is a task-clause
   echo. A seed-hash ledger (`seed_hash`, part ids,
   load-bearing ids) is stored with the work item
   inside the hashed structure, so the issued seed is
   exactly the audited seed. This is structure-mapping
   applied to issuance: relations with bindings, not
   object names (Gentner 1983, verified in the round-3
   note: Cognitive Science 7(2), 155-170,
   doi:10.1207/s15516709cog0702_3).

2. **caller_added[] origin contract.** The propose
   schema requires declaring `seed_parts_used` (seed
   part ids developed) and `caller_added` (parts the
   caller originated). Origin audit is computed from
   the ledger plus overlap analysis: a relation part
   counts developed only with its binding intact
   (subject-verb-object ordered within a clause-sized
   window); mechanism content in neither task, seed
   nor declaration is undeclared caller content —
   flagged and demoted (-0.06 score), never credited
   to JagMind. Claiming an unissued seed part gates.
   Classification (seed-originated /
   seed-developed-undeclared / caller-originated) and
   seed-originated proportion ride in promotion
   provenance, so blind origin audit no longer depends
   on judge inference alone. Backward compatible:
   old candidates without declarations still score,
   flagged when undeclared content dominates.

3. **Placebo ablation harness** (`_seed_ablation`).
   The same candidates are scored against the full
   structure, the seed removed (skeleton, precedents,
   directions, chains and their evidence links gone),
   and the seed shuffled (relation bindings swapped,
   same vocabulary, broken structure). If the seed is
   load-bearing, developed load-bearing parts and
   seed-originated proportion degrade; if not, the
   numbers say decoration.

   Measured on the seeded library-tools probe
   (tests/test_caller_round4.py, deterministic):
   full — developed load-bearing 2, seed-originated
   proportion 0.667, passing 1, mean score 0.911;
   seed removed — developed 0, proportion 0.0,
   passing 0, mean score 0.891; seed shuffled —
   developed 0, proportion 0.0, passing 1, mean
   score 0.919. Honest reading: origin measures
   degrade to zero under both placebos, so the seed
   content is load-bearing for origin; candidate
   intrinsic score barely moves (shuffled even rises
   on evidence-link relevance noise), so score alone
   must never be quoted as seed contribution.

4. **Own-headline demotion shapes restored.**
   Checkpoint-pace headlines without a stated total,
   composition artefacts (internal identifiers, arrow
   records, pooled totals), supply/demand diagnostic
   templates on non-market tasks, and bare correction
   assertions against applied asks (including
   leave/arrive/when asks) demote to honest
   abstention, so caller work can issue instead.

5. **Final-gate false-kill fixes, false-done kept.**
   Value-only corrections (same words, different
   number) no longer read anchor-word overlap as
   stale assertion; a clause carrying the corrected
   value applies the correction. Single-class weak
   coherence signals (isolated/fragment/entity-noun-
   as-verb) on a multi-clause causal task-bound
   mechanism are recorded on provenance instead of
   killing it; strong salad signals still demote.
   Contrast-marked reversals (while/whereas) are the
   mechanism, not a shuffled chain. Measured on fresh
   probes: false-done shapes demoted 3/3, salad
   gated 2/2, correction applied 2/2, coherent
   mechanisms promoted 2/2.

6. **Directions, gaps, feelings from actual state.**
   Task-structure directions state roles and the
   carrier slot, never the task clause; failure
   points name the specific binding. Curiosity gaps
   name task entities no typed relation touches
   (unknown mechanism role), ranked goal-first, in
   place of graph bookkeeping. Feelings bias top
   need is the actual largest deficit with measured
   levels and strength, not a stale label.

## Weaknesses that remain

- Unseeded tasks still seed mostly roles/walls;
  load-bearing parts need graph/precedent material
  the mind may not hold. Origin proportion will
  honestly read caller-originated there.
- Ablation is measured on one deterministic probe
  candidate, not a blind set; blind origin counts
  remain the real test.
- Undeclared-content detection is stem-overlap
  based; paraphrased caller content can evade the
  ratio, and declared caller_added is taken at face
  value for proportion.
- Finite gate lexicons (Mahnoor audit 5 ceiling)
  unchanged; PASS scope remains stored classes.

No new literature was needed this round; design and
ablation evidence above are the record. Prior verified
sources stand in caller-structure-richness-20261230.md.

## Round-4 fix: Mahnoor origin-contract audit

Two scoped holes closed (Kabir/Farhan):

1. **Token declaration suppressed the undeclared
   flag.** Any non-empty `caller_added` disabled
   the flag regardless of coverage. Now declared
   text credits only the content stems it actually
   covers, and the flag judges the undeclared
   ratio that remains (> 0.55 flags and demotes,
   declaration or not). Measured on the probe
   candidate: honest declaration ratio 0.533
   unflagged; one-word/unrelated declaration
   ratio 0.733 flagged and demoted.
2. **Role-shuffled mechanism earned seed-originated
   promotion on 1/3 load-bearing developed.**
   Seed-originated classification now requires a
   minimum of the issued load-bearing seed
   actually developed: at least min(2, total)
   parts and a developed ratio >= 0.5, with a
   declared part among those developed. Honest
   2/3 still classifies seed-originated and
   promotes; shuffled 1/3 classifies
   seed-developed-insufficient. Promotion
   decision: claiming more load-bearing seed
   than was developed while below the minimum is
   an overclaim and gates (no promotion on a
   false seed claim, score also demoted); an
   honest partial claim -- only the parts
   actually developed declared -- may still
   promote under the insufficient label, because
   caller-originated work legitimately promotes
   in the caller-power design and only the
   seed-origin credit is gated. The audit now
   also reports load_bearing_total,
   developed_ratio and seed_minimum_met.
