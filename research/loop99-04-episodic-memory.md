# Loop 99, round 4 — episodic memory: diagnostic cues, encoding specificity, pattern separation

Date: 2026-12-27. State in rotation: episodic memory (next:
semantic memory). Files: `store.py` (`Store.recall`),
`tests/test_episodic_memory.py`, one threshold note in
`tests/test_night4_sleep.py`.

## Research (this round, verified sources)

- Tulving, E. & Thomson, D. M. (1973), "Encoding specificity
  and retrieval processes in episodic memory", *Psychological
  Review* 80(5), 352–373, doi:10.1037/h0020071. What is stored
  is determined by the encoding operations performed on the
  event, and what is stored determines which retrieval cues
  work. A strong everyday associate that was not present at
  encoding can fail as a cue while a weak cue that was encoded
  with the target succeeds; recognition can fail for words that
  are nevertheless recallable with the right cue. Engineering
  implication: a cue's power is not its general association
  with a memory but its presence in the encoded event, so
  retrieval should distinguish cues stored with the episode
  from words that merely appear around it.
- Nairne, J. S. (2002), "The myth of the encoding–retrieval
  match", *Memory* 10, 389–395; Poirier, M., Nairne, J. S. et
  al. (2012), "Memory as discrimination: a challenge to the
  encoding–retrieval match principle", *Journal of
  Experimental Psychology: Learning, Memory, and Cognition*
  38(1), 16–29, doi:10.1037/a0024956; Goh, W. D. & Lu, S. H. X.
  (2012), "Testing the myth of the encoding–retrieval match",
  *Memory & Cognition* 40, 28–39. Across these experiments the
  better predictor of retrieval is the cue's diagnostic value:
  how sharply it specifies one target against its competitors.
  Increasing encoding–retrieval match can even hinder recall
  when it reduces diagnosticity, and an "overloaded" cue that
  subsumes many memorised items retrieves none of them well.
  Engineering implication: cue weight must fall as the number
  of episodes the cue points to rises; two common cues can be
  worth less than one sharp cue.
- Yassa, M. A. & Stark, C. E. L. (2011), "Pattern separation in
  the hippocampus", *Trends in Neurosciences* 34(10), 515–525,
  doi:10.1016/j.tins.2011.06.006 (PMC3183227). Discriminating
  similar experiences is a critical feature of episodic memory.
  Computational models and converging evidence assign pattern
  separation — storing similar inputs in distinct,
  non-overlapping form, strongly in dentate gyrus — against
  pattern completion, in which CA3 recurrent circuitry fills in
  a whole stored representation from a partial or degraded cue.
  The mossy-fibre pathway is cast as forcing separated
  representations onto CA3 to reduce interference during new
  learning, while direct entorhinal input supports completion.
  Engineering implication: separation and completion are two
  opposed operations retrieval must balance, not one similarity
  score; a partial cue should reinstate the whole episode, but
  a near-identical neighbour episode must be actively
  discriminated, not silently merged.
- The Mnemonic Similarity Task literature (Kirwan & Stark
  2007; reviewed in Yassa & Stark 2011 and in "Building up and
  wearing down episodic memory: mnemonic discrimination and
  relational binding", *Journal of Experimental Psychology:
  General* 148(9), 1463–1479, doi:10.1037/xge0000583,
  PMC6715497). Episodic memory decomposes into mnemonic
  discrimination of similar items/contexts and relational
  binding of an event's elements; lure items that are similar
  but not identical to studied items are the diagnostic test,
  and correct lure rejection depends on hippocampal DG/CA3
  signals. Morcom, A. M. (2015), "Resisting false recognition:
  an ERP study of lure discrimination", *Brain Research* 1624,
  336–348 (PMID 26256253), adds that correctly rejecting a lure
  is supported by post-retrieval monitoring, and that false
  recognition of lures can carry phantom recollection — the
  system feels it remembers details that were never studied.
  Engineering implication: when the cue cannot distinguish two
  similar episodes, retrieval should say so (a lure-risk flag)
  instead of returning one with full confidence; a
  distinguishing detail in the cue is what licenses confidence.
- Johnson, M. K., Hashtroudi, S. & Lindsay, D. S. (1993),
  "Source monitoring", *Psychological Bulletin* 114(1), 3–28,
  doi:10.1037/0033-2909.114.1.3. People attribute where a memory
  came from — perceived, imagined, said by one person or
  another — from the qualitative characteristics of the record,
  not from a literal source tag; failures produce cryptomnesia,
  misattributed familiarity and fiction incorporated as fact.
  JagMind stores an explicit source per episode, which is an
  advantage a human does not have; the implication is that the
  source must travel with every recall and never be detached
  from the completed episode, especially when two similar
  episodes came from different sources.

## Gap found in JagMind

`Store.recall` was substring search with a recency/mood/
workspace modulator. A query term matched if it appeared
anywhere inside the episode text, so "cat" recalled
"category"; every matched term counted one raw overlap point,
so two cues shared by twenty episodes outranked one cue that
pointed at a single episode; a word present in the text but
never encoded with the episode's stored words counted the same
as an encoded cue; and two near-identical episodes from
different sources were returned with no discrimination signal
at all — the top hit looked exactly as confident whether the
cue separated the pair or not. Live build before this round
was a2d6cd1; keyless `/episodes` and `/recall` correctly
returned 401 (owner lock intact), so the defect was verified
locally against the same code path the live build runs.

## Mechanism implemented

In `Store.recall` (the one retrieval path used by the mind's
recall surface, task evidence gathering and generation):

1. Whole-word cue matching. Query terms are tokenised and must
   match a whole word in the episode; substrings no longer
   recall.
2. Encoding specificity. A term stored in the episode's
   encoded word list (allowing simple plural forms) is an
   encoded cue; a term present only in the text counts half.
   Legacy episodes with no encoded word list treat their text
   as the stored record. Both lists are exposed per hit as
   `encoded_terms` / `text_only_terms`.
3. Cue diagnosticity. Each term's weight is
   `0.35 + 0.65 * log((N+2)/(df+1)) / log(N+2)` over the
   candidate set, replacing raw overlap in the score (overlap
   is still reported). A cue in nearly every candidate is
   nearly worthless; a cue in one candidate is a sharp handle.
   Mean diagnosticity is exposed as `cue_diagnosticity`.
4. Pattern separation against the nearest lure. Among the
   leading candidates each hit finds its most similar neighbour
   episode (Jaccard over encoded words). If the cue contains a
   term the lure does not match, that term is reported in
   `distinguishing_terms` and separation is floored at 0.75 —
   recollection rejection succeeding. If the nearest lure is
   at least half-similar and the cue cannot distinguish them,
   the hit is flagged `lure_risk: high` and its score is
   penalised by the separation factor `0.82 + 0.18*separation`
   instead of masquerading as a confident memory.
5. Pattern completion with source. Each hit reports
   `completed_words`: the encoded words of the episode the
   partial cue reinstated, and `source` inside `score_parts`
   alongside the existing top-level source, so provenance
   cannot be detached from the completed memory.

Recency, mood congruence, workspace match, retrievability,
gist trace and honest fading behave as before. Response fields
are only added, so the API stays backward compatible. One
existing threshold moved with a recorded reason:
`tests/test_night4_sleep.py` asserted sleep separates useful
from junk recall by 1.8x; the junk cue is genuinely rarer
(more diagnostic) and its lure fades during sleep, both of
which raise junk recall for episodic reasons unrelated to
sleep utility, so the assertion is now a clear 1.4x separation
plus reversal of the before-sleep ordering.

## Verification

`tests/test_episodic_memory.py` (new) fails on the old code at
the first assertion and passes now: diagnosticity (one sharp
cue 0.8563 beats two common cues 0.6049), encoding specificity
(encoded 0.4849 vs text-only 0.2424, newer text-only episode
loses), lure separation (distinguishing term "blue" picks the
market-watch episode with `lure_risk: low`; shared cue alone
flags `lure_risk: high` at lure similarity 0.5), pattern
completion (cue "brine" reinstates kelp/thrives/cold/pools/
harbor/stones with source field-notes), substring rejection
("cat" recalls nothing from "category"). `test_mind.py` and
bench200 results are recorded in the round log; the deployed
build is live-verified after push.

## Honest limits

Diagnosticity is computed over the fetched candidate set (SQL
cap 1000), not the whole episode store, so a very common cue's
weight is approximate at large scale. Separation compares
encoded word sets, not event structure: two episodes with the
same words in different roles still look identical. Source is
a stored tag, not Johnson-style attribution from qualitative
characteristics, so a mislabelled source at encoding is
believed. None of this makes recall human; it removes three
specific ways the old retrieval was not episodic at all.
