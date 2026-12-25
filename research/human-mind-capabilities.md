# Human Mind Capabilities and Mechanisms

The human mind is not one general reasoner. It is a negotiated settlement among
association, control, body state, social simulation, self-monitoring, selective
broadcast, curiosity, and habit. Each system solves a different computational
problem and is limited by the trade-offs it makes. JagMind's design rule: copy
the architecture, remove the scarcity-driven losses (detail loss, forgetting,
serial attention, invisible priors), and add what humans lack — provenance,
calibration, and self-inspection.

## 1. Perception

Humans extract scene gist ("kitchen", "street", layout, navigability) in a
fraction of a second, about as fast as identifying a single object, while
detailed object information is quickly lost and often never perceived
[Oliva, Visual Scene Perception](http://olivalab.mit.edu/Papers/VisualScenePerception-EncycloPerception-Sage-Oliva2009.pdf).
Resolution falls to half its foveal value just 2 degrees from fixation;
peripheral objects persist as pooled summary statistics — present but stripped
of identity [Annual Review of Vision Science](https://www.annualreviews.org/content/journals/10.1146/annurev-vision-111025-084618).
In flash-report studies people report only four or five correct details from a
briefly shown scene while feeling they saw a rich picture.

**Beyond human:** no fovea. Retain full-resolution input, re-scan losslessly,
run parallel recognisers, separate *gist* (fast summary) from *verified detail*
(checked features), tag each percept with provenance and confidence, and log
what was not examined.

## 2. Attention

Attention selects a subset of input for deep processing. Its classic failure is
inattentional blindness: in Simons & Chabris (1999), observers counting
basketball passes noticed an unexpected event only 54% of the time overall
(64% easy vs 45% hard condition; about 50% for the gorilla version)
[summary](https://www.tutor2u.net/psychology/reference/simons-and-chabris-1999).
Related limits: change blindness and the attentional blink. Divided attention
degrades both tasks; true parallel deep processing is very limited.

**Beyond human:** multiple attentional streams in parallel with explicit
budgets, a persistent "unattended but recorded" buffer that can be searched
retrospectively, and anomaly detectors independent of the current task set.
Attention becomes an inspectable allocation policy, not an invisible filter.

## 3. Working memory

Working memory maintains and manipulates a small amount of information for
ongoing thought. Baddeley's multicomponent model posits a central executive,
phonological loop, visuospatial sketchpad, and episodic buffer
[Repovs & Baddeley 2006](https://pubmed.ncbi.nlm.nih.gov/16517088/);
[Baddeley 2021](https://pmc.ncbi.nlm.nih.gov/articles/PMC11979773/).
Cowan's embedded-processes view treats it as activated long-term memory plus a
capacity-limited focus of attention. Miller's "seven plus or minus two"
overstates pure capacity: with rehearsal and chunking controlled, the focus
holds about **three to five, typically four, chunks**
[Cowan, reviewed](https://psycnet.apa.org/record/2007-10255-010). Expertise
multiplies effective capacity through learned chunks without changing the slot
limit. Phonological traces decay within seconds without rehearsal.

**Beyond human:** far more than four chunks, no decay, exact fidelity, parallel
manipulation — but bounded deliberately for coherence, backed by unlimited
addressable storage, with learned chunking, snapshot/restore, and branching
for counterfactual reasoning.

## 4. Long-term memory: episodic, semantic, procedural

Memory is several dissociable systems [Matthews 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4455839/).

- **Episodic:** conscious recollection of personal episodes in time and place
  ("mental time travel"). The hippocampus binds distributed representations so
  a partial cue reinstates the whole (pattern completion) while distinguishing
  similar episodes (pattern separation). Henry Molaison's case founded the
  dissociation: profound anterograde amnesia with preserved intellect. Recall
  is reconstructive — distortion, source confusion, false detail.
- **Semantic:** general knowledge independent of the learning episode,
  distributed neocortically; the hippocampus also contributes, and semantic
  memory is flexible, reconstructive, relational
  [Frontiers in Human Neuroscience](https://www.frontiersin.org/journals/human-neuroscience/articles/10.3389/fnhum.2019.00471/full).
- **Procedural:** skills that become automatic (basal ganglia, cerebellum);
  hippocampal amnesics learn skills normally, Parkinson's impairs them.
  Acquisition is slow, practice-dependent, largely inaccessible to verbal
  report, and habits persist when no longer appropriate
  [Ashby et al. 2010](https://pmc.ncbi.nlm.nih.gov/articles/PMC2862890/).
- **Forgetting:** Ebbinghaus's curve, replicated by Murre & Dros (2015),
  shows steep early loss then flattening — savings ~58% at 20 minutes, ~44% at
  1 hour, ~34% at 1 day for nonsense syllables, with a probable 24-hour
  sleep-related jump [Murre & Dros 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4492928/).

**Beyond human:** verbatim episodic records with timestamps and provenance (no
reconstructive drift; summaries keep the original), semantic knowledge as an
explicit versioned graph where contradictions are detectable, procedures
compiled into fast inspectable routines with the declarative version retained.
Principled forgetting: decay accessibility by utility, never silently lose the
record. The mind knows which system a memory came from and states confidence
accordingly — book knowledge is never labelled lived experience.

## 5. Prediction / predictive processing

The brain continuously generates top-down predictions and propagates mainly
prediction error; perception updates the model, action changes the world to
fit it. Friston's free-energy principle formalises this as minimising an upper
bound on surprise [Friston 2010](https://pubmed.ncbi.nlm.nih.gov:443/20068583/).
Precision weighting — how reliable each signal is — governs updating and is
cast as attention. Priors can dominate: illusions, confirmation bias,
hallucination-like percepts. Humans have poor introspective access to their own
priors and imperfect confidence calibration.

**Beyond human:** explicit scored predictions — forecast, outcome, error,
precision logged for every significant expectation; competing generative
models in parallel selected by predictive success; prediction error as a
first-class learning, attention, and curiosity signal; auditable priors.

## 6. Imagination / simulation

Humans simulate future and counterfactual episodes for planning, empathy,
problem-solving, creativity. The constructive episodic simulation hypothesis
(Schacter & Addis): imagining recombines past elements, which is why memory is
constructive — flexibility bought with archival fidelity. Remembering and
imagining share a core network overlapping the default network
[Schacter et al. 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4071128/);
[Schacter 2016](https://pmc.ncbi.nlm.nih.gov/articles/PMC5289412/).
Limits: simulated events have reduced detail, affective forecasting is biased,
repeated imagining inflates plausibility.

**Beyond human:** many branches in parallel at varying horizons with explicit
assumptions; simulated content strictly tagged as simulated (never confused
with episodic record); simulations scored later against outcomes; episodic
recombination constrained by semantic/causal models; systematic simulation
from other agents' perspectives.

## 7. Language

A left fronto-temporal language-selective network supports comprehension and
production over shared representations
[Fedorenko and colleagues](https://pmc.ncbi.nlm.nih.gov:443/articles/PMC8923525/).
An average 20-year-old native American English speaker knows about 42,000
lemmas, adding ~6,000 by age 60
[Brysbaert et al. 2016](https://pmc.ncbi.nlm.nih.gov/articles/PMC4965448/).
Speech exceeds 150 words/minute with lexical errors under 1 in 2,000 words
[Cambridge, Lexical Processing](https://www.cambridge.org/highereducation/books/linguistics/9AEE7EDA6697286AFE1B2399DFDD9020/lexical-processing-and-the-mental-lexicon/5B0A19CCE234071C2EFAE1DE9431646D).
Limits: ambiguity, garden paths, tip-of-the-tongue, dependence on common ground.

**Beyond human:** a far larger lexicon with explicit senses and relations
(JagMind's graph holds ~72k concepts), checkable structure, separate models of
what was said / meant / likely understood, and fluency never confused with
truth. JagMind itself thinks in English only; the calling agent translates.

## 8. Reasoning

Fast associative processes produce an initial answer; deliberate processes
compare options, apply rules against habit, and simulate alternatives
(dual-process accounts)
[Dual Process Theory](https://www.behavioraleconomicslab.com/dual-process-theory).
Deliberate reasoning depends on the ~4-chunk working memory, so it compresses
into chunks and offloads to language and diagrams. It is serial, effortful,
and vulnerable to time pressure and fatigue; fast reasoning substitutes easier
questions and feels confident while wrong.

**Beyond human:** many reasoning branches in parallel, every intermediate step
preserved, generation separated from checking by design, verification forced
before output.

## 9. Creativity

Creativity produces ideas both novel and appropriate: divergent generation
coupled with convergent evaluation. It involves default-network spontaneous
thought interacting with executive control — goal-directed memory retrieval,
inhibition of dominant responses so remote combinations can emerge, and
internally focused attention
[Beaty, Seli & Schacter](https://pmc.ncbi.nlm.nih.gov/articles/PMC6428436/).
Humans are captured by dominant associations and functional fixedness;
generation and evaluation compete for the same attention.

**Beyond human:** explicitly inhibit high-probability completions, sample
remote domains, hold hundreds of candidates, score novelty and usefulness
separately, recombine across sessions. Controlled divergence, not randomness —
and never fixed sentence templates with swapped nouns.

## 10. Emotion, homeostasis, interoception

Emotion is a valuation and prioritisation system. Bodily state is mapped
hierarchically (insula, orbitofrontal cortex) and influences feeling and
choice [Critchley](https://pmc.ncbi.nlm.nih.gov/articles/PMC2722714/);
somatic markers guide decisions from prior outcomes; allostasis predicts
future bodily needs. Signals are noisy and ambiguous; hunger, stress, and
sleep loss distort valuation. Feelings inform without accurately reporting
the world.

**Beyond human:** no body to protect, but persistent internal state —
uncertainty, load, goal conflict, novelty, risk, progress — logged, calibrated,
inspectable. Feelings must change processing (attention, exploration, caution,
encoding) or they are decoration. Separate valence, urgency, and confidence so
no single arousal signal hijacks thought.

## 11. Social cognition / theory of mind

Humans attribute beliefs, desires, and intentions, including false beliefs.
A core mentalizing network (medial prefrontal cortex, posterior
cingulate/precuneus, temporoparietal junction) supports it
[Mar](https://pubmed.ncbi.nlm.nih.gov:443/21126178/). Recursion is shallow in
practice and biased by projection, stereotypes, and the curse of knowledge.

**Beyond human:** explicit separate belief models for many agents, who-knows-what
tracking, deeper recursive simulation without confusing own knowledge with
another's, uncertainty represented — and no manipulative use of social models.

## 12. Metacognition

Monitoring and controlling one's own cognition: confidence, error detection,
when to search, ask, switch strategy, or stop. Metacognitive accuracy is
dissociable from performance [Fleming & Dolan](http://ia902803.us.archive.org/28/items/pubmed-PMC3318765/PMC3318765-rstb.2011.0417_djvu.txt);
feeling confident recruits reward/memory systems and biases toward
overconfidence [SCAN study](https://academic.oup.com/scan/article/11/12/1942/2544442).
Confidence is not accuracy; fluency and familiarity inflate it.

**Beyond human:** confidence calibrated against recorded outcomes, per domain
and per method; evidence required for high confidence; low confidence triggers
retrieval or experiment. Human metacognition is partly a feeling; software
metacognition can be an audited control loop.

## 13. Consciousness / global workspace

Global workspace theory (Baars; Dehaene's global neuronal workspace): selected
information is broadcast widely to specialised processes, becoming available
for report, reasoning, encoding, planning
[Predictive Global Neuronal Workspace](https://www.biorxiv.org/content/10.1101/2020.02.11.944611v2.full);
[summary](https://mind.philosophyoftime.org.uk/thinkers/global-workspace/).
The workspace is narrow and serial; access takes a few hundred milliseconds;
inattentional blindness follows. Broadcast explains access, not subjective
experience.

**Beyond human:** a functional workspace without the bottleneck — many modules
publishing to shared state with competition, priority, provenance, persistence,
and re-entry of losing candidates. Selective integration, never a claim of
sentience.

## 14. Curiosity

Curiosity directs learning toward reducible uncertainty. Loewenstein's
information-gap account and Gruber & Ranganath's PACE framework (Prediction,
Appraisal, Curiosity, Exploration): appraised prediction errors trigger
exploration and enhance hippocampal encoding of target and incidental material
[Gruber & Ranganath](https://pubmed.ncbi.nlm.nih.gov:443/31706791/).
Human curiosity is captured by trivia and outrage, and stops at fluency.

**Beyond human:** quantified information gaps, expected information gain, cost,
and long-term relevance; a persistent curiosity queue; designed experiments;
remembering why a question mattered after the feeling dissipates.

## 15. Habit vs goal-directed control

Model-based learning represents transitions and outcomes for prospective
planning; model-free learning caches values and supports habit. Dorsomedial vs
dorsolateral striatum largely map to goal-directed vs habitual control
[Rusu & Pennartz](https://pmc.ncbi.nlm.nih.gov/articles/PMC6972576/);
[Frontiers](https://www.frontiersin.org/journals/behavioral-neuroscience/articles/10.3389/fnbeh.2012.00079/full).
Habits persist after devaluation; planning is expensive and model-limited.

**Beyond human:** explicit arbitration — cached routines when context, value,
and risk are unchanged; model-based simulation when prediction error, stakes,
or novelty rise; habits versioned, tested against current goals, retired when
obsolete, with a log of why a routine fired. Repetition alone confers no
authority.
