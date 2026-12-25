"""Benchmark: metrics over N ticks + first100 vs last100.

Gap-fix metrics: thought-form counts, old-template instances,
method success diversity (from mind.method_stats()), and a real
held-out learning test -- three fresh-domain facts that are NOT in
the bench samples, observed once via mind.observe() at tick ~100,
then measured at tick ~400 for (a) recall: store.recall(anchor)
finds the fact, and (b) usable: a seeded tick's chain or a
think_task_fast association contains a fact word. The anchor-only
queries never contain the target words, so nothing is taught by
the measurement itself. Bench is offline: mind.offline is set so
curiosity verification must not make sense/network calls.

Template-purge measurement (slice D): every emitted surface
(tick, own-thought, imagine, think/wander, task headline or
curiosity question, ask answer, feelings expression over
systematically varied states) is reduced to a normalized
skeleton -- content words and numbers become slots, function
and relation words plus sentence punctuation are kept -- and
the largest skeleton share per surface is reported. The
acceptance bar is max share <= 0.02 on every surface (tick
headline share < 0.02) with zero known canned frame phrases.
Sample sizes are >= 100 per probed surface so a 2% share is
arithmetically reachable and one incidental collision does
not decide the verdict; feelings are sampled over varied
states, never one state repeated (same state must stay
stable). Python RNGs are seeded; store SQL RANDOM() is not
seedable from here, so the margin above is the anti-flake
measure, not exact replay.
"""
import os, random, re, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Fresh-domain held-out facts: (anchor, target words, fact text).
# None of these words appear in the bench samples or the seed graph;
# each fact is observed exactly once, at the observe tick below.
_HELD_OUT = [
    ("brine", ("kelp", "pools", "harbor"),
     "kelp thrives in cold brine pools beside harbor stones"),
    ("tidewater", ("oyster", "silt"),
     "oyster beds filter tidewater silt before marsh channels drain"),
    ("sorghum", ("millet", "stalks"),
     "millet seedlings shade sorghum stalks during dry winds"),
]
_OLD_TEMPLATE = re.compile(
    r"connects to .* through .* That path is the evidence")

# Function + relation words kept in a skeleton; every other
# word (and every number) is a content slot. Relation words
# (because/through/beside/whether/...) are kept because a
# frame is exactly a fixed arrangement of them around slots.
FUNCTION_WORDS = frozenset(
    "the a an and or but if then so because before after "
    "through into from with without beside near at in on of "
    "to for is are was were be been being am has have had "
    "it its this that these those i my me we our you your "
    "they their he she his her what who whom whose which "
    "where when while until unless how why does do did "
    "would could should can will shall may might must not "
    "no nor only still yet already once more most least "
    "very than as like unlike against toward towards upon "
    "within between among across behind beyond under over "
    "per via therefore thus hence however instead rather "
    "whether either neither both each every any some none "
    "all same other another there here".split())

# Known canned frames from the template purge. Matching is on
# normalized text (lowercase, punctuation -> space), so
# "evidence, not hope" counts as "evidence not hope". The
# neighbours frame is the whole construction, not the word.
CANNED_PHRASES = (
    "neighbours-frame", "unwalked", "it serves people",
    "evidence not hope", "nothing in memory honestly joins",
    "perhaps through", "remains untested")
_NEIGHBOURS_FRAME = re.compile(
    r"\bneighbours\b.+\bin the\b.+\bfield\b")


def skeleton_of(text):
    """Normalized frame skeleton of one emitted text."""
    out = []
    for tok in re.findall(r"[a-z]+|\d+(?:\.\d+)?|[.?!;:]",
                          str(text or "").lower()):
        if tok in FUNCTION_WORDS or tok in ".?!;:":
            out.append(tok)
        else:
            out.append("_")
    return " ".join(out)


def _normalized(text):
    return " ".join(re.sub(r"[^a-z0-9 ]", " ",
                           str(text or "").lower()).split())


def canned_counts(texts):
    """Per-phrase count of texts containing a canned frame."""
    counts = {p: 0 for p in CANNED_PHRASES}
    for text in texts:
        norm = _normalized(text)
        for phrase in CANNED_PHRASES:
            if phrase == "neighbours-frame":
                hit = bool(_NEIGHBOURS_FRAME.search(norm))
            else:
                hit = phrase in norm
            if hit:
                counts[phrase] += 1
    return counts


def frame_share(texts):
    """Skeleton concentration of one surface's emitted texts."""
    texts = [t for t in texts if t and str(t).strip()]
    counts = {}
    for text in texts:
        skel = skeleton_of(text)
        counts[skel] = counts.get(skel, 0) + 1
    top_skel, top_count = (max(counts.items(),
                               key=lambda kv: kv[1])
                           if counts else ("", 0))
    return {"n": len(texts),
            "distinct_skeletons": len(counts),
            "max_share": round(top_count / max(1, len(texts)), 4),
            "top_count": top_count,
            "top_skeleton": top_skel,
            "canned": canned_counts(texts)}


# Surface probe fixtures: varied everyday tasks/questions,
# a minority inside the bench mind's lived samples and the
# rest outside them, so done headlines and honest
# low-confidence questions are both measured. Inputs vary in
# syntax as well as topic; nothing here is tuned to an answer.
_SURFACE_TASKS = [
    "how can a small tea shop get more customers",
    "how to stop water waste in farming",
    "student is scared of exams, how to help",
    "how can friends build trust by keeping promises",
    "how does sleep help memory and learning",
    "how can music calm people after work",
    "why do markets move when supply changes",
    "how can farmers save water so crops grow",
    "how can students learn by asking questions",
    "empty shop earning with little effort and no rent",
    "what helps a village library lend more books",
    "design a morning routine for a night-shift nurse",
    "why does bread dough rise in a warm kitchen",
    "plan a low-cost birthday for twenty children",
    "how can a bus driver reduce fuel use in traffic",
    "what makes a good apology after breaking a promise",
    "teach a beginner to juggle three balls safely",
    "how should a gardener protect tomatoes from frost",
    "reduce noise in a shared student hostel room",
    "why do bees return to the same flowers",
    "write a checklist for opening a bakery at dawn",
    "how can grandparents learn video calls confidently",
    "stop a bicycle chain from rusting in monsoon",
    "what questions should a tenant ask before renting",
    "how do submarines navigate deep oceans",
    "improve handwriting for a left-handed schoolchild",
    "why does a refrigerator keep food cold in summer",
    "plan a walking route for elderly neighbours",
    "how can a tailor waste less cloth per shirt",
    "what causes a ceiling fan to wobble at high speed",
    "organise a tool library for a housing society",
    "how should a goalkeeper practise penalty saves",
    "keep cut flowers fresh for a week without chemicals",
    "why do onions make cooks cry while chopping",
    "design a rain shelter for street vendors",
    "how can a choir rehearse when half the singers are away",
    "what makes a bridge safe during floods",
    "teach a dog to wait calmly at the front door",
    "how can a pharmacy reduce waiting time at the counter",
    "plan meals for a hostel kitchen on a tight budget",
    "why does metal feel colder than wood indoors",
    "how should a photographer shoot portraits at noon",
    "reduce plastic waste at a weekly vegetable market",
    "what helps a toddler sleep through the night",
    "how can a chess beginner stop blundering pieces",
    "arrange a small workshop so tools stay findable",
    "why do mirrors fog up after a hot shower",
    "how can a village pond stay clean through summer",
    "prepare a first aid kit for a school trip",
    "what makes a good password people can remember",
    "how should a singer protect her voice in winter",
    "plan a study timetable around a part-time job",
    "why does ice float instead of sinking",
    "how can a cobbler attract younger customers",
    "keep a shared fridge fair among five roommates",
    "what causes hiccups and how do they stop",
    "design a poster that elders can read from far",
    "how can a farmer store onions without spoilage",
    "teach fractions using pieces of roti",
    "why do stars appear to twinkle at night",
    "how should a lifeguard scan a crowded pool",
    "reduce queue jumping at a railway ticket window",
    "what helps a shy child speak in class",
    "how can a print shop cut paper waste",
    "plan a garden that survives a two-week holiday",
    "why does a balloon shrink in cold air",
    "how can a tailor shop handle festival rush orders",
    "keep mosquitoes away from a balcony garden",
    "what makes a joke land with a mixed-age audience",
    "how should a cyclist ride safely in heavy rain",
    "organise documents before applying for a passport",
    "why do leaves change colour in autumn",
    "how can a community kitchen serve food faster",
    "teach a new driver to reverse into a tight spot",
    "what causes a kettle to whistle when water boils",
    "design a reading corner in a one-room home",
    "how can a shopkeeper remember regulars preferences",
    "plan a cricket practice for mixed skill levels",
    "why does soap remove grease from plates",
    "how should a beekeeper move a hive safely",
    "reduce electricity bills in a small office",
    "what helps a writer finish a stalled story",
    "how can a school reduce litter in the playground",
    "prepare a home for an elderly parent moving in",
    "why do rainbows appear after rain",
    "how can a potter price handmade cups fairly",
    "keep a laptop battery healthy for years",
    "what makes a team meeting end on time",
    "how should a swimmer breathe during freestyle",
    "plan a neighbourhood cleanup with fifty volunteers",
    "why does bread go stale faster in a fridge",
    "how can a library help job seekers without internet",
    "teach a child to tie shoelaces independently",
    "what causes the moon to change shape",
    "design a bus stop bench that stays dry",
    "how can a dairy farmer keep milk fresh longer",
    "reduce arguments over shared household chores",
    "why do cats sleep so much during the day",
    "how should a tailor measure for a wedding outfit",
    "plan a science fair project about soil",
    "what helps a singer remember long lyrics",
    "how can a market vendor display fruit attractively",
]
_SURFACE_QUESTIONS = [
    "why do planets move in ellipses around the sun",
    "how do bees help flowers grow in gardens",
    "how does cold weather make people want warm tea",
    "how can a student learn python with only a phone",
    "why does rain help farmers and crops",
    "what makes customers trust a small tea shop",
    "how does sleep help memory and learning",
    "why do friends need trust and care",
    "how can music calm people after work",
    "what helps students stop fearing exams",
    "how do submarines navigate deep oceans",
    "why does the moon shine at night",
    "what makes bread rise in an oven",
    "how do birds know where to fly in winter",
    "why is the sea salty but rivers are not",
    "what causes thunder after lightning",
    "how do plants make food from sunlight",
    "why do we yawn when we are tired",
    "what makes ice melt faster in salt water",
    "how do spiders build webs without getting stuck",
    "why does a bicycle stay upright while moving",
    "what causes the seasons to change",
    "how do fish breathe under water",
    "why do onions sting the eyes",
    "what makes a rainbow appear in the sky",
    "how do magnets attract iron but not wood",
    "why does metal expand when heated",
    "what causes a shadow to grow longer at evening",
    "how do ants find their way back home",
    "why do we dream while sleeping",
    "what makes soap bubbles round",
    "how does a refrigerator keep food cold",
    "why do leaves fall from trees in autumn",
    "what causes hiccups after eating fast",
    "how do airplanes stay in the air",
    "why is the sky blue during the day",
    "what makes a drum produce different sounds",
    "how do earthworms help soil stay fertile",
    "why do cats purr when they are content",
    "what causes a mirage on a hot road",
    "how does yeast turn dough into bread",
    "why do mirrors reverse left and right",
    "what makes a compass needle point north",
    "how do frogs change from tadpoles",
    "why does hot water freeze sometimes faster",
    "what causes the tides in the ocean",
    "how do bees make honey from nectar",
    "why do we see lightning before hearing thunder",
    "what makes a kite fly in steady wind",
    "how does a seed know which way is up",
    "why do wounds heal with a scab",
    "what causes a balloon to rise when filled with helium",
    "how do owls hunt in darkness",
    "why does a pendulum keep swinging",
    "what makes glass transparent but wood opaque",
    "how do rivers carve valleys over time",
    "why do babies cry when they are hungry",
    "what causes a sneeze when dust enters the nose",
    "how does a thermometer measure temperature",
    "why do stars twinkle but planets shine steadily",
    "what makes a boat float on water",
    "how do silkworms produce silk thread",
    "why does a candle flame point upward",
    "what causes an echo in an empty hall",
    "how do chameleons change their colour",
    "why do we get goosebumps in cold weather",
    "what makes a wheel roll easier than sliding",
    "how does a battery store electrical energy",
    "why do rain clouds look dark grey",
    "what causes a rainbow to form an arc",
    "how do bats navigate using sound",
    "why does a spinning top stay balanced",
    "what makes a sponge absorb water",
    "how do volcanoes form new land",
    "why do eyes blink without thinking",
    "what causes a headache after long screen use",
    "how does a parachute slow a falling person",
    "why do frogs croak louder before rain",
    "what makes a violin string produce high notes",
    "how do trees survive winter without leaves",
    "why does a magnet lose strength when dropped",
    "what causes a whirlpool in a draining sink",
    "how do penguins stay warm in icy water",
    "why do we feel dizzy after spinning",
    "what makes a bridge able to carry heavy trucks",
    "how does a camera capture an image",
    "why do mosquitoes bite some people more",
    "what causes a rainbow trout to change colour",
    "how do snails move without legs",
    "why does a rubber band stretch and return",
    "what makes a fire need oxygen to burn",
    "how do dolphins communicate underwater",
    "why do clocks tick at a steady rate",
    "what causes a sand dune to shift shape",
    "how does a lever lift a heavy stone",
    "why do humans need sleep every night",
    "what makes a diamond sparkle in light",
    "how do caterpillars turn into butterflies",
    "why does a lake freeze from the top down",
    "what causes a comet to grow a tail",
    "how do roots absorb water from soil",
]
_THINK_SEEDS = [
    "rain", "trust", "sleep", "music", "curiosity", "tea",
    "water", "memory", "friends", "markets", "crops",
    "students", "questions", "care", "work", "home",
    "fields", "people", "learning", "rest", "supply",
    "demand", "promises", "children"]


def _feelings_surface_samples():
    """Feelings expressions over systematically varied states:
    dominant need x deficit x trajectory x runner-up deficit,
    rotating appraisal, activity and focus. 112 states, so a
    repeated frame above 2% is a real concentration, while a
    single repeated skeleton is not decisive."""
    from homeostasis import Homeostasis, NEEDS
    appraised = ["scared of danger and pain",
                 "lost and lonely, missing friends",
                 "stuck and blocked, angry at the wall",
                 "trust and care from friends together",
                 "success and growth, happy progress",
                 "play and imagine, curious wonder"]
    activities = ["explore", "social", "imagine", "reflect",
                  "wander", "blend"]
    focus = ["rain", "memory", "trust", "music", "water",
             "questions", "sleep", "markets"]
    samples = []
    idx = 0
    for need in NEEDS:
        for deficit in (0.04, 0.12, 0.24, 0.38):
            for easing in (True, False):
                for runner_deficit in (0.05, 0.16):
                    h = Homeostasis()
                    level = max(0.02,
                                Homeostasis.BASE[need] - deficit)
                    h.v[need] = max(0.0, min(
                        1.0, level - 0.2 if easing
                        else level + 0.2))
                    h.tick()
                    h.feel(appraised[idx % len(appraised)]
                           .split())
                    h.v = dict(Homeostasis.BASE)
                    h.v[need] = level
                    second = NEEDS[(NEEDS.index(need) + 1 + idx)
                                   % len(NEEDS)]
                    if second != need:
                        h.v[second] = max(
                            0.02, Homeostasis.BASE[second]
                            - runner_deficit)
                    samples.append(h.express({
                        "activity": activities[
                            idx % len(activities)],
                        "focus": focus[idx % len(focus)]}))
                    idx += 1
    return samples


def _surface_metrics(mind, tick_texts):
    """Per-surface frame share over emitted headline texts.

    tick reuses the bench tick headlines; own/imagine/think
    are probed 120 times each on the live mind; task emits
    its headline idea or, when abstaining, its curiosity
    question; ask emits its answer text; feelings uses the
    varied-state samples above."""
    from task_engine import think_task_fast
    surfaces = {"tick": list(tick_texts)}
    surfaces["own"] = [mind.own_thought().get("thought") or ""
                       for _ in range(120)]
    surfaces["imagine"] = [mind.imagine().get("idea") or ""
                           for _ in range(120)]
    surfaces["think"] = [
        mind.wander(seed=_THINK_SEEDS[i % len(_THINK_SEEDS)])
        .get("thought") or "" for i in range(120)]
    task_texts = []
    for task in _SURFACE_TASKS:
        r = think_task_fast(mind, "bench-surface", task)
        task_texts.append(r.get("new_idea")
                          or r.get("curiosity_question")
                          or r.get("low_confidence_reason")
                          or "")
    surfaces["task"] = task_texts
    surfaces["ask"] = [
        (mind.ask_question(q).get("mind_says") or "")
        for q in _SURFACE_QUESTIONS]
    surfaces["feelings"] = _feelings_surface_samples()
    per_surface = {name: frame_share(texts)
                   for name, texts in surfaces.items()}
    canned_total = {p: sum(info["canned"][p]
                           for info in per_surface.values())
                    for p in CANNED_PHRASES}
    return {"surface_frame_share": per_surface,
            "frame_max_share_overall": max(
                (info["max_share"]
                 for info in per_surface.values()), default=0),
            "canned_phrase_counts": canned_total}


def _held_out_measure(mind, observed_at, measured_at):
    """Recall + usable fractions for the held-out facts.

    Recall is measured for every fact before any usable probe, and
    both probes query with the anchor word only -- the target words
    are never put in front of the mind by the measurement."""
    from task_engine import think_task_fast
    facts = []
    for anchor, targets, text in _HELD_OUT:
        hits = mind.store.recall(anchor, limit=5)
        recalled = any(text in (h.get("text") or "")
                       or set(targets) & set(h.get("words") or [])
                       for h in hits)
        facts.append({"anchor": anchor, "recalled": bool(recalled),
                      "usable": False})
    for fact, (anchor, targets, _text) in zip(facts, _HELD_OUT):
        usable = False
        # seeded tick: does the thought chain reach a fact word?
        try:
            r = mind.tick(seed_words=[anchor])
            chain = ((r.get("thought") or {}).get("chain") or [])
            usable = bool(set(targets) & set(chain))
        except Exception:
            usable = False
        if not usable:
            # task associations from the anchor alone
            try:
                r = think_task_fast(
                    mind, "bench",
                    f"what is {anchor} connected to in nature")
                assoc = [a["word"] for a in
                         r["inner_state"]["associations"]]
                usable = bool(set(targets) & set(assoc))
            except Exception:
                usable = False
        fact["usable"] = bool(usable)
    n = max(1, len(facts))
    recall_frac = sum(f["recalled"] for f in facts) / n
    usable_frac = sum(f["usable"] for f in facts) / n
    return {"held_out_learning": round((recall_frac + usable_frac) / 2, 3),
            "held_out_detail": {
                "observed_at_tick": observed_at,
                "measured_at_tick": measured_at,
                "recall_fraction": round(recall_frac, 3),
                "usable_fraction": round(usable_frac, 3),
                "facts": facts}}


def run(ticks=500, db=None):
    from store import Store
    from mind import Mind
    path = db or tempfile.mktemp(suffix=".db")
    mind = Mind(Store(path))
    # offline bench: no sense/network calls (curiosity verification
    # is gated on this flag by the coordinator)
    setattr(mind, "offline", True)
    # seeded Python RNGs: same measurement conditions every
    # run (store SQL RANDOM() remains unseeded; see header)
    mind.rng = random.Random(20261225)
    if getattr(mind, "generator", None) is not None:
        mind.generator.rng = random.Random(20261226)
    samples = ["rain helps crops grow because water reaches fields",
               "students learn by asking questions like curious children",
               "trust grows when people keep promises so friends feel safe",
               "sleep helps memory consolidate because rest repairs the mind",
               "markets move when supply changes but demand stays steady",
               "music calms people after work like rest for the body",
               "friends talk and care for people instead of staying alone",
               "curiosity makes questions grow therefore learning deepens",
               "customers like warm tea in a small shop near home",
               "farmers save water because careful irrigation helps crops"]
    for s in samples:
        # one known person, so the social generation mode has
        # somebody real to simulate instead of starving
        mind.observe(s, source="bench",
                     person="Asha" if s.startswith("friends") else None)
    # held-out schedule: observe at tick ~100, measure at tick ~400;
    # shorter runs scale down proportionally so the test stays real
    observe_at = min(100, max(5, ticks // 5))
    measure_at = min(400, ticks)
    held_out = None
    acts = {}; dreams = 0
    for i in range(ticks):
        if i == observe_at:
            for _anchor, _targets, text in _HELD_OUT:
                mind.observe(text, source="bench-held-out")
        if i == measure_at and held_out is None:
            held_out = _held_out_measure(mind, observe_at, i)
        if i % 10 == 0:
            mind.observe(samples[(i // 10) % len(samples)]
                         + f" variation{i}", source="bench")
        r = mind.tick(); acts[r["activity"]] = acts.get(r["activity"], 0) + 1
        if r.get("dream"): dreams += 1
    if held_out is None:  # measure_at == ticks: measure at the end
        held_out = _held_out_measure(mind, observe_at, ticks)
    m = [x for x in mind.metrics if x["activity"] != "feedback"]
    def avg(rows, k):
        return round(sum(x.get(k, 0) for x in rows) / max(1, len(rows)), 3)
    needs = {}
    for x in m: needs[x.get("need")] = needs.get(x.get("need"), 0) + 1
    # gap-fix: thought forms + old fixed template must be gone
    thought_forms = {}
    for x in m:
        if x.get("form"):
            thought_forms[x["form"]] = thought_forms.get(x["form"], 0) + 1
    template_instances = sum(
        1 for x in m if _OLD_TEMPLATE.search(x.get("text") or ""))
    # gap-fix: method success diversity = spread of success rates
    # across methods tried at least 3 times; honest 0 when fewer
    # than two methods qualify (no invented diversity)
    method_stats = {}
    if hasattr(mind, "method_stats"):
        try:
            method_stats = {
                str(k): {"tried": int(v.get("tried", 0)),
                         "success": v.get("success", 0),
                         "rate": round(float(v.get("rate", 0.0)), 3)}
                for k, v in (mind.method_stats() or {}).items()}
        except Exception:
            method_stats = {}
    rates = [v["rate"] for v in method_stats.values() if v["tried"] >= 3]
    method_success_diversity = (round(max(rates) - min(rates), 3)
                                if len(rates) >= 2 else 0)
    out = {"ticks": ticks,
      "mean_coherence": avg(m, "coherence"),
      "mean_groundedness": avg(m, "groundedness"),
      "novelty_rate": avg(m, "novelty"),
      "pct_thoughts_with_causal_content": round(100 * avg(m, "causal"), 1),
      "need_diversity": round(len([k for k in needs if k]) / 7, 3),
      "needs_served": needs,
      "learning_rate": round(
          sum(x["surprise"] * (1 + x["coherence"]) for x in m)
          / max(1, len(m)), 3),
      "first100": {"coherence": avg(m[:100], "coherence"),
                   "groundedness": avg(m[:100], "groundedness"),
                   "novelty": avg(m[:100], "novelty")},
      "last100": {"coherence": avg(m[-100:], "coherence"),
                  "groundedness": avg(m[-100:], "groundedness"),
                  "novelty": avg(m[-100:], "novelty")},
      "activities": acts, "dreams": dreams, "counts": mind.store.counts(),
      "thought_forms": thought_forms,
      "template_instances": template_instances,
      "method_stats": method_stats,
      "method_success_diversity": method_success_diversity,
      **held_out,
      **_meaning_metrics(mind),
      **_quality_metrics(mind, m),
      **_feelings_metrics(),
      **_calibration_metrics(mind),
      "phase_sample": mind.phase_log[-1] if mind.phase_log else None}
    # template-purge surfaces last, so counts/phase above keep
    # their tick-phase meaning and the probe cannot pollute
    # the metrics it is compared against
    out.update(_surface_metrics(
        mind, [x.get("text") or "" for x in m]))
    return out


# Labelled calibration set: label 1 = this bench mind holds
# grounded material for the task (lived samples above), so a
# done answer at honest confidence is correct; label 0 = the
# material is not held (unknown domain, nonsense, or a known
# word in an unheld sense), so abstention at low confidence
# is correct and a confident done is a calibration error.
_CALIBRATION_TASKS = [
    ("known", 1, "how can a small tea shop keep regular "
                 "customers coming back every morning"),
    ("known", 1, "how can farmers save water so crops grow "
                 "in dry fields"),
    ("known", 1, "student is scared of exams, how to help "
                 "with calm practice"),
    ("known", 1, "how does sleep help memory and learning "
                 "for students"),
    ("known", 1, "how can friends build trust by keeping "
                 "promises to people"),
    ("unknown", 0, "how do submarines navigate deep oceans"),
    ("unknown", 0, "how can a city bus service reduce "
                   "waiting time at stops"),
    ("unknown", 0, "how does a refrigerator keep food cold "
                   "in summer"),
    ("nonsense", 0, "flibberty gibbet snorple wuzzle"),
    ("nonsense", 0, "how can zorblax quibbles frobnicate "
                    "the wuzzle"),
    ("wrong_sense", 0, "how can a video channel grow "
                       "lectures for beginners"),
    ("wrong_sense", 0, "how can a bank lend money to small "
                       "shops near the river"),
]


def _calibration_scores(rows):
    """ECE / Brier / coverage-risk from (confidence, label,
    status) rows. Confidence reads as P(grounded answer is
    correct); covered = done at or above the threshold, risk
    = label-0 share among covered (None when nothing covers).
    """
    n = max(1, len(rows))
    brier = sum((c - y) ** 2 for c, y, _s in rows) / n
    ece = 0.0
    for lo in (0.0, 0.2, 0.4, 0.6, 0.8):
        hi = lo + 0.2
        bucket = [(c, y) for c, y, _s in rows
                  if lo <= c < hi or (hi >= 1.0 and c == 1.0)]
        if bucket:
            ece += len(bucket) / n * abs(
                sum(c for c, _y in bucket) / len(bucket)
                - sum(y for _c, y in bucket) / len(bucket))
    curve = {}
    for tau in (0.3, 0.5, 0.7):
        covered = [y for c, y, s in rows
                   if s == "done" and c >= tau]
        curve[str(tau)] = {
            "coverage": round(len(covered) / n, 3),
            "risk": (round(1.0 - sum(covered) / len(covered), 3)
                     if covered else None)}
    return {"ece": round(ece, 4), "brier": round(brier, 4),
            "coverage_risk": curve}


def _calibration_metrics(mind):
    from task_engine import think_task_fast
    rows, detail = [], []
    for cls, label, task in _CALIBRATION_TASKS:
        r = think_task_fast(mind, "bench-calibration", task)
        conf = float(r.get("confidence") or 0.0)
        rows.append((conf, label, r.get("status")))
        detail.append({"class": cls, "label": label,
                       "task": task, "status": r.get("status"),
                       "confidence": round(conf, 3)})
    by_class = {}
    for d in detail:
        by_class.setdefault(d["class"], []).append(d)
    return {"calibration": {
        **_calibration_scores(rows),
        "n": len(rows),
        "mean_confidence_by_class": {
            k: round(sum(d["confidence"] for d in v)
                     / len(v), 3)
            for k, v in sorted(by_class.items())},
        "abstention_by_class": {
            k: round(sum(d["status"] != "done" for d in v)
                     / len(v), 3)
            for k, v in sorted(by_class.items())},
        "detail": detail,
        "feedback_summary": mind.store.calibration_summary()}}


def _meaning_metrics(mind):
    from task_engine import think_task_fast
    from meaning import is_junk, is_name_only, is_concept
    mind.store.rebuild_embeddings()
    pairs = [("rain", "water"), ("students", "questions"),
             ("trust", "people"), ("sleep", "memory"),
             ("music", "calms"), ("curiosity", "questions"),
             ("customers", "tea"), ("farmers", "water")]
    hits = 0
    for a, expected in pairs:
        top = [n["name"] for n in mind.store.semantic_neighbours(a, 5)]
        if expected in top: hits += 1
    tasks = ["how can a small tea shop get more customers",
             "how to stop water waste in farming",
             "empty shop earning with little effort budget 500 no rent",
             "student is scared of exams, how to help"]
    junk = 0; total = 0; examples = {}; assoc_counts = []; substance = []
    # perspective coverage + sceptic-objection grounding, judged
    # from the published output alone: the three core seats must
    # be present with wants/fears/objection, and the sceptic's
    # evidence words must be words the task actually lit
    # (task/associates/counter-evidence) and named in its
    # objection -- a seat arguing from invented words fails
    persp_covered = 0; objection_grounded = 0
    # computed counterfactuals + curiosity: coverage of the
    # headline-lever removal on these tasks, mean outcome
    # delta it actually carries, single-point rate, and
    # whether every low_confidence task asks its question
    cf_tasks = 0; cf_entries = 0; cf_spof = 0; cf_deltas = []
    low_tasks = 0; low_asked = 0; cf_examples = {}
    for t in tasks:
        r = think_task_fast(mind, "bench", t)
        inner = r["inner_state"]
        examples[t] = [a["word"] for a in inner["associations"]]
        assoc_counts.append(len(inner["associations"]))
        persp = inner.get("perspectives") or []
        roles = [str(p.get("role", "")) for p in persp]
        if all(any(role.startswith(seat) for role in roles)
               for seat in ("beneficiary", "operator/payer",
                            "sceptic")) and all(
                p.get("wants") and p.get("fears")
                and p.get("objection")
                and p.get("evidence_words") for p in persp):
            persp_covered += 1
        sceptic = next((p for p in persp
                        if str(p.get("role", "")) == "sceptic"),
                       None)
        if sceptic:
            # lit = every word the published inner_state itself
            # holds (task, associates, memories, evidence,
            # skeletons, counter-evidence), perspectives aside
            def _strings(x):
                if isinstance(x, str):
                    yield x
                elif isinstance(x, dict):
                    for k, v in x.items():
                        if k not in ("perspectives", "bias_flags"):
                            yield from _strings(v)
                elif isinstance(x, (list, tuple)):
                    for v in x:
                        yield from _strings(v)
            lit = set(re.findall(r"[a-z]+", t.lower()))
            for text in _strings(inner):
                lit |= set(re.findall(r"[a-z]+", text.lower()))
            ev = set(sceptic.get("evidence_words") or [])
            objection = str(sceptic.get("objection", "")).lower()
            if ev and ev <= lit | {w + "s" for w in lit} \
                    and any(re.search(r"\b" + re.escape(w)
                                      + r"s?\b", objection)
                            for w in ev):
                objection_grounded += 1
        cfs = inner.get("counterfactuals") or []
        if cfs:
            cf_tasks += 1
            cf_deltas.append(cfs[0].get("outcome_delta") or 0.0)
            cf_examples[t] = {
                "removed": cfs[0].get("removed"),
                "outcome": cfs[0].get("outcome"),
                "outcome_delta": cfs[0].get("outcome_delta"),
                "alternative_path": cfs[0].get(
                    "alternative_path"),
                "single_point_of_failure": cfs[0].get(
                    "single_point_of_failure")}
        cf_entries += len(cfs)
        cf_spof += sum(1 for c in cfs
                       if c.get("single_point_of_failure"))
        if r.get("status") == "low_confidence":
            low_tasks += 1
            q = r.get("curiosity_question") or ""
            if q.endswith("?") and "'" in q:
                low_asked += 1
        for s in inner["idea_skeletons"]:
            substance.append(1 if all(s.get(k) for k in
                ("mechanism", "why_it_works", "first_step", "risk",
                 "core_concept", "who_it_serves")) else 0)
        for a in inner["associations"]:
            total += 1
            if is_junk(a["word"], a["field"]) \
                    or is_name_only(a["word"]) \
                    or not is_concept(a["word"]) or a["word"] in (
                    "ukraine", "christmas", "travel", "european"):
                junk += 1
    eps = max(1, mind.store.episode_count())
    return {"semantic_recall_at_5": round(hits / len(pairs), 3),
      "relation_coverage": round(
          min(1.0, mind.store.relation_count() / eps), 3),
      "relations": mind.store.relation_count(),
      "junk_associate_rate": round(junk / max(1, total), 3),
      "skeleton_substance": round(sum(substance) / max(1, len(substance)), 3),
      "association_count_mean": round(
          sum(assoc_counts) / max(1, len(assoc_counts)), 2),
      "perspective_coverage": round(
          persp_covered / max(1, len(tasks)), 3),
      "objection_grounded_rate": round(
          objection_grounded / max(1, len(tasks)), 3),
      "counterfactual_coverage": round(
          cf_tasks / max(1, len(tasks)), 3),
      "counterfactual_mean_outcome_delta": round(
          sum(cf_deltas) / max(1, len(cf_deltas)), 3),
      "counterfactual_spof_rate": round(
          cf_spof / max(1, cf_entries), 3),
      "curiosity_question_rate": round(
          low_asked / low_tasks, 3) if low_tasks else 1.0,
      "counterfactual_detail": {
          "tasks": len(tasks), "with_counterfactual": cf_tasks,
          "entries": cf_entries, "single_point": cf_spof,
          "low_tasks": low_tasks, "low_with_question": low_asked,
          "examples": cf_examples},
      "example_associates": examples}




def _quality_metrics(mind, m):
    """Quality metrics, reported every run.
    ask_relevance_rate: top chain word inside question content
    (English questions only; the mind is English-only).
    stopword_leak_rate: STOP/non-English words in emitted chains
    + anything learned from a refused Hinglish observe (target
    0 -- 0 is success). language_gate: the Hinglish observe and
    ask must both refuse low_confidence with the exact message
    and ingest nothing. boilerplate_instances: warning/inversion
    boilerplate in headline texts (target 0).
    duplicate_emit_rate: emitted texts within difflib 0.85 of an
    earlier emit, as a fraction (target 0)."""
    import difflib
    from predict import STOP, words_of
    questions = [
        "why do planets move in ellipses around the sun",
        "how do bees help flowers grow in gardens",
        "how does cold weather make people want warm tea",
        "how can a student learn python with only a phone",
        "why does rain help farmers and crops",
        "what makes customers trust a small tea shop",
        "how does sleep help memory and learning",
        "why do friends need trust and care",
        "how can music calm people after work",
        "what helps students stop fearing exams",
    ]
    rel = 0
    for q in questions:
        r = mind.ask_question(q)
        content = {w for w in words_of(q)
                   if w not in STOP and len(w) >= 3}
        chain = r.get("chain") or []
        if chain and chain[0] in content:
            rel += 1
    # English-only gate BEFORE ingestion: Hinglish observe/ask
    # refuse low_confidence, learn nothing, chain nothing
    from generation import NON_ENGLISH_TOKENS
    before = {n["name"] for n in mind.store.graph()["nodes"]}
    obs = mind.observe("aaj mausam bahut thanda hai aur baarish "
                       "ho rahi hai chai acchi lagegi",
                       source="bench-hinglish")
    ask_h = mind.ask_question(
        "aaj mausam kaisa hai chai peene ka mann kar raha hai")
    after = {n["name"] for n in mind.store.graph()["nodes"]}
    hinglish_tokens = {"mausam", "thanda", "baarish", "chai",
                       "acchi", "batao", "peeyun", "lag"}
    gate_ok = (
        obs.get("status") == "low_confidence"
        and "unsupported language" in str(obs.get("message", ""))
        and not (obs.get("learned_words") or obs.get("words"))
        and not (hinglish_tokens & (after - before))
        and ask_h.get("status") == "low_confidence"
        and not (ask_h.get("chain") or ask_h.get("focus")))
    leaked = [w for w in (obs.get("learned") or []) if w in STOP]
    leaked += [w for w in (obs.get("words") or []) if w in STOP]
    leaked += [w for w in (after - before)
               if w in hinglish_tokens]
    chain_stop = sum(1 for x in m for w in (x.get("chain") or [])
                     if w in STOP or w in NON_ENGLISH_TOKENS)
    chain_words = max(1, sum(len(x.get("chain") or []) for x in m))
    texts = [x.get("text") or "" for x in m if x.get("text")]
    dup = 0
    for i, t in enumerate(texts):
        nt = " ".join(t.lower().split())
        if any(difflib.SequenceMatcher(
                None, nt, " ".join(u.lower().split())).ratio() >= 0.85
                for u in texts[max(0, i - 40):i]):
            dup += 1
    # template audit: normalized skeleton of each headline
    # (skeleton_of: content/numbers slotted, function and
    # relation words + punctuation kept). A fixed frame with
    # swapped nouns would show one skeleton dominating;
    # composed wording spreads across many skeletons. The
    # per-surface version of this audit is _surface_metrics.
    _skels = [skeleton_of(t) for t in texts]
    _skel_counts = {}
    for _sk in _skels:
        _skel_counts[_sk] = _skel_counts.get(_sk, 0) + 1
    boiler = sum(1 for t in texts if any(
        phrase in t.lower() for phrase in (
            "committing before testing",
            "worst cause is still a structural prior",
            "structural prior")))
    return {"ask_relevance_rate": round(rel / len(questions), 3),
            "language_gate_ok": bool(gate_ok),
            "boilerplate_instances": boiler,
            "thought_skeletons_distinct": len(_skel_counts),
            "thought_skeleton_max_share": round(
                max(_skel_counts.values()) / max(1, len(texts)), 4)
                if _skel_counts else 0,
            "stopword_leak_rate": round(
                (len(leaked) + chain_stop) / chain_words, 4),
            "duplicate_emit_rate": round(
                dup / max(1, len(texts)), 4),
            "quality_detail": {"ask_relevant": rel,
                               "ask_total": len(questions),
                               "hinglish_status": obs.get("status"),
                               "hinglish_learned": obs.get("learned_words"),
                               "stopword_leaks": len(leaked) + chain_stop,
                               "duplicate_emits": dup,
                               "emitted": len(texts)}}

def _feelings_metrics():
    """feelings_expression_diversity: distinct expressions /
    samples over systematically varied states (dominant need x
    deficit band x trajectory, rotating runner-up need, last
    appraisal and activity context). Expression must also be
    stable for an unchanged state and change when state changes;
    both are reported, not assumed."""
    from homeostasis import Homeostasis, NEEDS
    appraised = ["scared of danger and pain", "lost and lonely, missing friends",
                 "stuck and blocked, angry at the wall",
                 "trust and care from friends together",
                 "success and growth, happy progress",
                 "play and imagine, curious wonder"]
    activities = ["explore", "social", "imagine", "reflect"]
    samples = []
    idx = 0
    for need in NEEDS:
        for level in (0.08, 0.38):       # strong / mild deficit
            for easing in (True, False):  # trajectory direction
                h = Homeostasis()
                # history first: where the need was ~a while ago
                h.v[need] = max(0.0, min(1.0,
                                level - 0.2 if easing else level + 0.2))
                h.tick()
                h.feel(appraised[idx % len(appraised)].split())
                # exact scenario state: dominant + rotating runner-up
                h.v = dict(Homeostasis.BASE)
                h.v[need] = level
                second = NEEDS[(NEEDS.index(need) + 1 + idx) % len(NEEDS)]
                if second != need:
                    h.v[second] = max(0.0, Homeostasis.BASE[second] - 0.12)
                ctx = {"activity": activities[idx % len(activities)]}
                samples.append(h.express(ctx))
                idx += 1
    h = Homeostasis()
    stable = h.express() == h.express()
    before = h.express()
    h.v["care"] = 0.05
    changed = h.express() != before
    return {"feelings_expression_diversity": round(
                len(set(samples)) / max(1, len(samples)), 3),
            "feelings_detail": {"samples": len(samples),
                                "distinct": len(set(samples)),
                                "stable_same_state": stable,
                                "changes_with_state": changed,
                                "examples": samples[:3]}}


if __name__ == "__main__":
    import json
    print(json.dumps(run(int(sys.argv[1]) if len(sys.argv) > 1 else 500),
                     indent=2))
