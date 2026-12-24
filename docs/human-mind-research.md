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
