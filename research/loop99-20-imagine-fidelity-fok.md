# Loop 99, round 20 — imagination seed fidelity, FOK honesty

Date: 2026-12-27. Core generation still first (owner
16:59 IST); ML permission withdrawn 17:13 IST, no ML
component; template ban and no-LLM-inside ban stand.

## Gaps found live (build 1a28a19, defect hunt 17:45 IST)

- /imagine anchored on the seed's first token — literally
  "a"/"an" — so chains walked to television/programs and
  refills/medicine with zero seed content, idea empty,
  ~18 s each. Walk-only drift spent maximum latency to
  produce nothing on-seed.
- Feeling-of-knowing published 0.94-1.0 on abstentions
  with empty candidate slates: word familiarity was being
  reported as knowing the mechanism.
- Monitor surfaces (coverage/uncertainty) certified a
  gazetteer false-done in round 19's hunt; that gate was
  generalised in round 19, FOK was left for this round.

## Research (verified by web search this round, Track B)

- Schacter & Addis (2007, Phil. Trans. R. Soc. B):
  constructive episodic simulation — imagination flexibly
  extracts and recombines episodic elements under a
  scaffold; it is not a free associative walk. Fidelity
  is won or lost at construction: elements must be bound
  to the intended scene, not merely activated nearby.
- Hassabis et al. (2007, PNAS) and Hassabis, Kumaran &
  Maguire (2007, J. Neuroscience): scene construction is
  a distinct process; hippocampal amnesia fragments
  scenes. Summerfield, Hassabis & Maguire (2010,
  Neuropsychologia): roughly three bound elements suffice
  for a coherent scene; below that it is fragmentary.
- Levine et al. (2002, Psychology and Aging),
  Autobiographical Interview: internal (scene-bound)
  versus external (off-scene/generic) details — fidelity
  is measurable as that ratio; cake/birthday fragments in
  a desert-library scene are external details.
- Collins & Loftus (1975) spreading activation: decay
  and distance cost bound a walk; Roediger & McDermott
  (1995) DRM: strong associates are falsely recalled
  with confidence — drift feels like knowing.
- Hart (1965) feeling-of-knowing; Reder & Ritter (1992)
  cue familiarity; Koriat (1993) accessibility model and
  Koriat (1995): accessibility without correctness is
  anti-diagnostic — FOK inflated by familiar cue words
  predicts failure, not retrieval. FOK is honest only
  when tied to partial correct knowledge of the answer.
- Nelson & Narens (1990) monitoring/control: a monitor
  that does not drive control (abstain/ask/search) is
  decoration.

Full brief: goal workspace parallel-briefs/
imagination-fidelity-fok-brief.md (Track B, sources with
journals/years).

## Mechanism implemented this round

- imagine(): anchor = up to four seed CONTENT words
  (stopwords, non-English tokens and short tokens
  excluded), first content word is the gate anchor, all
  seed words head the seed pool. Stopword-only seed
  invents no anchor.
- Seeded imagine gets two gate attempts, not four:
  walk-only drift abstains fast instead of burning ~18 s.
- Published fields added (API backward compatible):
  seed_words, seed_fidelity (fraction of seed content
  words present in chain/text), seed_drift,
  simulation_present. Drift is now visible to the caller
  instead of hidden behind coherence.
- FOK honesty in _metacognitive_monitor: familiarity
  (known-word ratio + slate relevance) is published
  separately; feeling_of_knowing = familiarity discounted
  by mechanism presence (stated hypothesis 0.6 +
  addressed-constraint coverage 0.4), hard-capped at
  0.35 when no hypothesis exists, however familiar the
  words feel. mechanism_presence published.

## Honest limits

- Local seeded imagine still often silent: anchor is now
  correct, but the walk from seed words reaches generic
  hubs (remember/learn/question) and simulation fragments
  are not yet forced on the imagine surface
  (simulation_present exposes this). Next: fragment
  admission requiring anchor contact + named arrow,
  distance-to-anchor cost, fan/degree penalty (brief).
- FOK discount weights are hand-set from the literature's
  direction, not fitted; calibration table from logged
  outcomes is still future work.
- Latency: seeded imagine attempts halved; grounded task
  latency still seconds-scale.
- Strict grade unchanged ~60-63/100 until live core
  probes show on-seed scenes and concrete mechanisms
  together. Not 99; loop continues.
