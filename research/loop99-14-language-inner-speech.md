# Loop 99, round 14 — language / inner speech

Date: 2026-12-27. State in rotation: language / inner
speech (next: sleep / consolidation / forgetting). Files:
`task_engine.py` (`_rehearsal_register` wired into the task
path), `tests/test_inner_speech_rehearsal.py`.

## Research (this round, verified sources)

- Baddeley, A. D. & Hitch, G. (1974), working memory model;
  Baddeley, A. D., Thomson, N. & Buchanan, M. (1975),
  "Word length and the structure of short-term memory",
  *Journal of Verbal Learning and Verbal Behavior*
  14:575-589. The phonological loop is two parts: a passive
  phonological store whose trace decays in roughly two
  seconds, and an articulatory control process that
  refreshes it by subvocal rehearsal. Span is priced by
  articulation time, not item count — sets of long words
  are recalled worse than short words because fewer fit
  inside the rehearsal window (the word-length effect);
  cross-linguistic digit-span differences track digit-name
  duration and vanish under suppression (Chincotta &
  Underwood 1997, *European Journal of Cognitive
  Psychology* 9:89-96). Engineering implication: a verbatim
  hold must cost syllables/articulation seconds, and
  chunking by the material's own separators lowers the
  effective load because chunks refresh in sequence.
  JagMind had no rehearsal object at all: live probes
  (2026-12-27 13:50 digits, 14:05 alphanumeric code, 14:20
  instruction sequence) all returned honest
  low_confidence with the exact item treated as ungrounded
  content, coverage 1.0 blind to the missing register.
- Baddeley, A. D., Lewis, V. & Vallar, G. (1984),
  articulatory suppression studies: repeating an irrelevant
  word blocks rehearsal, abolishes the word-length and
  phonological-similarity effects, and cuts digit span —
  but recall does not fall to zero, because heard material
  still reaches the store directly. Engineering
  implication: concurrent verbal load must degrade the
  register with a floor, not a cliff, and explicit
  suppression is a distinct, stronger state than ordinary
  talking. Paired controls (quiet vs answering questions,
  free rehearsal vs suppression) must discriminate;
  identical output across those conditions is the failure.
- Schooler, J. W., Ohlsson, S. & Brooks, K. (1993),
  "Thoughts beyond words: when language overshadows
  insight", *Journal of Experimental Psychology: General*
  122:166-183. Forced concurrent verbalisation impairs
  insight problem solving (non-reportable restructuring)
  while sparing analytic problems. Engineering
  implication: the verbal channel is not free — rehearsal
  and self-cueing should be gated down while insight-type
  search is the stated work, and resumed for verbatim hold
  and constraint checking. This is a gate on the channel,
  not a claim that JagMind performs insight restructuring
  the way the participants did.
- Alderson-Day, B. & Fernyhough, C. (2015), "Inner speech:
  development, cognitive functions, phenomenology, and
  neurobiology", *Psychological Bulletin* 141:931-965.
  Inner speech is multicomponent — condensed vs expanded,
  dialogic vs monologic — and serves self-regulation and
  executive control, not only storage. Engineering
  implication: the rehearsal register is one channel;
  dialogic steering already lives partly in the
  perspective seats, and this round deliberately does not
  add template self-talk. A distanced self-cue that
  measurably gates control remains open work.

## Gap closed

`workspace.py` working memory holds need-bound method
chunks; nothing held an exact verbal item, priced its
articulation, chunked it, decayed it under verbal load, or
refused to echo it once lost. The `/inner-speech` display
frame fed nothing back into the loop.

## Mechanism

`_rehearsal_register(task)` on the task path: extracts the
exact item only when the task asks to hold/repeat it
verbatim (quoted string, code token, or stated step
sequence); chunks by the task's own separators (steps,
hyphens, digit groups, else articulation-bounded word
groups); prices syllables (digit/letter names counted) at
~4.5 syllables/second against the ~2 second store, with
effective load = longest chunk plus a discounted
remainder; concurrent verbal load (answering N questions,
talking, busy planning) and explicit articulatory
suppression decay strength toward a 0.32 floor;
phonological similarity among chunks costs accuracy;
insight-stated work gates rehearsal down. An intact
register (strength >= 0.62) answers done with the exact
item, its chunks, and the refresh strategy composed from
those values. A decayed register abstains, does not
publish the item it lost, and asks for a repeat or written
copy. Additive compact `inner_speech` field only when a
register exists; API backward compatible.

## Honest limits

Syllable estimation is orthographic, not phonetic; no
phonological-similarity structure beyond chunk endings; no
serial-order error model; the register lives for one task,
not across turns; dialogic/distanced self-cueing is not
implemented; metacognition coverage does not yet count a
held item as addressed. Strict grade unchanged ~60-63/100,
human-like thinking ~40%. Not 99; the loop continues.
Next state: sleep / consolidation / forgetting.
