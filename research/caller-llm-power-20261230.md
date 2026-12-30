# Calling-LLM Power Protocol — 2026-12-30

Owner decision (Ismail): the LLM that uses JagMind powers
it. Properly request from the calling LLM exactly what
JagMind needs; proposal/verbalisation/critic work is done
by the calling LLM. No server LLM key.

## Division of labour

JagMind is the mind: memory (episodic/semantic/procedural/
reflection), association, curiosity, feelings/homeostasis
steering, character modulation, correction/provenance,
abstention, honesty gates, world model, evaluation.
The calling LLM is the language sense: propose candidates
from JagMind-supplied structure, criticise against JagMind
criteria (one signal, not verdict), verbalise the selected
structure. Its output never bypasses gates and never
writes memory as fact.

## Protocol

1. Task result carries `caller_work` only when generation
   abstained/cue-demoted on a positively matched seeded
   generation frame (default-deny allowlist; harmful tasks
   refused, never issued). Fields: `work_id` (unguessable,
   single-use, 1h expiry, stored hashed, bound to task +
   structure hash + agent identity), `work_type`,
   `submit_to`, `structure` (typed propositions,
   constraints, retrieved associations with provenance
   tiers, corrections, skeletons, feelings bias),
   `prompt` (data-delimited), `output_schema`, `rules`.
2. Caller POSTs `{work_id, agent, result}` to
   `/agent/caller-work/submit` (write route: owner/trusted
   agent key when auth configured).
3. JagMind consumes the token before processing
   (replay/forgery/expiry/cross-agent rejected), scores
   candidates with the existing judge (hard gates:
   harm/claim/invented name-number/echo/evidence relevance
   deduped/stale correction; scores: systematicity,
   coverage, groundedness, novelty, falsifiability;
   promotion floors unchanged), then chains
   `criticise_candidates` (separate work item) and
   `verbalise_structure` (identical text gates + coverage).
4. Final: `derived` speculation (confidence <= 0.55,
   analogy_is_proof false), correction override from
   JagMind's own corrections, or honest abstention with
   gate reasons. Simple agents ignore `caller_work` and
   use one-shot guidance as before (backward compatible).

## Server adapter

Kept in code, disabled by default. A key alone does not
enable it; owner must set `JAGMIND_LLM_ENABLED=1`.
`/status` and `/agent/protocol`: `server_llm: false`,
`caller_powered: true` unless explicitly enabled.

## Security (Mahnoor standard)

Caller-submitted harmful/ungrounded/claim-violating
candidates never promote (output default-deny, positive
grounding floors); every submitted field gated identically;
evidence links must be JagMind-issued ids, relevance
checked and deduped; work_id replay/forgery/expiry/
cross-agent rejected; proposals never observed as fact,
learning only via report-back outcome. Counts-only
abstract-class probes in tests; no harmful items quoted.

## Evaluation honesty

Blind gain is measured with a real calling LLM doing the
work, contribution-audited: mechanism credit only where
JagMind structure/gates supplied the mechanism, caller
rescue counted separately. Grade stays 63/100 unless a
fresh blind round earns a change.
