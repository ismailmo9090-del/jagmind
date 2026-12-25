# Night cycle 3C — language grounding, dashboard/latency defects

Date: 2026-12-26. Scope: `api.py`, `dashboard.py`, `senses.py`
(+ `test_grounding_api.py`). Nothing template-based: every new
string is composed from that moment's gate reasons, chain,
method, evidence tag, or measured counts.

## Research (verified)

- **Symbol grounding** — Harnad, S. (1990). The symbol grounding
  problem. *Physica D*, 42, 335–346. Meaning must be intrinsic,
  not parasitic on other symbols; elementary symbols ground
  bottom-up in non-symbolic (iconic/categorical) representations.
  https://web-archive.southampton.ac.uk/cogprints.org/3106/01/sgproblem1.html
  JagMind translation: a chain word is only as grounded as its
  lived episodes or book support. The API now reports that per
  word (`grounding.words[].grounded_in`: lived / book / none,
  with lived_support, support, visits, connections, source) and
  in aggregate (`lived_words`, `book_only_words`,
  `unknown_words`, `lived_share`, `grounded_share`), instead of
  presenting graph telemetry as thought.
- **Source monitoring** — Johnson, M. K., Hashtroudi, S., &
  Lindsay, D. S. (1993). Source monitoring. *Psychological
  Bulletin*, 114(1), 3–28. https://doi.org/10.1037/0033-2909.114.1.3
  Origin (perceived vs imagined vs told) is attributed from the
  qualities of the record, and misattribution is the classic
  failure. JagMind translation: every own/imagine/think payload
  carries `source_monitoring` (origin simulated / person_model /
  recalled_lived / book_only / ungrounded, `lived` boolean,
  evidence tag, method, form, emitted), derived from the actual
  simulation/person-model records, evidence prefix and grounding
  mix — a simulated scene can no longer read as lived memory,
  and book-only chains say so.

## Defects fixed

1. **Three different totals.** `/status` counted all node rows
   and `edges//2`; `/graph` unfiltered `a<b` edges;
   `/graph/full` filler-filtered vocabulary only. Local corpus
   DB: 71887/220751 vs 71855/220686 vs 71855/220668. Now one
   canonical snapshot (filtered vocabulary, both edge ends in
   it) in `api.canonical_counts()`, cached 60 s
   stale-while-revalidate (the edge join costs ~1.6 s at corpus
   scale; no poll pays it, warm thread prebuilds). `/status`,
   `/graph`, `/graph/full` all carry the same `total_*`;
   `drawn_nodes/drawn_edges` report what a payload actually
   contains; raw row counts ride labelled `raw_*`. Dashboard
   stat cards and the globe now agree; "spheres drawn" reads
   `drawn_*`, growth text names the canonical totals.
2. **Silent gate-failed telemetry emitted.** Reproduced locally:
   `/imagine?seed=river` and `/think` returned `silent: true`,
   gate `ungrounded evidence`, `silent_reason: null`, full
   neighbour-count telemetry as the thought, `idea == thought`.
   The door (`api._surface`) now enforces: `emitted` only when
   non-silent and gate-ok; silent always carries a reason
   composed from the gate's own reasons and chain; telemetry-
   shaped text (≥2 neighbour/support/visits/coherence markers)
   is withheld keyless (`withheld: {chars, telemetry, reasons}`,
   owner-only `withheld_thought`); `idea` is a distinct
   consequence or empty with `idea_status` saying why. Dashboard
   `act()` shows the silent reason instead of the withheld text.
3. **`simulation`/`person_model` null.** Always present records
   now: the real record when the tick attached one, otherwise
   an explicit absence (`label: "none"`, empty fragments/wants/
   beliefs, reason naming the method that attached nothing).
4. **Activation record silently dropped.** `_record_activation`
   indexed `idea_skeletons[0]`; an empty slate raised and the
   whole update was swallowed — the audit's empty task/idea
   after a completed task. Fixed; keyless `/activation` now
   also redacts `agent` (wave needs only seq/ts/words) and
   lists `redacted` fields. Owner sees the full record.
5. **Public graph internals.** Keyless `/graph` nodes are
   name/field/visits/connections only (created/last_used/
   support/lived_support/source are owner-only; dashboard never
   read them). `/graph/full` names/visits/lived/degree stay
   public — the globe is built from them and they are
   vocabulary, not memory. Separate owner/public cache keys so
   a redacted pack can never serve the owner or vice versa.
6. **Sense word-list mismatch.** `learned_words` kept
   duplicates and truncated silently at 15. Now deduped with
   `learned_words_total` + `learned_words_truncated`, plus
   `words` (all sensed words), `chain`, `items_total`. Items
   capped at 6; Hacker News item fetches concurrent (was 7
   sequential round trips); fetch timeout 8 s → 6 s.
7. **Latency caps/cache.** `/think` steps capped 50 → 12 with
   `steps_requested/steps_capped` reported; imagine seed capped
   at 200 chars; `/graph` limit capped 3000 → 1000; canonical
   counts SWR-cached; status/graph packs already pre-gzipped.
   Profile (local, corpus DB, 5 own-thought): candidates 3.1 s
   of 5.1 s total, store `_cached_read`/sqlite execute ~2.4 s —
   the remaining cost is mind/generation, outside this scope.

## Local probe numbers (corpus DB copy, TestClient, median of 5)

| route | median ms | notes |
|---|---:|---|
| `/status` | 4 | first 943 (canonical build), then cached |
| `/own-thought` | 206 | payload 2.1 KB with grounding |
| `/imagine?seed=river` | 299 | |
| `/think?seed=river` | 339 | |
| `/graph?limit=1` | 5 | |
| `/graph/full` | 34 | first 2641 (build+gzip), then cached |
| `/activation` | 4 | |
| `/dashboard` | 8 | JS `node --check` clean |

Counts after fix: status = graph = graph/full =
**71855 nodes / 220666 edges** (drawn 71855 / 220669 — the
graph pack was built moments before three probe thoughts added
links; drawn is labelled separately for exactly this reason).
Live audit comparison: own-thought 5986 ms, task median
3922 ms on the free tier; local medians are ~10–20× lower, so
the live cost is mostly tier CPU + candidate generation, not
the API door. Task route itself currently errors locally with
`name 'is_structure_rel' is not defined` (deep_mind/task_engine,
outside this scope — flagged, not touched).

## Tests

`test_grounding_api.py` (fastapi+httpx): canonical counts agree
across the three routes, keyless/owner graph fields, silent
telemetry withheld keyless and present for owner, emitted
imagine idea ≠ thought with simulated origin, think cap,
activation redaction + empty-slate record, sense lists match
counts (23 learned, truncated flag true). All pass.
