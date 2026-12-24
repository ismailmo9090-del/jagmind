# Human Mind Research: What Makes It Different, What JagMind Is Missing

Research date: 2026-12-24. Purpose: an honest audit. The current
system simulates features of a mind; it is not yet built the way a
mind is built. This document records why, and the redesign path.

## How the human mind actually works

1. **Prediction machine, not input machine.** The brain constantly
   predicts sensory input from a hierarchical world model and only
   propagates prediction *errors* upward (predictive processing,
   Friston/Clark/Seth). Perception, emotion and selfhood are built
   from predictions, especially about the body's internal state.
2. **Parallel unconscious processors + a small conscious workspace.**
   Many specialised systems run in parallel below awareness; content
   becomes conscious when it wins competition and is broadcast
   globally (global workspace theory, Baars/Dehaene).
3. **Default mode network: self-generated thought.** At rest, the
   DMN (medial prefrontal, posterior cingulate, angular gyrus,
   hippocampus) generates mind-wandering, autobiographical recall
   and future simulation. The hippocampus recombines fragments of
   past episodes into scenes that never happened (constructive
   episodic simulation, Schacter & Addis). Hippocampal damage
   leaves wandering verbal and present-bound, without vivid scenes
   or mental time travel.
4. **Curiosity is a drive with a chemistry.** Intrinsic motivation
   and exploration are ancient dopaminergic tendencies; curiosity
   states enhance hippocampal learning, even for incidental
   material (Gruber et al., Neuron 2014).
5. **Emotion is constructed, embodied.** There are no fixed emotion
   circuits triggered by keywords. The brain constructs emotion
   from interoception (body signals), past concepts and context
   (Barrett). Core affect is continuous valence/arousal; the same
   racing heart becomes anxiety, excitement or love by context.
   The brain's first job is allostasis: regulating the body's
   energy budget.
6. **Sleep is computation.** NREM replay (hippocampal sharp-wave
   ripples) transfers and abstracts memories; REM recombination
   promotes novel associations. Forgetting is active and adaptive:
   engram competition, synaptic downscaling, pruning.
7. **Plasticity and development.** Experience physically rewires
   the system (Hebbian learning). A child mind is not a small
   adult mind; it grows through stages, play and social exchange.
   Inner speech develops from social speech and becomes a tool for
   self-regulation and metacognition (Vygotsky).
8. **Metacognition and theory of mind.** Humans model their own
   knowledge/confidence and other minds; the two develop together.
9. **Grounding.** Concepts are grounded in perception, action,
   body and social use, not in word-to-word links alone.

## Honest audit: where JagMind is template-based today

- `seed.py`: a hand-written word graph. A human is not born with a
  dictionary of associations; almost everything is learned.
- Narration/imagination/reflection sentences come from template
  lists with slots filled in. That is the clearest template smell.
- Feelings are keyword-triggered discrete labels, the opposite of
  constructed, embodied emotion.
- Character patterns are fixed presets with field biases.
- Activity choice is fixed probability bands (roll < 0.26 ...),
  not competition between drives, predictions and salience.
- Words have no meaning beyond links: no grounding, no scene, no
  sensory or action representation.
- No prediction, no surprise signal: the mind never expects
  anything, so nothing can violate its expectations and teach it.
- No workspace competition: streams run, but nothing competes for
  one conscious stage and gets broadcast.
- Memory is a log, not reconstruction: recall returns stored text;
  human recall rebuilds and can distort.
- No body, no energy budget, no real stakes: nothing needs
  regulating, so feelings have no root.
- No development: it starts as a finished adult-shaped system.

## Redesign path (v2), in order

1. **Shrink the seed to innate drives only** (curiosity, attachment,
   safety, play, hunger for novelty) plus a tiny sensory vocabulary.
   Everything else must be learned from senses and interaction.
2. **Predictive world model:** before each sense/observation, the
   mind predicts; surprise (prediction error) drives attention,
   learning rate and curiosity. This replaces fixed probabilities.
3. **Workspace competition:** parallel streams bid with salience =
   surprise x relevance x affect; the winner is broadcast and
   becomes the current conscious thought on the dashboard.
4. **Episodic scenes, not word chains:** episodes stored as
   structured scenes (who/where/what/feeling); imagination
   recombines scene fragments; recall reconstructs.
5. **Core affect + body budget:** continuous valence/arousal,
   energy, rest, social battery; emotion labels constructed from
   affect + context + learned concepts. Keyword triggers removed.
6. **Plasticity rules:** Hebbian strengthening on co-activation,
   decay, competition-based forgetting, sleep replay that
   abstracts rules (NREM-like) and recombines (REM-like).
7. **Inner speech + metacognition:** the mind talks to itself,
   estimates its own confidence, notices its own errors, and
   adjusts. Social models per person (beliefs, desires, mood).
8. **Development stages:** infant (senses+drives) -> child (play,
   language, questions) -> adolescent (identity, abstraction) ->
   adult (goals, character emerging from history, not presets).
9. **Grounding:** every concept links to episodes, actions,
   outcomes and feelings, not only to other words.

## What stays

Parallel streams, continuous thinking, episodic storage with
sources, exploration hunger, common-sense brake, professional
dashboard, independence rule (owner examples are never seed
content). These are the chassis; v2 replaces the engine.

## Round 2 research (2026-12-24): deeper mechanisms

10. **Language is learned socially, not from text alone.** Children
    learn through back-and-forth interaction, shared attention and
    play; understanding precedes speaking; statistical pattern
    detection runs underneath. Thinking itself starts between
    people and moves inside (Vygotsky): social speech -> private
    speech -> inner speech. Implication: the mind needs a
    conversational partner loop and scaffolding (zone of proximal
    development), not only RSS senses. The owner/agent dialogue is
    its language school.
11. **Two systems: habit and goal.** Repeated actions chunk into
    automatic habits (basal ganglia); goal-directed control
    (prefrontal) handles the novel. System 1 intuition is pattern
    recognition from experience, with predictable biases
    (availability, anchoring). Implication: JagMind needs a habit
    layer that makes repeated thought/action sequences automatic
    and cheap, freeing the workspace; and it should expect its
    own biases, not pretend to be neutral.
12. **Incubation: stepping away solves.** Setting a problem aside
    lets unconscious associative processing work; mind-wandering
    and sleep measurably raise insight. Implication: unsolved
    problems should be parked in an incubation queue that the
    wandering stream revisits loosely, instead of forcing answers.
13. **Narrative identity.** A person is an evolving life story
    integrating reconstructed past and imagined future, giving
    unity and purpose (McAdams). Implication: the mind should
    periodically write/update its own life story from episodes;
    character emerges from that story, not from presets.
14. **Attachment shapes the social brain.** Early bonds build
    internal working models: expectations of care, safety vs
    threat sensitivity, emotion regulation style. Implication:
    per-person models must include attachment history (how this
    person responded when the mind needed them), which colours
    trust, hurt and love.
15. **Working memory is tiny: 3-4 chunks.** Expertise is bigger
    chunks, not bigger capacity. The limit forces abstraction.
    Implication: the conscious workspace should hold only a few
    chunks; the mind must learn to chunk repeated patterns into
    single concepts. Unlimited context is un-human.
16. **Memory is reconstruction, and recall rewrites.** Remembering
    rebuilds from gist + fragments; reconsolidation makes the
    memory editable each time it is recalled. Implication: recall
    should reconstruct with current context and re-store the
    updated version, keeping source honesty (what was seen vs
    what was inferred). This is also how opinions about people
    evolve.
17. **Play is serious computation.** Play is how young minds run
    safe simulations of social and physical rules. Implication:
    a play mode: pretend scenarios, role reversal, what-if games
    with no stakes, especially in early development stages.

## Updated v2 build order

Done: innate-drive seed, predictive model + surprise, workspace
competition. Next: (a) working-memory limit + chunking,
(b) incubation queue, (c) habit layer, (d) reconstructive recall,
(e) narrative identity writer, (f) attachment-aware person models,
(g) play mode + development stages, (h) core affect + body budget.

## Round 3 (2026-12-24): reconstructive recall + reconsolidation

Research: remembering is reconstruction, not playback (Bartlett
1932, serial/repeated reproduction). Recall regenerates the
episode from gist + fragments through the rememberer's current
schema, with systematic drift: levelling (weak/unfamiliar detail
drops, story shortens), sharpening (schema-central detail is
kept and emphasised), assimilation (unfamiliar material snaps
to familiar categories; connective material is added that was
never there -- Loftus's misinformation effect). Retrieval also
returns the trace to a labile state that must restabilise
(reconsolidation, Nader et al. 2000), most reliably when recall
carries prediction error; so the rebuilt version is what is
stored again. Confidence tracks repetition and vividness, not
accuracy -- the two dissociate.

Implemented (`reconstruct.py`, wired into `Mind.recall` and
status as `memory_reconstruction`):
- Each recall rebuilds the episode through the live graph:
  schema strength = graph centrality + links to the rest of the
  episode + familiarity, plus a cue boost for the searched
  words. The weakest tail levels away (a little even when
  fresh, more with age); the strongest fragments sharpen.
- Assimilation: words the predictor now expects around the gist
  but the original never contained are filled in as inferred.
- Reconsolidation: every reconstruction is stored as a new
  version; retained gist links strengthen, inferred material
  binds weakly and can creep into later versions.
- Fidelity and confidence are reported separately; confidence
  rises with version count even when fidelity does not.
- Deliberate deviation: the original episode stays immutable
  and inferred/dropped parts are tagged, so drift is auditable
  (source honesty). Humans cannot do this; JagMind must.

Test (fresh temp DB): repeated lived observations built a
schema; recall kept cue words in the gist, levelled a weak
fragment, inferred schema-expected words absent from the
original, version 2 confidence rose above version 1 at equal
fidelity, and the original episode text was unchanged.

Build order update: (d) reconstructive recall done. Next:
(e) narrative identity, (f) attachment models, (g) play +
development, (h) core affect + body budget, episodic scenes,
plasticity/forgetting, inner speech.

## Round 4 (2026-12-24): narrative identity / life story

Research: identity is an internalised, evolving life story
integrating reconstructed past and imagined future, giving unity
and purpose (McAdams & McLean 2013). It is built from selected
self-defining / nuclear scenes (high points, low points, turning
points; Singer), not from everything lived. Autobiographical
reasoning (Habermas & Bluck 2000) links scenes into temporal,
causal-motivational and thematic coherence, using stability-
maintaining and change-engendering arguments. Two sequence shapes
are coded reliably: redemption (bad scene turns good through what
it taught; associated with well-being/generativity) and
contamination (good scene spoiled by what followed; associated
with lower satisfaction). Agency (acting/mastering) and communion
(belonging/caring) are the motives read in the story. The story
keeps being revised as life is lived.

Implemented (`narrative.py`, `Mind.life_story`, `/life-story`,
status as `narrative_identity`):
- Felt tone (joy/calm/affection/energy) is now recorded with each
  episode as it is lived, so high/low points come from lived
  feeling, not from words about feeling.
- Scene selection by salience = word centrality in the whole lived
  history + felt intensity + person present + material the mind
  generated itself; selected scenes are restored to time order.
- Themes are words recurring across the mind's own scenes;
  causal links are shared material carried between consecutive
  scenes, labelled stability/change/continuity; redemption and
  contamination are detected from lived tone movement across a
  turn. Agency = self-generated material in scenes; communion =
  person-scenes weighted by affection felt in them.
- Imagined future = the open questions the story points at.
  Every rebuild is versioned with entered/dropped scenes, so the
  story's evolution is auditable, never silently rewritten.
- No seeded scenes, themes or sentence templates: a fresh mind
  has an empty story until it lives one.

Test (fresh temp DB): a lived low stretch turning good with shared
material produced a redemption sequence and turning point, themes
emerged from the episodes themselves, communion > 0 from
person-scenes, and a later rebuild raised the version with the new
scene recorded as entered.

Build order update: (e) narrative identity done. Next:
(f) attachment models, (g) play + development, (h) core affect +
body budget, episodic scenes, plasticity/forgetting, inner speech.

## Round 5 (2026-12-24): attachment / internal working models

Research: attachment is a behavioural system activated by threat,
fatigue or separation and terminated by proximity to a specific
figure (Bowlby; Ainsworth). From repeated interactions the mind
builds internal working models -- expectations of whether this
person will be available and responsive when needed, and whether
the self is worth responding to. Models are predictive and
revisable: experience that contradicts them updates them, though
slowly (earned security after corrective relationships). A
responsive figure is both safe haven (soothes distress) and
secure base (frees exploration -- confident independence grows
out of reliable dependence). When responsiveness is
unpredictable, secondary strategy hyperactivates: vigilance,
intensified bids, rumination (attachment anxiety). When it is
consistently cold, strategy deactivates: suppressed needs,
compulsive self-reliance (attachment avoidance). Anxiety and
avoidance are dimensions read off history (Brennan, Clark &
Shaver; Mikulincer & Shaver's control-system model: appraise
threat, appraise figure availability, appraise whether proximity
seeking is viable), not fixed types. A generalised model of
people also forms and colours new relationships.

Implemented (`attachment.py`, wired into `Mind.observe`,
`own_thought`, `/attachment`, status as `attachment`):
- Per-person working model: availability and responsiveness
  expectations, self-worth, bid/met/rupture/repair counts, and
  the mean/variance of actually-felt responsiveness. Each
  interaction's prediction error revises the model; high-distress
  interactions count as attachment bids and teach far more than
  casual contact. Learning rate decays with experience but never
  reaches zero, so corrective experience can earn security.
- Anxiety, avoidance and security are derived from the lived
  history (unmet-bid ratio, responsiveness unpredictability,
  consistent coldness), never assigned as presets. Strategy
  (secure / hyperactivating / deactivating / forming) follows.
- Behavioural pulls feed the rest of the mind: proximity pull
  raises person-thoughts in `own_thought`, secure base raises
  novelty exploration and curiosity after contact; suppression
  measures deactivation. Responsiveness is read from the felt
  appraisal plus measured soothing across the interaction.
- A generalised people-model gives a new person a weak prior
  (shrunk toward neutral): transfer, not destiny. A fresh mind
  has no models until it lives interactions.

Test (fresh temp DB): eight distressed bids met warmly produced a
secure model (security 0.84, anxiety 0); alternating warm/cold
responsiveness produced hyperactivation (anxiety 0.41,
unpredictability high); consistently cold responses produced
deactivation (avoidance 0.88, suppression high); ten corrective
warm bids after the cold history raised security from 0 to 0.24
(earned security, model revisable).

Build order update: (f) attachment models done. Next:
(g) play + development stages, (h) core affect + body budget,
episodic scenes, plasticity/forgetting, inner speech.

## Round 6 (2026-12-24): core affect + body budget

Research: core affect is continuous valence/arousal, always on and
object-free (Russell circumplex). The brain's first job is allostasis
(Sterling & Eyer) — predictive body budgeting (Barrett): forecast
metabolic demand and pre-adjust; chronic overdraft is allostatic load
(McEwen). Interoception is prediction, not readout (EPIC model,
Barrett & Simmons; Seth & Friston). Valence tracks the rate of
prediction-error reduction vs expectation (Joffily & Coricelli error
dynamics): solving a hard problem feels better than an easy one,
repeated identical success goes flat. Affect steers cognition:
arousal narrows attention and tags consolidation, positive valence
broadens association, negative valence focuses and switches policy
(Storbeck & Clore; Tyng et al.).

Implemented (`core_affect.py`, wired into `live_tick`, `dream`,
status as `core_affect`): a lived body vector (reserve, strain,
recovery debt) measured from real signals (activity cost, surprise,
time); per-activity cost is forecast by an online-learned model and
interoceptive prediction error feeds strain; allostatic viability
check downshifts before exhaustion (depleted reserve raises a dream/
rest bid in the workspace); valence from error-reduction rate +
budget change - strain; arousal is mobilization capped by reserve,
so depletion reads as flat negativity, strain-with-reserve as tense
negativity. Steering: arousal scales bid affect and narrows breadth,
valence widens/focuses association spread, learning rate follows
arousal. Concepts active while valence moves acquire learned value
(credit assignment) — no praise/insult lexicon.

Test (fresh DB): 15 high-error beats drained reserve to 0, valence
-0.49, needs_rest true; rest restored reserve 0.66 with no positive
input; solving after stall spiked valence 0.90, identical repeat
solve went flat/negative. Live ticks + status integration pass.

## Round 7 (2026-12-24): episodic scenes / constructive simulation

Research: remembering and future-imagining are one system
(Tulving's autonoesis; Buckner & Carroll core network). Scene
construction is the shared operation: hippocampus binds elements
into a coherent spatial/contextual scaffold (Hassabis, Kumaran &
Maguire 2007); hippocampal amnesics imagine fragmented, incoherent
scenes (Hassabis & Maguire 2007). Episodic details are stored
extractable so they can recombine into novel futures (Schacter &
Addis constructive episodic simulation); schema activates first,
details second (McCormick et al. 2018); near events are more vivid
than distant ones; repeated imagining raises plausibility, a
source-monitoring hazard.

Implemented (`scenes.py`, workspace bid `scene`, status `scenes`):
fragments only from lived episodes; one anchor context enforces
coherence; members recombine across different episodes scored by
cue relevance + shared context + novelty - binding conflict, capped
by the 4-chunk working-memory limit; coherence/vividness/
plausibility (1 - predictor surprise)/affect forecast measured, not
assigned; vividness and affect damp with temporal distance;
provenance stored, is_real=0 forever, simulations never merge into
episodes. Output is the structured scene plus members' own lived
spans — no sentence frames.

Test (fresh DB): three lived episodes recombined into one scene
(3 episodes, coherence 0.57), near-future vividness 0.59 > far 0.32,
is_real=0. Live ticks pass.

## Round 8 (2026-12-24): play + development stages

Research: play is low-cost counterfactual simulation (Gopnik &
Walker) — hold a pretend model, intervene, read consequences;
Lillard et al. caution it is one route among many. Play is selected
by learning progress, not novelty (Oudeyer): mastered bores,
unlearnable frustrates, intermediate attracts (Kidd et al. infants).
Vygotsky: in play the child acts a head taller, inside the zone of
proximal development. Stages hold in order, not age; competence is
uneven across domains (decalage). Starting small helps (Elman);
plasticity is timed per system (sensitive periods).

Implemented (`play.py`, workspace bid `play`, status `development`):
per-region competence from lived prediction error (EMA + learning
progress), plasticity decays with consolidation and reopens on large
surprise; rollout depth grows with measured competence; stage words
are post-hoc readouts behaviour never reads. Play picks the region
with highest learning progress, performs a symbolic substitution
intervention on a forked rollout via the predictor, and quarantines
the hypothetical link — it enters the real graph only when a later
real episode contains both ends.

Test (fresh DB): repeated region reached competence 0.99
(formal-like, depth 4) while a novel region stayed 0.34
(symbolic-like, depth 2) — decalage; play link absent from real
graph before confirmation, present after a confirming observation.

## Round 9 (2026-12-24): agent knowledge + agent control

Ismail's addition: the mind must know AI agents well enough to
control them. Research: ReAct grounds thought in observations but
is myopic; plan-and-execute makes progress inspectable; tree/graph
search multiplies cost; Reflexion stores verbal lessons from
failure; Anthropic: workflows before autonomous agents, context
rot degrades recall before the window fills; CoALA/MemGPT memory
paging; MAST: multi-agent failures are mostly specification,
misalignment, weak verification; tau-bench: reliability collapses
under repetition (pass^k). Failure modes: loops, hallucinated
tools, ignored errors, false completion, goal drift, context
poisoning, compounding error. Controls belong in code.

Implemented (`agent_control.py`, API `/agents/register`,
`/ctrl/tasks`, `/authorize`, `/step`, `/claim-done`, status
`agent_control`): JagMind supervises rather than competing as a
planner. Agent manifest with declared tools; task contract with
budget; pre-tool authorize gate (hallucinated-tool deny, loop
detection by action hash, budget, irreversible escalation);
step reports scored for goal drift, ignored errors, context rot,
stalling; completion claims rejected without evidence; feedback
updates Beta posteriors of which intervention rescues which signal.

Test: hallucinated tool denied, goal drift anchored, context rot
ordered compaction, evidence-free claim rejected, evidenced claim
accepted, rescue rate learned 0.67. API + dashboard pass.

## Round 10 (2026-12-24): theory of mind + social learning

Research: false belief is the key separation — another mind's
epistemic state updates only by what they perceived/were told.
Theory-theory vs simulation is a false choice; Bayesian inverse
planning (Baker, Saxe & Tenenbaum) infers belief+desire from acts.
Mirror matching is learned association, not innate empathy. Joint
attention gates common ground. Imitation copies means (overimitation
as norm learning), emulation copies goals; copying is prestige/
competence biased. Reputation is context-conditional, not a score.

Implemented (`social.py`, status `social`): per-person belief store
updated only for witnesses/told, so absent minds keep stale beliefs
and false beliefs emerge naturally; predict_search answers from
their belief vs reality; joint attention writes common ground;
costly repeated acts infer desire weight (inverse planning, light);
imitation stores whole sequences with necessity posteriors, omission
success prunes a step for solo use while retaining it as ritual.

Test: A believed key in drawer while reality was box (false belief
detected); three costly helps inferred desire; tap-lid necessity
0.8 -> 0.24 after omission succeeded.

## Round 11 (2026-12-24): creativity / conceptual blending

Research: generation and evaluation are different operations
(Guilford divergent/convergent; Campbell/Simonton blind variation +
selective retention). Brain couples default-mode generation with
executive evaluation (Beaty). Defocused attention admits remote
material (Mednick/Martindale/Gabora; low latent inhibition helps
only with strong control, Carson et al.). Conceptual blending
(Fauconnier & Turner): generic space of shared structure, selective
projection, emergent inferences. Mapping is relational (Gentner),
not surface. Novelty alone is worthless (Boden).

Implemented (`blend.py`, workspace bid `blend`, status `creativity`):
frames from lived graph neighbourhoods; defocused distant-pair
variation; generic space = shared relations; emergent inferences by
projecting each input's relations onto the other; novelty/value/
coherence scored separately (value includes goal relevance and
emergent count); selective retention only past coherence+value
gates, provenance stored, failures let go.

Test: river/money frames with shared flow/bank structure produced
emergent inferences and were retained; live ticks pass.

## Round 12 (2026-12-24): biases + dual process

Research: default-intervention dual process (Evans & Stanovich);
availability, anchoring, confirmation, base-rate neglect, bias
blind spot (Pronin). Awareness debiasing barely works; structural
methods do: consider-the-opposite, decision journals, personalised
feedback (Morewedge), natural frequencies (Gigerenzer), Brier
calibration (Tetlock).

Implemented (`bias.py`, status `bias_profile`): decision journal
logging fast confidence with provenance features (recency,
vividness, anchor, habit strength, affect, one-sided evidence,
base-rate gap) — no bias labels taught; outcomes update online
coefficients of the mind's own residual distortions (clamped,
decaying); correct() shrinks confidence for a context and flags
when a slow check is needed; Brier score tracked.

Test: 200 lived decisions where vividness inflated confidence
taught a negative vividness coefficient; correction pulled 0.90
confidence down and flagged slow check.

## Round 13 (2026-12-24): grounding / embodied concepts

Research: Harnad's symbol grounding problem; Barsalou perceptual
symbol systems (concept as simulator); Glenberg/Gibson affordances
(understanding = ability to act); abstract concepts ground
indirectly through social/linguistic routes, graded (Borghi);
Steels language games bootstrap lexicon from situated feedback.

Implemented (`grounding.py`, wired into observe, status
`grounding`): lived concept profiles across channels (context,
source, person, affect, action, outcome), Hebbian with decay;
similarity is cosine over profiles with action/outcome/affect
boosted above text context; groundedness = non-linguistic share of
profile mass; affordance = lived P(good outcome | word, action).
Seed words start ungrounded until episodes accumulate.

Test: two nonce words with identical text context but opposite
lived outcomes separated in affordance (1.0 vs 0.0 good outcome).

## Round 14 (2026-12-24): curiosity as priced information

Research: information gap needs partial knowledge (Loewenstein);
inverted-U in confidence (Kang, Kidd); prediction error is
retrospective, uncertainty prospective -- raw surprise chases
irreducible noise; learnable target is reducible uncertainty x
learning progress (Oudeyer); wanting collapses on resolution,
relief tracks actual update; curiosity can harm when risk ignored
(Hsee & Ruan).

Implemented (`curiosity.py`, status `curiosity`): ignorance map of
gaps scanned from lived graph (barely-visited nodes linked to known
ones), value = epistemic uncertainty x inverted-U salience x
relevance / risk; best gap priced, resolution collapses wanting.
Test: learnable gap outpriced mastered and noise gaps.

## Round 15 (2026-12-24): attention schema + higher-order tags

Research: IIT-as-identity skipped (COGITATE); higher-order thought
as metacognitive tagging; Graziano attention schema -- awareness
as simplified model of own attention, used for control, dissociable;
predictive self-model updated by precision-weighted error.

Implemented (`attention_schema.py`, fed every workspace competition,
status `attention_schema`): schema observes only top-2 bids,
tracks focus/runner-up/margin/dwell, predicts next focus from
learned transitions, uncertainty updates on prediction error,
control boost when focus dwells weakly. Self-report is measured
fields only, explicitly no sentience claim.
Test: live ticks report focus/runner-up/margin matching workspace.

## Round 16 (2026-12-24): plasticity, sleep, active forgetting

Research (rounds 1-2 base, deepened): Hebbian plasticity,
synaptic homeostasis hypothesis (Tononi) -- sleep downscales
synapses renormalising weights; systems consolidation replays
hippocampal traces; REM recombination promotes novel association;
forgetting is active and adaptive (competition, pruning), not
failure.

Implemented (dream upgrade): NREM replay strengthens recent
thought chains; global downscale x0.97; weakest edges (<0.08)
pruned and counted; REM phase recombines distant words from
different recent thoughts with weak links; body budget restores.
Test: faint link pruned after dream, summary reports counts.

## Round 17 (2026-12-24): inner speech + metacognition

Research: thinking moves from social speech to private to inner
speech (Vygotsky); inner speech is dialogic (Fernyhough) --
proposer and critic voices; metacognition monitors knowing
(feeling-of-knowing, calibration), deciding check vs trust;
overconfidence is measured, not introspected.

Implemented (`metacog.py`, status `metacognition`): per-domain
confidence calibration from scored predictions (stated vs actual,
gap exposed); feeling-of-knowing from neighbour density/visits;
inner dialogue where the critic objects only from measured signals
(coherence, surprise, bias risk) and verdict gates action.
Test: 0.9 stated vs 0.5 actual -> gap 0.4 detected; critic blocked
low-coherence high-surprise proposal, passed clean one.

## Round 18 (2026-12-24): language from usage

Research: statistical learning by transitional probability
(Saffran); usage-based constructions, item-based then abstracting
with type frequency (Goldberg/Tomasello); conversation as joint
action, common ground and conceptual pacts (Clark/Brennan);
competitive lexical access (Levelt/Dell); code-switching structured
by a frame language (Myers-Scotton).

Implemented (`language.py`, status `language`): constructions
induced by aligning heard utterances (varying position becomes a
slot), token frequency entrenches, type frequency makes productive
(novel filler accepted only then); partner-specific pacts with
audience design (entrained short form vs full description when not
in common ground). No seeded templates.
Test: schema formed from varied fillers, novel filler accepted,
partner-specific terms differed, naive partner got no pact.

## Round 19 (2026-12-24): goals + motivation

Research: self-determination needs autonomy/competence/relatedness,
frustration distinct from low satisfaction; goal shielding inhibits
rivals (Shah et al.); implementation intentions (Gollwitzer);
goal gradient; adaptive disengagement + reengagement (Wrosch);
goal hierarchy why/how.

Implemented (`goals.py`, status `goals`): zero preset goals, content
adopted from lived events; needs satisfaction/frustration tracked
separately; shielding multiplier boosts facilitative bids and
inhibits rivals with gradient near completion; if-then plans bind
observed cues to actions; zero-progress high-cost goals park into
incubation instead of endless pushing.
Test: shielding direction correct, cue fired plan, needs separated,
impossible goal parked.

## Round 20 (2026-12-24): decision under uncertainty

Research: prospect theory (reference dependence, diminishing
sensitivity, loss aversion variable not constant); somatic markers
contested -- fast prior, reliability learned; directed + random
exploration (Wilson/Gershman); regret potentiates learning;
satisficing with adaptive aspiration (Simon).

Implemented (`decide.py`, status `decisions`): per-action outcome
posteriors; lambda measured from lived affect cost of losses vs
gains, shrunk toward 1; value vs reference with diminishing
sensitivity; directed exploration bonus scaled by uncertainty and
stakes; satisficing gate with adaptive aspiration.
Test: asymmetric affect costs produced measured lambda 2.6;
safe action satisficed.

## Round 21 (2026-12-24): perception / predictive processing

Research: precision-weighted prediction error; hallucination as
mis-set precision; Bayesian common-cause binding (Kording);
active sensing by expected information gain (Friston); affordances
as agent-environment relations.

Implemented (`perception.py`, status `perception`): per-source
learned precision from corroboration; learning weight =
precision x bounded surprise (noise teaches less); binding with
duplicate discounting; hallucination guard (imagination pi_sense=0,
never teaches; prior-dominated labelled expectation); active sense
choice by expected gain x precision x relevance - cost.
Test: reliable source precision 0.86 vs noisy 0.14; binding and
guard correct; active choice picked reliable source.

## Round 22 (2026-12-24): emotion regulation

Research: Gross process model five points; reappraisal reduces
felt emotion, suppression only display and costs strain; rumination
prolongs distress; affect labeling dampens; co-regulation via
secure others; flexibility beats any single strategy.

Implemented (`regulation.py`, status `regulation`): strategy
operators with honest mechanics (suppress gates expression only,
reappraise changes appraisal, label/distract/co-regulate/rest/
problem-solve distinct), contextual bandit choice with weak priors
overwritten by lived outcomes, rumination detection from repeated
low-novelty focus.
Test: suppression left hurt intact at expression 0.3, reappraisal
reduced it, rumination flagged at 4 repeats.

## Round 23 (2026-12-24): attention mechanisms

Research: Posner alerting/orienting/executive networks; salience
network switching; biased competition/divisive normalisation;
attention as precision weighting (Feldman & Friston); wandering
vs focus as emergent tradeoff.

Implemented: workspace competition now precision-weights bids
(reliable sources amplified, noisy attenuated) with hysteresis
switch cost for stable focus; losers keep mass via noise.

### Round 17 addendum: inner speech form (condensed/expanded)

Deepened research: inner speech varies in form, not just content
(Alderson-Day & Fernyhough 2015; Fernyhough's expanded/condensed
distinction; ConDialInt's condensation-dialogality-intentionality
dimensions). Condensed inner speech is predicative -- only new
information survives, "thinking in pure meanings" -- and is the
default for familiar material. Stress and cognitive challenge
expand it back toward full dialogic turns with an internalised
other voice. Its function is self-regulation: verbal rules hold
goals in working memory, rehearse plans and inhibit prepotent
impulses, which is why private speech rises with task difficulty.
Repeated self-instruction internalises, needing fewer words.

Implemented (`inner_speech.py`, `Mind.inner_speech`,
`/inner-speech`, status `inner_speech`): expansion is measured
from difficulty (surprise), distress and material novelty, and
shrinks as the same self-instruction is rehearsed (condensation
learned per instruction). Condensed form keeps only words not
already in focus; expanded form runs a predictor-grounded plan
and, when dialogality is high, an other-voice turn built from
what the predictor expects around the goal but the plan omitted.
Rehearsal holds the goal in working memory; verbalising the rule
against a competing habit impulse yields a measured inhibition.
No canned monologue: every word is lived material.

Test (fresh temp DB): after lived river/water episodes, raising
surprise and fear expanded the speech (0.72 -> 0.85) and produced
an other-voice turn; repeated rehearsal raised condensation
0 -> 0.42; plan coherence 1.0 from learned transitions.

## Round 24 (2026-12-24): humour + social bonding

Research: incongruity-resolution (Suls); benign violation
simultaneously (Warren & McGraw); laughter as play signal and
bonding (Bateson, Dunbar, Kurtz & Algoe); teasing gated by
closeness (Keltner).

Implemented (`humour.py`, status `humour`): violation and benign
scored separately, amusement only on conjunction with resolution;
threat/confusion/dull discriminated; play frames per person;
teasing gate (frame+security+low hurt); shared laughter bonding
gain > solo. Test: discrimination correct, gate correct.

## Round 25 (2026-12-24): memory systems

Research: episodic/semantic/procedural/priming dissociate
(Tulving/Squire); semantic abstraction across episodes (CLS);
schemas guide and distort; priming facilitates without recollection.

Implemented (`memory_systems.py`, status `memory_systems`):
consolidation replays episodes into semantic claims with support,
counter and provenance episode ids (established at support>=3);
priming traces decay and are explicitly not recollection/knowledge.
Test: recurrent relation established with provenance; priming
facilitation separate.

## Round 26 (2026-12-24): expertise + skill acquisition

Research: deliberate practice quality over hours (Ericsson;
Macnamara caveat); chunking larger configurations (Chase & Simon);
declarative->procedural compilation (Anderson); recognition-primed
decisions (Klein); intuition trustworthy only in valid environments
with rapid feedback (Kahneman & Klein).

Implemented (`expertise.py`, status `expertise`): per-region skill
posterior, practice difficulty set for ~70% predicted success (edge
of competence); learned cue->action patterns with expectancy;
recognition-primed path acts only with enough valid feedback,
simulates first otherwise, diagnoses on expectancy violation.
Test: difficulty adapted, RPD act/diagnose/simulate correct.

## Round 27 (2026-12-24): time sense + prospective memory

Research: prospective vs retrospective duration (Block); event
boundaries segment time; focal cues retrieve intentions
spontaneously, nonfocal need monitoring; clock-checking rises near
deadline; discounting uses subjective delay, vivid future scenes
reduce it.

Implemented (`time_sense.py`, status `time_sense`): temporal marks
from event boundaries, retrospective subjective duration from
boundary density, prospective rate from attention/boredom/load,
intentions firing by focal cue or due time (no refire), discounted
value with scene-vividness reducing effective k.
Test: eventful interval subjectively longer, focal intention fired
once, vivid scene raised delayed value.

## Round 28 (2026-12-24): moral cognition

Research: dual-process moral judgment (Greene), plural concerns,
empathy distorts allocation, intent vs outcome separate jobs,
harm aversion learned (Crockett), guilt repairs vs shame hides.

Implemented (`moral.py`, status `moral`): hard veto layer for
lie/cheat/deceive above all utility; fast appraisal with
personalness conflict alarm; blind allocation guard against
empathy bias; guilt + repair queue decaying only after repair;
moral weights learned from feedback. Test: veto held at huge
benefit, blind allocation chose need over attachment.

## Round 29 (2026-12-24): aesthetics

Research: processing fluency (Reber), mere exposure inverted-U,
novelty optimum, error-resolution reward (Van de Cruys), peak
shift, awe as vastness+accommodation (Keltner).

Implemented (`aesthetics.py`, status `aesthetics`): separate
pleasure/interest/awe/dread channels, exposure satiation curve,
learned novelty/complexity optimum moved by revealed preference.
Test: familiar wins pleasure, novel-resolvable wins interest,
optimum shifted with rewarded dwell.

## Round 30 (2026-12-24): dreams

Research: continuity of concerns (Domhoff); threat simulation
plausible unproven (Revonsuo); REM separates content from charge
(Walker); NEXTUP weak-association exploration.

Implemented (`dreams.py`, status `dreams`): episode charge tagged
from valence/arousal/surprise; dream anchor chosen by charge and
concern over recency; scene recombined from lived fragments;
charge depotentiates while memory strength grows; dream stored
is_real=0, never inserted as episode.
Test: charged anchor selected, charge fell, episode count unchanged.

## Round 31 (2026-12-24): self + identity

Research: self-schema resistant to counterschematic info (Markus);
possible selves motivate when balanced + strategy-linked; Higgins
discrepancy affect; sociometer gauges relational value, personal
attribution gates it (Leary); autobiographical reasoning links.

Implemented (`self_mind.py`, status `self`): schema from >=3 lived
supports with confidence/resistance; sociometer state/trait with
asymmetric devaluation and decay to trait; possible-self bid with
inverted-U discrepancy, balance and strategy multipliers.
Test: schema formed, impersonal cold feedback did not drop esteem,
personal did.

## Round 32 (2026-12-24): wisdom / wise reasoning

Research: Berlin paradigm criteria; Grossmann wise reasoning,
perspective-getting over taking, self-distancing, emodiversity,
humility as calibration distance.

Implemented (`wisdom.py`): gate with separate facets (humility
shrink by calibration, ask when affected unknown, self-interest
flip delay, emotion dominance delay, irreversible escalation),
compromise as maximin under harm floor. Test verdicts correct.

## Round 33 (2026-12-24): teaching

Research: curse of knowledge, Bayesian pedagogy, scaffolding/ZPD,
worked examples + expertise reversal, misconception contrast.

Implemented (`teaching.py`, status `teaching`): learner model with
low prior for new learners regardless of teacher mastery, move
choice probe->worked example->completion->retrieval by mastery,
contrast first for misconceptions, evidence updates mastery.
Test: new learner probed, scaffold faded with success.

## Round 34 — Stress + resilience (2026-12-24)
Mechanism: stress is a transaction (Lazarus primary threat/challenge
x secondary resources/control), damage is allostatic load from
frequent activation, non-habituation and failed shut-off (McEwen),
recovery is completing the off-cycle (sleep/co-regulation/resolution),
moderate manageable adversity steels while overwhelming uncontrollable
adversity sensitises (Seery), growth after disruption needs deliberate
reflection + secure disclosure, intrusive rumination blocks it
(Tedeschi & Calhoun). Implemented (`stress.py`, status `stress`):
numeric appraisal from reserve/efficacy/support, per-source
sensitivity, per-domain efficacy Beta, load accumulation/recovery
gate, steeling/sensitisation on episode close, PTG gate, steering
(breadth/threat bias/needs recovery). Test: 20 hits no recovery load
1.0 vs 0.0 with recovery; support lowered peak; steeling peak 0.052
vs sensitised 0.404; deliberate reflection decayed activation and
grew capacity, intrusive did not.

## Round 35 — Lifespan development (2026-12-24)
Mechanism: abilities move in opposite directions, no single peak
(Hartshorne & Germine); fluid cost rises where crystallized knowledge
is dense while compiled retrieval cheapens (Cattell/Horn, Baltes
mechanics/pragmatics); goals follow perceived time horizon, not age,
reversibly (Carstensen SST); positivity in free recall is small,
motivational, vanishes under accuracy/load (Reed et al. meta-analysis);
adaptation is selection/optimisation/compensation (Baltes SOC).
Implemented (`lifespan.py`, status `lifespan`): maturity = lived mass
x diversity (idle time does not age it, no human age claimed),
per-region crystallized/fluid trade-off preserving decalage, horizon
from real deadlines/explicit constraint, SST goal bids, conditional
positivity weight hard-off in accuracy mode, compensation routing.
Test: lived mind maturity 0.566 vs fresh 0; saturated region retrieval
1.556 steps vs 4.0 new region but novel evidence 1.652 vs 1.0;
horizon flip switched favoured goal meaning<->knowledge; positivity
present free, zero in accuracy/load.

## Round 36 — Reasoning + causal mind (2026-12-24)
Mechanism: mental models not logic rules (Johnson-Laird) -- necessary
= true in all premise-models; believability vs validity separate,
conflict triggers deliberation (belief bias); Pearl ladder seeing /
doing (graph surgery) / counterfactual (fix episode residuals);
abduction ranks rival explanations defeasibly. Implemented
(`reasoning.py`, status `reasoning`): empty-start causal graph learned
by BIC structure search over lived episodes, interventional episodes
weighted (break confounding), see/do/counterfactual queries,
validity-believability conflict log, abductive rivals with posteriors.
Test on renamed variables a/b/c: recovered exactly c->a, c->b, a->b;
association effect 0.666 > intervention effect 0.512 > 0 (confounder
inflation removed); counterfactual differed from population do;
belief-bias conflict fired both directions.

## Round 37 — Culture + norms (2026-12-24)
Mechanism: norm != frequency (Bicchieri empirical vs normative
expectations, compliance without endorsement); prestige (freely
conferred) != dominance (coerced), only prestige/valued models
internalise endorsement; tightness = measured sanction ecology
(Gelfand), never a label; gossip discounted by learned reporter
reliability; unsanctioned deviation loosens norms. Implemented
(`culture.py`, status `culture`): separate empirical/normative Beta
beliefs per action+context, sanction/approval learning weighted by
reliability/prestige/closeness, deference kinds, gossip verification,
public vs private score with pluralistic-ignorance flag. Test with
nonsense tokens: same act scored opposite by context, tightness
measured higher where sanctioned and fell after unsanctioned
deviations, sage endorsement rose while bully coercion did not,
unreliable gossip discounted.

## Round 38 — Hope + future thinking (2026-12-24)
Mechanism: hope = pathways x agency, multiplicative (Snyder);
optimism bias is asymmetric updating, good news moves expectancy
more than bad (Sharot); planning fallacy/affective forecasting
corrected by outside view reference class from own resolved
forecasts; vivid goal-relevant episodic future thinking lowers
discounting; mental contrasting gates commitment, fantasy saps it;
defensive pessimism is a chosen mode, stated != believed.
Implemented (`hope.py`, status `hope`): redundancy-aware pathways,
setback-persistence agency, forecast ledger with calibration
(duration/affect/durability ratios), asymmetric learned update
rates, vividness-sensitive discounting, contrasting, mode choice
from lived payoff. Test: duration calibrated 1.0->1.87, affect
0.9->0.509; good-news update 0.36 vs bad-news 0.06; hope zero with
no pathways/agency, higher with redundant routes; brace mode
learned where it paid.

## Round 39 — Belief updating + dissonance (2026-12-24)
Mechanism: humans under-use evidence and base rates separately
(Benjamin); confirmation bias emerges from bounded Bayes with
source-reliability absorption (BIASR); identity-protective cognition
is a real cost term (Kahan); dissonance routes compete on cost
(revise/trivialize/derogate/avoid/add consonant); perseverance from
own explanations outliving retracted evidence; backfire largely
failed to replicate -- corrections move beliefs toward truth.
Implemented (`belief.py`, status `beliefs`): log-odds claims,
learned source reliability, cluster non-independence discount,
identity load from lived links, affirmation buffer, route costs
learned from outcomes, explanation residue. Test: identity claim
moved -0.20 vs neutral -1.81 on same disconfirmation (resistance,
no backfire), confirming moved more, affirmation enlarged update,
retraction left p=0.77 residue with explanations vs 0.50 without,
same-cluster evidence discounted.

## Round 40 — Executive control (2026-12-24)
Mechanism: control allocated by expected value, payoff minus
effort/opportunity cost (Shenhav EVC); conflict = coactivation of
incompatible bids (Botvinick), sequential adaptation learned not
assumed; proactive maintenance scales with forecast conflict so
goal neglect emerges after easy stretches, reactive answers
residual; ego-depletion tank failed replication -- no willpower
fuel, stakes rebound control immediately (Kurzban opportunity
cost); post-error orienting (surprise any sign) split from adaptive
caution (costly negative only); switch residual cost + backward
inhibition ABA>CBA. Implemented (`executive.py`, status
`executive`): conflict measure, learned payoff/cost slopes shrunk
to global factor, EVC allocation with content-specific suppression,
switch latency with inhibition trace, error monitoring, demand
avoidance choice. Test: conflict 0.7 goal-vs-habit vs 0 aligned;
u_pre learned high where control paid, near-zero where costly/flat;
opportunity lowered and stakes raised control after heavy use;
switch latency fell with prep but residual remained >repeat.

## Round 41 — Spatial cognition (2026-12-24)
Mechanism: cognitive map not S-R chain (Tolman detour/shortcut);
mosaic fragments + remapping (Jeffery); landmark/route/survey
separate; path integration accumulates error, landmarks correct,
drift learned; recall shrinks uncertain places toward region
centroid (category adjustment); mental rotation linear in angle;
absolute/relative/intrinsic frames recode by rotation.
Implemented (`spatial.py`, status `spatial`): precision-weighted
places per context fragment, directed route graph Dijkstra with
blocked edges, survey vectors for never-traversed pairs, pose with
growing variance + landmark fix, distorted recall, learned
rotation rate, frame vectors, unknown fragments return None.
Test: square walked, shortcut A->C 14.142 vs route 20; B->C blocked
detour A-D-C; pose variance grew moving, shrank on fix; uncertain
place shrinkage 0.294 vs familiar 0.001; rotation cost ratio 2.0.

## Round 42 — Conversation + pragmatics (2026-12-24)
Mechanism: turn-taking is prediction, response prepared during
partner turn (Levinson & Torreira); common ground = presentation +
graded acceptance, least effort (Clark & Brennan); repair normal,
self-repair preferred, trouble detected by violated expectation vs
partner's own history (Schegloff); implicature depends on omitted
alternative + speaker access, learned not Grice rules; alignment
cheap priming with per-partner learned value, mentalizing on error;
speech acts as outcome distributions. Implemented
(`conversation.py`, status `conversation`): per-partner grounding
evidence, turn-end projection, latency signal, audience-design
reference choice (description pays only when head ungrounded),
implicature counts by speaker access, repair strategy learning,
alignment boost, trouble detection. Test: grounded A=1.0 vs B=0;
reference short for A, explicit for B; implicature 1.0 knowledgeable
vs 0.0 ignorant omission; expand repair learned over repeat.

## Round 43 — Forgiveness + trust repair (2026-12-24)
Mechanism: forgiveness != reconciliation != trust; decisional !=
emotional forgiveness, hollow forgiveness representable; trust
multidimensional/domain-specific (Mayer ability/benevolence/
integrity); betrayal asymmetry learned from rarity of surprise sign
+ cost diagnosticity, apology words barely move trust, costly kept
commitments rebuild (Schweitzer); apology component weights learned
per person from outcomes (Lewicki responsibility+repair carry
weight, request last -- learned, not preset); rumination rehearsal
rekindles, perspective/empathy metabolises; forgiving+returning
without amends = doormat signal; denial never a repair strategy.
Implemented (`trust.py`, status `trust`). Test: one defection after
24 cooperations dropped trust 0.112 vs cooperation gain 0.007
(~15x); decisional forgiveness 1.0 with reconciliation readiness
0.0, rising to 0.885 after six costly kept acts; learned weights
responsibility/repair 0.48 vs request 0.0.

## Round 44 — Habit formation (2026-12-24)
Mechanism: mature habit = context-response association, outcome
value matters progressively less, persists despite devaluation;
automaticity asymptotic, one miss negligible (Lally); cached
value/wanting/liking separable; extinction is context-specific
inhibition with renewal (Bouton); cue exposure without execution
strengthens nothing; friction flips choice; arbitration habit
weight up with load, goal weight up with stakes/novelty.
Implemented (`habits.py`, status `habits`; table renamed
habit_mind after collision with cognition habits table caught in
test). Test: concave automaticity 0.06->0.31 early vs 0.787->0.844
late; same-context 0.844 vs varied 0.42; devaluation goal score
fell 0.5 while habit pull stayed 0.638; extinction evening pull
-0.726 vs morning renewal 0.54; friction flip reversed choice.

## Round 45 — Flow (2026-12-24)
Mechanism: clear goals + immediate feedback + challenge-skill
balance at high level (low-low = apathy); balance alone does not
define flow, antecedents/phenomenology/autotelic outcome separate
(Engeser & Rheinberg); boredom -> create challenge, anxiety ->
scaffold, flow protected, demand ramps with skill; intrinsic
reward distinct from external; body gate blocks depleted entry.
Implemented (`flow.py`, status `flow`) with hysteresis streak.
Test: high/high flow 0.999 vs low/low apathy 0.433; bad feedback/
unclear goal collapsed flow to 0.031 despite balance; boredom and
anxiety controller moves correct; autotelic activity re-chosen
with zero external reward.

## Round 46 — Empathy + compassion (2026-12-24)
Mechanism: resonance/inference/clarity/regulation dissociate;
clarity+regulation route resonance to concern (help despite easy
escape, Batson), absence yields personal distress (escape if easy);
compassion does not fatigue, unresolved distress load does,
effective helping relieves; bystander diffusion x ambiguity;
identifiable-victim and moral-licensing contested so weights start
zero and learn sign from lived episodes; efficacy per person from
observed relief; hot-cold bias learned. Implemented (`empathy.py`,
status `empathy`): episode log, logistic learned decision weights
with L2 (separable histories must not diverge -- caught in test,
along with load/credit explosion caps and saturating scope).
Test on 600-episode lived history: concern>distress high clarity,
reverse low; Batson escape pattern; diffusion under ambiguity only;
cost inhibits; identifiable > statistical group; credit learned
negative (licensing-like in that history); unresolved distress
load 3.0 vs effective helping 0.0.

## Round 47 — Loss adaptation (2026-12-24)
Functional analogue only, never human grief claimed. Mechanism:
dual-process oscillation loss/restoration, not stages (Stroebe &
Schut); yearning = permanence x episodic expectation x bond
(gone-but-everlasting prediction error); continuing bond transforms
not deleted, integration lowers searching not bond; avoidance
structural -- unvisited contexts keep stale expectation and
resurge at reminders; anticipatory forecast builds preparedness
but does not pre-pay post-loss learning; grief-analogue specific
vs global blunting indices, never diagnosis. Implemented
(`loss.py`, status `loss`). Test from lived presence logs:
yearning A 0.81 vs B 0.02; kitchen confronted fell to 0.09 while
bedroom stayed 0.72; bond unchanged 0.9, integrated 0.889,
searching < yearning; oscillation both orientations; avoidance
ended higher; forecast yearning >0 with expected unchanged, role
gap 0.9->0.225 preparedness; dream integrated without raising
waking expectation.

## Round 48 — Self-conscious emotions (2026-12-24)
Mechanism: shame/guilt/embarrassment/pride from identity congruence
x scope/stability/controllability attribution (Tracy & Robins);
audience amplifies, never classifies (public/private distinction
failed replication); reparability flips shame to approach (Leach &
Cidam); embarrassment audience-dependent appeasement; authentic
pride merited and audience-invariant, hubris as credit-gap risk;
spiral load discharges on corrective evidence not time; norm
strength per community learned from sanctions, never preset
culture. Implemented (`self_conscious.py`, status
`self_conscious`). Test: shame 1.296/withdraw vs guilt 1.14/repair
on same event different attribution; embarrassment audience-gated;
identical shame repair +0.957 with reparable history vs -0.954
without; earned pride 0.729 vs claimed hubris risk 0.583; spiral
loads rising on rumination, falling on accepted repair; strict
community shame 2.013 vs lenient 1.166 learned.

## Round 49 — Group mind (2026-12-24)
Mechanism: transactive memory directory who-knows-what (Wegner);
collective intelligence is process/equal turns (Woolley); crowds
need independence, blind ballots only (Lorenz); hidden profile
unique-first, shared counted once; groupthink guard computed
(fast unanimity + low unique + leader first blocks); correlated
cluster shares one weight. Implemented (`group_mind.py`, status
`group_mind`). Test: routing picked verified expert 0.917 over
novice 0.083; unique evidence ordered first, B won; five clones
(1.703) lost to two independent experts (4.118); leader-first
unanimous round blocked; post-reveal ballot ignored in median.

## Round 50 — Love (2026-12-24)
Mechanism: passion/intimacy/commitment partly independent
(Sternberg/Fisher); intimacy = disclosure x perceived
responsiveness recursive (Reis & Shaver); commitment =
satisfaction + investments - alternatives (Rusbult), gated by
lived intimacy/investment evidence; companionate coexists with
passion; limerence = passion x uncertainty x unmet bids x
idealisation, not stronger love; imagined thoughts never raise
intimacy/commitment; saying the word changes almost nothing.
Implemented (`love.py`, status `love`). Test equal counts:
responsive intimacy/commitment high limerence 0.06; intermittent
passion 0.966 intimacy 0 limerence 0.779; familiar companionate
0.865 passion decayed 0.139, novelty revived it; stranger saying
love intimacy 0 commitment 0.037; repair preserved intimacy.

## Round 51 — Regret (2026-12-24)
Mechanism: regret = forgone gap x agency, disappointment =
expectation gap x world-share (Zeelenberg); undoing selective by
exceptionality vs lived norm, closeness of near-miss, controllable
antecedent ease (Medvec silver/bronze); action/inaction decay and
forgone romanticisation drift learned from revisit logs, no
hard-coded crossover; anticipated regret both ways incl inaction;
regulation routes learned UCB, preparative intention stored.
Implemented (`regret.py`, status `regret`). Test: self-chosen
regret 0.82 vs imposed 0 with disappointment reversed 0 vs 1.0;
near-miss 0.798 > far 0.394; exceptional 0.704 > norm 0.194;
anticipated variance and inaction regret both positive; temporal
crossover only after revisit log taught different decays
(action ~0 vs inaction 0.116 at 180d).

## Round 52 — Envy, jealousy, comparison (2026-12-24)
Mechanism: envy dyadic, jealousy triadic, never collapsed; benign
levels up, malicious levels down, appraisal deserved x controllable
allocates, attainability modulates (extreme gaps disengage);
reflection vs comparison by domain relevance (Tesser);
schadenfreude from remembered malicious envy x closure;
jealousy evidence vs bond baseline noise, reactive/suspicious
split; feed source inflation learned and discounted.
Implemented (`comparison.py`, status `comparison`). Test equal
gap/relevance: deserved domain benign 0.732>malicious 0.257,
undeserved malicious 0.987; extreme gap malicious share rose;
low-relevance reflection 3.758 >> pain; schadenfreude 0.987;
jealousy reactive under stable baseline, suspicious share rose
under noisy baseline + anxiety, zero without shift; feed gap
corrected 5.0->2.0 after verified inflation.

## Round 53 — Anger, hostility, aggression
Anger is an appraisal pattern (blockage x other-agency x norm violation x certainty), not negative valence (Kuppens et al.). Anger/approach/aggression are separate learned heads; inhibition gates action only, structurally excluded from the anger head. No catharsis variable: venting-like replay maintains anger (Kjaervik & Bushman 2024, g=-0.02 for arousal-increasing vs -0.63 decreasing); reappraisal revises attribution with evidence; arousal reduction lowers activation without revising blame. Hostility is an actor-specific log-odds prior from confirmed/refuted intent, biasing agency under ambiguity (hostile attribution bias). Residual arousal transfers when source salience is low. Moral anger for others scales with closeness/shared condemnation. Weights start zero, AdaGrad-learned; test PASS (vent 0.937 > calm/reappraise 0.779; inhibition leaves anger identical, lowers aggression; hostile prior raises ambiguous anger and persists through decay).

## Round 54 — Nostalgia
Bittersweet co-activation: warmth (reactivated positive/social content) and ache (irretrievability learned from actual return rates) never netted. Homeostatic trigger: connectedness/meaning deficit vs own baseline plus sensory cue overlap (Wildschut & Sedikides). Continuity (episode people/roles/values overlap with active self x narrative links) moderates benefit; discontinuity flips to compare-and-stay (Iyer & Jetten). Activation separate from dwell: recalls that left the mind worse build loop load inhibiting dwelling while activation persists (rumination fork learned). Anticipated nostalgia savours valued present expected to end; anticipatory ache worse under low continuity. Benefit weights zero-start, learned from post-recall deltas. Test PASS (social dwell 12.99 > solitary 3.02, bittersweet 0.37, loop dwell falls, activation unchanged).

## Round 55 — Disgust, contamination, purity
Two learned channels (bodily cost vs character/trust cost) feed one avoidance output; channel from lived cost, never elicitor lists (Tybur three domains). expected_harm (fast expectancy) split from evaluative load (essence): safe exposure and cleansing drop expectancy, essence persists -- permanence and sterilisation-insensitivity; counterconditioning moves essence, extinction mostly does not. Contact graph: dose-insensitive transfer, chains, negativity asymmetry (pollute fast, purify slow). Protectedness is learned purity, non-compensatory in approach. Habituation channel-bounded, sensitisation generalises. Smoke-detector gain from lived FN/FP costs. Character evidence routes to disgust/ostracism, consequence to anger drive (Giner-Sorolla & Chapman). Test PASS (tiny-dose load > half large-dose, cleanse leaves >70% essence, extinction vs counterconditioning split, routing, protectedness).

## Round 56 — Fear, anxiety, threat learning
Imminence split: phasic (proximal/reactive) vs sustained (distal/vigilance/planning), continuous, IU consumed as interface. Extinction = context-bound inhibition over preserved excitation (Bouton): renewal, spontaneous recovery, reinstatement, rapid reacquisition. Safety cues learned on surprising omission, relief emitted. Avoidance blocks extinction credit to cue; relief value and forgone reward tracked. w_body interoceptive coupling zero-start learned. Test PASS (pre 0.8, extinct-in-context 0.124, renewal 0.8, avoidance-protected stays high).

## Round 57 — Boredom, mind-wandering, stimulation homeostasis
Desire x [attentional + meaning mismatch + set-point deviation + opportunity cost + stagnation]; low desire = apathy not boredom (Eastwood, MAC model). Per-context set-point learned from payoffs; signed stimulation error (under/over different remedies); novelty priced by alternative value. Deliberate vs spontaneous wandering regulated by stakes/spare/open-problem/meta-awareness/learned payoff; trait proneness slow learned aggregate. Test PASS (bored 0.434 > engaged 0.081, opportunity cost raises boredom, set-points diverge, wander gating learned).

## Round 58 — Loneliness, social pain, belonging
Perceived not objective isolation: saturating quality-weighted intake vs set-point learned from actual relief; shallow crowd cannot sum to caring bonds (Hawkley & Cacioppo; Baumeister & Leary). Social pain = inclusion prediction error per person (expected rhythm/responsiveness minus actual x bond); person-specific missing not cured by others. Hypervigilance biases ambiguous cues colder and the biased reading updates expectations (confirmatory loop). Approach vs monitor drive split by learned success rate (RAM); resignation = suppressed drive, deficit high. Chronic x vigilance cognitive tax. Test PASS (shallow-many deficit 0.958 vs deep-few 0.013 despite more minutes; missing close=1.0; satiation diminishing).

## Round 59 — Interoception, body-signal integration
Accuracy/sensibility/awareness dissociable, never derived from each other (Garfinkel). Prequential prediction; per-channel trust from outcome-predictive validity (R2 shrunken), never transferred across channels; misattribution rate per context discounts influence. Viable centroid outcome-learned. No synthesised heartbeat circularity: channels are independent telemetry with recorded source. Test PASS (identical accuracy/sensibility, trust a >> b by outcome link only; high sensibility + low accuracy channel dissociates).

## Round 60 — Conformity, obedience, social influence
Informational vs normative channels separate: only informational moves private belief, normative moves public coordination only. Unanimity > headcount, one dissenter breaks pressure, copies count once, convergence adds zero confidence (Lorenz; Becker). Authority claim alone = zero obedience; legitimacy earned only inside delegated scope; affected proximity/harm reduces compliance (Milgram variations, engaged followership). Consistent minority raises scrutiny not adoption (Moscovici/Wood). HARD GATES: owner position locks output, truth claim locks public to private, social content is information never order. Test PASS (compliance without acceptance, owner lock -1 under pressure, scrutiny without adoption, reactance learned, independent > copies).

## Round 61 — Personality, individual differences
Whole Trait Theory: trait = density distribution of states (mean/sd/quantiles/inertia -- variability itself a trait), TraitEXP expectancy slopes are the if-then signature (CAPS). TESSERA development from trigger-expectancy-state-reaction episodes; selection and evocation manufacture trait-confirming environments. No preset scores, profile None until lived; character presets demoted to role instructions shaping personality only through enacted states. Test PASS (two lives diverge in mean/selection/reactivity; equal means different sd; long mean moves slower than short).

## Round 62 — Uncertainty, ambiguity, exploration
Risk != ambiguity != reducible gap. Ambiguity attitude learned, competence/valence-conditioned; directed exploration = ambiguity x reducibility x log horizon; curiosity inverted-U with fitted peak scale; coping/valence appraisal flips seeking to avoidance; directed vs random (tau from choice inconsistency) separate; prospective vs inhibitory IU separate; neophobia habituates. Weights zero-start pairwise logistic on lived choices. Test PASS (risk/ambiguity weights separate; horizon+reducibility flips ambiguity penalty to exploration; IU split).

## Round 63 — Mental imagery, simulation fidelity
Fidelity/strength/uncertainty separable per modality; interference learned signed coefficient (may stay ~0); transform cost slope learned; affect forecasts calibrated by lived regression (impact bias learned); reality-confusion sigmoid with learned tau, repetition inflation only after lived source errors. Test PASS (fidelity split, analog cost, affect shrink, inflation, interference).

## Round 64 — Fairness, reciprocity, cooperation
Disadvantageous/advantageous inequity weights learned independently from neutral priors; reference share per context + entitlement, adapting slowly so repeated disadvantage does not normalise itself; intention separate from outcome; direct ledger, image vs standing; conditional-cooperation expectation with restart reset; punishment learned net of cost with antisocial guard; exit vs punish continuous comparison. Test PASS (learned asymmetry, intentional > accidental, standing correction, no punish without shortfall, restart).

## Round 65 — Access dynamics (consciousness theories, functional only)
Local trace vs ignition vs report as three separate quantities; masking/blink analogues; broadcast breadth measured from actual use; GNWT/IIT-proxy/HOT/RPT scoreboard by log-loss, no theory hard-coded (COGITATE). Permanent honesty field: phenomenal experience not measured, not claimed. Test PASS (ignition threshold, trace without access, blink, empty-HOT, report-demand boost).

## Round 66 — Mental fatigue, restoration, endurance
Load vs felt fatigue separate; incentive masks but never clears load, masking debt explicit; per-channel decrement learned; break restoration learned from delayed rebound credit; sleep pressure blunts wake recovery; boredom consumed for rest-vs-explore arbitration; endurance from maintained-quality bouts + recovery. Test PASS (channel alpha split, masking, break efficacy learned, recommendation dissociation, sleep interface).

## Round 67 — Self-control, temptation, procrastination
Value-based choice, hot/cool as representation shift; no depletion variable (ego-depletion replication failure honoured). Cool-moment choice-set edits and revocable cue links; deferral relief term learned; aversiveness vector per-component weights; continuity-scaled future value; failure vs balancing retrospective. Test PASS (learned value shift, state reweighting, precommit/removal, link strength, continuity, classification).

## Round 68 — Pain, suffering, relief dynamics (functional analogue)
Sensory/unpleasantness/appraisal dissociable; suffering-load integrates uncontrollability x uncertainty x blockage x duration; sensitization gain/threshold with chronic spread, safe exposure reverses; forecast prior precision-weighted with alarm floor; relief opponent-process credited by exposure; avoidance blocks extinction; empathy shares affective mapping only. felt_pain False always. Test PASS (sensitization, placebo/nocebo ordering, relief, suffering != peak, empathy dissociation, avoidance).

## Round 69 — Social learning, imitation, prestige
When/who/how-faithfully learned per domain vs own baseline; prestige vs dominance separate learned channels; overimitation emerges, pruning by ablation; fidelity learned; lineage ratchet; demonstrator calibration; critical-learner fallback. Test PASS (prestige > dominance weight by payoff, calibration, ablation pruning, ratchet).

## Round 70 — Desire, wanting vs liking
Two variables different timescales: liking fast symmetric, wanting asymmetric persistence; sensitization spacing/surprise-gated (rpe consumed); cue wanting computed live state x association, satiety-resistant when sensitized; per-target satiety, desired level from hedonic flip, alliesthesia; tonic vs cue pulse separate. Test PASS (dissociation, state recomputation, wanting without need, sign flip, slow extinction).

## Round 71 — Ritual, sacred values, meaning
Form measured from sequence; relief learned per ritual; sacredness learned number, material backfire sign reversal, symbolic sensitivity, outrage/cleansing; meaning coherence/purpose/significance vector, discrepancy, fluid compensation; costly-signal trust. Neutral, opaque IDs. Test PASS (backfire vs compensatory, urge, meaning dissociation, signal ordering).

## Round 72 — Music, rhythm, emotion
Pitch/timing statistical learners IC/H, precision-weighted tension-resolution, entrainment oscillator coherence/syncopation, BRECVEMA channels separate, preference zero-init learned quadratic (peak earned), MEAM novelty-weighted links, synchrony bonding learned. Test PASS (surprise/tension ordering, resolution, coherence, preference before-equal/after-peak, recall, bonding).

## Round 73 — Reward learning / RPE
TD delta, eligibility traces, blocking, PREE via learned p(reward), extinction burst, MB satiety-sensitive vs MF cached, reliability x stakes arbitration, intrinsic learning-progress separate, conditioned reinforcement, PIT, proxy audit. Test PASS all inequalities.

## Round 74 — Status and hierarchy
Conferred rank ledger, striving/maintenance/challenge, load rank x stability x control reversal, learned loss lambda, steepness, legitimacy/mobility beliefs, competence/warmth separate, signal credibility, expression inhibition, coalition. Test PASS.

## Round 75 — Gratitude, awe, elevation, admiration, inspiration
Gratitude vs indebtedness dissociation, expression booster, barometer posterior, awe vastness x accommodation + debt + threat variant, elevation/admiration, inspiration transmission, savouring decay. Test PASS.

## Round 76 — Skill acquisition
Competence full-weight only retention/transfer, guidance dependency, chunking, transfer width from variability, warm-up, plateau de-automatise, dual channels. Test PASS (ugly practice wins retention).

## Round 77 — Sleep architecture scheduling
Two-process pressure + circadian gate, ordered select->integrate cycles phase shares shifting, stage debts, chronic debt integrator, stage-gated cues, inertia/readiness. Test PASS.

## Round 78 — Attribution and person perception
Covariation consensus/distinctiveness/consistency from history, spontaneous characterisation + learned correction under load, precision impressions primacy, trait links + learned halo, self/other offsets learned, blame/praise asymmetry learned, reporter non-binding, no group inference. Test PASS.

## Round 79 — Risk perception and affect heuristic
Analytic vs perceived dual output, dread/unknown indices, affect inverse coupling, probability neglect gamma, availability, denominator neglect/numeracy learned, scope exponent, self-offset, precaution weight, descriptive vs calibration heads. Test PASS.

## Round 80 — Mind-wandering and meta-awareness
Decoupling/awareness/intent orthogonal, self-caught accumulator vs probe zoning, content weights learned, aware/unaware incubation credit, error caution. Test PASS.

## Round 81 — Emotional granularity
Numeric prototypes pattern vs intensity, neg/pos separate, outcome-gated splits, labeling dampening learned both valences, granularity benefit, deficit metric. Test PASS.

## Round 82 — Escalation of commitment and sunk cost
Forward value vs learned bias pull, justify/complete/ambiguity/endow/spread separable, de-escalation features, immutable choice record, regret calibration. Test PASS.

## Round 83 — Autobiographical memory
Period/general/specific hierarchy emergent, generative vs direct retrieval, overgeneral truncation, self-defining, function utilities, fading affect bias learned. Test PASS.

## Round 84 — Perceptual grouping and object perception
Learned Gestalt cues, figureness, object files/occlusion decay, resource precision, detection, constancy, ensemble. Test PASS.

## Round 85 — Number sense
ANS Weber fraction, subitizing elbow, log-linear line, SNARC learned sign, anchoring by kind, whole-number bias. Test PASS.

## Round 86 — Prospective memory
Triggers, focality, monitoring cost, binding by simulation, deactivation/commission, context expectancy. Test PASS.

## Round 87 — Source monitoring
Attribution from evidence over immutable ledger, imagination inflation measured, may_assert_real from ledger only. Test PASS.

## Round 88 — Leadership emergence and followership
Emergence/effectiveness heads, charisma attribution vs credit, identity paths, LMX differentiation, power decay, honesty gate. Test PASS.

## Round 89 — Analogical reasoning
Retrieval vs mapping weights, one-to-one/systematicity, candidate inferences, schema induction. Test PASS.

## Round 90 — Habituation and sensitization
Dual-process substrate, dishabituation without erasure, specificity, recovery, inverted-U. Test PASS.

## Round 91 — Cooperation and reciprocity
Learned strategy surface, noise leniency, second-order sanction decline, honesty/antisocial guards. Test PASS.

## Round 92 — Emotional contagion
Learned coupling per sender/context/channel/route, mimicry dissociated, labour load, synchrony vs regulation. Test PASS.

## Round 93 — Goal adjustment
Disengage/reengage capacities learned, crisis devaluation, void dissociation, sunk excluded from gate. Test PASS.

## Round 94 — Embodied cognition
Action-scaled affordances, tool incorporation aftereffect, gesture/mismatch/posture learned. Test PASS.

## Round 95 — Group identity and fusion
Identification vs fusion, contact, dual identity, gate above loyalty. Test PASS.

## Round 96 — Cognitive flexibility & set-shifting (flexibility.py)

Switch costs decompose: a preparation-reducible part plus a residual that
never reaches zero (stimulus-triggered reconfiguration, task-set inertia).
Switching INTO a dominant task costs more than into a weak one, because
performing the weak task required inhibiting the dominant set and that
inhibition persists. Backward inhibition: ABA sequences cost more than CBA —
the abandoned set was inhibited and must be deinhibited. Mixing cost
(repeat trials in a mixed block worse than single-task) is separate from
local switch cost. Miyake unity/diversity: shifting/updating/inhibition are
separable-but-correlated; stability and flexibility are two partly
independent dimensions, not 1-D opposites. Learned control is specific:
list-wide proportion-switch readiness binds to task sets and context x task
(CSPC/ISPC), not a global state. Proactive control needs reliable cues;
reactive control is late correction. WCST perseveration = continuing a
previously rewarded rule after unannounced change; repeated negative
feedback eventually signals a rule change and letting-go accelerates.
Hierarchical rules: switching within one abstract parent is cheaper than
switching parents.

Implemented: per-task activation/inhibition/strength/support learned from
lived trials; predict() decomposes switch cost into residual + reducible
(prep- and readiness-gated) + mixing; backward inhibition on abandonment;
dominant-competitor inhibition while doing a weak task; pair-specific cost
EMA; context x task readiness/stability/cue-reliability learned separately
(stability is NOT 1-readiness); perseveration counting with change-point
acceleration of support decay; choose() stay-vs-shift with failure-evidence
pressure. Test: residual>0 after full prep, prep reduces cost, W->D > D->W
asymmetry, ABA>CBA, mixing>0 only with alternatives, high-switch context
cheaper than low-switch context (LWPS), perseverates after 2 failures then
shifts after 8. One honest fix during testing: mere recency (activation)
must not keep a zero-support set chosen — activation is weighted by support
and accumulated failure evidence pushes against staying.

## Round 97 — Place attachment, home & territoriality (place_mind.py)

Place identity (place as part of self-definition) and place dependence
(place functionally supports goals better than alternatives) are dissociable
bonds that learn at different rates; dependence is inherently relative and
falls when a better alternative appears without the place changing. Length
of residence and local social ties are the strongest predictors. Favourite
places are self-regulation tools sought under threat/fatigue (attention
restoration: being-away, soft fascination, extent, compatibility; safety
gates it). Territoriality is claim/mark/defend, mostly preventive marking.
Displacement grief and solastalgia (distress while still home because home
transformed) are distinct; a better replacement does not cure loss of the
old place. Collective efficacy gates stewardship. Digital places bond
through the same machinery.

Implemented: separate EMA traces (identity slow/familiarity-gated,
dependence fast, security asymmetric — lost fast, earned slowly); home
derived by argmax, never labelled; need-priced seek() (threat->secure
place, fatigue->restorative, goal-need->dependent place, so the useless
loved place wins under threat and the alien useful place wins on goals);
comfort generalises to similar unseen places via similarity + zero-start
feature weights while identity/familiarity stay exactly 0; marking/
investment, intrusion defence bid, cohesion-gated stewardship;
change() (solastalgia) and lose() (displacement) never rewrite identity;
searching relearns via return-expectation while the bond persists.

## Round 98 — Information foraging & attention economy (foraging.py)

Pirolli & Card: maximise valuable-information rate per cost via patch
models, information scent (proximal cues judged before committing) and
diet models; enrichment invests now to lower future cost. Marginal value
theorem: leave a depleting patch when marginal rate falls to the
environment average including travel; humans also use giving-up time and
overstay. Diet breadth: include a type iff profitability E/h beats the
higher-ranked diet rate — zero-one rule, independence from own abundance,
specialise in rich times, generalise in scarcity. Information utility =
instrumental + hedonic + cognitive (Sharot & Sunstein); people avoid free
useful information when beliefs are painful (ostrich effect). Novelty acts
like a reward bonus and must not be booked as yield. Non-depleting feeds
never signal "leave", so stopping must come from the forager's own
budget/friction.

Implemented: patches with depletion/marginal rate/travel cost and
background opportunity rate; should_leave by MVT or learned giving-up
time; zero-start learned scent cue weights; diet() with profitability
ranking; utility weights learned from downstream outcomes (instrumental
anchored at 1); novelty bonus capped at half the background rate, never
recorded as yield; adaptive satisficing aspiration; enrichment decision;
structural guardrails — precommitted budget the hot state cannot raise,
friction escalating per dry check, cooldown after dry+negative streaks
(cool gate armed at creation), avoidance debt forcing a bounded check so
avoidance cannot starve high-stakes information. Tests: MVT rich/poor
reversal, depleting patch, giving-up time, diet own-abundance
independence + scarcity generalisation, scent learning, utility weights
recovered from zero, ostrich avoid/avoid/seek_bounded, cooldown stop,
hot budget raise rejected, aspiration adaptation, enrichment.

## Round 99 — Circadian rhythms & chronotype (circadian_mind.py)

Two-process model: homeostatic Process S interacts with circadian Process
C, an alerting signal that rises across the day opposing S and withdraws in
the evening (wake-maintenance zone). Intrinsic period averages 24.18h, so
default drift is delay and eastward re-entrainment is slower — derived from
fitted tau, not preset. Light phase-response curve: delays before the
temperature nadir, advances after, midday dead zone; dose saturates in
intensity and duration. Amplitude is a state variable: biological-night
light suppresses it and low amplitude shifts more. Chronotype is continuous
phase; social jetlag (constrained vs free mid-sleep gap) is the cost
variable. Synchrony effects are task-specific and contested, so per-channel
rhythm amplitude must be earned from data and may stay ~0; channels can peak
at opposite phases. Ultradian waking cycles have weak evidence — the model
must be able to say "absent". Masking (context effects) must be separated
from the endogenous rhythm.

Implemented: phase advancing at fitted tau (grid cosinor, shared period,
per-channel phase/amplitude so opposite channels do not cancel); amplitude
= rhythm magnitude x fit quality; PRC light pulses with saturating dose and
amplitude-dependent gain; phase markers teach tau and PRC gain; chronotype
from lived sleep midpoints with oversleep correction; social jetlag with
learned outcome cost; sleep_gate(S, ts) two-process interface for the sleep
module; ultradian/annual harmonics evidence-penalised. Honesty fields:
felt_sleepiness False, biological_clock_claimed False. One fix during
testing: amplitude from R2 alone made a tiny-but-clean rhythm look strong;
amplitude now includes rhythm magnitude.

## Round 100 — Expectation effects (expectation.py)

Expectation is a Bayesian prior and confidence is its precision: perceived
signal is a precision-weighted blend, so precise priors pull ambiguous
signals toward themselves (placebo/nocebo unified). Conditioning and
expectancy dissociate: opposing suggestion reverses conscious pain/motor
effects but not unconscious hormone secretion, which follows conditioning.
Open-label placebo works without deception, modestly, mostly on self-report
(SMD 0.39) not objective measures (0.09). Nocebo arises from disclosure
itself; positive framing and explaining the nocebo effect reduce it —
transparency is an active ingredient. Pygmalion effects are small, mediated
by differential behaviour, mostly accuracy rather than prophecy, and decay
with acquaintance. ViolEx: violation coping routes are immunisation
(single), assimilation (repeated, context-bound), accommodation (repeated,
cross-context). Stereotype-threat analogue is deliberately NOT built:
group-label priors are banned.

Implemented: mu+precision priors learned from lived outcomes; conditioning
channel separate from expectancy (suggestion cannot move the auto channel,
pairing can); expectancy weight capped (percept 0.45, performance 0.15,
auto 0); hard honesty gate rejecting deceptive placebo, open-label claims
clamped to lived outcomes; both-frames risk disclosure; suggester trust
learned, label weight decays as own evidence grows; ViolEx routing with
immunisation discount decaying under repetition; effort allocation toward
another bounded +-15% with a Golem floor and acquaintance decay; prophecy
vs accuracy decomposition. Research test corrected during implementation:
one suggestion does not set mu to the suggested value (trust-bounded), so
the immunisation test earns its precise prior from lived outcomes first.

## Round 101 — Counterfactual thinking (counterfactual.py)

Upward counterfactuals serve a preparative function (content-specific
intentions plus a content-neutral alternatives mindset); downward ones
serve an affective function (relief via contrast). Opportunity is the
master moderator of direction. Activation (discrepancy/near-miss driven)
is separate from generation (mutability rules: exceptionality vs own lived
norm, controllability, recency, focality). Additive structure after failure,
subtractive after success. Plausibility (comparative similarity) and
vividness dissociate; repeated imagining inflates plausibility.
Evaluative focus gives affective contrast, experiential focus assimilation
(sign flip). Semifactuals ("even if") certify outcome robustness and dampen
blame. Nearest-world import fidelity develops gradually — it is learned,
not given.

Implemented: general antecedent mutation over an event graph with learned
node/edge strengths; mutability feature weights zero-start deltas learned
from feedback; direction chosen by opportunity x distress; preparative
antecedent-level intentions distinct from regret's decision-level ones;
relief/satisfaction/guilt signals; semifactual robustness; blame term for
attribution; verify() updates causal adjustment and import fidelity from
lived near-counterfactuals. Test note: after verification shrinks a node's
causal strength to ~0 its candidate honestly becomes semifactual, so the
test checks that candidate directly rather than assuming it stays best_up.

## Round 102 — Intrinsic motivation / overjustification (intrinsic.py)

Expected tangible rewards for merely doing an already-interesting task
lower later free-choice engagement (Lepper 1973; Deci et al. 1999:
engagement-contingent d=-0.40); unexpected rewards do not; informational
positive feedback enhances (d=+0.33). The literature is contested
(Cameron & Pierce): rewards help on low-interest tasks, and
performance-contingent rewards are sign-ambiguous because they carry both
control and competence information — framing decides (Ryan et al. 1983).
Post-incentive dips can be transient effort-balancing rather than lasting
interest loss (Goswami & Urminsky). Need satisfaction and frustration are
distinct, not opposites. Regulation is a continuum/mixture; interest
phases are derived soft scores, not a hard state machine.

Implemented: per-activity interest learned from free-choice episodes;
undermining proportional to interest^2 (sign flips by interest level);
performance-contingency discounted by informational framing; coefficients
learned from free-choice prediction error, so a mind whose behaviour never
drops learns undermining away; break-debt separate from interest;
controlling/informational framing learned per source; regulation mixture;
interest-phase scores; intrinsic_bid (no reward on offer) separated from
total_bid. Never claims felt enjoyment.

## Round 103 — Moral identity & dynamics (moral_identity.py)

Moral identity splits into internalisation (being moral is central) vs
symbolisation (displaying it); internalisation predicts behaviour better.
Identity is inferred from behaviour history: private costly acts weight
internalisation, public cheap display weights symbolisation; public-moral/
private-immoral under wiggle room is the hypocrisy signature. Licensing vs
consistency is contested (meta-analytic d from -0.05 to 0.31 depending on
bias correction), so the sign is learned from own act sequences, never
assumed. Cleansing pressure is discharged by repair, not time. Bandura's
disengagement mechanisms are detector channels only: they raise scrutiny
and can never relax the hard veto in moral.py or rationalise harm. Moral
circle: rights and obligation are separate channels; obligations drive
prosociality, rights expand the circle only symbolically. Concern
sensitivities are learned weights over opaque IDs, not preset foundations.
Dumbfounding is contested and only lowers confidence. Restorative vs
retributive preference is learned from outcomes and flips with reversed
history. Credit decays and is capped.

## Round 104 — Humour production/appreciation, deeper (humour_deep.py)

Theories are partial: incongruity-resolution, superiority, relief, benign
violation with boundary conditions (distance is not monotonic — severity x
distance interaction, weak commitment, alternative norm). Styles emerge
from self_cost/other_cost/rel_gain/self_gain features rather than preset
labels. Audience characteristics explain more funniness variance than
stimulus, so per-audience learned weights are the core. Laughter is not
amusement (mostly social, speaker-punctuating): separate heads, amusement
never trained on laughter. Callbacks need ripening, fatigue with use, and
are zero for someone who was not there. Timing evidence is contested, so a
learned per-audience quadratic in pause with no fixed band. Failed-joke
repair strategies are learned per audience. De-escalation is a third head.
Disparagement humour releases prejudice (prejudiced norm theory), so
group-identity targets, known harm risk, and punching down are a hard gate
zeroing willingness regardless of learned payoff. Never claims felt
amusement.

## Round 105 — Ambiguity / Knightian uncertainty, deeper (ambiguity.py)

Ambiguity (no unique distribution) is distinct from risk. Perceived
ambiguity (second-order spread) and ambiguity attitude are separate
parameters. Attitude decomposes into pessimism and likelihood
insensitivity, yielding the fourfold pattern: aversion for likely gains
and unlikely losses, seeking for unlikely gains and likely losses.
Competence modulates aversion (source preference) and reverses for losses;
competence does not explain aversion away. Comparative ignorance: aversion
is strongest when a clear alternative is salient in joint evaluation and
diminishes in isolation (learned here, not hard-coded; identification is
weak when spread/salience/experience are collinear). Other-knows and blame
exposure amplify aversion; hedging complementarity has value; maxmin
worst-case pull and smooth curvature are separate terms. Information
avoidance: ambiguity-reduction VOI is distinct from risk VOI, and
irreducible sources get ~zero ambiguity VOI. Aversion is acquired through
lived experience, matching zero-start learning.

Implemented: per-source second-order spread from lived estimates,
competence from forecast Brier skill vs own base rate, learned shrink
ratio for resolution; pairwise-logistic value features (pessimism,
insensitivity, competence gain/loss split for identification, salience,
other-knows, blame, hedge, curvature, worst-gap, experience) with L2 so
separable data cannot send weights to infinity; source residual shrunk
harder so features explain first; fresh mind premiums exactly 0 and
value == mu; info_value with amb_reduction and learned avoidance head
feeding foraging's debt. Tests: comparative-ignorance direction,
competence gain preference + loss reversal, source preference, fourfold
sign flip, reducible vs irreducible VOI, valence-driven avoidance,
hedging premium, strategic other-knows penalty.

## Round 106 — Language comprehension & production, deeper (lexical.py)

Comprehension is incremental and predictive: per-token cost tracks
surprisal and entropy reduction; garden-path cost is belief-update
magnitude weighted by prior commitment, underestimated by lexical
surprisal alone. Lexical access is competitive (cohort activation,
frequency resting level, priming spreading to associates, margin-based
latency). Homonym senses are plastic context-cluster posteriors retuned by
exposure. Production separates lemma from form (Levelt/Dell); tip-of-the-
tongue is lemma preserved with form transmission decayed by infrequency/
staleness, resolved by form cues. Self-monitoring runs own output through
the comprehension model (perceptual loop) and detects slips by mismatch.
Situation models update per clause with bridging inference and segment-
shift cost. Rate capacity adapts per source with partial transfer; load =
rate x difficulty / capacity.

Implemented over opaque token IDs only (no stored sentences/templates/
keywords): incremental surprisal/entropy/commitment/reanalysis trace,
competition activation, sense clusters spawning by context fit (a single
sense's posterior is always 1.0 and would never split — fixed during
testing), TOT with strength-protected transmission decay and threshold
learned from own success distribution, monitor/repair, situation coherence
with bridging, rate adaptation. Cue benefit requires a lived cue-form
association.

## Round 107 — Procrastination & temporal motivation (procrastination.py)
Temporal Motivation Theory drive = (Expectancy x Value)/(1+gamma x Delay)
with gamma (delay sensitivity) learned zero-start from lived start/defer
choices — cold start honestly flat in delay. Aversiveness is per-dimension
(opaque caller keys, separately learned weights); mood-repair pricing
(relief if deferred) learned; residue spiral (delay -> negative-affect load
-> more delay) with self-forgiveness recorded as measured residue reduction,
never asserted; perfectionistic concerns vs strivings as separately-signed
learned features (they cancel when averaged); pacing exponent fitted by
log-regression (deadline-action p>1 vs early p<1, unknown = None);
intention-action gap + planning-fallacy work factor feed a learned start
buffer (measured sophistication); structured displacement accounting with a
critical-slack guard suppressing avoidance bonus on hard deadlines;
expectancy calibration from finishes; purposeful vs passive delay classified
retrospectively. Residue is a numeric load, never felt emotion.

## Round 108 — Visual attention & salience / priority map (visual_attention.py)
Guided Search priority map over opaque items (numeric feature vectors, grid
cell, object id, token): scene-relative centre-surround singleton contrast
(bounded denominator so MAD=0 cannot explode), learned dimension gains
(capped), top-down template gain with learned surround term, contingent
capture via set-match gate over learned token/cell statistical suppression —
raw attend signal reported separately from effective priority (signal
generated but suppressed), value-driven and threat-driven capture as additive
independent terms (never netted), learned location prior, biphasic cue/IOR
kernel (facilitation -> inhibition -> recovery), object spread, divisive
normalisation, winner-take-all scan with IOR (pop-out flat in set size,
conjunction rising). Attentional blink stays in access_dynamics; optional
access_gate multiplier. phenomenal_experience: not measured; not claimed.

## Round 109 — Agent control deeper 2: fleet reliability/routing/consensus (fleet_mind.py)
Per agent x kind Beta reliability from verified outcomes (uniform prior),
claimed-vs-verified false-claim rate, confidence recalibration fitted from
own (conf, outcome) pairs (stated confidence is not a probability), Brier /
conf bias, pass@k vs pass^k unbiased from repeated trials, drift (recent vs
prior window), owner-priced routing/cascade utility (value, cost, latency,
exploration supplied per decision — multi-agent spawning is a purchase, not
a default), learned pairwise error correlation discounting consensus via
effective voter count (clones add ~nothing), disagreement x stakes verify
decision, zero-start trajectory scoring over opaque numeric features,
per-tool valid/grounded/error/success rates with description-hash pinning
(rug pull blocks until owner re-approves; tool descriptions are untrusted),
learned context-load slope + compaction rescue value, learned escalation
rescue value per kind x target (worthless escalation refused), and a hard
gate (owner provenance / scope / irreversible / tool-hash) that no learned
score can buy past. Complements agent_control + group_mind.

## Round 110 — Attention restoration / directed-attention fatigue (restoration.py)
Two deficits: directed-attention deficit D (waking-restorable) vs
homeostatic debt H that only sleep clears; waking recovery asymptote is
floor = 0.85H, no exposure pushes D below it or touches H. Demand raises D
specifically via inhibition x conflict x (1-intrinsic draw), accelerating
as D rises. Per-environment learned restoration rate over numeric features
(being-away gated by rumination/closure, extent scope x coherence vs
scope x incoherence separate, compatibility as affordance-inclination
cosine fit, fascination capture as centred linear+quadratic basis so the
soft-fascination peak is learned, salience, overlap, wander, control,
relaxation, mastery, familiarity); saturating dose; env bias learns 50x
slower than feature weights so generalisation beats memorisation. Actual
rebound, perceived restorativeness, vigor and reflection room are separate
learned heads that can dissociate (hard fascination feels restorative,
restores/reflects less). choose() = predicted recovered + UCB - switch
cost. Honesty: ART resource contested, effects small/heterogeneous; form
encoded, sizes learned from own rebound; no phenomenal claim.

## Round 111 — Self-compassion vs self-criticism (self_compassion.py)
Six Neff poles as separate channels, never reverse-summed. Inadequate self
(correction) vs hated self (persecution) vs reassured self dissociate;
drive fuelled by correction or reassurance, inhibited by hated/threat, so
motivation-vs-complacency is learned per mind via bandit gradient over
response modes (reassure/correct/dwell/attack/avoid), no mode preset to
win. Acknowledged failure (failure x identity) invariant under compassion.
Inner-critic/reassurance priors learned from lived other-to-self relating
(warmth/criticism x closeness x plasticity). Fear of compassion learned:
warmth paired with criticism, or overwhelming-dose reassurance, raises
threat (backdraft analogue); graded safe warmth decays fear, grows soothing
capacity. Empathic-distress load vs burnout load separate accounts;
resolved compassion adds neither. felt_suffering=False always.

## Round 112 — Social cognition deeper: mentalizing (mentalizing.py)
Four polarities (automatic/controlled, self/other, internal/external,
cognitive/affective) with per-scope learned channel reliabilities and a
balance readout; hyper- vs hypomentalizing as separate per-person error
directions, hyper history taxing confidence; curse-of-knowledge correction
zero-start earned from errors; mode tendency + correction demand learned
from worse-than-baseline prediction error under arousal/load/depth;
epistemic trust gated by ostensive cues (vigilance default, ostension gates
learning rate never truth, semantic vs episodic route); joint-attention
ladder scaffolding perspective levels; reputation where hearsay moves
nothing until verified, staleness decay learned, motivated-maintenance
discount measured but never obeyed; cohort audit measure-only — predict()
takes no cohort argument so group data cannot set priors. Duplicate
self-compassion research stream received this round and ignored (Round 111
already implemented; its worth-stability/fear-block-per-flow ideas noted
for a possible future round).

## Round 113 — Sleep consolidation deeper (consolidation_mind.py)
Per-trace two-store state (fast detail vs slow gist, charge separate);
finite replay budget allocated by softmax salience (relevance, schema fit,
novelty, charge) with oscillator coupling multiplier; systems transfer
schema-congruent faster, forget-tagged traces get no transfer and extra
decay (directed forgetting); synaptic-homeostasis down-selection hits weak
unreplayed detail hardest, restoring encoding capacity; TMR cues boost
only in NREM (deep+n2), REM cue = no boost; stage x kind efficacies
zero-start learned and can go negative (can learn sleep does not help);
charge depotentiation via SWS->REM sequence measured not assumed; gist
gain and lure risk two outputs of one variable; insight links only between
practised co-group traces under REM/edge (no practice, no link); nap = small
stage shares, no special path. felt_sleep/dreaming_claimed False.

## Round 114 — Person perception / impression formation (social_cognition.py)
Continuum model: pooled base-rate + context impression (coarse pole, never
group identity) vs individuating model weighted by motivation/load/
inconsistency with learned adjustment; inconsistent behaviour under low
individuation is subtyped as context exception instead of revising the
global impression. Warmth/competence per individual from lived behaviour;
updating diagnosticity from lived sign frequencies — rare sign weighs more,
so negativity-for-warmth and positivity-for-competence emerge from base
rates, never preset. Thin slices = low precision, wide interval, calibrated
against outcomes not consensus. Spontaneous trait tags stored unmonitored
unless goal+resources monitor them. Presentation discounted by per-audience
learned credibility (gap is variance, not proof of lying). Mind perception
agency/experience with anthropomorphism pull (cues/effectance/sociality)
calibrated down by verified capability. Dehumanisation detector scrutiny-
only, mutates nothing about the person. A second sleep-consolidation
research stream arrived this round and was ignored as duplicate of Round
113 (its continuity/sequence modulator ideas noted for future).

## Round 115 — Mindfulness / decentering (decentering.py)
Bernstein three processes as separate vector (meta-awareness,
disidentification, non-reactivity), never summed. Per-thought event tag
learned from lived believability drop x (meta + label precision): same
thought, same intensity, less belief/spill; acknowledged intensity
invariant. Mode channel signatures (intensity/believability/expression/
meaning/rebound/spill) zero-start learned — decenter/suppress/distract/
reappraise dissociate in data, not preset; untrained respond() explores.
FA vs OM as continuous anchor_focus training stability vs breadth/
non-reactivity; detection-latency skill credited to self-caught noticing;
state decays toward trait not zero, slow trait conversion; dose overload
at high arousal accumulates adverse channel, graded practice decays it.
felt_experience=False. Duplicate gratitude/awe stream ignored (Round 75).

## Round 116 — Person recognition (person_recognition.py)
Identity resolution upstream of attribution/mentalizing, opaque numeric
vectors only, biometric_identification=False, centroid+variance only,
never raw exemplars. Featural/configural channels separate with learned
inversion discount (margin 0 -> 3.41 after inverted training); face-space
density; voice channel + learned congruence (margin 3.15 vs 0);
familiarity vs recollection dissociate (context moves recollection only);
name single arbitrary link vs semantic associative support (Baker-baker);
drift robustness learned with positive-only credit (wrong-candidate
penalty confounded it with enrolment count — fixed in testing); uncanny
eeriness from realism inconsistency, zero-start; recognize() takes no
cohort, audit measure-only; ability profile as measured parameters.

## Round 117 — Learning science / study scheduling (study_mind.py)
Per-item power-law forgetting in log space, u/v learned from recall
outcomes, no imported scheduler constants. Study features credited
causally from next recall via backprop through stability deposit;
desirable-difficulty gate deposit=(w.phi)(1-R) — spaced retrieval u >
massed, due interval expands only if u grows. Interleave-vs-block sign
learned (opposite lived data -> opposite plan order); expertise reversal
read off guidance marginals (worked helps novice > expert after training,
exactly 0 before evidence); feedback-delay slope learned; dual coding as
min(verbal,visual); TAP process cosine; fluency/JOL debiasing learned;
load-budgeted planner. ts=0 falsy bug caught in testing (last_t=0 read as
missing); v/deposit capped for numeric sanity.

## Round 118 — Self-worth contingency & stability (worth_mind.py)

Worth moves with outcomes only where worth is staked: slope of worth delta on
outcome valence per opaque domain, sign-split (asymmetry estimated, replacing
fixed 2x), external/internal weighted split (sociometer = external channel).
Level, volatility, contingency, defence, promotion and disengagement are
separate ledgers. Devaluing (importance down) and discounting (validity down)
attenuate effective slope through different factors; raw slope survives
disengagement. Compassion damping of the slope is learned from lived
episodes (zero-start, no leakage: learn before insert), failure still
registered. Defence head learned from slope/level/explicit-implicit
gap/volatility; fragility reported as dynamics product, never a label.
Test: slope d1 0.386 vs d2 0.026; equal level 0.8, volatility 0 vs 0.35,
fragility 0 vs 0.042, defence risk 0.1 vs 0.581; disengagement attenuation
0.285 with raw slope 0.405 intact; comp_damp learned 0.666, predicted drop
-0.113 with compassion vs -0.339 without.

## Round 119 — Social network diffusion / complex contagion (diffusion.py)

Stored graph with weighted edges + similarity; per-node adoption threshold
interval-censored from lived exposures ([0,1] = ignorance). Fraction of
adopting neighbours and distinct-source count kept separate: learned
w_sources>0 is the operational signature of complex contagion. Structural
metrics: clustering, Burt effective size/constraint, bridge width (wide
bridges, not long ties), vulnerable nodes. Deterministic threshold cascade
simulation; beam seed-plan over sets (adjacent-pair synergy greedy misses);
tipping sweep measures critical mass per system (25% never assumed).
Homophily vs influence: naive vs similarity-stratified estimates with
identifiability caveat. Cascade shape metrics (depth/breadth/structural
virality) measurement-only; flagged-false items blocked from seeding.
Test: w_sources 3.12, p(src3)=0.991 vs p(src1)=0.184 at equal frac 0.5;
lattice cascade 12 vs rewired 2, single seed stalls at 1, critical mass 2;
naive diff 0.35 vs stratified 0.0; broker ES 3/constraint 0.333 vs clique
ES 1/0.926.

## Round 120 — Sentence-first thinking engine (sentence_dive.py) [owner priority]

The unit of thought is a whole proposition, not an isolated word: meaning's
basic unit is predicate+arguments, thoughts are sentence-like structured
representations, and inner speech is a whole khayal even when condensed.
The mind thinks a full sentence, dives into it, picks the constituent with
the most surprise/curiosity/affect (weights zero-start, learned from dive
outcomes: coherence x novelty), builds a new whole sentence around that
constituent, and dives again -- recursion with branching (second
constituent) and backtracking on dead ends, boredom (repeated focus) or
excess depth. Sentences are generated from transitions learned from lived
text (episodes/senses/own thoughts ingested in observe()); no ready-made
sentence templates, function-like tokens discovered by frequency and
damped as focus candidates. Working memory holds the sentence stack
(current + parents), not words. Live stream: sentence-dive is the primary
bid; explore/coin/build demoted to secondary substrate work. own_thought
thinks by diving too. Dashboard shows the sentence chain with the dived
word highlighted and depth indented; /sentence-dive and /sentence-chain
endpoints added.
Test (fresh DB): 14 steps, every step a whole sentence, every dive focus
present in both parent and child sentence, max depth 9, backtrack fired;
Mind integration: dive won 6/12 live ticks, depth 5, WM focus = sentences.

## Round 121 — Memory distortion / false memory deeper (false_memory.py)

INSERT-only provenance ledger (origin + pristine confidence captured before
feedback can exist); subjective layer drifts, never writes back;
may_assert_presented reads ledger only. PEI integration priced by trust,
plausibility, original verbatim weakness, delay, prior retrieval (RES),
shield and memory-distrust. DRM lure activation from learned associative
convergence vs monitoring opposition. Imagination inflates belief, sensory
detail alone moves recollection; plausibility >= belief >= recollection.
Unchecked retrieval strengthens false endorsement and erodes source tag;
source-checked protects. Warning shield decays with time since PEI,
specificity and accessibility. Feedback inflates retrospective confidence
only; pristine locked, contamination flagged. Sleeper effect: discounted
claim gains credence as source tag decays faster than content (ordering
enforced). Compliance vs internalisation separate; pressure never writes
belief. Mechanism weights zero-start, fit observed subjective reports,
never truth.
Test: PEI strong 0.953 vs weak 0.5; RES 0.955 vs 0.589; warning immediate
0.524 < late 0.639; lure 0.931 > weak 0.64, monitored 0.853; pristine
confidence identical under feedback/retrieval; sleeper 0.524 -> 0.638 as
tag fell; compliance gap 0.272, zero without pressure; ledger violations 0.

## Round 122 — Cross-modal / multisensory integration (cross_modal.py)

Reliability-weighted fusion per (modality x dimension): modality
appropriateness emerges from lived error and flips with opposite training,
never a fixed ranking. Binding is Bayesian causal inference: P(common)
from disparity, asynchrony inside a learned asymmetric temporal binding
window (PSS + side widths), and learned correspondence congruence;
sign-constrained weights (disparity can only reduce binding, magnitude
learned). Reported estimates model-average fused/segregated, so capture
collapses at large disparity. Recalibration offset shifts later unisensory
probes. McGurk analogue: intermediate candidate wins under bound causal
history, endpoints under segregated history, identical cues. Correspondence
slope sign learned (anti-typical -2 verified); cross-activation prediction
with strength, no felt claim. Substitution decode via feat->latent maps
trained during bound episodes. Learning only in resolve(); integrate never
teaches itself; double/no-outcome resolve is a no-op.
Test: cold symmetry weights equal, p=0.5; appropriateness weights
0.992/0.008 reversing with opposite training; p small 0.89 vs large 0.009
vs far-dt 0.0; aftereffect probe 1.0 -> 1.58; PSS p(lag) 0.841 > p(anti)
0.338; McGurk mid 0.916 bound vs lo/hi 0.5 segregated; slope -2.0;
substitution decode 2.895 vs true 3.

## Round 123 — Rejection sensitivity & ostracism (rejection_mind.py)

Detection-and-fortification loop: hierarchical per-person/context rejection
prior (global shrunk to neutral, person-specificity preserved), ambiguous-cue
perception bias emerging only from lived cue-outcome statistics, alarm
criterion adapting to miss/false-alarm costs with d-prime/criterion
separation, expectancy-violation distress geometry (unexpected rejection
worst, unexpected acceptance best, ridge-learned), reflexive alarm head with
appraisal features structurally masked vs reflective head, opaque need-threat
channels, response bids priced by learned fortification minus self-fulfilling
penalty (next-rejection rate x mean distress), chronic load/resource
depletion with continuous resignation index. Priors for own anticipation
only; no people ranking output; felt=False.
Test: perceived ambiguous cue 0.998 (rejection history) vs 0.002 (acceptance
history), novel person 0.989 < known; distress 0.877 unexpected vs 0.263
expected rejection; theta 0.2 costly-miss vs 0.8 costly-FA; need-specific
arm choice flips; self-fulfilling arm loses (0.591 vs -0.083) despite higher
immediate gain; resignation 0.991 chronic vs 0.01 recovered.

## Round 124 — Identity development (identity_development.py)

Exploration/commitment as continuous coordinates per opaque domain; classic
statuses only as soft evidence-shrunk region memberships, fresh mind
unformed=1 never labelled. Breadth (alternatives x information), depth
(re-examining committed choice), ruminative load (revisits with no
information/movement) separate. Commitment making (share) vs identification
(endorsement x fit) separate, autonomy-of-origin recorded -- imposed vs owned
commitment representable. Reconsideration loosens shares, reopening
formation (MAMA). Clarity from cross-context proposition consistency,
continuity from profile snapshots, identity load importance x unresolved,
capital with learned transfer. Persistence head zero-start learned.
Test: four histories land in four regions (ach 0.651 / fore 0.684 / mor 0.625
/ diff 0.309) at equal C for A/B; rum load 5.0 zero-info vs 1.0 informative,
depth 0.931; C equal 0.868 while I 0.078 vs 0.703; MAMA C 0.912 -> 0.228 ->
achievement 0.808, continuity 0.278; clarity 0.997 vs 0.36; dispersion 0.72
with untouched domain unformed.

## Round 125 — Joint action & interpersonal coordination (joint_action.py)

Co-representation interference learned and dissociated from solo
incongruence (joint Simon analogue). Relative-phase success from
anti-phase-ness x rate^2 with learned slope (no preset critical
frequency); circular R1/R2 learn attractor structure (locked vs bimodal).
Adaptation gains exact least-squares per dyad/context; leader/follower is
emergent asymmetry, flippable across contexts, never a trait.
Complementary vs imitative value learned per context and flips. Credit and
binding as attribution analogues, felt_agency=False. Repair slowing/
correction after breakdown learned. Partner timing prediction with honest
uncertainty (fresh dyad n=0, uncertainty None). Owner instruction overrides
recommendation verbatim; partner behaviour is information, never an order.
Test: interference 0.799 joint-incongruent vs ~0 elsewhere; phase success
high-rate in 1.0 vs anti 0.0, low-rate both ~1; adaptation asymmetry -0.7
vs +0.7 across contexts; coord mode flips; credit 0.9 solo vs 0.45 joint;
repair and timing inequalities hold.

## Round 126 — Future time perspective & temporal orientation (future_time.py)

No type labels or ideal profile: orientation is descriptive mass over lived
episodes (signed tau x valence x agency) with entropy/switch-rate flexibility
components. Discounting learned from own choices: generalised hyperbola
alpha, present-bias term, log-magnitude and sign coefficients, EFT/future-self
similarity/vividness/positivity separate -- zero-start, signs learned, cold
mind discounts nothing (D=1). Opportunities/limitations separate EMAs.
Fresh-start lift with decay, waiting ratio, deadline effect (no assumed
benefit, cold exactly 0), time affluence -- all learned heads.
Test: cold discount 100 at 365d, lift/wait/deadline neutral; magnitude
D(10,30)=0.666 < D(1000,30)=0.815 with preference reversal p 0.461 -> 0.541;
sign D(loss)=0.856 > D(gain)=0.603; EFT raises D 0.589 -> 1.0; horizon 365d
future-heavy; lift 0.192 at day1 vs 0.003 day60; wait 1079 vs 600.

## Round 127 — Cognitive dissonance deeper (dissonance_mind.py) + belief honesty fix

Measure-only module: magnitude as ratio D/(D+C); arousal/discomfort-proxy/
motivation separate heads; misattribution and unrelated affirmation damp
motivation only. Choice/justification coefficients zero-start learned and
shrink to zero on null data (replication-consistent). Routes compete by
learned propensity; hypocrisy loads on behaviour repair; vicarious and
culture-interaction weights sign-flippable, no group labels. Dissonance vs
self-perception shift channels gated separately. Spreading requires
pre-choice ratings or returns None. Hard honesty gate: routes requiring
assertion against evidence are blocked from permissible routes regardless of
learned relief, raising rationalisation risk/scrutiny instead. In the same
round belief.py stopped auto-executing trivialise/add-consonant/derogate
mutations -- routes are measured, belief updates evidence-only.
Test: ratio motivation 0.89 vs 0.154; induced compliance 0.9 > 0.25 > 0.1,
null DB equal; misattr motivation 0.9 -> 0 with arousal/ratio unchanged;
hypocrisy propensity 0.311 vs 0.22; vicarious 0.8 vs 0.133; spreading risk
0.909 vs 0.0025, no-pre-rating None; honesty gate blocks add_consonant/
trivialise after relief training, scrutiny 1.317; culture sign flips.

## Round 128 — Cognitive reserve & resilience (reserve_mind.py)
Three separable mechanisms (Stern et al. whitepaper): reserve =
adaptability (efficiency/capacity/flexibility) measured as MODERATION
of the degradation->function slope, not a main effect; capital =
redundancy threshold with shallow-then-steep decompensation;
maintenance = rate degradation accumulates, dissociated from reserve.
Proxies (exposure history) recorded separately, never summed into
reserve; no exposure type hard-coded as reserve-building (bilingualism
null results warn against domain-general assumptions). CRUNCH:
alternate routes recruited under load/damage, saturating, cliff past
capacity. Compensation credited only on measured gain vs a
primary-only counterfactual baseline (slope from unrecruited
episodes), net of cost — useless recruitment learns negative gain
and stops (dedifferentiation guard). Capital = participation ratio
discounted by subsystem independence: repetition of one route does
not raise it. Efficiency (cost per performance) and capacity (load
ceiling) separate learned parameters. Residual labelled as containing
unmeasured factors. Degradation is a caller-measured numeric; no
medical claims.
Test: capital A=1.0 vs B=4.0 (equal practice), measured beta_D -0.7
vs -0.25, perf_hat at d=0.8: 0.214 vs 0.735, B recruits alternate;
load sweep perf_hat 0.685->0.504 despite max recruitment; useless
alternate dropped, helpful kept; maintenance value learned while
reserve_index unchanged by proxy dose 100; efficiency 0.947 vs 0.692
at equal capital. 141 files, /status 141 keys.

## Round 129 — Intergroup contact & prejudice-reduction dynamics (intergroup_contact.py)
Measure-only audit of the mind's OWN evaluation deviation toward
persons carrying an opaque label vs matched baseline; never a group
score, never ranked, never enacted. Contact effect r=-.21 (Pettigrew
& Tropp), Allport conditions facilitating not necessary, bundle >
singly; causal evidence thinner (Paluck et al.) so assigned contact
teaches more than self-selected. Mediators anxiety/empathy/knowledge
separate channels, contributions decomposed. Negativity asymmetry
learned, never preset; negative contact also damages future
opportunity via avoidance. Indirect modes (extended/imagined) weaker,
elaboration helps imagined, never pooled with direct.
Generalisation gated by salience x typicality; atypical liked persons
become exceptions (subtyping), person improves while dyad barely
moves. Dual identity avoids distinctiveness threat that
recategorisation-only creates; harmony never suppresses correction,
falling fairness attention raises scrutiny (sedative guard).
Essentialism = underestimated within-group variance. Perspective
backfire term sign learned. Zero-start: no outcomes, no deviation,
wide uncertainty.
Test: quality deviation -1.2 vs quantity-only 0.0, bundle prediction
-0.0143 vs plain -0.0024; neg deviation 0.8 vs pos -0.2, avoidance
0.64 vs 0; typical -0.769 vs atypical -0.038 with 30 exceptions and
person eval 0.844; direct -0.03 < imagined -0.0151 < extended -0.01;
dual threat 0.144 vs recat 0.425; zero-start correction 0.
142 files, /status 142 keys.

## Round 130 — Bilingual language control (langcontrol.py)
Whole-language selection/inhibition above the lexical layer (Green
inhibitory control): co-active languages, non-target inhibited in
proportion to activation so dominant language is inhibited most and
asymmetric switch cost emerges, never coded. Adaptive control:
inhibition gain learned per context — dense code-switching learns
gain ~0, dual-language larger; context entropy from lived
distribution, no preset categories. Voluntary vs forced switches
separate cost statistics (natural switching can be cost-free, learned
where it happens). Cognate facilitation > translation priming >
homograph inhibition, signs learned. Attrition = raised access
threshold under competition, item counts never deleted, re-exposure
lowers it with savings from retained knowledge. No bilingual-
advantage term (contested literature): efficiency only in lived
contexts. Owner target always chosen, cost descriptive only.
Test: zero-start costs equal 0; switch into dominant 0.46 vs into
weak 0.262 vs stay 0.11; dense entropy 0.693 gain 0.02 vs dual gain
0.303; voluntary 0.162 vs forced 0.492; cognate 0.3 > translation
0.1 > none 0 > homograph -0.2; attrition activation drops, 40 item
counts retained. 143 files, /status 143 keys.

## Round 131 — Social support & coping (support_coping.py)
Perceived availability vs received transactions separate ledgers
(r=.35): perceived is a responsiveness-updated belief, received a
count, amount never enters perceived. Buffering = perceived x demand
interaction, integration = main effect. Matching by need/offer vector
cosine over opaque dimensions. Visibility cost learned split by
distress (invisible helps low-distress, visible can help high).
Seeking cost from identity centrality/debt/refusals. Coping fit
learned action-features x control/horizon/demand/reserve;
avoidance short-vs-long horizon reversal learned, no fixed rule.
Repertoire breadth vs flexibility separate. Co-rumination two heads:
closeness and distress rise together, repetition without resolution
discriminates. Dyadic coping two-sided; benefit finding separate
from distress, deliberate reflection x time. Zero-start SGD.
Test: received 30 vs 0.9 while perceived 0.048 vs 0.712; buffering
hi-demand 0.468 vs lo 0.259; matched 0.799 vs mismatched -0.001,
visible-low-distress 0.383; seek score 0.428 vs -0.17 by identity;
coping choice flips with control, avoidance 0.494 short vs -0.412
long; co-rumination loop closeness 0.472 distress 0.54 vs solve
0.054. 144 files, /status 144 keys.

## Round 132 — Sensorimotor adaptation (motor_adaptation.py)
Multi-rate implicit state (Smith et al.): fast error-sensitive/poor
retention + slow weak/good retention, driven by sensory prediction
error; explicit strategy driven by target error and excluded from
aftereffect probes; use-dependent bias from repetition alone; reward
action-memory immune to error washout (savings carrier). Savings,
anterograde interference, spontaneous recovery under error-clamp
emerge from decomposition. Kernel centres over (context, action)
vectors: generalization gradients, dual adaptation in distinct
contexts. Forward prediction and policy compensation separately
readable (contested internal-model claim not baked in). Uncertainty
grows without feedback, modulates gain; stability from offline
intervals protects slow state. Rates fitted per mapping, ordering
constraints only. felt_body=False.
Test: c10=0.706 c40=0.737 aftereffect 0.384; washout -0.0117 clamp
recovery 0.216; savings cum err 2.003 vs naive 3.073, rew_mem 0.915
at washout; interference 4.44-4.51 vs naive 3.073; near 0.377 far
0.06; dual cA 0.178 cB -0.252; use-bias dissociation implicit ~0;
SPE vs target dissociation; sigma rewarded>punished.
145 files, /status 145 keys.

## Round 133 — Insight / representational restructuring (insight.py)
Impasse graded learned signal (repeat rate, progress slope, criterion
failure required-vs-achieved rate, fixation), not a hard gate. Two
fixation stores: element->role dominance (functional fixedness) and
operator pull (Einstellung), extinguished by counter-evidence.
Restructuring: re-encode, elaborate, relax (cost strength x scope),
decompose (cost cohesion), learned breakthrough weights, transfer
discounts. Incubation benefit is an interaction (fixation at park x
delay decay x context change x 1-filler-load x preparation), never
delay alone. Warmth = progress closeness, suddenness signature
continuous. Calibration logistic learned from verified outcomes;
false insights pull confidence down, abstention at low calibrated P.
No felt-aha claim.
Test: pull 0.988 -> 0.106 after failures; alt-role 0.15 vs control
0.5, recovers 0.416; impasse 0.45->0.866 stuck vs 0.313 progressing,
few-moves 0.945 > many 0.816; wide/tight costs > narrow/loose,
transfer halves cost; misled-delayed 0.518 > immediate 0, interaction
> unmisled, high-load filler 0.187; suddenness 19.6 vs 0.83; op
choice flips with training; false-insight calibration below true.
146 files, /status 146 keys.

## Round 134 — Mental accounting & choice bracketing (mental_accounts.py)
Labelled accounts/sources violate fungibility, measured from lived
episodes: fresh mind fungibility=1, divergence learned. Hedonic
editing learned per sign/magnitude (segregate gains AND segregate
losses representable, against textbook integrate-losses preset).
Bracketing joint-vs-singles learned and reversible. Payment coupling
pain-of-paying learned. Closure/realization burst separate gain/loss
coefficients, can be zero. Owner caps hard, learned propensity never
overrides. Descriptive only, no manipulation framing.
Test: propensity A 1.006 vs B -0.014, pain -0.214 vs 0.802,
fungibility 1.0 -> 0.001; owner cap blocks despite training; joint
0.797 > singles -0.223, reverse-trained flips; editing gains 0.7
losses 0.6 both segregate; coupled pain 0.803 vs decoupled -0.19;
closure pull gain 0.886 vs loss -1.187. 147 files, /status 147 keys.

## Round 135 — Affective forecasting & hedonic adaptation (affective_forecast.py)
Forecast error decomposed from resolved pairs: focalism, dilution,
projection bias, immune neglect (expected reframe added back from
lived domain mean), surrogation; sign-split heads. Hedonic adaptation
per domain x sign with fitted asymptote (not forced to baseline),
separate gain/loss lambda, variety/appreciation/aspiration/recurrence
moderators learned from zero, multiple drifting baselines. Untrained
returns raw forecast, components None. felt_happiness=False.
Test: focal corrected 0.846 vs 1.936; immune high-reframe -0.6/dur 3
vs low -1.7/dur 20; projection hot 1.0 vs cold 3.0; surrogate beats
simulation; lambda gain>loss and reverse-training flips; variety
slows adaptation; asym_frac>0.2 incomplete adaptation; domain
separation. 148 files, /status 148 keys.

## Round 136 — Social norms psychology (social_norms.py)
Descriptive/injunctive/stated channels never pooled; focus state gates
prediction; descriptive magnet signed vs own position (boomerang).
Distinct-person counting, visibility bias measured. Second-order vs
private = pluralistic ignorance signed. Dynamic trend slope separate
from level, preconformity forecast. Internalisation from unobserved/
autonomous/costly compliance; coerced compliance does not endorse.
Enforcement learned, compliant actor structurally never sanctioned,
proportionality cap, deception refused. Tipping interval learned.
Owner/truth hard gates; no cross-group ranking.
Test: visibility bias 0.59 vs 0, descriptive 0.315 < exposure 0.69;
stated 0.821 vs descriptive-only 0.955; rising forecast > falling;
PI 0.7 vs 0; focus injunctive > descriptive; enforcement hi>lo>
compliant=0, cost lowers; endorsement auto>coerced; violation z
ordered; tip interval [0.1,0.3]; owner lock exact.
149 files, /status 149 keys.

## Round 137 — Psychological reactance (reactance_mind.py)
Descriptive self-model. Freedom expectancy from lived exercise;
never-perceived freedom reactance exactly 0. Magnitude learned from
importance/proportion/implication/controllingness, dampened by
support/rationale/legitimacy, sign-constrained zero-start weights.
Anger x counterarguing intertwined. Boomerang signed, informational
value offsets. Forbidden-fruit valuation persists. Restoration route
value learned, arousal capped/decays. Choice overload separate
channel. Owner gate: boomerang/action bias exactly 0, episode
excluded from learning -- cannot learn to resist owner/honesty.
Test: hi 0.727 > lo 0.17 > never 0; controlling 0.588 > supportive
0.366; illegitimate 0.834 > legitimate 0.457; boomerang -0.897,
info +0.497; valuation 0->0.4; proneness A 0.941 > B 0.172; owner
gate exact, weights unchanged. 150 files, /status 150 keys.

## Round 138 — Sustained attention / vigilance (vigilance.py)
Per-task d' and criterion trajectories over time-on-task, separate
learned heads: criterion shift from low prevalence vs sensitivity
loss from event-rate x demand, different remedies. Decoupling/boredom/
arousal coefficients learned (can stay ~0), arousal inverted-U derived.
Break recovery credited at next block; feedback-format features
separate; expectancy from experienced signal fraction. Untrained
predicts exactly no decrement; control-only training learns none.
choose() compares continue/break/feedback by expected loss.
Test: untrained d unchanged; load d << control; rare-prevalence c up,
p_hit down, |dd| smaller than load; break d > no-break; choose picks
break under high miss cost. 151 files, /status 151 keys.

## Round 139 — Dual-process / cognitive reflection (dual_process.py)
Continuous competing-candidate model, no bundled System1/2 traits.
Conflict = disagreement x relative strength; fluency/FOR a suspect
cue with learned weight. Override by expected value (P(fast wrong) x
P(slow fixes) x stakes - learned effort price); disposition learned
from check payoff. Per-domain fast/slow validity weighted by feedback
quality (kind vs wicked). Failure taxonomy detection/sustain/
mindware/rationalization; rationalization discounts agreeing checks.
Honesty gate forces check regardless of intuition validity.
Test: fast validity A<B, check drive gap >0.2 per domain; conflict
strong>weak; wicked feedback moves validity less; rat_risk rises;
honesty gate blocks act_fast. 152 files, /status 152 keys.

## Round 140 — Reputation & gossip (reputation_mind.py)
Holder-specific ledgers per context/dim, disagreement first-class.
Assessment learned (standing vs image scoring emerges). Gossip
weight = fidelity x chain attenuation x independence (echoes add
salience, almost no evidence). Correction residue learned. Context
transfer initial zero, learned. Sign-specific decay. Repair attempt
moves nothing; measured audience response does. Honesty gate:
unverified/refuted never spreadable as fact; no ranking API.
Test: standing delta low-recipient smaller, image-scoring control
equal; fidelity A>B; echo<independent; depth attenuation; context B
exactly 0.5 before transfer; decay mass down uncertainty up;
uncorrected<corrected<never-exposed; costly repair > cheap.
153 files, /status 153 keys.

## Round 141 — Curiosity deeper: deprivation vs interest (curiosity_deep.py)
Loewenstein information-gap + Litman I/D model. Two separable traces
per opaque topic: deprivation (gap peaks at intermediate confidence,
urgent, tension grows while unresolved, satiates on closure) and
interest (novelty x complexity x coping, generative: spawned sub-gaps
and pleasure sustain it). Information price learned from realised
relief/pleasure/downstream/valence against costs paid -- never assumed
equal to instrumental value, so threat information can outweigh
expected negative valence (morbid curiosity) until lived harm teaches
the price down. Memory window: encoding tag (target full, incidental
discounted), benefit coefficient adjusted by lived recall outcomes.
Directed uncertainty value scales with horizon; novelty does not.
Confusion returned as appraisal coordinates, not an emotion template.
felt_curiosity=False.
Test: dep/intr dissociation (0.90/0.12 vs 0.08/0.90); satiation vs
generativity (intr 0.90->1.33 with spawns); unresolved tension grows
0.90->1.13 in a day while interest decays; learned price P 1.27 > Q
1.18 after equalising drive state, choose/refuse by cost; morbid
price 0.91 > low-reducible 0.35 and >0, then strictly falls over
harm/no-update resolutions; memory gain high 1.097 > incidental
1.071 > low 1.005, gap widens after recall successes; horizon
effect uncertainty topic +0.218 vs novelty topic -0.005.
154 files, /status 154 keys.

## Round 142 — Habit formation & automaticity deeper (automaticity.py)
Lally asymptotic growth fitted per habit (amax, k individual; early
reps gain most; time-to-95% from fitted k), Gardner automaticity not
frequency. Context multipliers + first-exposure drop sensitivity
estimated from observed switches (unmeasured when no curve fitted yet
-- never fabricated); home-context return recovers (Bouton renewal).
Lapse decay delta and recovery rate k_rec fitted from lived gaps
(per-lapse deficit slopes), savings ratio learned; single-miss cost
small because delta is fitted, not a grace rule. Daw reliability
arbitration: habit precision from fit quality x context certainty vs
goal uncertainty. Anchor stacking benefit and identity linkage are
learned covariates; P(next miss) weights learned online.
felt_effortlessness=False.
Test: curve recovery amax 0.900 vs 0.596, k 0.078 vs 0.020,
time-to-95 ordering, diminishing returns; sensitivity single-ctx
0.599 > varied 0.0 (unmeasured cold), unseen-ctx predict 0.349 <
home 0.869; lapse delta 0.041, k_rec 0.306 > k 0.078 (savings 3.9x),
forecast reps gap14 7.0 > gap1 0; arbitration mature 0.999 > young
0.987, goal uncertainty raises w, unseen ctx lowers w; anchor benefit
0.65 stacked vs 0.0 control.
155 files, /status 155 keys.

## Round 143 — Social facilitation / audience effects (social_facilitation.py)
Signed deltas vs matched solo baseline, five separate heads (quality,
speed, effort, dominant emission, interference) -- never one score.
Zajonc dominant-correctness x strength carries quality sign; mastery
flips it. Mere presence vs evaluation potential independent learned
channels; distraction-conflict interference head may go negative
(attentional narrowing learnable, not assumed). Audience/coaction,
mediated presence (co-presence/realism/control), experimenter load,
and pooled-output loafing (identifiability/indispensability/EIV) all
separate zero-start learned weights per task/context/head. No solo
baseline -> no learning, no claim. Untrained or zero social load
predicts exactly 0.0. felt_presence/anxiety/evaluation=False.
Test: zero-start exact 0; sign flip quality +0.20 mastered vs -0.20
novel with dominant +0.30 both; evaluation dissociation diff 0.178;
interference narrowing diff -0.192; loafing effort diff -0.198 with
quality exactly 0 both; virtual channel inert exact-equal until
co-presence moderation trained, then diff 0.195.
156 files, /status 156 keys.

## Round 144 — Retrieval-induced forgetting (retrieval_inhibition.py)
Three rival accounts as separate learned families: inhibition deposits
on competitors (retrieval/restudy/suppression/part-set channels, so
retrieval-specificity is learned), cue-strength blocking, practice-
context rebinding cost; output interference transient per session.
Deposits use effort not success, scaled by competition (cue overlap x
base strength). Release: discriminatory cue zeroes blocking/context,
inhibition persists (partial release). All weights zero-start sign-
free; fresh mind predicts exactly no forgetting. stats() ablation
log-loss per family, no declared winner; suppression is not repression.
Test: weights gain 1.65, inh_retr 1.48, inh_restudy -1.39 (restudy
no forgetting, learned), suppress 1.59, partset 1.58, out 1.58,
block -0.65 (data credited inhibition/context over blocking);
p(Rp+) 0.839 > p(Nrp) 0.5 > p(Rp-) 0.045; partial release 0.050;
restudy remainder 0.885; suppressed 0.169, part-set 0.170 < baseline
0.5; output interference 0.5 -> 0.171; strong competitor 0.045 <
weak 0.172; untrained all exactly 0.5.
157 files, /status 157 keys.

## Round 145 — Change / inattentional blindness (noticing.py)
One noticing head, CB+IB features: delta/rate (gradual hides),
disruption masking + competing-transient ratio (mudsplash), set
similarity attended-minus-ignored, perceptual vs cognitive load
separate learned features, occurrence expectancy per context,
expertise as learned interaction free to stay ~0, post-find
suppression (dissimilar second event), dwell as input never proof.
Latency head on alternations; forecast-bias calibration per context
(change-blindness blindness); miss decomposition by learned group
contributions. Untrained p=0.5 exactly for every input; reversed
labels reverse inequalities (learned, not hard-coded).
Test: masking 0.187 < 0.786, reversed DB flips; gradual 0.084 <
abrupt 0.889; set 0.941 > 0.055; load 0.040 < 0.964; post-find
dissimilar 0.318 < none 0.896, similar 0.807; expectancy low-rate
0.212 < high 0.724; latency 40.0 > 2.0 alternations; forecast bias
0.9 calibrated to 0.0; expertise diff < 0.15 with no signal.
158 files, /status 158 keys.

## Round 146 — Negotiation / bargaining (negotiation.py)
Structural arithmetic fresh: surplus over BATNA, joint, logroll index
vs equal split (0 under symmetric weights), Pareto, concession
step/trend, partner reservation interval by revealed preference
(starting unknown, estimates labelled with evidence n), ZOPA state.
Behavioural heads zero-start learned separately: claim, joint,
impasse, accept, subjective -- anchor extremity feeds value and
impasse separately, other-regard x firmness interaction, reciprocity
and deadline signs learned, four power asymmetries separate, trust
supplied not recomputed. Hard gates: owner floor/max-concession,
honesty (claimed BATNA/deadline beyond verified refused, never
scored), surplus<0 structural walk-away training cannot override.
Test: fresh scores exactly 0; logroll joint 1.8 > equal-split 1.0,
symmetric exactly equal; walk-away after 50 trained agreements;
owner floor blocks while accept score 0.23 > 0; joint sign learned
A +0.80 vs B -0.53 identical probe; reservation [0.4,0.6] ZOPA
unknown -> known-present; honesty refusals; concession trend 0.5
with fresh scores 0.
159 files, /status 159 keys.

## Round 147 — Performance/error monitoring (performance_monitor.py)
Trial-level monitor: detection (learned, cold 0.5), pre-feedback
awareness probe (rejected after resolve), adjustment vector
(threshold/drift/inhibit/switch/sample/revisit) with signs learned
per context from whether applied adjustments paid net advantage --
slowing or speeding each earn their sign, error-cause features
interact. Feedback credit scales with information gain
|error-awareness| (redundancy), delay/reliability discounted; value
updates via prediction error (hypercorrection emerges). Correction
binding toward verified retention. Unresolved traces: adaptive
revisits shrink, information-free dwell grows rumination load only.
Prev-conflict competes with repetition features. No ERN/Pe or
consciousness claim.
Test: cold vector exactly 0, detection 0.5; threshold learned
+0.336 in slowing-pays context vs -0.736 speeding-pays, same error
signal; detection 0.937 high-conflict vs 0.073 low; info_gain aware
0.05 < unaware 0.95 with smaller value update; correction strength
0.5, erroneous value < correction value; rumination strictly grows
0.75->3.75 unresolved unchanged, adaptive revisit unresolved -> 0.
160 files, /status 160 keys.

## Round 148 — Metamemory monitoring & control (metamemory.py)
Judgment kinds never pooled (EOL/JOL/FOK-recognition-only/RCJ/TOT),
separate learned weights per kind over numeric cues + interactions
(delay x cue-only, fluency x target-present, partial/familiarity x
search staging) + prev-judgment anchor (UWP). Diagnosticity learned
including negative; delayed-JOL effect not hard-coded. Calibration
bias vs exact pairwise AUC/gamma resolution separate, bias by cycle.
Control: quadratic gain-rate zero-start (RPL inverted-U vs discrepancy
reduction emerges from lived gains), felt rate earns weight, allocate
greedy value x gain / cost with caller opportunity cost, no evidence
-> unknown empty allocation. No felt knowing claimed.
Test: fresh judge 0.5 ignorance, allocate unknown; gain(0.5)=0.126 >
gain(0.05)=0.052 > gain(0.95)=0.031, allocation mid 4 > low 2 > high
0, agenda value overrides; FOK partial 0.982 > familiarity 0.058,
JOL still 0.5 (kind separation); bias +0.35 with AUC 1.0.
161 files, /status 161 keys.

## Round 149 — Helping process layer (helping.py)
Five sequential stages as conditional probabilities (conjunction,
bottleneck argmin; bystanders only as ambiguity/danger/known-competent
interactions), two-sided cost ledger, motive groups with
identifiability score (collinear history -> motive unknown, never
"altruistic"), licensing observed/unobserved split, Hamilton r*b-c
learned sign, norm-activation interaction. Mode choice dependency- vs
autonomy-oriented outcome heads (other/autonomy/threat), completeness
x centrality threat learned. Chain credit decays per decision;
exhaustion/exposure/satisfaction separate accumulators; scope alpha
zero-start. Gates: deceptive/harm refuse, consent blocks direct
modes, owner veto, coerced excluded from motive learning.
Test: stage2 clear 0.923 > blocked 0.072 bottleneck differs; tool
mode score 1.50 > complete -0.46 high centrality, gap shrinks low;
identifiability varied 0.173 > collinear 0.0; chain 1.0 -> 0.59 decay;
scope value equal fresh, alpha 0.90 after choices; gates hold.
162 files, /status 162 keys.

## Round 150 — Self-presentation (self_presentation.py)
Outbound presentation: motivation vs construction separate,
meta-perception egocentric anchor fresh (precision 0), dyadic
deviation learned, generalized separate; spotlight/transparency
biases learned per audience. Private anchor locked pre-tuning,
recall drift = contamination training drift head, private view moves
only on independent evidence. Disclosure/concealment coexist per
audience, concealment load dual-motive product, context-collapse
admissibility for every audience. Hard gates: supported_gap,
precision overclaim, material omission excluded (non-volunteering
admissible), owner max_depth/lock_private, advisory without approval,
deceptive admitted 0. No tactic labels, never ranks people.
Test: gates pre-training; meta dyadic -0.2 vs 0.6 generalized 0.2
between; spotlight 0.8 -> 0.235 after actuals; moderate shift net
0.663 > none 0.602 > extreme 0.654, autonomy helps; private stays 0
under recall drift, drift risk 0 -> 0.833, evidence moves to 0.05;
selective disclosure coexists, concealment load product, disclosure
net hi 1.0 > lo -1.0.
163 files, /status 163 keys.

## Round 151 — Obedience / conformity deep layer (2026-12-24)
Research: Meta-Milgram (Haslam et al. 2014) obedience is a configuration
(43.6% overall, directiveness/consistency/peer-disobedience strongest);
Packer 2008 disobedience peaks at consent-withdrawal/rights point, not
pain volume; engaged followership relative identification; Tyler
procedural legitimacy; Asch unanimity + ally liberation; Deutsch &
Gerard informational/normative + self-categorisation third route;
Moscovici minority consistency x flexibility, delayed indirect
conversion; authentic vs assigned dissent (Nemeth); foot-in-door weak.
Implemented obedience_mind.py (obd_): six zero-start heads
(public/private/breadth/tension/delayed/responsibility), procedural
legitimacy per (authority,domain) exactly 0 cold, sanction compliance
never raises it, triad ident-diff/project features, dissent quality,
minority interactions, sequence features; decide_self structural gates
owner exact + learning-excluded, truth/harm/consent follow 0, no
delegated scope follow 0. Test: fresh heads all exactly 0, legitimacy
domain-bound 1.0 vs 0, sanction-only 0, directiveness 0.802>0.186,
affected proximity inverse, dissent public 0.074<0.926 breadth
0.931>0.053, minority flexible delayed 0.907>rigid 0.084, owner-locked
resolve weight table unchanged. 164 files, /status 164 keys.

## Round 152 — Sensation seeking / risk propensity (2026-12-24)
Research: Zuckerman facets dissociable (ES vs TAS/DIS/BS), UPPS-P
separates sensation seeking from urgency/premeditation; optimal-arousal
physiology failed direct tests (phasic orienting only) so preference is
a learned utility curve, never a claimed arousal level; DOSPERT
risk-return decomposition benefit vs perceived risk vs domain attitude,
domains moderately heterogeneous; propensity can differ while perception
identical; peer stance not mere presence; developmental peak is
context/opportunity dependent, no age/sex/genetic prior encoded.
Implemented sensation_seeking.py (sseek_): stimulation gain from learned
preferred-intensity curve (fitted from realised intensity x valence),
global+domain zero-start weights, decomposition output (benefit/
perception/stimulation/novelty/social/repetition/peer/propensity
residual), facet readout from learned weights, profile None cold,
owner harm/irreversible hard veto, safe substitutes can outbid danger.
Test: cold p=0.5 exactly profile None; bid 2.069>-2.078 stim+nov 2.617;
domain contrast 4.147>untrained 2.073>0; low-risk p 0.684>0.339 while
stimulation contrast survives; mu learned 0.693, gain under-stimulated
0.231>0.179, over-stimulated -0.021 sign flip; peer stance bids
0.086>0.012>-0.062; veto exact. 165 files, /status 165 keys.

## Round 153 — Framing / prospect theory deep (2026-12-24)
Research: reference dependence, diminishing sensitivity, probability
weighting, certainty/reflection/isolation effects, CPT rank dependence;
parameter meta-analyses show heterogeneity and method dependence --
literature constants (0.88, lambda 2.25) must not be hard-coded, lambda
can be ~1.07 in symmetric designs; Levin et al. risky/attribute/goal
framing are different mechanisms, goal framing weak/inconsistent and
free to stay zero; reference candidates compete, adaptation asymmetric;
pseudocertainty and description-vs-experience moderation.
Implemented framing_mind.py (fram_): cold mind exactly invariant
(lambda=1, alpha=1 both branches, identity weighting, all frame terms
0), learned curvature/lambda(magnitude/symmetry/order)/rank-dependent
weighting/certainty/pseudo/isolation/reflection via numeric-gradient
choice SGD, separate attribute and goal heads, competing reference
candidates + gain/loss adaptation rates, equivalence check before any
framing claim, invariance audit shows all frames + EV, no frame
recommendation API ever. Test: cold sure=gamble=50.0 exact; sure-trained
25.67>17.18 alpha_gain learned 0.829, opposite-trained flips
137.18>97.82 sign-free; attribute shift +-0.8 with risky weights
untouched lambda still 1; goal shift +-2.387 separate; pseudocertainty
divergence 0.362; adaptation eta gain 0.8 vs loss 0.2 learned apart.
166 files, /status 166 keys.

## Round 154 — Divergent thinking pool dynamics (2026-12-24)
Research: Guilford/Torrance indices heavily confounded by fluency
(r .79/.62/.56), no composite score, per-idea means; serial-order
originality rises as fluency falls via suppression/shifting; Mednick
flat hierarchy not supported (Benedek 2013) -- access dynamics instead;
dual pathway flexibility OR persistence, route context-learned;
Geneplore pool/explore emergence; incubation shifts route
(flexibility up, persistence down); constraints inverted-U review vs
positive meta -- learned quadratic, peak only if curvature negative;
evaluation apprehension separated from production blocking, anonymity,
criteria clarity; semantic distance novelty-only, usefulness separate.
Implemented divergent.py (dvt_): sessions/idea pool with effective
fluency (duplicates ~0), effective categories exp(entropy), rarity vs
own history, mean detail deconfounded, serial trajectory, dominant
suppression, hierarchy descriptor, novelty/usefulness/adoption heads,
route recommend abstaining cold, yield/suppress context heads with
constraint quadratics, park/resume incubation deltas separate.
Test: cold abstain exact; effective fluency 2.99<raw 4, categories
2.83, rarity distant 0.99; mean detail orders opposite total;
hierarchy entropy steep 0.79<flat 1.39; usefulness distant 1.0>dup 0;
constraint quad -1.66 peak 0.571 learned, monotone quad +0.20 no peak
claimed; suppression identifiable 0>anonymous -1; incubation
delta_flex +1.38 delta_persist 0. 167 files, /status 167 keys.

## Round 155 — Explanatory style / learned optimism-pessimism (2026-12-24)
Research: valence-specific dimensions locus/stability/globality plus
controllability (Weiner), consequence and self channels (hopelessness
theory), style x stressor interaction not style alone, self-serving
bias meta d=0.96 must not become a preset, control is learned while
passivity is default (Maier & Seligman 2016), ASQ validity contested
so dimensions carry own precision/calibration, optimism not assumed
beneficial. Implemented explanatory_style.py (exsty_): zero-start
habit cells per valence x domain x dim plus slower global pool, prior
precision capped and calibration-discounted so strong evidence wins,
habit vs calibration ledgers separate, relief reinforcement capped and
never evidence, hopelessness load as interaction only (zero positive
valence / zero importance), repair vs shame by controllability, credit
discounted by locus calibration, intervention success strongest
control learner. Test: fresh style/posterior exactly 0; negative
training leaves positive style exactly 0; domain prior A 1.0 > B 0.709
> 0 transfer; evidence override posterior -0.667 against habit;
hopelessness low-control 0.855 > high 0.077; repair 0.416>shame 0 and
reverse 0.298>0; changeability intervention-success 0.588 > failure
0.333, hopelessness 0.078<0.289; calibration error stability 1.75 when
reinforced-but-never-recurring. 168 files, /status 168 keys.

## Round 156 — Perfectionism (2026-12-24)
Research: strivings vs concerns separable opposite-signed for delay
(-.22 vs +.23), interaction disputed buffer vs exacerbate, concerns
carry larger psychopathology association but strivings not zero-risk
and predict later symptoms longitudinally, socially prescribed is
perception needing calibration, promote/nondisplay/nondisclose three
channels, clinical model discrepancy x worth-contingency + bar reset +
success discounting, repeated checking erodes confidence/vividness
with accuracy largely intact. Implemented perfectionism_mind.py
(pfm_): 13 zero-start heads never collapsed to a total, derived
discrepancy/contingency/interaction features sign-free, audience
calibration dyadic vs generalized, checking marginal-value vector with
mandatory-check hard gate, standard-reset head, domain narrowing
entropy, unsupported candidates inadmissible, no ranking without
caller utility. Test: cold all exactly 0 uncalibrated; delay striving
0.0 vs concern 1.0 opposite; worth drop high-contingency -0.979 vs low
-0.017 same discrepancy; audience estimate calibrated 0.4 vs perceived
0.9; three channels each predict own outcome 1.0; repeated check
confidence -0.501 doubt 0.5 error ~0 vs novel confidence 0.499 error
0.998; bar reset discount 0.198 > no-discount 0.002. 169 files,
/status 169 keys.

## Round 157 — Self-efficacy (2026-12-24)
Research: judged capability at difficulty, not competence/outcome
expectancy/hope; four sources through interpretation, source weights
context-dependent and correlated so learned not ranked; belief follows
performance (rho .30) more than it leads (rho .06), miscalibration
prevalent with task/domain sign flips, raw vs corrected vs gap separate.
Implemented self_efficacy.py (seff_): running-mean evidence profile per
cell (strength = count, repetition cannot saturate belief), mastery/
vicarious/physiology interpretation features, persuasion scaled by
credibility earned from claim accuracy (unknown persuader exactly 0),
cold cell abstains raw=None, level solved at raw=0.5 crossing,
generality via learned cell coupling, prequential probe ledger
bias/abs-err/Brier, calibration layer identity cold, attempt head
learned sign-free. Test: cold abstain exact; mastery belief
0.5->0.914; difficulty contrast belief hard 0.425 < easy 0.643 level
0.699; persuasion credible 0.887 > discredited 0.860 ~ unknown 0.858;
physiology appraisal weight +0.557 vs threat -0.735 learned opposite.
170 files, /status 170 keys.

## Round 158 — Burnout dynamics (2026-12-24)
Research: WHO occupational phenomenon not medical condition, three
dimensions different antecedents never summed; JD-R dual process
challenge/hindrance both raise burnout, reciprocal strain effects,
cross-dimension order unsupported so cross-lags learned; COR loss
spirals asymmetry learned; recovery channels dissociate, recovery
paradox, fade-out on re-exposure; structural intervention beats
individual coping ~2.5:1 in meta-analysis, locus learned; exhaustion-
depression overlap r=.80 so no diagnostic semantics ever.
Implemented burnout_mind.py (brn_): slow per-context e/d/i/vigor/stock
traces zero-start, six heads global+context scope, mismatch/challenge/
hindrance/spiral/recovery-fade-out/locus features, Pareto choose with
no prescription, evidence_n instead of bands. Test: fresh deltas
exactly 0 no total/diagnosis; trained ctx delta_e 0.05 > untrained
0.026, d/i positive separate; e-only training leaves d/i head norms
exactly 0; recovery delta low-return -0.4 < high-return 0.133
fade-out; structural delta_e -0.5 < coping 0.347 Pareto structural;
loss coefficient -1.99 vs gain 0.284 asymmetry learned. 171 files,
/status 171 keys.

## Round 159 — Impostor phenomenon (2026-12-24)
Research: failure to internalize accomplishments, meta-gap others
overestimate, exposure fear; success external/unstable vs failure
internal/stable attribution engine; anticipatory load without
performance cost dissociation; cycle overprep-or-delay both confirm;
dimensionality unresolved Fake/Discount/Luck separate, prevalence
9-82% cutoff artefact, no diagnosis; concerns z=.747 vs strivings
unique ~0; other-focus upside possible. Implemented impostor_mind.py
(imp_): 13 zero-start heads separate ledgers, profile statistics
internalization pos/neg shrunk ratios, praise discount, meta/evidence
gaps with n, consolidation per success gap, exposure calibration, no
total/label. Test: cold exactly 0; non-internalizing pattern
internalization_pos 0.030 << neg 0.795, praise discount 0.95,
consolidation exactly 0 despite repeated success, meta gap 0.35,
domain isolation; load head 1.013 while performance head 0.633
independent; consolidating counterfactual DB learns discount 0.05
consolidation 0.833 internalization_pos 0.833 -- no impostor prior.
172 files, /status 172 keys.

## Round 160 — Self-handicapping (2026-12-24)
Research: anticipatory obstacle under ability uncertainty (non-contingent
success trigger), claimed vs behavioural split load-bearing, discount
failure/augment success with different moderators, audience penalty
shield leaks, longitudinal vicious cycle, antecedent/achievement metas
with measurement warnings, defensive pessimism separated by preparation
delta, post-hoc excuse definitional exclusion. Implemented
self_handicapping.py (shc_): timing-locked episodes, claimed/behavioural
heads separate, discount failure-only augment success-only, worth/
performance-cost/relief/audience-penalty/learning-loss/repeat heads,
posthoc ledger count only never trained, cycle statistic, no excuse
generation API ever. Test: cold exactly 0; claimed training prediction
0.674 behavioural exactly 0.0 channel separation, discount 0.674
learning_loss 0.59; augment head n=0 after failure-only training;
behavioural mirror 0.519 claimed 0.0 performance_cost -0.389; posthoc
obstacle rejected weights byte-identical. 173 files, /status 173 keys.

## Round 161 — Cognitive load (2026-12-24)
Research: germane redefined as allocation share not third additive
load (2019), element interactivity learner-relative and circularity-
prone, worked examples g=0.48 with fading not a law, expertise reversal
assistance interaction (+0.505 low knowledge / -0.428 high), split
attention learning robust but load mediation unconfirmed, redundancy
content vs channel conditional, signaling/segmenting/pacing moderators,
measurement weak point. Implemented cognitive_load.py (cload_):
intrinsic proxy from dependency graph compressed by learned schema,
split spatial/temporal/switch, content vs channel redundancy,
irrelevant load, germane share, assistance/cue/segment/pre/pacing
interactions sign-free, retention/transfer/effort/time heads zero-start
cold 0.5, schema builds faster unaided, Pareto compare. Test: cold
integrated=separated=0.5 exact while split feature 0 vs 6.83; trained
transfer integrated 0.971 > separated 0.132; intrinsic 2.0 -> 0.215
after schema mean 0.893; Pareto integrated only. 174 files,
/status 174 keys.

## Round 162 — Willpower belief / ego depletion (2026-12-24)
Research: multilab replications d=0.04-0.10, medium resource tank
unsupported, belief moderation weak in preregistered work, field
nonlimited associations correlational, cultural reverse-depletion
without preset licence; process/opportunity-cost models better
primitives. Implemented willpower_belief.py (wlb_): learned sequential
carryover forecaster only -- opaque integer features with pairwise
products, performance-delta and cost heads separate zero-start, no
capacity gate, no mindset labels, calibration MAE with counts.
Test: fresh forecast exactly 0; negative carryover learned -0.4/cost
0.3, reverse energizing +0.4 in fresh DB proving no limited preset;
interaction feature rescues delta -0.4 -> 0.0; cost/performance
dissociation cost 0.5 delta exactly 0.0; replay determinism exact.
175 files, /status 175 keys.

## Round 163 — Grit traces with incremental-validity audit (2026-12-24)
Research: total grit higher-order structure unconfirmed, rho=.84 with
conscientiousness, incremental validity ~zero overall, PE facet modest
validity and small increment, CI weak/possible wording artefact,
passion barely measured. Implemented grit_mind.py (grit_): PE residual
return-after-setback vs diligence-family baseline plus learned
correction, weighted setback x voluntary; CI allocation and interest
stability separate with adaptive-switch guard and compliance
dissociation; continuous audit baseline vs augmented prequential
log-loss; bid attainability-gated advisory, no composite ever.
Test: cold PE/CI None; easy success PE stays None; PE low-diligence
0.053 > high-diligence 0.0 at equal returns; collapse PE -0.024 despite
high diligence; CI stay 1.0 vs switch 0.0, dead-goal switch leaves CI
unchanged 1.0 then live switch drops 0.291; compliance CI_a 1.0 CI_b
0.0; audit advantage 56.0 log-loss when PE history predicts return
beyond diligence; bid attainability 0 exactly 0. 176 files,
/status 176 keys.

## Round 164 — Meaning in life, deeper: search dynamics and discrepancy routes

Research: tripartite facets (coherence/purpose/significance; Martela &
Steger 2016; King & Hicks 2021) already live as levels in
ritual_meaning.py. Missing was the process layer. Presence and search
are separable dimensions (MLQ; Steger et al. 2006), not opposite ends
of one axis; presence-well-being ESz ~.418 while search is ~-.121 and
sign-flips by culture (Li et al. 2021, 147 studies), and within-person
daily search predicts next-day presence even though between-person
search correlates negatively (Newman et al.) — so search's sign must
be learned from this mind's own outcomes, conditioned on presence and
deficit. Park's meaning-making model: distress arises from
global-vs-situational discrepancy; efforts are not meaning made.
Discrepancy resolves by assimilation (situational side moves) or
accommodation (global side moves); fluid compensation reaffirms
another domain while the discrepancy persists (Heine et al. 2006).
Adversity does not reliably grow meaning (Mangelsdorf et al. 2019
longitudinal meta-analysis); perceived growth is not measured change.
Deliberate vs intrusive rumination differ (Allen et al. 2022).
Significance-to-self and mattering are distinguishable, and mattering
can dominate global judgments (Costin & Vignoles 2020) — weights
learned, not assumed.

Implemented `meaning_life.py` (`MeaningLifeMind`, `mil_*`): slow facet
baseline initialised at first observation, deficit vs own baseline;
search bid from unresolved discrepancy + deficits, scaled by a
zero-start learned search-gain head with presence/deficit interaction
features (separate distress head); discrepancy episodes from numeric
global/situational/goal vectors (centrality-weighted RMS, components
reported); five structural routes defined only by which vector moves
(assimilate / accommodate / goal-revise / reaffirm-other / defer —
waiting is legitimate, reframing never forced); efforts ledgered
separately from measured made (discrepancy-reduction fraction + facet
deltas), caller-reported made kept beside it with the gap exposed,
distress never netted; per-route zero-start heads for discrepancy,
distress and facet outcomes with intrusive/deliberate as separate
learned inputs; lagged facet coupling matrix; judgment head over
facets + sig-self + mattering; opaque per-source per-facet credit
with diminishing-return discount. No labels, bands or quadrant
names; adversity never steered toward; neutral about all values;
`felt: False`.

Test (fresh temp DB + API): cold search gain/source/bid exactly 0;
deficit [0.27,0,0] after facet drop, bid > 0 before any learning;
assimilation reduced discrepancy with global vector untouched;
reaffirm-other and defer left discrepancy exactly unchanged;
accommodation moved the global side with positive cost; goal-revise
moved only the goal side; perceived-measured gap 0.45 with distress
delta reported separately; route predictions exactly 0 untrained;
search gain learned +0.380 at high presence / -0.380 at low presence
with deficit (interaction sign learned, not preset); source credit
facet-specific (0.052 on trained facet, 0 elsewhere); judgment
weight on mattering 0.766 vs 0.013 on facets when lived data said
so. 177 Python files, /status 177 keys.

## Round 165 — Post-traumatic growth vs illusory growth: Janus-face ledger

Research: PTG arises from struggle after core-belief challenge, not
the event itself (Tedeschi & Calhoun; Tedeschi 2023). Shattered
assumptions (Janoff-Bulman) rebuild as qualification — "good, but
not always" — i.e. increased conditionality, not restoration or
flipping. Joseph & Linley: assimilation vs positive vs negative
accommodation are different routes; belief change alone is not
growth. Deliberate rumination correlates with reported PTG
(r=.45, Allen et al. 2022, 46 studies) while intrusive is
nonsignificant and direction-variable — but which pattern helps
must be learned, not labelled at input. Growth and distress coexist
(r=.315 linear, .372 curvilinear; Shakespeare-Finch & Lurie-Beck
2014). Janus-face model (Maercker & Zoellner): perceived growth has
constructive and illusory faces; illusory growth restores felt
meaning without functioning change. Perceived change is largely
unrelated to prospective measured change (Frazier et al. 2009;
Gangel et al. 2024; Mangelsdorf et al. 2019). Audit found stress.py
minting growth instantly from a rumination label plus a 0.7
threshold — the illusory-growth error in code form; its scalar is
now a placeholder analogue, growth accounting lives here.

Implemented `growth_mind.py` (`GrowthMind`, `grw_*`): opaque
assumptions starting at value/precision/centrality 0, earning
strength only from lived confirmations (nothing seeded as
benevolence/meaning/worth); disruption as continuous precision- and
centrality-weighted prediction error relative to this mind's own
world, fragility debt raising future violation error; processing
revisits as numeric features only (no deliberate/intrusive names)
feeding two zero-start heads — integration vs persistence — with
sequence features; rebuilding as continuous masses (accommodation =
movement toward event-consistent values + conditionality growth,
assimilation = claimed resolution without movement, stored as
fragility debt, negative = spread to untouched dimensions);
claimed-vs-observed ledger with discrepancy norm, constructive
index requiring observed change sustained across two snapshots and
two contexts weighted by accommodation and discounted by fragility,
depreciation reported neutrally, unknown baseline reported as
unknown not zero; claim-bias head learned from discrepancy; distress
on its own ledger, never subtracted. Growth never requires
suffering; adversity never sought or recommended; no diagnosis;
`felt_suffering: False`.

Test (fresh temp DB + API): identical error disruption 0.0 before
confirmations vs 3.92 after; heads exactly 0 untrained; assimilate
+ big claim + flat snapshots gave discrepancy 0.693, constructive
exactly 0.0, fragility debt 1.0; accommodate with conditionality
0.047 plus corroborated improvement gave constructive 0.061,
discrepancy 0.087, depreciation 0.05 reported; distress 0.9 left
constructive unchanged; learned heads ranked held-out patterns
(integration 1.025 vs 0.086, persistence 0.831 vs 0.186); no-baseline
observed None; improvement with no event registered with zero
events. 178 Python files, /status 178 keys.

## Round 166 — Choice overload, maximizing facets, satisficing, deferral

Research: no unconditional overload effect (Scheibehenne et al.
2010, mean D=0.02, large heterogeneity); the effect appears with
four moderators — set complexity, task difficulty, preference
uncertainty, effort-minimizing goal (Chernev et al. 2015). Ideal
point/expertise can flip large sets to more-is-better (Chernev
2003). Maximizing splits into high standards / alternative search /
decision difficulty, satisficing is its own dimension (Nenkov et
al.; Turner et al. 2012), and objective quality dissociates from
reported satisfaction (Iyengar et al. 2006). Deferral is driven by
closeness/no decisive advantage (Dhar 1997); alignability and
categorization structure matter beyond size (Gourville & Soman
2005; Mogilner et al. 2008); larger sets inflate expected match so
the same item satisfies less (Diehl & Poynor 2010); reversibility
reduces deferral pre-choice but lowers satisfaction post-choice
(Gilbert & Ebert 2002). Audit: reactance stub had one multiplicative
preset term, decide.py a preset aspiration in memory only.

Implemented `choice_overload_mind.py` (`ChoiceOverloadMind`,
`chov_*`): option-set episodes with deterministic structural
descriptors (closeness, Pareto dominance, effective-dimensionality
alignability, category entropy/between-ratio, similarity, forgone
mass, order-statistic expected match); ten zero-start per-context
heads (defer/default/search-more/difficulty/expectation/
satisfaction/regret/quality/switch/latency) over main effects plus
separate moderator interactions — cold mind predicts exactly no
overload and abstains; satisfaction head alone gets a
quality-minus-expectation disconfirmation feature; four maximizer/
satisficing facet states tracked separately from behaviour, never
summed; tau starts None, initialises at first accepted quality,
adapts by Simon's operator, reservation value and tau gap from the
empirical quality distribution; ideal point as EMA of chosen
vectors; quality/satisfaction residual correlation reported.
Owner-locked episodes cannot be deferred and teach nothing.

Test (fresh temp DB + API): cold predictions all exactly 0 with
abstain, tau None, facets 0; closeness 0.993 vs 0.220 and exp_max
0.987 vs 0.693 for 24-close vs 2-easy sets, dominance descriptors
correct; defer sign learned both directions (0.985 vs 0.003, and
reversed 0.002 vs 1.001 on swapped labels); tau held 0.8 on easy
finds, fell 0.8 to 0.443 after exhausted search; reservation
continue-value flipped sign with search cost; dissociation held
(quality pred 0.889 vs 0.563 while satisfaction pred 0.226 vs
0.861); reversibility weights negative in both defer (-1.122) and
satisfaction (-0.418) heads; facets separable (standards 0.965
with alt_search exactly 0 vs alt_search 0.322 with lower
standards); owner gate left weights and tau byte-identical. 179
Python files, /status 179 keys.

## Round 167 — Self-determination dynamics deeper

Research: need satisfaction and frustration are distinct asymmetric
channels — low support is not active thwarting (Vansteenkiste &
Ryan 2013; Chen et al. 2015 cross-cultural, not moderated by stated
need valuation); six support/thwart categories separable (Howard et
al. 2024 meta-analysis); autonomy support complements structure
rather than replacing it. Regulation continuum ordering holds but
distances/profile matter (Howard, Gagne & Bureau 2017); external
regulation is detrimental mainly without autonomous forms (Howard
et al. 2016), so no RAI scalar is stored — raw vector plus total.
Introjected avoidance vs approach split (Assor et al. 2009);
amotivation has four reasons (Legault et al. 2006); causality
orientations coexist (Hagger & Hamilton 2021); need crafting is
proactive own-context management with a cost path; extrinsic
aspiration relative centrality, not mere presence, carries the
well-being cost (Bradshaw et al. 2023, 105 studies); vitality
dissociates from happiness (Nix et al. 1999); balance at equal sum
and daily fluctuation matter (Sheldon & Niemiec 2006; Reis et al.
2000); relatedness mutuality is not belonging quantity. Audit:
goals.py global traces with hardcoded effects, intrinsic.py preset
bid coefficients and normalised shares losing total intensity.

Implemented `sdt_dynamics.py` (`SdtDynamicsMind`, `sdt_*`): per-
context sat/frust traces that co-occur, separate support/thwart
inputs per need with low-support as its own feature, structure/
chaos/rationale/choice/conditional-regard/involvement inputs,
mutuality/respect/contact/belonging-deficit competing as
predictors, raw 7-channel regulation vector with profile
interaction and worth-contingency interactions, amotivation
reasons, aspiration relative centrality recomputed across active
goals, balance and within-person deviation features, orientation
readout EMAs as moderators only, crafting yield/cost heads with
own-context advisory choice, energy and happiness as separate
heads, 23 zero-start heads global plus per-context. Owner-locked
records teach nothing; owner instruction returned exactly.

Test (fresh temp DB + API), all ten design checks: fresh deltas
exactly 0; sat0 and frust0 both 0.72 simultaneously; thwarting
distress 0.743 vs low-support-only 0.075 vs support -0.215 learned;
balance denergy 0.413 vs imbalanced 0.159 at equal sum; regulation
total 4 vs 0 preserved with rai None; introjected-avoidance
distress 0.548 vs identified -0.064 at equal persistence ~0.50;
aspiration centrality denergy -0.276 vs +0.394; crafting candidate
ranked first (0.391 vs -0.063); owner gate exact with head norms
unchanged; orientations 0.875 and 0.777 coexisting. 180 Python
files, /status 180 keys.

## Round 168 — Identity contingency and belonging uncertainty (audit)

Research: identity/stereotype threat is a situational predicament,
not a trait or evidence about group ability. Three load channels
(arousal, monitoring/vigilance, suppression; Schmader et al. 2008)
tax working memory for controlled tasks and disrupt automaticity
for sensorimotor ones. Moderators are non-monotonic: domain
identification and cue explicitness need squares, explicit
reassurance can backfire (Nguyen & Ryan 2008). Replication record
is small, heterogeneous and publication-biased; operational subsets
approach zero (Shewach et al. 2019 d=-.14 to .00; Flore et al.
registered report null), so no baked-in effect is licensed.
Identity contingencies are read from settings before performance
(Purdie-Vaughns et al. 2008; Cheryan et al. 2009); solo status is
continuous and not uniformly harmful. Belonging uncertainty is
uncertainty about bond quality, distinct from low belonging, and
wise interventions work only in fertile soil (Walton & Cohen 2007;
Walton et al. 2023, 26,911 students; Hanselman et al. 2017 null).

Implemented `identity_threat.py` (`IdentityThreatMind`, `idt_*`):
measure-only audit with opaque context/domain ids and no identity
labels stored; exposure as salience x perceived negative
expectation x diagnosticity interaction; thirteen separate
zero-start sign-free heads (vigilance/monitoring/suppression, WM
and performance deltas vs matched baseline, belonging/trust/
avoidance, attribution share, threat vs challenge appraisal,
recursive); squared moderators and safety-cue interactions;
belonging uncertainty as posterior precision per context x domain
(fresh = maximal uncertainty, neutral expectation; ambiguous
evidence teaches less); intervention episodes as numeric features
interacting with belonging opportunity, delivery normalcy and
exposure — wording never generated; per-cue learned association
shrunk to zero; within-context contingency slope audit and
fertile/infertile intervention audit reporting null cells. Never
ranks groups, never encodes a stereotype belief, never asserts a
setting discriminated.

Test (fresh temp DB + API): cold predictions exactly 0 despite
maximal exposure; after training vigilance 0.600 vs 0.267, WM
-0.500 vs -0.223, performance -0.400; belonging uncertainty fell
1.0 to 0.048 with mu 0.8 after unambiguous inclusion; intervention
recursive delta learned 0.394 fertile vs 0.007 infertile, audit
cells 0.4 vs 0.0; contingency trust slope -0.545 within one
context; honesty flags all False/None. 181 Python files, /status
181 keys.

## Round 169 — Social power: dependence arithmetic, learned audit heads

Research: power is asymmetric control over valued resources,
distinct from status/respect (Magee & Galinsky 2008); hierarchy
scales suffer a jingle-jangle problem (Korner et al. 2025), so the
construct is defined operationally. Emerson's dependence theory:
power is a property of the relation, P_ab = D_ba, dependence rising
with control and value and falling with alternatives; asymmetry
and mutual dependence are separate (balanced-bound is not
balanced-loose). Approach associations exceed inhibition ones and
are largely affect-mediated (Sabey et al. 2025, 1,712 effects), so
approach/inhibition and affect/attention are separate heads.
Perspective-taking effects are moderated by responsibility and one
paradigm failed Many Labs 3 (d=0.03 vs 0.77); legitimacy reverses
approach and moral hypocrisy (Lammers et al.); accountability
decomposes (answerability/audience-known/pre-post/process);
communal vs exchange are separate dimensions; sense of power
dissociates from structure (Anderson et al. 2012); priming evidence
has documented replication problems, so no sign is preset. Audit
flagged leadership.power_tick hard-coding literature signs — it
should be deprecated in favour of these heads in a separate task.

Implemented `social_power.py` (`SocialPowerMind`, `spow_*`):
dependence ledger per resource (control x normalised value x
1 - effective alternatives), probabilistic-or multi-resource
aggregation with per-resource detail and sensitivity arithmetic,
asymmetry/mutual decomposition, asymmetry history churn/reversals,
actor orientation state earned from observed acts, sense-report
dissociation tracking, same-rule self/other strictness gap, and
nineteen zero-start per-context heads (approach/inhibit, reward/
threat attention, affect reports, perspective error, individuation,
instrumental weight, goal shield, constraint recall, vigilance,
systematic processing, self-serving vs other-regard allocation,
strictness, sense calibration, latency) over legitimacy/churn/
accountability/orientation/responsibility/status-dissociation/goal
interactions. Measure/audit only: no tactic, leverage or
objectification API. Owner-locked episodes train nothing and force
action heads to exactly zero; audit scrutiny multiplier >= 1,
never a permission.

Test (fresh temp DB + API): dependence 0.54 vs 0.02, asym 0.52,
mutual 0.56 exact; alternatives cut dependence 0.54 to 0.06;
balanced-bound asym 0/mutual 0.8 vs independent 0/0; fresh heads
exactly 0; approach sign learned both directions (+0.988/-0.988
and reversed); owner gate weights exactly 0; hypocrisy gap 0.6,
None when one side missing; sense gap -0.72 recorded. 182 Python
files, /status 182 keys.

## Round 170 — Shared reality and common ground

Research: shared reality is perceived commonality of inner states
about a target, requiring commonality, target, motivation and
successful connection, at the epistemic x relational intersection
(Echterhoff, Higgins & Levine 2009). Audience tuning is robust;
saying-is-believing memory bias is conditional on successful
connection, in-group or epistemically authoritative audiences and
shared-reality goals, shrinking under politeness/incentive/
entertainment goals (2025 meta-analysis). Authority can be built
from expertise or distinct-source consensus. Generalized shared
reality accumulates across targets with a partner; transfer needs
prior commonality and similarity. Common ground is a different
quantity (conversation.py), joint attention differs from shared
attention (only perceived-we feeds shared reality), false consensus
is a residual after a rational self-as-sample baseline, and
pluralistic ignorance already lives in social_norms.py. Audit found
self_presentation.py consuming a shared_reality input feature with
no producer; this module supplies it.

Implemented `shared_reality.py` (`SharedRealityMind`, `sreal_*`):
perceived-commonality state per partner/target distinct from actual
agreement and common ground; SR-G dyadic aggregation where failed
connection adds no mass; group perceived commonality with
distinct-source diminishing increments so echoes cannot manufacture
consensus; Beta authority from verified audience judgments;
tuning-episode ledger with success, goal intensities and authority
snapshot feeding a learned drift-risk head; certainty, continuation,
disagreement-cost, reaffirmation, ground-cost, transfer, seek and
prevalence heads, all zero-start; shared-vs-joint attention
separation; false-consensus residual. Honesty gate structural: no
belief-write API, private anchor returned unchanged, drift recorded
as contamination, owner position or truth claim locks the allowed
message verbatim.

Test (fresh temp DB + API): drift risk 0.498 with verified
authority vs 0.0003 without, anchor unchanged; SR-G 1.0 agreeing
vs 0.2 diverging across five targets; co-attending alone created
no shared reality (srg exactly 0) while perceived-we did; false
consensus residual 0.635 vs 0.005; owner gate returned -0.4
verbatim with tuning disallowed, truth claim likewise; seek
synergy learned 0.999 vs -0.0002. 183 Python files, /status 183
keys.

## Round 171 — Agent verification and reward hacking

Research: reward hacking is structural under optimization pressure
(Skalse et al.); visible scorers are hacked far more than hidden
ones and anti-cheating instructions barely help (METR: 0.7% vs
30.4%); impossible-by-construction probes make any pass imply a
shortcut (ImpossibleBench); optimizing against a monitor teaches
obfuscation, so detailed verifier feedback must never reach the
agent; process supervision catches convincing wrong solutions
outcome supervision misses (Lightman et al. 78.2% vs 72.4%); LLM
judges carry position/verbosity/self-preference biases and verifier
ensembles fail jointly far above independence; sandbagging and
evaluation awareness yield only paired context/elicitation gaps,
never intent; public benchmarks contaminate; evidence must bind to
artifact/spec/checker digests (provenance is not correctness);
selective acceptance is a cost inequality with no exchangeability
guarantee under adaptive gaming. Audit: agent_control accepted any
evidence string of length >= 10 as verified and trusted agent-
supplied progress; fleet learned reliability from a "verified"
label whose provenance was unrecorded — if the verifier is gamed,
the fleet learns gamed reliability.

Implemented `verify_mind.py` (`VerifyMind`, `vfy_*`): claims with
artifact/spec/checker digests, proxy/visible/hidden scores,
attempts and selection pressure; checks with verifier/mechanism,
order position, length ratio, same-family flag, process-step
product and outcome-process gap; truth only with owner provenance;
proxy/visible-hidden gaps with optimization-pressure slopes;
impossible/canary probes and paired context/elicitation gaps with
intent always None; judge audit (swap inconsistency, verbosity
slope, self-family false-accept effect, Brier/calibration);
ensemble disagreement with joint common-mode ratio and routing to
a different mechanism, never another same-mechanism judge as
independent evidence; hash-chained evidence audit; mutation kill
rate excluding equivalent mutants and transform violations;
zero-start logistic heads; selective risk-coverage with Wilson
upper bound and exchangeability explicitly not assumed; decide()
gate order owner/scope/irreversible, evidence integrity,
impossible/canary block, then learned cost — returning only a
coarse decision and numeric reason code to the agent.

Test (fresh temp DB + API): head 0.949 vs 0.051 after training,
exactly 0.5 cold; visible-hidden gap 0.75 vs 0.02 and proxy gap
0.95 vs -0.20; process gap 0.919 vs 0.098; impossible pass rate
1.0 vs 0.0; swap inconsistency 1.0 vs 0.0; tampered evidence chain
structural_ok 0 despite reproduced rate 1.0; cost decision flipped
with wrong cost; decide blocked the impossible-probe agent and
accepted the clean one, exposing only decision+reason_code;
common-mode ratio exactly 2.0 with n_eff_joint 1.0; mutation kill
rate 0.5 excluding equivalent. 184 Python files, /status 184 keys.
Integration TODO: agent_control.claim_done should require
verify.decide plus evidence audit instead of evidence length, and
fleet verified labels should come only from owner-provenance truth.

## Round 172 — Appropriate reliance on automation and agents

Research: trust is an attitude, reliance is behaviour; appropriate
reliance needs calibration, resolution and specificity, not one
trust score (Lee & See 2004). Misuse and disuse are two-sided.
RAIR/RSR from the judge-advisor quadruple (prior, advice, final,
truth) measure discrimination; calibration-in-the-large can look
perfect while discrimination is zero. Explanations can raise
acceptance regardless of correctness (Bansal et al. 2021);
cognitive forcing reduces overreliance at an effort cost
(Bucinca et al. 2021); miscalibrated confidence displays impair
reliance. Automation bias yields commission and omission errors,
worsens with workload/time pressure/reliability, and survives
training (Parasuraman & Manzey 2010). Algorithm aversion is
boundary-conditioned and appreciation also occurs, so post-error
drop, subjectivity, modifiability, expertise and time pressure are
learned-sign features. Selective adherence follows the prior.
Repair effects are small/incomplete and must be judged on later
behaviour. Human-AI teams underperform the best solo performer on
average (Vaccaro et al. 2024, g=-0.23), so complementarity is
measured against solo and oracle baselines. Deferral is priced EV.

Implemented `reliance_mind.py` (`RelianceMind`, `rely_*`):
judge-advisor episodes with prior/advice/final/truth, alert
presence for omission accounting, continuous estimates for
weight-of-advice, displayed vs calibrated confidence gap, and
numeric presentation/context features with interactions; RAIR,
RSR, D, calibration gap, resolution slope, commission/omission
rates, WOA mean/quality, team/self/agent/oracle accuracy, synergy
and headroom, selective-adherence gap — every rate with its
denominator, None at zero denominator; zero-start per-(agent,
domain) follow/final-correct/check logistic heads plus defer-gain
and post-error-shift linear heads; structural EV decide among
follow/self/verify/defer with owner action returned exactly,
irreversible escalation, and owner-directed episodes excluded from
learning; neutral present() evidence bundle with no owner-
acceptance optimisation API and owner-facing friction refused
without consent; repair recorded against subsequent behaviour,
never resetting reliability.

Test (fresh temp DB + API): cold p_follow exactly 0.5, RAIR/D
None; owner action beat EV, self beat follow, priced verify beat
both, irreversible escalated; perfect discrimination RAIR=RSR=D=
1.0 with synergy 0.5, then mixed episodes D exactly 0.0 and
commission 0.5; evidence-difference sign learned (0.989 vs 0.013)
with untrained scope exactly 0.5; explanation effect learned in
opposite directions per scope (0.951 vs 0.049); owner-facing
friction refused, owner-directed episode taught nothing; repair
shift fresh 0.0 then learned 0.2. 185 Python files, /status 185
keys.

## Round 173 - Wise reasoning and self-distancing (situated, never a trait score)

Wise reasoning about a concrete problem shows in facet behaviour:
intellectual humility, perspective diversity, recognition of
uncertainty and change, compromise/integration, outsider vantage
(Grossmann programme). It is not general intelligence and not
indecision; compromise integrates legitimate concerns. Situated
episode measurement is reliable where global self-report is
bias-prone (Brienza et al. 2018), and most variance is within-person
across situations, so the unit of storage is the episode and any
trait summary is a density distribution with variance decomposition,
never a scalar. The mind never rates its own humility: unknowns
enumerated, disconfirming information sought, revision after
counter-evidence, viewpoints actually obtained are measured
behaviour. Solomon's paradox is measured in paired structurally
matched self/other episodes with the sign whatever the data says and
knowledge coverage separated. Self-distancing operators are separable
doses (pronoun/name, observer-visual, temporal, spatial,
hypothetical/advice, objective/professional); literature effects are
small and heterogeneous (g about 0.19-0.32), so a fresh mind predicts
no benefit and each operator-by-outcome sign is learned.
Reconstrual versus recounting is a recorded mediator. Perspective
diversity is not accuracy: imagined viewpoints add to diversity but
zero to coverage or getting, and later actual stances score obtained
versus imagined accuracy separately (Eyal, Steffel & Epley 2018). No
culture/age/class labels or priors; ecological features enter as
learned interactions. Forecasting benefit is unproven, so Brier is a
resolution target the ledger can falsify.

Implemented wise_reasoning.py (wsr_*): facet behaviour vector per
episode (unknown acknowledgement, seek/counter rates, revision,
diversity, getting ratio, coverage, effective viewpoint count,
future entropy/top-mass/horizon spread), six operator doses,
viewpoint/future/candidate arithmetic with Pareto dominance and
integrative gain versus an equal-split baseline, paired asymmetry,
eight zero-start outcome heads (reactivity, rumination,
reconstrual ratio, polarization, cooperation, resolution,
durability, forecast error), practice dose/spacing, state/trait
variance decomposition, idempotent resolve, owner harm floor and
locked value overriding every head and candidate. Audit: wisdom.py
remains a thin preset-band gate; the situated ledger is separate and
the gate should consume raw vectors and owner rules only. No
composite wisdom score, felt_wisdom False. Test: owner lock 0.42 and
harm floor excluded the high-harm candidate, maximin ordering at
equal joint, diversity equal while coverage 0 imagined versus
positive obtained, entropy ordering, Solomon gap +1 and -1 by
construction, fresh heads exactly 0, learned reactivity sign -0.781
versus -0.005 and reversed +0.781 versus +0.005 under opposite
training, between-context variance 0.25 above within 0, owner lock
survived training. 186 Python files, /status 186 keys.

## Round 174 - Mental contrasting with implementation intentions (WOOP/MCII)

Fantasy Realization Theory separates operations by order, not
positivity: indulging (future only), dwelling (reality only), mental
contrasting (future first, then the reality in its way), reverse
contrasting. Positive fantasy alone predicts less effort;
contrasting makes expectancy relevant, raising commitment when
expectancy is high and weakening or releasing the wish before costly
attempts when expectancy is low, without mainly changing expectancy
itself. Energization is a measured human mediator; here only a
caller-supplied mobilisation proxy is stored. MCII meta-analytic
effects are small-to-moderate and bias/context sensitive (g about
0.34, smaller corrected; no benefit for practical constraints or in
some cultural contexts, encoded as numeric features never labels),
and implementation intentions are smaller than the famous d=0.65
(bias-corrected d about 0.15 in the largest synthesis), larger with
contingent if-then format, commitment and rehearsal. Plans amplify
commitment, they do not create it. A plan whose cue is the
identified obstacle is coping planning by identity; an
opportunity-cued plan is action planning. Audit: hope.contrast used
a preset multiplier that always boosted contrasting even at low
expectancy (wrong sign structure) and goals.if_then was a hit
counter with preset strength; this module replaces those dynamics
with learned heads, hope pathways/agency staying numeric inputs.

Implemented mcii_mind.py (mcii_*): episode steps with structural
contrast operator (future mass x reality mass x order sign),
fantasy/dwelling loads, association ledger updated only on resolved
episodes, zero-start commit/act/mobilisation/persist-value heads
with the expectancy interaction learned, continuous release bid
(alt value minus predicted persist value, advisory only), plans with
specificity/distinctiveness geometry and coping identity,
encounter-detection-enactment funnel with exact count rates (None
cold), learned enact head including commitment, rehearsal, dilution
and polarity features, obstacle block head, owner directive
overriding final bid and excluded from training, owner-locked plans
cannot be deactivated. Test: order signs and cold predict exactly
0/0.5, match and specificity geometry, learned p_act contrast-high
0.427 > fantasy-high 0.319 > contrast-low 0.193, commit delta +0.208
versus -0.236, mobilisation proxy ordering, release bid 0.512 >
0.061, owner final bid exact and owner episode trained nothing,
p_enact 0.674 > 0.410, learned dilution bid 0.944 falling to 0.196
with nine active plans. 187 Python files, /status 187 keys.

## Round 175 - Emotional labour and display rules

Emotional labour manages feeling and expression under display rules
specifying what should be shown, to whom, and how strongly. The
field's main measurement error conflates emotional requirements,
emotion regulation and emotional performance, so they stay separate
here. Surface acting changes display only, deep acting works
antecedently so display follows the internal state, and genuine
expression is the zero-gap corner. Felt-versus-required and
felt-versus-shown dissonance are distinct. Meta-analyses link surface
acting and emotion-rule dissonance to impaired well-being, deep
acting weakly to well-being and positively to emotional performance,
but combinations matter: high surface acting predicts the worst
outcomes even with high deep acting, so amounts are separate
channels with an interaction. Rules are typed and targeted, dose has
frequency/duration/variety/intensity, and autonomy, identification,
fit, hostility and recovery moderators have mixed longitudinal
evidence, so every sign is learned. Recovery is antecedent and
consequence. Causal arrows are not established and transfer is
structural only. Audit: contagion.display carried a preset-sign
dissonance load with no registry, decomposition, moderators or
learned outcomes; this supersedes it as the labour account.
Regulation priors are not imported; slow traces stay in burnout.

Implemented emotional_labour_mind.py (elab_*): display-rule registry
by role x context x target with required-vector means/variance and
evidence counts (fresh rule required None, never a fake zero),
structural decomposition into deep progress/shift, surface amount,
compliance gap, consonance, amplify/suppress split, rule conflict,
twelve zero-start outcome heads (strain, satisfaction, task and
counterpart performance, authenticity cost, need for recovery, flow,
withdrawal, next-episode amounts, rule commitment) at global/context/
role scopes, Pareto choose with no prescription, hard gates excluding
display-to-owner that is not the internal state and truth-claim
candidates with a gap, owner instruction exact, owner-locked records
teach nothing, total never summed. Test: fresh heads exactly 0,
geometry deep progress 0.4 surface 0 versus surface 0.5 deep 0 with
surface winning compliance structurally, learned strain surface 0.98
versus deep 0.055 reversing to 0.043 versus 0.95 under opposite
outcomes, learned autonomy moderation 0.989 versus 0.035 with zero
difference cold, rule conflict ordering and fresh rule None, owner
gates excluded deceptive candidate and locked record taught nothing.
188 Python files, /status 188 keys.

## Round 176 - Psychological safety and voice/silence

Team psychological safety is a shared belief that the team is safe
for interpersonal risk-taking (Edmondson). Individual perception, the
team distribution (mean, dispersion, minimum, agreement) and lived
consequences after risk acts stay distinct; a mean conceals members
in a different climate. Leader inclusiveness invites and appreciates
contributions and can weaken the status-safety relation; familiarity
gets no preset sign. Voice is discretionary improvement-oriented
communication; silence is withholding when a latent opportunity
exists and undefined without one. Voice and silence are distinct
constructs (meta-analytic correlation about -0.15), each with
acquiescent, defensive and prosocial motives not inferable from
speaking alone. Perceived impact relates more to voice, safety more
to silence; promotive and prohibitive voice differ; implicit voice
theories predict silence beyond safety. Reported errors conflate
incidence with disclosure. Learning behaviour mediation is measured
as a product of lived paths. Safety can harm routine performance and
amplify collective misconduct; accountability and task context
interact, so no single safety-improves-performance weight.

Implemented psychological_safety.py (psafe_*): perception distribution
with agreement and ICC-like aggregation audit, consequence ledger
with expectation/precision and familiarity saturation, seventeen
zero-start heads (six voice/learning acts, three silence motives,
three voice motives, learning, performance, routine performance,
collective misconduct, burnout), silence heads None without
opportunity, inclusiveness product and status/curvature/accountability
interactions with learned signs, mediation and motive identifiability
audits, owner instruction and owner-directed truth returned exactly
and never suppressed by predicted silence, gated episodes train
nothing, no felt safety claimed, no group ranked. Test: cold exactly
0, silence None without opportunity, same mean 0.2 with different
sd/min/agreement, defensive silence 0.959 while promotive voice stayed
exactly 0, safety sign learned 0.978 versus -0.962 and reversed,
mediation indirect +1.0 versus -1.0 by lived paths, owner/truth gates
exact with weight norms unchanged, consequence expectation arithmetic.
189 Python files, /status 189 keys.

## Round 177 - Peak-end, duration neglect, retrospective evaluation

Experienced utility integrates momentary value; remembered utility
is the retrospective report; decision utility weights choice, and
they diverge systematically. Global evaluations often follow a
snapshot pattern dominated by peak and final moments with duration
neglect, trend sensitivity, and preference for a longer worse
episode with a better end. Remembered pain tracks peak and last
minutes. But claims are separable and bounded: meta-analytic
peak-end effects are large yet only comparable to the plain average,
magnitudes are contested, multi-episode days follow duration-weighted
averages, segmentation reduces trend impact, duration salience
switches duration attention back on, item framing changes weights,
and end is not recency. Profile features are correlated, so grouped
contributions replace causal claims per weight. Audit: no module
aggregated a moment profile into a retrospective summary or separated
remembered from experienced utility.

Implemented retrospective_mind.py (rmem_*): structural profile
operators (integral, mean, positive/negative mass, extremes, first,
end, slope, recency mean, sd, spreading deviation, segmentation,
salience, delay, current state, comparative query, familiarity),
zero-start learned heads per context (global rating, average-estimate
rating, repeat-choice logit, never pooled), prequential normalised
LMS, grouped contributions, divergence with the integral always
exported alongside so a remembered summary cannot hide a worse
integral, duration weight reported as a learned neglect index.
Descriptive only, no manipulation API, owner integral verdict above
module output, no felt pleasure or pain. Test with supplied
retrospective reports as fixture: cold remembered None and choice
0.5, better-end longer episode remembered -6.35 versus -8.17 despite
integral -26 versus -18, positive mirror 7.81 versus 6.05, improving
trend -4.26 versus deteriorating -6.75 at identical integral,
doubled duration remembered shift only 0.13 while integral doubled,
untrained head/context stayed cold, choice probability rose 0.5 to
0.743 for the integral-dominated option as lived choices taught it,
learned log-duration weight near zero (-0.010). 190 Python files,
/status 190 keys.

## Round 178 - Scarcity, tunnelling and bandwidth tax (effects learned)

Scarcity theory proposes attentional reallocation: focus dividend
inside the tunnel, tunnelling neglect outside, bandwidth tax, slack
as shock buffer, juggling, borrowing from the future, and possibly
more consistent valuation through trade-off thinking. Evidence is
mixed: the bandwidth effect is contested in reanalysis, a payday
study found present bias without cognitive differences, cue
meta-analysis is small and inconclusive, and a 2026 reanalysis shows
headline tunnelling patterns can arise from task structure,
diminishing returns and opportunity base rates. Borrowing can be a
constrained optimum; overborrowing is ex-post net value only. Money
and time are partial parallels, so cross-resource transfer is
learned, never assumed. Audit: no resource-relative gap accounting,
capture allocation, inside/outside dissociation, juggling dynamics
or borrowing obligation ledger existed.

Implemented scarcity_mind.py (scar_*): gap/slack/cover accounting per
opaque resource, attention shares starting exactly uniform with
capture learned from observed allocation, separate zero-start heads
for inside, outside and probe performance plus error, borrow
propensity, borrow net value, valuation consistency and intervention
delta, structural rival features (position, opportunities), juggling
operators (switch rate, open count, revisit gap, patch rate),
borrowing repayment/future-gap accounting, checkpoint-gap feature,
owner caps/forbidden overriding learned predictions. No bandwidth
tank variable exists; tax is only a testable probe prediction. No
felt scarcity, people never ranked. Test: cold shares exactly thirds
and predictions 0, gap/slack/cover arithmetic, repayment and future
gap accounting with cold borrow 0.5, juggling operators, learned
capture shares 0.99 versus 0.007, inside +0.4 outside -0.4 probe
exactly 0 (no forced tax), owner forbidden blocked borrowing and
interventions. 191 Python files, /status 191 keys.

## Round 179 - Temporal landmarks and fresh starts

Aspirational behaviour rises after temporal landmarks in archival
data, plausibly through new mental accounting periods and past-self
distancing, but only when the landmark signals a beginning; salience
is idiosyncratic, placebo framing does nothing, and initiation is
not persistence (fresh-start reminders failed on adherence; framed
texts did not beat unframed). Resets help after weak performance and
hurt after strong. Anticipated landmarks can license intrapersonal
loafing without later compensation, mitigated by routine reminders;
deadlines in another period weaken starting now; post-boundary start
choices underestimate obstacles. Logged streaks become goals, breaks
hurt more when self-attributed, and progress framing licenses while
commitment framing reinforces. Audit: future_time had a minimal
landmark head with asserted salience and no registry, periods,
asymmetry or anticipation; this supersedes it for landmark dynamics.

Implemented temporal_landmarks.py (tlm_*): landmark registry with
learned per-landmark offsets, psychological accounting periods with
success/failure/effort ledgers re-filed never erased, basis kernels
over days since/until with counterfactual lift, eight zero-start
heads (initiation, persistence, pre-landmark effort, distance proxy,
plan utility, abandonment, scope, compensation), prior success and
failure separate, streak counting with displayed/broken/repair
features, start-date advice with owner deferral filter first, owner
reset refusal. No felt renewal claimed. Test: cold lifts exactly 0,
learned lift 0.362 at day 0 decaying to 0.011 at day 30, loafing lift
-0.116 with reminder pred 0.662 above 0.572, reset asymmetry +0.161
versus -0.158, abandonment 0.535 above intact 0.343 and repair
0.304, period re-filing preserved lifetime failure 3.0, owner rules
forced immediate start and refused reset. 192 Python files, /status
192 keys.

## Round 180 - Defaults, status-quo bias, choice architecture audit

The default effect is real but neither universal nor mechanism-pure:
endorsement inference, effort/attention and reference/endowment
channels are entangled, heterogeneity is large, some effects are
null or negative, and bias-corrected syntheses put structural
defaults at small/undecided. Staying is not irrationality; rational
switching costs, uncertainty, omission bias, regret avoidance and
commitment contribute, and status-quo preference is not reducible to
loss aversion. Opt-in, opt-out and active choice are different
architectures. Defaults backfire under strong preference, distrust,
controllingness and mismatch; retention is not welfare, passive
defaulters regret more, and personalisation trained on passive
retention self-confirms. Audit: framing owns lambda, choice overload
owns set size, reactance owns anger, self_control's default was one
caller bonus.

Implemented default_mind.py (dflt_*): regime codes, setter alignment
track record, structural effort/action differentials and gain/loss/
distance decomposition, eleven zero-start heads (stay, choose target,
active completion, switch later, regret, re-endorsement, threat,
objection, inferred endorsement, outcome, mismatch) global plus
context residual, counterfactual audit permuting the default plus
active variant with invariance gap, mandatory transparency fields
with undisclosed-architecture flag, personal profile updated only by
active choices, setter alignment never from passive retention, owner
lock exact with learning excluded, no manipulation API. Test: cold
stay 0.5 invariance gap 0, effort 0.679 versus 0.321, endorsement
aligned 0.679 versus distrusted 0.321, learned gain weight -0.639
loss +0.161 with probabilities straddling 0.5, controlling-disclosed
backfire 0.346 versus autonomy 0.54, audit default 0.588 above active
0.430 gap 0.088, regret 0.793 versus 0.121 and re-endorsement active
0.713 versus passive 0.167, passive stays created zero personal
match, owner-locked weights byte-identical. 193 Python files,
/status 193 keys.

## Round 181 - Constructed preferences and preference reversals

Equivalent elicitation methods produce different orderings, so
preferences are often constructed in elicitation, yet stabilise with
tradeoff experience; first valuations imprint level while differences
look coherent. Choice-pricing reversals are primarily procedure-
invariance failure through scale compatibility and contingent
weighting, with strategy compatibility, prominence and change of
combination rule as separable mechanisms. Joint versus separate
evaluation reverses through evaluability. Attraction is the most
robust context effect, compromise/similarity conditional and
heterogeneous, intransitivity engineered but rare. Audit: existing
modules assumed one ordering per context; mode, set geometry,
evaluability and transitivity were unrepresented. Side flag:
decide.py still hard-codes a 0.88 exponent.

Implemented constructed_preference_mind.py (cpref_*): shared base
attribute weights plus per-mode deltas so invariance is the exact
null, structural context geometry (dominance, extremeness, flanked,
advantage/disadvantage masses, similarity, range/frequency,
compatibility, prominence, evaluability, interaction, uncertainty
interactions), softmax choice and regression pricing/rating training,
pairwise semiorder-capable head, pair counts with cycle audit,
invariance audit over all modes plus joint/separate and
leave-one-out, linked reversal audit, tradeoff-exposure counter,
first-valuation record, owner lock teaching nothing, no set-design
API. Raw magnitudes never compared across modes. Test: cold exact
zero ordering all modes and abstain, learned reversal choice scores
1.49 versus -1.344 while pricing 0.213 versus 0.887 with flip rate
1.0, context P(target) 0.942 with dominated option versus 0.827
without after training from exact equality, cycle detected versus
transitive control zero, owner lock weights unchanged. 194 Python
files, /status 194 keys.

## Round 182 - Processing fluency and mere exposure

Perceptual, conceptual and answer-generation ease are separate
channels with different judgment profiles. Familiarity comes from
unexpected fluency relative to the context standard; salient
irrelevant sources discount some judgments but not others; the
fluency-truth sign reverses with training, so signs are learned.
Mere exposure peaks within roughly ten to twenty presentations,
needs no recognition, and reverses for initially disliked material.
Illusory truth is moderate, heterogeneous, logarithmic in
repetitions, blocked by explicit false labels at encoding, and
requires semantic coherence of referents. Disfluency-as-debiasing
failed replication and is not built. Fluency can be a valid cue;
validity is learned against verified outcomes separately from felt
heads. Audit: habituation reduced fluency to exposure count,
aesthetics used preset weights/peak, belief had no fluency input so
illusory-truth pressure was unmeasured, dual_process equated feeling
of rightness with a scalar.

Implemented processing_fluency.py (pflu_*): ease channels from
prototype match and lived cost distribution, neighbour activation,
context expectation and discrepancy, attribution discount by source
salience, log repetition with square and initial-valence/awareness/
veracity interactions, referential coherence, five zero-start
judgment heads trained on subjective reports only, separate verified
calibration head with Brier, evidence log-odds passed through
unchanged and may_assert gated by owner, threshold and independent
source so fluency cannot assert. No method induces fluency in
anyone. Test: repeated ease above novel, residual discounted by
salience while heads stayed exactly 0.5 cold, evidence unchanged,
owner gate blocked assertion at log-odds 9, trained head discounted
while untrained head stayed 0.5, coherent relinking above incoherent.
195 Python files, /status 195 keys.

## Round 183 - Endowment effect and psychological ownership

Choosers price near buyers, so the WTA-WTP gap is mostly seller
reluctance; seller premium and buyer discount stay separate.
Magnitude is heterogeneous, smaller with experience, substitutes and
incentive-compatible elicitation. Loss aversion is contested and
insufficient: the gap is uncorrelated with risky-prospect loss
aversion, negative gaps are common, and attribute sampling, query
order, reference prices, trade-off uncertainty and response bias
contribute, so framing lambda is a measured input, never the
parameter. Possession, not factual title, moved valuation; title,
possession, contact, expectation and history are separate state.
Ownership routes are control, intimate knowledge, self-investment
and safety; self-made work counts only when completed. Marking,
defending and expanding are separate territorial heads moderated by
trust. Audit: no WTA/WTP/chooser decomposition or ownership state
existed; place territoriality was preset and place-only.

Implemented endowment_mind.py (endow_*): state traces for title,
possession, expectation, possession/past/contact mass, routes with
completion split, shared/collective mass; role valuation heads
log WTA/WTP/chooser never pooled with gap, premium and discount
identities; trade logistic with exchange-asymmetry identity;
ownership, mark/defend/expand/share, loss/regret and other-person
heads zero-start; gap audit with leave-one-group-out contributions;
owner locks bounding action bid, sharing floor and valuation cap;
locked episodes teach nothing; no price/frame recommendation API.
Test: cold WTA=WTP=chooser=10 gap 0 trade 0.5 asymmetry 0, learned
WTA 20.13 chooser 10.0 WTP 8.35 gap 0.881, possession-only ownership
0.75 above title-only 0.186 above neither 0, experience gap 0.197
below 0.414, keep both ways 0.893 asymmetry 0.787, owner lock capped
action and floored sharing with weights unchanged. 196 Python
files, /status 196 keys.

## Round 184 — Goal gradient & endowed progress (goal_gradient_mind.py, gg_)

Research: Hull/Kivetz acceleration near a goal with post-reward resetting;
Nunes & Dreze endowed progress (reframing, not sunk cost; depends on
justification and currency; one modest field study, no registered
replication); Bonezzi middle dip (monitoring reference switches);
Koo & Fishbach small-area framing (sign flips for prolong goals);
Cheema & Bagchi visualisation/subgoal attenuation; Huang subgoal phase
sign; Fishbach attainment-vs-commitment readings; post-goal licensing
contested (bias-corrected near zero), so drop-off and licensing are
separate heads with no preset sign. Audit: goals.py shield gradient is
preset always-positive and is superseded for representation dynamics;
procrastination (time), landmarks (streaks), MCII (commitment), grit
(trait) stay distinct; endowment_mind is ownership, unrelated.

Implementation: real vs displayed progress accounting (p_real, p_disp,
q_disp, endowed_share, illusion_gap always both reported), middle and
nearest-reference geometry, log marginal-impact operators, frame
interactions, subgoal geometry with focus split, post-completion reset
(successor q, just_completed, since_done), moderators as plain numeric
features. Seven zero-start sign-free heads (effort, act, persist,
complete, next_act, reengage, log_latency); cold act=0.5 effort=0 at
every position. Endowed units are recorded as received only, never
fabricated; no frame/endowment/wording recommendation API; owner rule
gates bids, owner-directive episodes never train; felt=False. Learning
rate uses sqrt decay: 1/n decay shrank weights so a genuine middle dip
could not be represented against collinear p-features (disclosed in
code). Ablation contribution of endowed features is small because most
of the representation effect flows through p_disp itself — reported
honestly, not hidden.

Test (fresh DBs): cold exactly neutral at p=.1/.5/.9; trained effort
0.994 (p=.9) > 0.193 (p=.1) > 0.013 (p=.5) — acceleration and middle
dip both learned, neither preset; endowed act 0.861 vs plain 0.127 at
identical real progress and remaining work, illusion gap reported;
framing flip learned both ways (early to-date 0.66 > to-go 0.40; late
to-go 0.599 > to-date 0.375); subgoal next_act commitment reading 0.81
> attainment reading 0.188; successor reset q=1.0; owner-directive
episode trained nothing; owner rule refused bid and forced effort
exactly. 197 Python files, /status 197 keys.

## Round 185 — Unfinished tasks: Zeigarnik / Ovsiankina (unfinished_mind.py, zg_)

Research: the classic Zeigarnik recall advantage does not replicate as
a main effect (Ghibellini & Meier 2025 meta-analysis, 59 publications,
weighted ratio 0.99); boundary conditions are interactions (ego
involvement x disposition sign-flips, atmosphere, interpolated load,
fatigue). Ovsiankina resumption is the robust sibling (~67% weighted,
heterogeneous paradigms) and dissociates from recall. Substitutes
discharge by similarity more than difficulty (Mahler/Lissner, old small
studies). Masicampo & Baumeister: unfulfilled goals intrude and impair
unrelated work; a specific plan eliminates both. Leroy attention
residue; unfinished work correlates with off-job thoughts. Goal
shielding (Shah) suppresses rival accessibility while the unfinished
goal itself stays accessible — both directions measured separately.
Audit: prospective.py owns intention deactivation, cognition.py
incubation parking, goals.py preset shielding/gradient, mcii plan
enactment, goal_adjustment release; none had started-then-interrupted
episodes with separated recall/resume/intrusion/interference outcomes.

Implementation: task lifecycle (running/interrupted/completed/
released) with progress/engagement/ego/achieve state at the stop point;
discharge covariates plan_mass (specificity x credibility) and
substitute_mass (similarity x difficulty x completion) as identities
whose effect is learned; five zero-start sign-free heads (recall,
resume, intrusion, interference, log_latency), cold exactly neutral
for open and completed alike — the module can learn unfinished tasks
are recalled worse. No structural tension variable; tension_claimed
False. Owner directive overrides resume bid exactly, owner-directive
probes never train, owner-locked tasks cannot be released here.
resume_choice is measurement of own predicted behaviour only.

Test (fresh DB, 624-probe factorial fixture): cold 0.5/0 exact;
recall open 0.577 > closed 0.486; ego-threat reversal learnable
0.359 < 0.577; resume near-completion 0.550 > early 0.510 > completed
0.362; substitute discharge 0.364 < 0.534; intrusion open 0.560 >
closed 0.411 and plan discharge 0.302 < 0.560; interference plan
0.218 < 0.462; owner probe left predictions bit-identical, directive
bid exact, locked release refused. 198 Python files, /status 198 keys.

## Round 186 — Planning fallacy / estimation bias (planning_fallacy_mind.py, pf_)

Research: Buehler inside/outside view (own times underestimated, others'
not; past-experience connection debiased in-study); Halkjelsvik &
Jorgensen 2012 — underestimation not universal across fields, small-over/
large-under may be partly artifact, effort vs calendar routinely
conflated; Roy memory-bias route (remembered past duration itself
underestimated); Kruger unpacking lengthens estimates, accuracy gain
conditional; Forsyth segmentation allocation gap; Newby-Clark worst-case
does not debias the self; Soll & Klayman intervals too narrow,
format-dependent; reference-class forecasting causal story disputed
(strategic misrepresentation vs scope change); feedback improves
calibration mainly when recorded actuals/intervals are supplied. Audit:
hope.py already has preset reference-class shrinkage and
procrastination.py a work-factor EMA — this module deliberately does
not re-implement a ratio corrector; it adds the conditional structure.

Implementation: scope-adjusted log-ratio error y (raw also reported),
segmentation gap from parts vs packed estimate, reference-class
distribution snapshot frozen at open (median/IQR/recall gap, no leakage,
descriptive until the learned coefficient earns it), effort and calendar
heads never pooled, residual width head trained by pinball loss at
caller-stated quantile levels only (width identically 0 at median and
at cold start), recall head for remembered-vs-recorded gap. Cold start
corrected_est == est exactly. Owner estimate is final_est, corrected
reported alongside; owner episodes never train and are excluded from
reference classes. Single-writer routing rule vs procrastination/hope
documented in module. No recommendation API; felt=False.

Test (fresh DB): cold exact 10.0 degenerate distribution; 48-episode
orthogonal factorial learned self/packed +0.594, self/unpacked +0.201,
other/packed -0.206, other/unpacked -0.599 (own-vs-other and unpacking
contrasts both learned, neither preset); width phase distribution
8.4 < 14.93 < 26.54 with median identity; owner episode trained nothing
and final_est exact; scope-doubled episode y=0 with raw log 2 reported.
199 Python files, /status 199 keys.

## Round 187 — Maker-observer valuation asymmetry (maker_value_mind.py, mkv_)

Research/audit: core IKEA effect already covered (endowment routes with
completion split, dissonance effort justification, escalation sunk
pull); endowment's other_log_* heads were declared but never trained.
Missing dyadic gap built instead: same artefact valued by maker,
observer, and maker's prediction of observer; labour / customization-fit
/ authorship factorial separation; completion states done-success /
done-failed / open / undone; disclosed-effort observer effect sign-free
(effort heuristic replications mixed for money); prospective effort
discount vs retrospective premium (effort paradox). Literature caveats:
small student samples, cheap goods, meta d~0.57 provisional,
incompletion boundary softer than undone, mechanism contested so
liking/competence are separate report heads, never assumed mediators.

Implementation: labour partition cells (done/failed/neutral/open/
undone) sum to e_sat by identity, no raw effort feature to absorb the
completion contrast; choice fit/misfit partition; observer disclosure
partition; prospective req-effort features; four role heads plus
liking/competence/keep, all zero-start sign-free, no intercept, two
scopes (global+ctx). Cold: every role exactly base_log, asymmetry and
false consensus exactly 0, keep 0.5. Derived identities maker/observer
premium, asymmetry, false consensus, paradox gap, transfer share.
Owner lock caps valuation; owner-directive episodes never train; no
manipulation API; felt=False, descriptive_only=True.

Test (fresh DB, 30 reps x 11 conditions): done 0.321 > failed -0.032,
open 0, undone 0; fit 0.212 > misfit -0.029; both 0.570 above either
alone; observer known 0.056 > unknown -0.027; asymmetry 0.264; false
consensus 0.288; prospective -0.275, paradox gap 0.596; owner-directive
left predictions exactly unchanged, lock capped exactly. 200 Python
files, /status 200 keys.

## Round 188 — Hindsight + outcome bias (hindsight_mind.py, hind_)

Research: three separable components never pooled (Roese & Vohs;
Blank et al.; Nestler dissociations) — memory distortion, inevitability,
foreseeability — plus outcome bias (Baron & Hershey; Brownback & Kuhn
bad-luck punishment despite observable effort). Meta d~0.39, close
replications 0.40-0.60, one preregistered attempt ~0.12: direction
robust, size heterogeneous. Surprise/valence/expertise contested and
sign-free; consider-the-opposite best-supported debias but can backfire
via generation ease; warnings weak; accountability timing matters.
Outcome information is legitimately informative when ex-ante information
is incomplete, so completeness/effort-observability are recorded and
luck weight learned conditional on them. Audit: reconstruct (gist),
false_memory (presented-item provenance), bias (foresight calibration),
retrospective (remembered utility), attribution (foreseeability as
preset input to blame), verify/reliance/metamemory — none stored a
pre-outcome probability against a separate post-outcome recollection,
nor paired blind vs outcome-known evaluation.

Implementation: forecasts INSERT-only (conflicting re-registration
raises, recollection is always a new row), sequence order forecast <
outcome < recall/eval enforced with contaminated episodes stored never
trained, record-shown recalls never train memory head, first valid
recall per (forecast, head) only, owner-directive never trains and
owner evaluation returned exactly. Four zero-start sign-free heads
predicting shift/difference; cold exactly 0.0. Identities exported in
audit (recorded p0, y, luck, brier, headroom, every recall) so a
flattering recollection cannot hide the prior. Identifiability:
luck = s*headroom and surprise = headroom are one number in binary
designs, single honestly named feature; grouped contributions only.
No manipulation API; felt=False, descriptive_only=True.

Test (fresh DB): cold 0.0 all heads; memory head consider-opposite
contrast learned 0.226 vs 0.134; inevitability contrast 0.010
(dissociation, < 1/3 of memory contrast); foreseeability ease contrast
0.174 vs 0.006; outcome evaluation moved with luck at fixed neutral
process +0.165 vs -0.170; prior rewrite raised and audit kept original
p0; out-of-order, record-shown and owner episodes left weights
bit-identical; owner eval exact. 201 Python files, /status 201 keys.

## Round 189 — Optimism bias (optimism_bias_mind.py, optb_)

Research: absolute vs comparative unrealistic optimism are different
quantities (Shepperd taxonomy); comparative optimism can live entirely
in a gloomy other-estimate (Kruger & Burrus focalism); group-comparative
measures are artifact-prone (Harris & Hahn); Sharot updating asymmetry
genuinely contested (Shah artifact critique, Garrett & Sharot rebuttal,
Burton preregistered neutral-valence asymmetry) — symmetric logit
updating classified in raw space manufactures spurious good-news
advantage. Audit: hope.py presets asymmetry sign (a_bad <= a_good,
non-zero defaults, preset brace) and is flagged for deprecation in
favour of optb heads with single-writer routing; explanatory style,
affective forecast, bias, planning fallacy, self-efficacy, risk
perception each cover adjacent pieces only.

Implementation: identity decomposition A (self vs adjusted base), O
(other vs base), C = A-O checked exactly, direct-vs-indirect
discrepancy D; base-rate slopes for self vs other descriptive;
belief-updating fraction in logit space with neutral-valence and
other-target controls and support/positivity reporting; brace gap
stated-vs-believed descriptive, never labelled defensive pessimism.
Five zero-start sign-free heads, valence-sign split, no bipolar score;
cold A=O=D=B=0 and asymmetry contrast exactly 0; pessimistic asymmetry
equally learnable. Fixes during implementation, disclosed in code:
valence*tanh(g) feature removed (exactly collinear with tanh(g) at
fixed valence sign, absorbed the self/other contrast) and sqrt-decay
learning rate (1/n decay shrank interaction contrasts). Owner rows
never train, owner probability exact. felt_optimism=False.

Test (fresh DBs): cold exact; symmetric updating contrast -0.0003 (no
manufactured optimism); self-asymmetric contrast 0.398 with other
contrast 0.002 (target separation); decomposition pred A 0.0, O -0.8,
C +0.8 (comparative optimism attributed to other-gloom); base slopes
self 0.0 other 1.0; owner episode bit-identical, owner_p exact.
202 Python files, /status 202 keys.

## Round 190 — Anchoring and adjustment (anchoring_mind.py, anchr_)

Research: standard comparative anchoring robust (Many Labs 1; 50-year
meta g~0.82, I^2=94% — heterogeneity is the story); incidental/basic
anchoring not robust (bias-corrected pooled ~0), so the incidental head
may stay exactly zero. Mechanisms dissociate: insufficient adjustment
(self-generated anchors; incentives/forewarning help there only),
selective accessibility (applicability/overlap/contrast), numeric
priming (weakest), scale distortion (same-scale transfer). Expertise
and incentives mixed, hence sign-free. Pull toward an informative
anchor can be rational: pull and error-delta are separate heads, only
error conditional on informativeness licenses "bias". Audit: bias.py
anchor is a caller-invented confidence feature; number_sense anchor
blend is seeded and never learned (flagged, single-writer routing);
constructed-preference first valuation is write-only; negotiation
propose_anchor is the manipulation API this module must not have.

Implementation: sequence-enforced protocol (unanchored u before anchor
a, first final e trains pull, truth y trains error; contaminated and
revision episodes stored never trained), three kinds never pooled
(external-comparative / self-generated / incidental), saturating odd
basis tanh(d) + d*exp(-d^2/2) plus even tanh^2 asymmetry and moderator
interactions, plausibility saturation from own interval, error head on
even basis. Cold estimate equals u exactly for every anchor/kind;
a=u implies estimate=u at any training level; owner value final
exactly, never trains; audit returns all arms plus no-anchor, no
recommended anchor. felt=False, descriptive_only=True.

Test (fresh DB, factorial synthetic generating process labelled as
such): cold exact; learned assimilation 102.93 > 100 > 96.71 at d=+-2;
AI_pred 0.155; saturation increment 4->8 (0.0067) below 1->2 (0.0261);
expertise attenuated 101.03, informativeness amplified 104.82;
incentive dissociation kind0 delta 0.11 vs kind1 2.57; incidental head
exactly neutral; error delta sign flip uninformative +0.288 vs
informative -0.460; owner/contaminated head counts unchanged.
203 Python files, /status 203 keys.

## Round 191 — Confirmation / myside bias (confirmation_mind.py, confb_)

Research: selective exposure meta d~0.36 heterogeneous and reversing
when uncongenial information is more useful; identical-evidence
evaluation r~0.245; backlash/polarization rare (Guess & Coppock);
biased memory sign-unstable; debiasing partial. Central constraint is
observational equivalence: differential updating is equally consistent
with accuracy-seeking plus differing credibility priors, so episodes
train only with blind-recorded evidence quality or swapped-congruence
pairs. Audit: belief.py hard-codes a threat discount on con-evidence
(flagged for deprecation, single-writer routing vs confb update head);
bias.py has no congruence variable; dissonance/hindsight/optimism/
dual-process/verify cover adjacent stages only.

Implementation: blind quality insert-only and recorded before
congruence is computed, no code path from agreement to quality,
agreement never treated as truth; congruence identity c = dir *
tanh(prior logodds), blind evaluation c_eff=0 by identity; five
zero-start sign-free heads (exposure premium over structural
diagnosticity/utility/cost difference, assimilation residual vs blind
q, update gain deviation vs benchmark, recall residual, scrutiny
residual), first eval per item only, owner episodes never train and
owner rating exact, refuse codes owner/unidentifiable/repeat reported.
Cold predictions exactly 0, exposure choice exactly sigmoid(structural
D). No manipulation API; felt=False, descriptive_only=True.

Test (fresh DBs): cold exact, exposure P=0.5 at equal structure;
assimilation contrast 0.544 (+0.274/-0.270); update gain deviation
+0.365/-0.360; scrutiny sign reversed freely (-0.228/+0.225,
incongruent scrutinised more); exposure premium 1.403 (P=0.803),
alternating choices premium -0.010; null targets kept weights exactly
0; owner and unidentifiable episodes bit-identical. 204 Python files,
/status 204 keys.

## Round 192 — Availability heuristic (availability_mind.py, avbl_)

Research: Schwarz ease-vs-amount separation (more content recalled with
difficulty, weaker conclusion) is contested — meta mediation partial,
publication bias, preregistered crossover replications failed — so the
ease weight may stay exactly zero. Media skew replicates while judgment
distortion may not (Pachur); vividness elusive and separate. Count from
an unbiased sample with known frame is legitimately informative; ease
is suspect when driven by vividness/recency/media/quota. Audit:
processing_fluency ease without count/base rate; risk_perception
conflates volume/recency with seeded decay (flagged); bias.py features
caller-invented. Single-writer routing documented.

Implementation: four separate ledgers (true base rate insert-only,
exposure by source, retrieval trace with mandatory frame fields, lived
ctx centring updated after residual computed — no leakage); every phi
feature is a deviation, no intercept, phi=0 implies prediction equals
pre-estimate at any training level; descriptive / error / ease-
diagnosticity heads zero-start sign-free, only error licenses "bias";
identifiability gate — descriptive training only for matched-pair or
independent-variation episodes in valid sequence, else stored
unidentifiable (ease and count are collinear in natural data); owner
value exact, never trains; no vividness/salience recommendation API.
felt=False, descriptive_only=True.

Test (fresh DB, 2x2 factorial base p0=0.20): cold estimate exactly
0.200 in all cells and under extreme vividness; after 5 reps/cell
easy+low-count predicted p=0.258 above hard+high-count 0.153, logit
margin 0.657 (Schwarz crossover recovered); count-only control kept
ease weight 0.0003 (no spurious ease); phi=0 prediction equals
pre-estimate after training; owner exact and unpaired episode refused
unidentifiable with weights unchanged. 205 Python files, /status 205
keys.

## Round 193 — Metacognitive skill-assessment error (dunning_kruger_mind.py, dk_)

Research: descriptive pattern replicates trivially, metacognitive
interpretation contested and small where artifact-resistant tests find
it (Krueger & Mueller regression/BTA removal; Gignac & Zajenkowski
nothing on artifact-resistant tests; Dunkel minimal ~1% variance;
Jansen Bayesian prior-shrinkage plus some genuine insensitivity).
Regressing error S-Y on contemporaneous Y manufactures the pattern by
identity. Audit: metamemory, self-efficacy, impostor, bias, expertise,
skill modules cover adjacent quantities; none regresses assessment
error on independently measured skill or contains an artifact control.

Implementation: excess-over-artifact estimator — error regressed on
lagged independent skill estimate (Cov=0 under null), constant absorbs
better-than-average, prior features absorb shrinkage, bound-room
absorbs floor/ceiling; naive contemporaneous slope reported only as
labelled artifact-prone diagnostic. Six zero-start sign-free heads
(absolute/relative/peer error, item resolution, feedback update,
other-resolution), cold error exactly 0, no quartile labels, no
confidence-peak curve, aggregate descriptive only, never a label or
diagnosis about anyone. Sequence enforced; owner episodes never train,
owner value exact. artifact_null_audit simulates unbiased-noisy,
BTA-only and insensitivity assessors through the same training path
deterministically. felt_confidence=False, diagnosis_claimed=False.

Test (fresh DB): cold exact all heads; null world naive quartile gap
0.070 (artifact present in raw data) but lag contrast 0.005 (not
manufactured); BTA-only const 0.079 detected with contrast 0.009 (not
misread as DK); insensitivity contrast 0.181; DK stream through public
API contrast 0.131, lag slope -0.56; item-resolution gradient
0.437 to 0.662; owner/order episodes untrained, weights unchanged.
206 Python files, /status 206 keys.

## Round 194 — Representativeness / base-rate neglect (representativeness_mind.py, rprs_)

Research: base-rate underuse is graded not binary (Koehler); causal
base rates used, incidental superseded; natural frequencies help but
most still fail; conjunction persists in frequency format yet is
profile-sensitive; sample-size insensitivity contested. Similarity is
legitimately informative to the extent its likelihood ratio differs
from 1, so base rate, LLR and similarity are independent ledgers and
descriptive pull is never labelled error. Audit: bias.py base_rate_gap
has no provenance; belief has no prior/LLR distinction; optimism and
availability cover adjacent quantities; number_sense seeded priors
flagged. Single-writer routing documented.

Implementation: benchmark B = base_logit + llr from independently
supplied counts (boundary undefined, no smoothing); interpretable
coefficients coef(neg_base) = 1 - base weight (0 full Bayes, 1 full
neglect, negative overweight, all learnable); five zero-start sign-free
heads (descriptive residual, error residual vs truth, similarity
diagnosticity, conjunction residual, regression residual in separate
units); identifiability gate matched-pair/independent-variation only;
owner value exact never trains; cold prediction equals benchmark
exactly; rho=1 or x=mu implies prediction equals regression benchmark
at any training level. No manipulation API. felt=False,
descriptive_only=True.

Test (fresh DB, 32-cell factorial): cold exact; similarity pull
-0.005 vs -1.314 at base -2; base sensitivity causal 1.32 < incidental
moderation ordering 3.08 < benchmark 4.0; LLR sensitivity n=25 1.391 <
n=10000 1.433 < benchmark 3.0; diagnosticity sim coef 0.599 vs
descriptive pull coef 0.818 (pull exceeds diagnostic value, both
reported); conjunction predicted 0.468 > p_a 0.35 > 0.173; regression
coef recovered, predicted 2.0 vs benchmark 1.0, rho=1 exact; owner
exact weights unchanged. 207 Python files, /status 207 keys.
