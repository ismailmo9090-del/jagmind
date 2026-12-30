"""Local meaning: PPMI co-occurrence embeddings + typed relations.

No LLM, no external calls. Vectors are sparse dicts built from the
mind's own episodes and graph edges; cosine similarity gives semantic
neighbours. Relations are extracted from lived text patterns
(cause / similar / opposite / part / property) with evidence kept.
"""
import math, re
from functools import lru_cache
from collections import Counter, defaultdict
from predict import words_of, STOP as _PRED_STOP
from pos_lexicon import (NON_NOUN, PROPER_ONLY,
                         VERB_LEMMAS)

# Field priors for activation: everyday grounded concepts up,
# news/world names down. Junk = proper names + world-news nodes.
FIELD_WEIGHT = {"life": 1.45, "feelings": 1.4, "education": 1.4,
                "health": 1.35, "mind": 1.25, "nature": 1.2,
                "business": 1.15, "cyber": 1.25, "people": 1.35,
                "general": 1.0, "art": 1.0,
                "sport": 0.9, "tech": 1.2, "science": 1.0,
                "world": 0.32, "name": 0.08}
JUNK_FIELDS = {"name", "chunk", "coined"}
# Function/meta words carry no meaning; they must never become
# associates or PPMI contexts (junk like "because", "variation").
# Instruction framing: words that describe the ANSWER being
# asked for, not the task's domain. "Give one concrete idea to
# reduce missed appointments" lit concrete/idea/give as domain
# anchors and headlined "...inside 'clinic', 'patient',
# 'appointment' and 'concrete'; homework moving across one
# concrete..." live. They are meta wherever they appear: never
# anchors, associates, relation endpoints or focus.
INSTRUCTION_WORDS = {
    "give","gives","giving","given","concrete","idea","ideas",
    "suggest","suggests","suggestion","suggestions","propose",
    "proposes","proposal","provide","provides","please",
    "one","two","three"}
META_WORDS = {"variation","example","test","bench","sample","therefore",
              "because","makes","helps","also","just","like","when"
              } | INSTRUCTION_WORDS
def is_meta(word):
    return word in META_WORDS or word in _PRED_STOP

def field_weight(field):
    return FIELD_WEIGHT.get(field or "general", 1.0)

# Universal-context fields keep company with every domain (trust
# beside a shop, people beside an exam): they are never a wrong
# sense by themselves. A specific field (cyber beside a tech
# channel task, nature beside a programming task, art beside a
# coding task) is a sense claim: a book neighbour carrying it
# belongs to that sense of its seed word, and surfaces only
# when the task itself is in that field or lived context beside
# the task anchors earns it. This is field coherence, not a
# word ban: the same neighbour is welcome in its own field.
GLUE_FIELDS = {"general", "world", "name", "life", "feelings",
               "mind", "people"}

def sense_mismatch(field, task_fields):
    """True when a candidate's field is a specific sense the
    task is not in. No task fields -> no sense to mismatch;
    glue fields never mismatch."""
    return bool(task_fields) and field not in task_fields \
        and field not in GLUE_FIELDS

def is_junk(name, field):
    if field in JUNK_FIELDS or is_meta(name):
        return True
    if not name.replace("-", "").isalpha():
        return True  # chunk artefacts like "finally+letting"
    return (field == "world" and len(name) > 2
            and name not in {"world", "people", "water", "food"})

# Innate/seed fields are grounded by construction. Everything else
# must earn associate status from lived episodes (see
# is_grounded: visits/links alone are circular evidence). A word sensed once (random Wikipedia
# "crete/debut/ending" tagged education, novelty 0.9) is a weak trace,
# not a concept the mind may build ideas on.
# Field inference: a word learned from an agent task used to stay
# "general" forever, so field frames, diversity caps and bisociation
# all collapsed into one bucket (tea/shop/customers = general).
# Two grounded signals, no domain answers: (1) a small everyday
# vocabulary whose field is stable across contexts, (2) label
# propagation -- an unknown word repeatedly keeping company with
# words of one field in the same episode takes that field, the way
# distributional semantics assigns category from context. Inference
# never grounds a word by itself: is_grounded still needs support.
FIELD_LEXICON = {}
for _f, _ws in {
    "business": "shop shops customer customers budget price prices cost "
                "sell selling sold buy buying market markets money income "
                "earn earning rent business trade order orders payment "
                "profit loss salary job jobs work worker workers company "
                "insurance premium premiums claim claims policy policies "
                "bank banks loan loans savings debt credit cash wallet "
                "account accounts card cards fee fees discount discounts delivery "
                "stock stocks supplier suppliers",
    "education": "student students exam exams study studying learn "
                 "learning teach teacher school college class classes "
                 "classroom classrooms library libraries university "
                 "universities lesson lessons homework question "
                 "questions answer answers practice skill skills book "
                 "books reading competition competitions contest contests",
    "nature": "farm farms farmer farmers farming agriculture crop crops "
              "rain water river soil seed seeds plant plants tree trees "
              "field fields irrigation harvest weather season seasons "
              "animal animals snake snakes dog dogs cat cats bird birds "
              "horse horses cow cows goat goats fish fishes",
    "health": "doctor doctors patient patients illness disease pain "
              "medicine hospital health body fever treatment clinic",
    "feelings": "fear scared afraid anxiety anxious happy sad angry "
                "lonely shame proud guilt jealous calm joy love trust "
                "care hope grief joy",
    "life": "home house family families child children food hunger "
            "sleep rest people talk listen morning night safety play life "
                "wedding weddings marriage birthday",
    "mind": "curiosity wonder imagine dream dreams remember memory "
            "think thinking idea ideas mind attention focus wonder "
            "invention inventions innovation innovations concept concepts",
    # Tech/cyber everyday vocabulary: without it a channel/agent
    # or cyber-security task had no task field at all (only the
    # corpus label of whatever node happened to be in the graph
    # window), so sense selection could not tell a cyber
    # neighbour from a tech one. Field markers only -- which
    # sense a task is in is decided by field coherence in
    # task_engine, never by banning a word.
    "tech": "computer computers software code coding program programs "
            "phone phones internet website websites data machine "
            "machines robot robots python javascript programming "
            "agent agents channel channels video videos automation "
            "algorithm algorithms database databases server servers "
            "application applications",
    "cyber": "cybersecurity cyber security hacking hacker hackers "
             "encryption decryption cipher ciphers firewall firewalls "
             "malware phishing password passwords vulnerability "
             "vulnerabilities exploit exploits attacker attackers "
             "attack attacks threat threats authentication "
             "authorization privacy breach breaches",
    "art": "music song songs story stories film films cinema art "
           "painting dance theatre poem poems musician musicians singer "
                "singers artist artists crochet knitting sewing "
                "needlework handicraft craft crafts pottery weaving "
                "embroidery",
    "sport": "sport sports game games player players team teams match "
             "matches score scores race races",
    "science": "science experiment experiments measure measured energy "
               "gravity atom atoms chemical chemicals physics biology",
}.items():
    for _w in _ws.split():
        FIELD_LEXICON.setdefault(_w, _f)

# Adjectives/verbs/function words are not concepts of a field
# ("main" in "main road" headed a tea-shop slate at strength 1.0):
# propagation must not turn "small/low/stop" into business/nature
# associates. (Lexicon words keep their field regardless.)
NON_CONCEPT = set(
    "small empty little big new more less daily free low high good bad "
    "warm cold regular first last next same other another own "
    "stop start increase reduce improve earn grow prevent avoid build "
    "create find keep bring attract help reach return returns get make "
    "makes take give gives use using used want wants need needs try "
    "tastes feels feel felt become becomes happen happens "
    "after before stays stay staying move moves change changes "
    "reaches calms grows deepens steady near together alone "
    "young old fresh distant completely entirely really truly actually "
    "basically probably maybe perhaps often always never sometimes "
    "invent invents invented creates designed "
    "important different available possible certain sure ready able "
    "early late recent current whole single several "
    "many much few every each any some such own other "
    "careful curious asking repairs save saves saved buy sell "
    "honest dishonest kind cruel polite rude proud humble brave "
    "prepare prepares prepared preparing attract attracts attracted "
    "attracting handle handles handled solving solve solves "
    "safe unsafe fewer repeat main wait waits "
    # Deictic time words point at the moment of speaking, they do
    # not name a concept: "tomorrow" slated on a live exam task
    # (it is a noun in WordNet, so the POS gate below cannot catch
    # it) and "today/tonight/yesterday" are the same closed class.
    "today tomorrow yesterday tonight".split())

@lru_cache(maxsize=8192)
def base_forms(word):
    """Morphological bases of a word: farmers->farmer, studies->
    study, classes->class, farming->farm, making->make, scared->
    scare, stopped->stop. Used to recognise one concept wearing
    two inflections, never to merge distinct words (home/hope and
    love/live share no base)."""
    w = word.lower()
    out = {w}
    if len(w) > 4 and w.endswith("ies"):
        out.add(w[:-3] + "y")
    if len(w) > 4 and w.endswith("ied"):
        out.add(w[:-3] + "y")
    if len(w) > 4 and w.endswith(("ses", "xes", "zes", "ches", "shes")):
        out.add(w[:-2])
    if len(w) > 3 and w.endswith("s") \
            and not w.endswith(("ss", "us", "is", "ws")):
        out.add(w[:-1])
    if len(w) > 5 and w.endswith("ing"):
        stem = w[:-3]
        out.update((stem, stem + "e"))
        if len(stem) > 3 and stem[-1] == stem[-2]:
            out.add(stem[:-1])
    if len(w) > 4 and w.endswith("ed"):
        stem = w[:-2]
        out.update((stem, w[:-1]))
        if len(stem) > 3 and stem[-1] == stem[-2]:
            out.add(stem[:-1])
    return frozenset(out)

def same_variant(a, b):
    """One associate, two spellings/inflections: farmer/farmers,
    crop/crops, class/classes, study/studies, farm/farming,
    learn/learning, caffein/caffeine (prefix truncation). The
    slate dedupe used to run only on lit words with a length>=5
    prefix rule, so crop+crops both lit and farmer (lit) +
    farmers (fill) both slated live."""
    a, b = a.lower(), b.lower()
    if a == b or base_forms(a) & base_forms(b):
        return True
    return (min(len(a), len(b)) >= 5
            and abs(len(a) - len(b)) <= 2
            and (a.startswith(b) or b.startswith(a)))

# -ed/-en words that are nouns, not participle adjectives
# ("forbidden/tired/learned" kept surfacing as associates).
_ED_NOUNS = {"garden", "kitchen", "chicken", "speed", "greed",
             "breed", "deed", "need", "seed", "weed", "oxygen",
             "hydrogen", "citizen", "heaven", "eleven", "seven",
             "dozen", "linen", "woollen"}

@lru_cache(maxsize=32768)
def is_context_word(word):
    """PPMI context dimensions: content words, verbs included.
    "return/brings/feels" are how welcome lives beside customers;
    excluding every verb from contexts collapsed slate diversity
    to an identical seed tail (fatigue test). Context is not
    candidacy -- is_concept below decides what may slate.
    Associates/idea material must be concepts, not glue verbs or
    function words ("after/feel/grow/stays" kept surfacing). Lexicon
    words are concepts even when verb-shaped (care, talk, learn).
    Participle adjectives (forbidden, tired) describe, they are not
    things an idea can be built around.

    A declared non-concept stays one even if the field lexicon also
    lists it: "earn" is in both, and lexicon-first precedence made
    it a concept bridge -- shop -> earn -> student put "student"
    atop a tea-shop task and "earn" itself among exam associates,
    because a goal verb keeps company with every domain that wants
    it. The lexicon still gives such words a field; it cannot give
    them concept status back."""
    if word in NON_CONCEPT:
        return False
    # A gerund/participle of a glue verb is still glue: "earning"
    # (lexicon business) and "waiting"/"helping"/"growing" slated
    # live even though earn/wait/help/grow are declared
    # non-concepts. Real activity nominalisations survive because
    # their bases (learn, farm, read) were never declared glue.
    # Third-person -s forms stay concepts: "brings" is a bridge
    # word in lived episodes, and removing it from PPMI contexts
    # stopped welcome lighting for a tea-shop task (fatigue test).
    if word.lower().endswith(("ing", "ed")) \
            and (base_forms(word) - {word.lower()}) & NON_CONCEPT:
        return False
    if word in FIELD_LEXICON:
        return word.replace("-", "").isalpha() and not is_meta(word)
    if len(word) > 4 and word.endswith(("ed", "en")) \
            and word not in _ED_NOUNS:
        return False
    return (word.replace("-", "").isalpha() and not is_meta(word)
            and word not in NON_CONCEPT)

@lru_cache(maxsize=32768)
def is_concept(word):
    """Associate/idea material: a context word that names a thing.
    No noun sense in WordNet = action/state, not a concept:
    "protect" headed a live farm slate and "scared" (lexicon
    feelings) an exam slate, while the noun forms protection/
    fear are the idea material. Hand-listing these one live slate
    at a time never converges (28k verb/adj-only lemmas);
    pos_lexicon carries the whole class. Seed mind-verbs are
    exempt -- learn/listen/imagine/remember/hear are the mind's
    own acts and its innate vocabulary. Inflections inherit:
    protects/protected are protect, learning is learn (exempt)."""
    if not is_context_word(word):
        return False
    bases = base_forms(word)
    if word not in SEED_WORDS and not (bases & SEED_WORDS) \
            and (word in NON_NOUN or (bases - {word}) & NON_NOUN):
        return False
    # An inflected process is not a thing: "wasting" and "coming"
    # slated live beside farm/tea tasks because waste/come carry
    # noun senses in WordNet, so the POS gate above passes the
    # -ing form too. Lexicalised activity nouns (lexicon words
    # like farming/learning/painting, plus meeting/drawing/
    # cooking/housing/opening/beginning/lightning) are real
    # nominalisations and stay; a bare -ing whose base the mind
    # knows as a concept should slate as that base, not process.
    if word.endswith("ing") and word not in FIELD_LEXICON \
            and not (bases & SEED_WORDS) \
            and word not in _ING_NOUNS:
        return False
    # Period adverbs/adjectives describe when, they name nothing:
    # "monthly" and "annual" slated on farm tasks (a monthly
    # magazine / annual plant is a noun sense, but the word the
    # mind met was the period modifier); month/week/year/season
    # themselves are the concepts.
    if word in ("monthly", "weekly", "yearly", "hourly",
                "annual", "annually", "seasonal", "quarterly"):
        return False
    return True

def is_name_only(word):
    """A proper name with no common-noun sense (pos_lexicon
    PROPER_ONLY: utah/texas/london). It may seed and carry
    activation -- a task about India should light its neighbours
    -- but it is never slate material or quoted structure: an
    idea is built around a concept, not a place/person name the
    book happened to link in. Lexicon words (banks, fields --
    surnames that are everyday nouns) and seed words stay
    concepts; turkey/china/march have lowercase senses in
    WordNet and never enter the set."""
    return (word in PROPER_ONLY and word not in FIELD_LEXICON
            and word not in SEED_WORDS)

_ING_NOUNS = {"meeting", "drawing", "cooking", "housing",
              "opening", "beginning", "lightning", "wedding",
              "painting", "writing", "clothing", "suffering",
              "belonging", "morning", "evening", "king", "ring",
              "string", "spring", "thing", "training", "teaching",
              "shopping", "fishing", "camping", "swimming",
              "singing", "dancing", "reading", "studying"}

# Sensed channels with strong provenance keep their field; only the
# weak defaults (general, Wikipedia-style "education") may be
# overridden by lexicon/propagation.
_WEAK_BASE = {"general", "education"}

# Source monitoring: a request ("invent an idea combining rain,
# farmer, musician, wedding") is an instruction, not an observation
# of the world. Words merely listed together by an asker are weak
# evidence they belong together -- repeated related requests still
# accumulate (tea/shop/customers ground over repeats), but one
# ingredient list must not make musician a rain associate, label it
# nature by propagation, or weld farmer--musician edges at lived
# strength. Every learning channel scales request evidence by this.
REQUEST_SOURCES = {"agent-task", "agent-ask"}
REQUEST_WEIGHT = 0.15

def request_weight(words):
    """Evidence weight for one request episode. A coherent problem
    statement (tea shop + customers + budget: one domain) teaches
    the domain at full weight -- that is how an agent's repeated
    work grounds vocabulary. An ingredient list (rain + farmer +
    musician + wedding: many unrelated fields deliberately
    juxtaposed for novelty) teaches almost nothing about which
    words belong together. Coherence = dominant known-field share
    of the episode's fielded words."""
    votes = Counter(f for w in words
                    if (f := FIELD_LEXICON.get(w))
                    and f not in ("general", "world", "name"))
    if sum(votes.values()) < 2:
        return 1.0
    top = votes.most_common(1)[0][1]
    return 1.0 if top / sum(votes.values()) >= 0.6 else REQUEST_WEIGHT

# Ingestion-gate lexicon structures are built ONCE and cached:
# the POS lexicon alone is ~29k words, so rebuilding the union
# set on every is_lexicon_word call cost ~11ms a word and was
# 62% of think_task_fast at corpus scale (seen_episode alone
# re-normalised up to 300 stored episodes through it per task).
# Corpus ingest invalidates the caches (invalidate_lexicon_
# cache) so a newer artifact is recognised without a restart.
_BOOK_LEXICON = None
_LEXICON_WORDS = None
_LEXICON_CACHE = {}

def invalidate_lexicon_cache():
    """Drop cached book/lexicon structures; next use rebuilds.
    Called by corpus ingest, the only event that can change
    what the book knows."""
    global _BOOK_LEXICON, _LEXICON_WORDS
    _BOOK_LEXICON = None
    _LEXICON_WORDS = None
    _LEXICON_CACHE.clear()

def book_lexicon():
    """Concept names in the shipped corpus artifact, as a
    recognition lexicon only: a word the book knows (tea,
    pheromone) is English the mind can place even before corpus
    ingest creates its node, while fnord/blorp/qqq are in no
    lexicon at all. Loaded once; absent artifact -> empty."""
    global _BOOK_LEXICON
    if _BOOK_LEXICON is None:
        try:
            import gzip, json, os
            path = os.path.join(os.path.dirname(
                os.path.abspath(__file__)), "corpus.json.gz")
            with gzip.open(path, "rt", encoding="utf-8") as f:
                _BOOK_LEXICON = frozenset(
                    n[0] for n in json.load(f)["nodes"])
        except Exception:
            _BOOK_LEXICON = frozenset()
    return _BOOK_LEXICON

def _lexicon_words():
    global _LEXICON_WORDS
    if _LEXICON_WORDS is None:
        _LEXICON_WORDS = frozenset(FIELD_LEXICON) | SEED_WORDS \
            | NON_CONCEPT | NON_NOUN | PROPER_ONLY | META_WORDS
    return _LEXICON_WORDS

def is_lexicon_word(word):
    """Word (or a morphological variant) the mind can already
    place: everyday/seed vocabulary, the POS lexicon, or the
    book corpus. Anything else is unknown until taught.
    Memoised per word against the build-once lexicon sets."""
    w = (word or "").lower()
    if not w:
        return False
    hit = _LEXICON_CACHE.get(w)
    if hit is not None:
        return hit
    variants = {w, w + "s"} | set(base_forms(w))
    if "-" in w:
        variants |= set(w.split("-"))
    hit = bool(variants & _lexicon_words()) \
        or bool(variants & book_lexicon())
    if len(_LEXICON_CACHE) < 200000:
        _LEXICON_CACHE[w] = hit
    return hit

def ingestion_gate(text, words, existing=(), proper=(),
                   request=False):
    """Which unknown words this ingestion may NOT learn.

    A question/task asserts nothing about a word it merely
    names: unknown/non-lexicon words in an ask or task must
    not become lived nodes or episode words (live: fnord/
    blorp/qqq/zxqw probed once, then headlined own thoughts
    as lived memory). The one exception is a declarative
    taught fact with known context in the same text ("zorblax
    is a small robot that helps students learn python", or a
    declarative clause inside a task) -- that is teaching, and
    the new word is learned beside the known words anchoring
    it. A proper name in declarative text is a referent, not
    nonsense. Mostly-unknown text (known ratio <= 0.5 with at
    least two unknown words, or nothing known at all) teaches
    nothing at all: no episode, no support inflation for the
    few known words riding along.

    existing: words already grounded (book node, or a word a
    declarative episode taught earlier); a node created by an
    earlier probe does not count -- callers check provenance.
    Returns (blocked:set, teach_nothing:bool, known_ratio)."""
    uniq = list(dict.fromkeys(words or []))
    if not uniq:
        return set(), False, 1.0
    existing, proper = set(existing), set(proper)
    known = {w for w in uniq
             if w in existing or is_lexicon_word(w)}
    unknown = [w for w in uniq if w not in known]
    if not unknown:
        return set(), False, 1.0
    # proper names are real referents for the ratio even when
    # a question may not teach them as lived concepts
    placed = known | (set(unknown) & proper)
    known_ratio = len(placed) / len(uniq)
    taught = set()
    for sent in re.findall(r"[^.!?;\n]+[.!?;]?", text or ""):
        s = sent.strip()
        if not s or s.endswith("?") or _is_question(
                s.lower().rstrip(".!;")):
            continue
        toks = re.findall(r"[a-z][a-z-]*", s.lower())
        if request and toks and toks[0] in NON_CONCEPT:
            continue  # imperative instruction, not a taught fact
        swords = set(words_of(s))
        anchors = swords & placed
        if len(anchors) >= 2 and len(anchors) / max(
                1, len(swords)) >= 0.4:
            taught |= swords & set(unknown)
    blocked = set(unknown) - taught
    if not request:
        blocked -= proper
    teach_nothing = not placed or (
        len(unknown) >= 2 and known_ratio <= 0.5
        and not taught)
    return blocked, teach_nothing, known_ratio

def grounded_existing(store, words):
    """Unknown words already grounded in this store: a book
    node, or a lived node a declarative episode taught. A
    node an earlier ask/task probe created is not grounding
    (its episodes are all requests/questions), so it cannot
    launder itself into known vocabulary by repetition."""
    from generation import asked_episode
    out = set()
    for w in dict.fromkeys(words or []):
        if is_lexicon_word(w):
            continue
        for v in {w, w + "s"} | set(base_forms(w)):
            n = store.node(v)
            if not n or n.get("field") in (
                    "junk", "name", "chunk", "coined"):
                continue
            if n.get("source") in ("conceptnet", "wordnet"):
                out.add(w)
            else:
                try:
                    eps = store.recall(w, limit=8)
                except Exception:
                    eps = []
                if any(w in (e.get("words") or [])
                       and e.get("source") not in REQUEST_SOURCES
                       and not asked_episode(e) for e in eps):
                    out.add(w)
            break
    return out

def pair_compatible(fa, fb):
    """Cross-field pairs inside a request are the asker's
    juxtaposition, not the world's association -- unless a field is
    unknown/general or a universal seed field (life/feelings/mind
    glue beside any domain: trust beside a shop is real)."""
    glue = {"general", "world", "name", "life", "feelings", "mind"}
    return fa == fb or fa in glue or fb in glue

def infer_fields(words, known_fields=None, base_field="general",
                 propagate=True, book_fields=None):
    """word -> field for one episode's words.

    known_fields: fields already stored for these words (non-general
    stored fields are never changed here; add_node enforces that).
    Propagation needs >=2 votes for one field, strictly ahead of any
    rival, so a single stray co-word cannot relabel a concept.

    book_fields: words whose stored field is only a corpus guess
    (ConceptNet/WordNet lexicographer vote: welcome="mind",
    defeat="business") and which the mind has not yet lived twice.
    A guess is a prior, not a fact: the everyday lexicon or a lived
    context vote overrides it, a sensed channel default (news ->
    world) does not, and the guess itself never votes to label
    other words. Once lived twice the field settles as lived."""
    known_fields = known_fields or {}
    book_fields = book_fields or {}
    votes = Counter()
    for w in words:
        f = FIELD_LEXICON.get(w) or (None if w in book_fields
                                     else known_fields.get(w))
        if f and f not in ("general", "world", "name"):
            votes[f] += 1
    propagated = None
    if votes:
        ranked = votes.most_common(2)
        if ranked[0][1] >= 2 and (len(ranked) == 1
                                  or ranked[0][1] > ranked[1][1]):
            propagated = ranked[0][0]
    out = {}
    for w in words:
        stored = known_fields.get(w)
        if w in book_fields:
            if w in FIELD_LEXICON:
                out[w] = FIELD_LEXICON[w]
            elif propagated and propagate and w not in NON_CONCEPT:
                out[w] = propagated
            else:
                out[w] = book_fields[w]
        elif stored and stored not in _WEAK_BASE:
            out[w] = stored
        elif stored in _WEAK_BASE and w in FIELD_LEXICON:
            # Weak sensed default (education/general) stored earlier
            # must not freeze a known everyday word in the wrong
            # field forever (insurance stayed education).
            out[w] = FIELD_LEXICON[w]
        elif stored and stored not in ("general",):
            out[w] = stored
        elif base_field not in _WEAK_BASE:
            out[w] = base_field
        elif w in FIELD_LEXICON:
            out[w] = FIELD_LEXICON[w]
        elif propagated and propagate and w not in NON_CONCEPT:
            out[w] = propagated
        else:
            out[w] = base_field
    return out

SEED_FIELDS = {"life", "feelings", "mind"}
# The innate vocabulary itself (seed.py), not its fields: any word
# later labelled life/feelings/mind by propagation or sensing used
# to inherit seed grounding with zero lived support ("state" filled
# a tea-shop slate as grounded life memory). Grounding by birth
# belongs to these words only; every other word earns it.
SEED_WORDS = {"curiosity", "question", "wonder", "safety", "calm",
              "play", "joy", "love", "care", "trust", "hunger",
              "food", "sleep", "dream", "rest", "people", "talk",
              "listen", "see", "hear", "world", "learn", "remember",
              "imagine"}
# Innate acts, not things: see/hear/listen/talk/play/learn/
# imagine/remember are what the mind DOES. They are exempt from
# the noun gate above (a listening/learning task may build on
# them when the task actually lights them), but as unactivated
# distant fill they are glue -- "see" slated beside a live
# tea-shop task purely for being seed vocabulary with few
# visits, ahead of grounded noun memory. Fill must earn an act
# by activation, the way threat words earn theirs.
SEED_ACTS = {"see", "hear", "listen", "talk", "play", "learn",
             "imagine", "remember"}
def is_grounded(name, field, support=0, visits=0, connections=0,
                lived_support=None, source=None):
    """Associate status is earned from lived episodes, not self-use.

    visits only count how often the mind itself used the word (task
    associates are visited after surfacing), so they are circular
    evidence and no longer ground anything. Links alone are not
    evidence either: one episode gives a word at most two adjacency
    neighbours, and consolidation/REM add links without new living,
    so a link-only node (support 0) stays a weak trace however
    connected it looks. Non-seed words need >=2 episodes, or one
    episode plus integration into >=5 distinct neighbours (more
    contexts than a single episode can supply).

    Book knowledge is not living: corpus ingest raises support to
    2 for every one of 64k words, so support alone grounded
    obscure book leaves ("commissary", degree 5, slated beside a
    tea shop) exactly as if the mind had lived them twice. When
    lived_support is known it decides: a never-lived corpus word
    grounds only as a common, integrated book concept (degree
    >=10: market/crop/classroom), never as a rare leaf; a lived
    word grounds by its episodes as above."""
    if is_junk(name, field):
        return False
    if name in SEED_WORDS:
        return True
    if lived_support is None:
        return support >= 2 or (support >= 1 and connections >= 5)
    # One mention does not convert a corpus leaf into lived
    # memory: its >=5 neighbours are book links, not contexts it
    # lived in (drugstore/cooperative slated live after a single
    # sensed mention). Corpus words need >=2 lived episodes, or
    # common-concept degree below; lived-source words keep the
    # one-episode-plus-integration route.
    if lived_support >= 2 or (lived_support >= 1
                              and connections >= 5
                              and source not in ("conceptnet",
                                                 "wordnet")):
        return True
    # Degree alone is not commonness: corpus ingest links every
    # leaf to ~16 neighbours (bubble/origin both degree 16,
    # lived_support 0, slated atop a live tea-shop task as
    # "common integrated concepts"). A never-lived book word
    # grounds only as everyday vocabulary (market/crop/
    # classroom are in the field lexicon) or as a true hub.
    return (source in ("conceptnet", "wordnet")
            and connections >= 10
            and (name in FIELD_LEXICON or connections >= 28))

def build_ppmi(episodes_words, edges, window=4, top=48):
    """PPMI vectors: word -> {context: ppmi}. Episodes give sentence
    co-occurrence; graph edges add weighted co-occurrence."""
    # Modifier/verb words are never context dimensions: "low" in
    # low-confidence and low-budget made confidence similar to shop.
    # They keep their own vectors over concept contexts (music ->
    # calms still recalls via shared people/rest), they just cannot
    # be the shared context that bridges two domains.
    co = defaultdict(Counter); total = Counter(); pair_total = 0
    for item in episodes_words:
        # (words, weight): request episodes count fractionally
        words, ew = item if isinstance(item, tuple) else (item, 1.0)
        ws = [w for w in words if len(w) > 2 and not is_meta(w)]
        for i, w in enumerate(ws):
            total[w] += ew
            for j in range(max(0, i - window), min(len(ws), i + window + 1)):
                if i != j and ws[j] != w and is_context_word(ws[j]):
                    co[w][ws[j]] += ew; pair_total += ew
    for a, b, wt in edges:
        if is_context_word(b): co[a][b] += wt
        if is_context_word(a): co[b][a] += wt
        total[a] += wt; total[b] += wt; pair_total += 2 * wt
    if not pair_total:
        return {}
    vocab_total = sum(total.values()) or 1
    vectors = {}
    for w, ctxs in co.items():
        vec = {}
        for c, n in ctxs.items():
            pmi = math.log((n * vocab_total) /
                           max(1e-9, total[w] * total[c]))
            if pmi > 0:
                # PMI magnitude is not evidence: one fractional
                # request co-occurrence of two rare words scored
                # higher than fifty lived ones. Scale by count
                # confidence so thin evidence stays thin in the
                # vector, not just in the pair counter.
                vec[c] = round(pmi * n / (n + 1.0), 4)
        if vec:
            vectors[w] = dict(sorted(vec.items(),
                                     key=lambda kv: -kv[1])[:top])
    return vectors

def cosine(a, b):
    if not a or not b:
        return 0.0
    small, big = (a, b) if len(a) < len(b) else (b, a)
    dot = sum(v * big.get(k, 0) for k, v in small.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0

# ---- typed relation extraction from lived text ----
# Direction is the semantics: "A because B" means B causes A, and
# storing A-->B teaches skeletons the arrow backwards (rain cause
# water, sleep cause rest). Extraction is clause-based: find the
# marker, take concept endpoints from the clauses it joins, and
# orient by what the marker means. "like" as a preference verb
# (customers like tea) is not similarity.
_STOP = set("the and for with that this from when what more very much "
            "into over under than then them they their there where "
            "fewer repeat safe unsafe".split())
_REL_VERBS = set(
    "cause causes lead leads result results prevent prevents block "
    "blocks improve improves increase increases reduce reduces build "
    "builds restore restores calm calms help helps make makes create "
    "creates bring brings repair repairs save saves force forces "
    "allow allows enable enables grow grows deepen deepens".split())

def _concepts(clause):
    return [w for w in re.findall(r"[a-z][a-z-]{2,}", clause)
            if w not in _STOP and w not in _REL_VERBS
            and is_concept(w)]

def _first(clause):
    c = _concepts(clause)
    return c[0] if c else None

def _last(clause):
    c = _concepts(clause)
    return c[-1] if c else None

def _head(clause):
    """Head noun of the first noun phrase in a clause: English
    compounds put the head last, so "reduce water waste" acts on
    waste (not water) and "reduces stage fear" on fear (not
    stage). Taking the first concept stored farmers --opposite-->
    water and practice --opposite--> stage, and skeletons then
    taught that false structure. Skip leading modifiers, then
    take the last of the consecutive concept run (max 3)."""
    run = []
    # short words must tokenise too: "in/to/so" are the boundaries
    # that end the noun phrase ("water waste in farming").
    # Clause markers are hard boundaries even before the run
    # starts: "needs repair because rust weakens steel"
    # minted bridge--requires-->rust by skipping the
    # verb-noun object and crossing into the because clause.
    # a comma/semicolon ends the noun phrase's clause:
    # "keeps soil damp, tell me" must not head at tell
    clause = re.split(r"[,;]", clause, maxsplit=1)[0]
    for w in re.findall(r"[a-z][a-z-]*", clause):
        if w in ("because", "since", "when", "if", "without",
                 "but", "while", "although", "so", "then"):
            break
        if w in _STOP or w in _REL_VERBS or not is_concept(w):
            if run:
                break
            continue
        run.append(w)
        if len(run) >= 3:
            break
    return run[-1] if run else None

def _main_target(clause):
    """What a because/when clause explains: the object of the main
    clause's causal verb when it has one ("rain helps crops because
    water..." -> crops, not rain), else its first concept."""
    m = _CAUSAL_VERB.search(clause)
    if m:
        t = _head(clause[m.end():])
        if t:
            return t
    return _first(clause)

_CAUSAL_VERB = re.compile(
    r"\b(causes?|leads to|results in|prevents?|blocks?|improves?|"
    r"increases?|reduces?|builds?|restores?|calms?|helps?|makes?|"
    r"creates?|brings?|repairs?|forces?|allows?|enables?|"
    r"keeps?|maintains?)\b")

_AUX = set("can could should would do does did is are was were "
           "will shall".split())
_WH = set("how what why which who whom whose where when".split())

# Indirect interrogatives assert nothing either (Mahnoor
# F8): "tell me whether the ferry carries freight", "I
# wonder if smoke calms bees", "please explain how the
# gate holds runoff" carry no question mark and no
# inverted auxiliary, yet the embedded clause is asked
# about, not claimed. Request/report frames only -- a
# third-person "the manual explains how pumps work" is a
# plain assertion and must keep extracting. The frame is
# grammatical, not a phrase list: an imperative reporting
# verb (explain/describe/tell/show/clarify/confirm/check/
# determine/investigate/report/state/answer/see/find out)
# at sentence start, an optional addressee (me/us/the
# crew/to the class/for us), then an embedded wh/whether
# clause; an epistemic-unknown frame (curious/unclear/
# unknown/remains/question remains/nobody knows) over a
# whether/how clause; or a sentence-initial whether/how
# clause closed by unknown/unclear/remains. Third-person
# subjects never match the imperative anchor, so "the
# crew checks whether the tank holds water" and "the
# manual explains how pumps work" stay assertions.
_WH_EMB = (r"(?:whether|if|how|what|why|which|who|whom|"
           r"whose|where|when)")
_INDIRECT_Q = re.compile(
    # imperative reporting verb + optional addressee + wh
    r"^(?:please\s+)?(?:explain|describe|tell|show|"
    r"clarify|confirm|check|determine|investigate|report|"
    r"state|answer|see|find\s+out|say|ask)\b"
    r"(?:\s+(?:me|us|them|him|her|everyone|"
    r"the\s+[a-z][a-z-]*|"
    r"(?:to|for|with)\s+(?:me|us|them|him|her|"
    r"the\s+[a-z][a-z-]*)))?"
    r"(?:\s*[:,])?\s+(?:about\s+)?" + _WH_EMB + r"\b"
    # let me/us know + wh
    r"|\blet\s+(?:me|us)\s+know\b[^.!?]*\b" + _WH_EMB + r"\b"
    # first-person wondering / wanting to know / curious
    r"|\b(?:i|we)(?:\s+am|\s+are|'m|'re)?\s+"
    r"(?:wonder|wondering|curious|want\s+to\s+know|"
    r"need\s+to\s+know|would\s+like\s+to\s+know|ask|"
    r"asking)\b[^.!?]*\b" + _WH_EMB + r"\b"
    # aux + you + reporting verb + wh
    r"|\b(?:do|does|did|can|could|would|will)\s+you\s+"
    r"(?:know|tell|explain|say|show|describe|clarify|"
    r"confirm|check|determine|report|state|answer|see|"
    r"find\s+out)\b[^.!?]*\b" + _WH_EMB + r"\b"
    # reported asking/wondering
    r"|\b(?:asked|asks|asking|wondered|wonders|wondering|"
    r"question\s+is)\b[^.!?]*\b" + _WH_EMB + r"\b"
    # epistemic-unknown frame over whether/how/if
    # (curious needs a copula/frame, so "the curious
    # keeper checks whether..." stays an assertion)
    r"|(?:^|\b(?:am|are|is|be|seems?|feels?|was|were)\s+)"
    r"curious\b[^.!?]*\b(?:whether|how|if)\b"
    r"|\b(?:unclear|unknown|uncertain|unresolved|"
    r"question\s+remains|remains\s+(?:unknown|unclear|"
    r"uncertain|unresolved|to\s+be\s+(?:seen|"
    r"determined|decided|known))|"
    r"nobody\s+knows|no\s+one\s+knows|"
    r"not\s+(?:yet\s+)?known)\b[^.!?]*\b"
    r"(?:whether|how|if)\b"
    # sentence-initial whether/how ... unknown/remains
    r"|^(?:whether|how)\b[^.!?]*\b(?:unknown|unclear|"
    r"uncertain|unresolved|remains)\b"
    r"|^(?:whether|if)\b[^.!?]*\bor\s+not\b")

_WH_EMB_SET = {"whether", "if", "how", "what", "why",
               "which", "who", "whom", "whose", "where",
               "when"}
_PARTICLES = {"out", "into", "up", "down", "at",
              "about", "on", "over", "through", "off"}


def _verb_lemma_at(toks, i):
    """Base verb lemma at toks[i], gerund included."""
    if i >= len(toks):
        return None
    t = toks[i]
    if t in VERB_LEMMAS:
        return t
    if t.endswith("ing") and len(t) > 4:
        for cand in (t[:-3], t[:-3] + "e",
                     t[:-4] if len(t) > 5 else ""):
            if cand in VERB_LEMMAS:
                return cand
    return None


def _is_adverb(tok):
    """Generic adverb slot: any -ly adverb plus the
    non-ly discourse adverbs that lead or interrupt an
    imperative (just/simply/next/finally/also...)."""
    return tok in (
        "just", "simply", "next", "finally", "also",
        "first", "now", "then", "again", "still",
        "please", "kindly", "today", "tomorrow",
        "well", "soon", "once", "twice",
        # non-ly discourse lead-ins (Mahnoor F8 r3):
        # meanwhile/afterwards establish how...
        "meanwhile", "afterwards", "afterward",
        "subsequently", "thereafter", "henceforth",
        "forthwith", "beforehand", "instead",
        "otherwise", "anyway", "besides") or (
        tok.endswith("ly") and len(tok) > 3)


def _skip_adverbs(toks, j):
    while j < len(toks) and _is_adverb(toks[j]):
        j += 1
    return j


_ADVERBIAL_PHRASES = (
    ["once", "and", "for", "all"],
    ["first", "and", "foremost"],
    ["last", "but", "not", "least"],
    ["in", "the", "meantime"],
    ["for", "the", "time", "being"],
    ["step", "by", "step"],
    ["bit", "by", "bit"],
    ["point", "by", "point"],
    ["one", "by", "one"])
_PP_PREPS = {"in", "at", "for", "on", "of", "about",
             "with", "into", "over", "through", "by",
             "from", "beyond", "without"}


def _skip_adverbials(toks, j):
    """Adverb slot widened to adverbial phrases: single
    adverbs, fixed phrases (once and for all, in the
    meantime) and prepositional phrases (in detail, at
    great length, in the lab, beyond doubt) sitting
    where an adverb sits -- before the verb or between
    verb and wh clause. A PP is consumed only when a
    wh word, adverb or another PP follows it, so a
    verb's own object phrase is not eaten blindly."""
    for _ in range(4):
        hit = False
        # coordinated / comparative adverbials between
        # verb and wh (Mahnoor F8 r4): clearly and
        # precisely, as precisely as possible, in as
        # much detail as possible
        if j + 2 < len(toks) and _is_adverb(toks[j]) \
                and toks[j + 1] == "and" \
                and _is_adverb(toks[j + 2]):
            j += 3
            continue
        if toks[j:j + 1] == ["as"] and j + 3 < len(toks) \
                and _is_adverb(toks[j + 1]) \
                and toks[j + 2] == "as" and toks[j + 3] in (
                    "possible", "necessary", "feasible",
                    "practicable", "you", "we"):
            j += 4
            if toks[j - 1] in ("you", "we") and j < len(toks) \
                    and toks[j] == "can":
                j += 1
            continue
        for ph in _ADVERBIAL_PHRASES:
            if toks[j:j + len(ph)] == ph:
                j += len(ph)
                hit = True
                break
        if hit:
            continue
        j = _skip_adverbs(toks, j)
        for ph in _ADVERBIAL_PHRASES:
            if toks[j:j + len(ph)] == ph:
                j += len(ph)
                hit = True
                break
        if hit:
            continue
        if j < len(toks) and toks[j] in _PP_PREPS:
            k = j + 1
            if k < len(toks) and toks[k] in (
                    "the", "a", "an", "great", "full",
                    "some", "any"):
                k += 1
            # 1-2 content words, none of them wh/aux/
            # that/pronoun: in detail, at length,
            # in the lab, beyond reasonable doubt
            if k > j + 1 and k < len(toks) \
                    and toks[k] in _WH_EMB_SET:
                # in full how: the det-slot word is
                # itself the PP content
                j = k
                hit = True
            span = 0
            while not hit and k + span < len(toks) \
                    and span < 2 \
                    and toks[k + span] not in (
                        _WH_EMB_SET | _AUX | {
                            "that", "me", "us", "them",
                            "him", "her", "you", "it"}) \
                    and toks[k + span] not in _PP_PREPS:
                span += 1
                nxt = k + span
                if nxt < len(toks) and (
                        toks[nxt] in _WH_EMB_SET
                        or _is_adverb(toks[nxt])
                        or toks[nxt] in _PP_PREPS
                        or _verb_lemma_at(toks, nxt)):
                    j = nxt
                    hit = True
                    break
            if hit:
                continue
        break
    return _skip_adverbs(toks, j)


def _wh_after_verb(toks, i):
    """toks[i] is a verb; optional phrasal particle,
    adverb slot, addressee/PP chunks, idiom shape
    (verb + noun/adj + prep, verb + prep + noun:
    shed light on, make sense of, get clear on, bring
    to light), or infinitive complement (remember/try/
    make sure to + verb), then an embedded wh/whether
    clause -- the grammatical shape of an indirect
    question, whatever the reporting verb is. A
    that-complement never matches."""
    j = _skip_adverbs(toks, i + 1)
    # infinitive complement: (sure) to + verb + wh,
    # or pronoun + verb + wh (ensure you establish how)
    k = j
    if k < len(toks) and toks[k] in ("sure", "certain"):
        k += 1
    if k < len(toks) and toks[k] == "to":
        k = _skip_adverbs(toks, k + 1)
        if _verb_lemma_at(toks, k) and \
                _wh_after_verb(toks, k):
            return True
    if k < len(toks) and toks[k] in (
            "you", "us", "me", "them", "him", "her"):
        k2 = _skip_adverbs(toks, k + 1)
        if _verb_lemma_at(toks, k2) and \
                _wh_after_verb(toks, k2):
            return True
    # manner gerund: begin/start/proceed by|with
    # establishing how... -- the gerund governs the
    # wh clause, the matrix verb only frames it
    if j < len(toks) and toks[j] in ("by", "with") \
            and j + 1 < len(toks) \
            and toks[j + 1].endswith("ing") \
            and _verb_lemma_at(toks, j + 1) \
            and _wh_after_verb(toks, j + 1):
        return True
    if j < len(toks) and toks[j] in _PARTICLES:
        j = _skip_adverbs(toks, j + 1)
        # phrasal manner gerund: start off by
        # verifying how, set about establishing how
        if j < len(toks) and toks[j] in ("by", "with") \
                and j + 1 < len(toks) \
                and toks[j + 1].endswith("ing") \
                and _verb_lemma_at(toks, j + 1) \
                and _wh_after_verb(toks, j + 1):
            return True
        # phrasal infinitive: set out to establish
        # how, go on to verify whether
        if j < len(toks) and toks[j] == "to":
            k2 = _skip_adverbs(toks, j + 1)
            if _verb_lemma_at(toks, k2) and \
                    _wh_after_verb(toks, k2):
                return True
    for _ in range(3):
        j = _skip_adverbs(toks, j)
        if j < len(toks) and toks[j] in (
                "me", "us", "them", "him", "her",
                "everyone"):
            j += 1
        elif j + 1 < len(toks) and toks[j] in (
                "the", "a", "an") and \
                toks[j + 1] not in _WH_EMB_SET:
            j += 2
        elif j + 1 < len(toks) and toks[j] in (
                "for", "to", "with", "on", "into",
                "about", "of"):
            if toks[j + 1] in ("me", "us", "them",
                               "him", "her"):
                j += 2
            elif j + 2 < len(toks) and toks[j + 1] in (
                    "the", "a", "an"):
                j += 3
            elif toks[j] in ("on", "into", "about",
                             "of"):
                j += 1
            else:
                break
        else:
            break
        j = _skip_adverbs(toks, j)
        if j < len(toks) and toks[j] in _PARTICLES:
            j += 1
    j = _skip_adverbs(toks, j)
    if j < len(toks) and toks[j] in _WH_EMB_SET:
        return True
    # adverbial phrase between verb and wh: establish
    # once and for all / in detail / at length how...
    j2 = _skip_adverbials(toks, i + 1)
    if j2 < len(toks) and toks[j2] in _WH_EMB_SET:
        return True
    # idiom shape: verb + 1-2 content words + prep + wh
    # (shed light on how, make sense of how, get clear
    # on how, gain clarity on how), or verb + prep +
    # content word + wh (bring to light how, bring
    # into focus how). Content words are not wh/aux/
    # pronoun/that, so a that-complement assertion
    # ("establish that smoke...") cannot match.
    _preps = {"on", "of", "to", "into", "about",
              "over", "through", "at", "for"}
    _stop = _WH_EMB_SET | _AUX | {
        "that", "me", "us", "them", "him", "her",
        "you", "it", "the", "a", "an"}
    j = _skip_adverbs(toks, i + 1)
    if j < len(toks) and toks[j] in _preps:
        # verb + prep + noun + wh
        if j + 2 < len(toks) and \
                toks[j + 1] not in _stop and \
                toks[j + 2] in _WH_EMB_SET:
            return True
    for span in (1, 2):
        seg = toks[j:j + span]
        if len(seg) < span or any(
                t in _stop or t in _preps for t in seg):
            continue
        k = j + span
        if k < len(toks) and toks[k] in _preps:
            k = _skip_adverbs(toks, k + 1)
            if k < len(toks) and toks[k] in _WH_EMB_SET:
                return True
    # longer idiom: verb + up to four content/prep
    # tokens ending in a prep + wh (get to grips with
    # how, come to terms with why, get stuck into
    # how). No stop word inside, so a that-complement
    # or a subject clause cannot match.
    _preps2 = _preps | {"with", "in", "by", "from",
                        "around"}
    for span in (2, 3, 4):
        seg = toks[j:j + span]
        if len(seg) < span or seg[-1] not in _preps2 \
                or any(t in _stop for t in seg) \
                or all(t in _preps2 for t in seg):
            continue
        k = _skip_adverbs(toks, j + span)
        if k < len(toks) and toks[k] in _WH_EMB_SET:
            return True
    return False


def _indirect_question_grammar(toks):
    """Reporting-verb indirect questions by grammar, not
    verb list: sentence-initial bare verb lemma (any
    verb in the lexicon) governing an embedded wh
    clause, with lead-ins and embedded frames. Subject-
    initial assertions never match: their first token
    is a subject, and a that-complement is not a wh
    clause. Modal frames (the team should X, your job
    is to X, remember/make sure/be sure/try to X) are
    requests about the wh clause, not assertions of
    it, whatever subject fills the frame."""
    # candidate verb positions after each frame shape;
    # a frame only counts if a verb lemma governing a
    # wh clause actually follows it, so subject-initial
    # assertions sharing the opening words fall through
    starts = []
    i0 = _skip_adverbs(toks, 0)
    starts.append(i0)
    starts.append(_skip_adverbials(toks, 0))
    i = i0
    if i + 1 < len(toks) and toks[i] in (
            "before", "after", "by"):
        starts.append(_skip_adverbs(toks, i + 2))
    _frame_nouns = {"job", "task", "role", "duty",
                    "goal", "aim", "objective",
                    "mission", "assignment",
                    "responsibility", "brief"}
    # label prefix: task:/objective:/note to self:/
    # goal:/aim: + verb lemma + wh (colon lost in
    # tokenisation; a third-person verb form after
    # the label is an assertion and never matches)
    if i < len(toks) and toks[i] in (
            _frame_nouns | {"note", "reminder",
                            "question", "instruction",
                            "instructions", "directive",
                            "todo", "action", "step",
                            "prompt", "order", "request"}):
        j = i + 1
        if toks[j:j + 2] in (["to", "self"],
                             ["to", "me"],
                             ["to", "us"]):
            j += 2
        if toks[j:j + 2] in (["is", "to"], ["was", "to"]):
            j += 2
        elif j < len(toks) and toks[j] == "to":
            j += 1
        starts.append(j)
    # possessive frame noun: your/the/our job|task|
    # role|goal|aim|objective (is to) + verb + wh
    if i + 1 < len(toks) and toks[i] in (
            "your", "the", "our", "my", "his", "her",
            "their") and toks[i + 1] in _frame_nouns:
        j = i + 2
        if toks[j:j + 2] in (["is", "to"], ["was", "to"]):
            j += 2
        starts.append(j)
    # copula frame: it is your job/task/role to X,
    # it falls to you to X, it is up to you to X
    if toks[i:i + 2] in (["it", "is"], ["it", "falls"]) \
            or (i < len(toks) and toks[i] == "it's"):
        j = i + (1 if toks[i] == "it's" else 2)
        if j < len(toks) and toks[j] in (
                "your", "the", "our", "my"):
            j += 1
        if j < len(toks) and toks[j] in _frame_nouns:
            j += 1
        elif toks[j:j + 2] in (["up", "to"],
                               ["down", "to"]):
            j += 2
            if j < len(toks) and toks[j] in (
                    "you", "us", "me", "them"):
                j += 1
        elif toks[j:j + 1] == ["to"]:
            j += 1
            if j < len(toks) and toks[j] in (
                    "you", "us", "me", "them"):
                j += 1
        if j < len(toks) and toks[j] == "to":
            j += 1
        starts.append(j)
    # vocative / indefinite subject + imperative lemma
    # (Mahnoor F8 r4): team, establish how...;
    # somebody/everyone establish how... A third-person
    # verb form after the vocative is an assertion and
    # never matches (team establishes how...)
    if i < len(toks) and toks[i] in (
            "team", "folks", "guys", "crew", "class",
            "somebody", "someone", "everybody",
            "everyone", "anybody", "anyone", "all"):
        starts.append(i + 1)
    # next step: / step one: label (digits lost in
    # tokenisation, the label noun remains)
    if toks[i:i + 2] == ["next", "step"] or (
            i < len(toks) and toks[i] == "next"
            and i + 1 < len(toks)
            and toks[i + 1] in ("instruction",
                                "directive", "action")):
        starts.append(i + 2)
    # incumbent / deontic adjective frame: it is
    # incumbent on you to X, it is necessary for you
    # to X (Mahnoor F8 r4)
    if toks[i:i + 2] in (["it", "is"], ["it", "was"]) \
            and i + 2 < len(toks) and toks[i + 2] in (
                "incumbent", "necessary", "essential",
                "vital", "imperative", "obligatory",
                "required", "important"):
        j = i + 3
        if j < len(toks) and toks[j] in ("on", "for"):
            j += 1
        if j < len(toks) and toks[j] in (
                "you", "us", "me", "them", "him", "her"):
            j += 1
        if j < len(toks) and toks[j] == "to":
            j += 1
        starts.append(j)
    # second-person modal frame: you have to / will /
    # shall X, we have to X (Mahnoor F8 r4) -- a
    # directive about the wh clause, not an assertion
    if i < len(toks) and toks[i] in ("you", "we"):
        if toks[i + 1:i + 3] == ["have", "to"]:
            starts.append(i + 3)
        elif i + 1 < len(toks) and toks[i + 1] in (
                "will", "shall", "must", "should"):
            starts.append(i + 2)
    # deontic copula: you are to X, you're to X,
    # we/they are to X, she is to X
    if i + 2 < len(toks) and toks[i] in (
            "you", "we", "they", "he", "she") \
            and toks[i + 1:i + 3] in (
                ["are", "to"], ["is", "to"]):
        starts.append(i + 3)
    if i + 1 < len(toks) and toks[i] in (
            "you're", "we're", "they're", "he's",
            "she's") and toks[i + 1] == "to":
        starts.append(i + 2)
    # let's / let us + verb + wh (contraction counts)
    if i < len(toks) and toks[i] in ("let's", "lets"):
        starts.append(i + 1)
    if toks[i:i + 2] == ["let", "us"]:
        starts.append(i + 2)
    if toks[i:i + 2] == ["is", "to"]:
        starts.append(i + 2)
    elif toks[i:i + 2] in (["you", "should"],
                           ["you", "must"],
                           ["go", "and"]):
        starts.append(i + 2)
    elif toks[i:i + 4] in (["we", "need", "you", "to"],
                           ["i", "need", "you", "to"]):
        starts.append(i + 4)
    elif i < len(toks) and toks[i] == "help":
        j = i + 1
        if j < len(toks) and toks[j] in (
                "us", "me", "them"):
            j += 1
        starts.append(j)
    elif i < len(toks) and toks[i] == "to":
        starts.append(i + 1)
    for i in starts:
        i = _skip_adverbs(toks, i)
        if _verb_lemma_at(toks, i) and _wh_after_verb(
                toks, i):
            return True
    # embedded frames anywhere: want/need/would-like,
    # modal should/must (the team should X), job/task/
    # role/duty is to X, remember/try/make sure/be sure
    # to X, aux + you + verb lemma + wh clause. The
    # scan starts after the trigger's own tokens and
    # skips to/adverb slots before the verb.
    for k in range(len(toks)):
        window = toks[k:k + 4]
        trig_len = 0
        if toks[k] in ("want", "wants", "need",
                       "needs", "remember", "try",
                       "should", "must"):
            trig_len = 1
        elif window[:2] in (["would", "like"],
                            ["make", "sure"],
                            ["be", "sure"],
                            ["make", "certain"],
                            ["be", "certain"]):
            trig_len = 2
        elif len(window) >= 3 and window[0] in (
                "task", "job", "role", "duty", "goal",
                "aim", "objective", "mission",
                "assignment", "responsibility") \
                and window[1:3] == ["is", "to"]:
            trig_len = 3
        elif window[:2] in (["is", "to"], ["are", "to"],
                            ["falls", "to"]):
            # deontic copula anywhere: you are to X,
            # the aim is to X, it falls to you to X
            trig_len = 2
        elif toks[k] in _AUX and k + 1 < len(toks) \
                and toks[k + 1] == "you":
            trig_len = 2
        elif window[:2] in (["you", "have"],
                            ["we", "have"]) \
                and len(window) >= 3 \
                and window[2] == "to":
            trig_len = 3
        elif window[:2] in (["you", "will"],
                            ["you", "shall"],
                            ["we", "will"],
                            ["we", "shall"]):
            trig_len = 2
        elif toks[k] in ("incumbent", "necessary",
                         "essential", "imperative",
                         "obligatory"):
            trig_len = 1
        if not trig_len:
            continue
        j = k + trig_len
        while j < len(toks) and (
                toks[j] in ("to", "you", "on", "for",
                            "us", "me", "them")
                or _is_adverb(toks[j])):
            j += 1
        for cand in (j, _skip_adverbials(toks, j)):
            if _verb_lemma_at(toks, cand) and \
                    _wh_after_verb(toks, cand):
                return True
    # cleft (Mahnoor F8 r4): how smoke calms bees is
    # what you must establish -- the wh clause is the
    # thing to be established, not an assertion; and
    # the reverse what-you-must-establish-is-how form
    for k in range(len(toks) - 4):
        if toks[k:k + 2] == ["is", "what"] and \
                toks[k + 2] in ("you", "we", "i") and \
                toks[k + 3] in ("must", "should",
                                "will", "shall",
                                "need") and any(
                    t in _WH_EMB_SET for t in toks[:k]):
            j = k + 4
            if j < len(toks) and toks[j] == "to":
                j += 1
            if _verb_lemma_at(toks, j):
                return True
    if toks and toks[0] in _WH_EMB_SET \
            and len(toks) >= 4 \
            and toks[-4:-1] == ["is", "to", "be"]:
        return True
    # Defaults inversion (Arham+Ayaan brief 4.1):
    # three-valued proof state. A wh/whether
    # complement is MENTIONED (return True) unless
    # scope PROVES assertion: an indicative governor
    # with an explicit subject, no negation cue /
    # negative quantifier / modal / plug operator /
    # temporal filter scoping over it, and no
    # vocative-imperative structure. Absence of a
    # list match is UNPROVED, never assertion.
    # Closed classes below are complete for their
    # grammatical class: negation cues (not/n't/no/
    # never/none/nobody/nothing/neither/nor/nowhere
    # + negative quantifiers few/little/hardly/
    # scarcely/rarely/seldom/barely), modals,
    # temporal subordinators, plug predicates
    # (say/claim/report/ask/wonder class).
    _wh_positions = [k for k, t in enumerate(toks)
                     if t in _WH_EMB_SET]
    if not _wh_positions:
        return False
    _neg_cues = {"not", "no", "never", "none",
                 "nobody", "nothing", "neither",
                 "nor", "nowhere"}
    _neg_quant = {"few", "little", "hardly",
                  "scarcely", "rarely", "seldom",
                  "barely"}
    _modals = {"must", "should", "ought", "shall",
               "will", "would", "can", "could",
               "may", "might", "better"}
    _plugs = {"ask", "asks", "asked", "wonder",
              "wonders", "wondered", "inquire",
              "inquires", "inquired", "question",
              "questions", "questioned", "say",
              "says", "said", "claim", "claims",
              "claimed", "allege", "alleges",
              "alleged", "report", "reports",
              "reported"}
    _temporal = {"once", "when", "after", "before",
                 "until", "whenever", "while",
                 "whilst"}
    def _has_neg_cue(span):
        return any(t in _neg_cues or t.endswith("n't")
                   for t in span)
    # relative clause wh (which/who/where after a
    # noun, verb following) is not a complement:
    # "the valve which controls flow prevents
    # flooding" asserts. Only complement wh counts.
    _comp = []
    for _k in _wh_positions:
        # temporal/locative adjunct after a complete
        # matrix clause is not a complement of the
        # matrix verb: "pathogens cause fever when
        # they spread" asserts the matrix; "she knows
        # when rain falls" (no object before when)
        # embeds. Verb + noun object before when/
        # where, own subject after it: adjunct.
        if toks[_k] in ("when", "where") and _k > 1:
            _vbefore = [j for j in range(_k)
                        if _verb_lemma_at(toks, j)]
            if _vbefore:
                _lastv = _vbefore[-1]
                _obj = [t for t in toks[_lastv + 1:_k]
                        if t not in ("the", "a", "an",
                                     "me", "us", "you",
                                     "him", "her",
                                     "them", "it")]
                if _obj and _k + 2 < len(toks):
                    continue
        if toks[_k] in ("which", "who", "where") \
                and _k > 0 and _k + 1 < len(toks) \
                and toks[_k - 1] not in _AUX \
                and (base_forms(toks[_k + 1])
                     & VERB_LEMMAS) \
                and not any(_verb_lemma_at(toks, j)
                            for j in range(_k)):
            continue
        _comp.append(_k)
    if not _comp:
        return False
    _wh_idx = _comp[-1]
    if _wh_idx == 0:
        # wh-clause as subject (cleft) or temporal
        # adjunct. Temporal when/where with no
        # second complement asserts its clause
        # ("when rain falls, crops grow").
        if toks[0] in ("when", "where") and \
                len(_comp) == 1:
            return False
        _factive = {"known", "established",
                    "explained", "documented",
                    "clear", "understood", "proven",
                    "settled", "shown"}
        _antifactive = {"doubt", "mystery",
                        "question", "secret",
                        "unknown", "unclear",
                        "unexplained", "unproven",
                        "uncertain", "unresolved"}
        _neg = _has_neg_cue(toks) or "yet" in toks
        # Unproved matrix construction (Mahnoor A): an
        # infinitive-passive or modal/future passive
        # matrix projects the explaining event; it has
        # not occurred, whatever participle fills it
        # (factive or not, still or yet). Construction,
        # not vocabulary, decides.
        _irreg_part = {"known", "shown", "proven",
                       "understood", "given", "taken",
                       "made", "done", "seen",
                       "written", "spoken", "chosen",
                       "broken", "borne", "built",
                       "taught", "caught", "brought",
                       "thought", "found", "held",
                       "kept", "left", "sent", "sold",
                       "told", "won", "lost", "read"}
        def _is_part(_t):
            return _t.endswith(("ed", "en")) or \
                _t in _irreg_part
        for _k in range(len(toks) - 2):
            if toks[_k:_k + 2] == ["to", "be"] and \
                    _is_part(toks[_k + 2]):
                return True
            if toks[_k] in ("will", "shall", "would",
                            "could", "might", "must",
                            "should", "ought") and \
                    toks[_k + 1] == "be" and \
                    _is_part(toks[_k + 2]):
                return True
        # cleft matrix "how P is beyond/without <noun>"
        # asserts P settled, whatever the noun: the
        # preposition scopes over the matrix predicate,
        # not over P. A pronoun/determiner complement
        # ("beyond me", "beyond the gate") is locative
        # or personal, not settledness.
        for _bi, _bt in enumerate(toks):
            if _bt in ("beyond", "without") and \
                    _bi + 1 < len(toks) and toks[_bi + 1] \
                    not in ("me", "us", "you", "him",
                            "her", "them", "the", "a",
                            "an", "this", "that") and \
                    not _has_neg_cue(toks):
                return False
        if any(t in _antifactive for t in toks):
            # anti-factive noun under negation, beyond
            # or without scope asserts settledness
            # ("is not in doubt", "beyond dispute",
            # "without question"); bare positive
            # anti-factive mentions. Scope decides,
            # not the noun's identity.
            if any(t in ("beyond", "without")
                   for t in toks) and not _has_neg_cue(toks):
                return False
            return not _neg or "yet" in toks
        if any(t in _factive for t in toks):
            # Factive proof requires a settled
            # construction: copular/perfect predicate
            # (is/has been/remains <participle>, with
            # only adverbs intervening), never mere
            # token presence under some other frame.
            _settled_aux = {"is", "are", "was", "were",
                            "been", "remains",
                            "remained", "stays"}
            _settled = False
            for _k, _t in enumerate(toks):
                if _t not in _factive:
                    continue
                _j = _k - 1
                while _j >= 0 and toks[_j].endswith("ly") \
                        or (_j >= 0 and toks[_j] in (
                            "still", "already", "well",
                            "long", "now", "widely")):
                    _j -= 1
                if _j >= 0 and toks[_j] in _settled_aux:
                    _settled = True
            if not _settled:
                return True
            return _neg
        # unknown matrix predicate: UNPROVED
        return True
    _before = toks[:_wh_idx]
    # temporal filter frame scoping the governor:
    # once/when/after/before/until/as soon as +
    # subject + governor + wh -- establishing event
    # not proved occurred, complement mentioned.
    # A temporal adjunct after a proved matrix
    # assertion does not scope it.
    if toks and (toks[0] in _temporal
                 or toks[:3] == ["as", "soon", "as"]):
        # a past-tense establishing governor inside
        # the temporal frame proves the event occurred;
        # the complement is presupposed, not merely
        # mentioned ("after the trial she established
        # how..."). Present governor: filter, mention.
        _past = any(
            toks[_k].endswith(("ed", "en"))
            and (base_forms(toks[_k]) & VERB_LEMMAS)
            and _k > 0 and toks[_k - 1] in (
                "she", "he", "they", "we", "it")
            for _k in range(_wh_idx))
        if not _past:
            return True
    # negation / negative-quantifier scope over the
    # governor, correlative not-only and no-doubt
    # excepted by scope (cue scopes over the
    # correlative/doubt, not the complement)
    _scope = [t for t in _before]
    if _scope[:2] == ["not", "only"]:
        _scope = _scope[2:]
    if _scope[:2] == ["no", "doubt"]:
        _scope = _scope[2:]
    if _has_neg_cue(_scope) or any(
            t in _neg_quant for t in _scope):
        return True
    if any(t in _modals for t in _before):
        return True
    # plug class is a property of the governing
    # predicate, not any token ("the report
    # elucidates how..." -- report is the subject)
    if "yet" in _before and "to" in _before:
        return True
    if _before[:2] in (["it", "is"], ["it", "was"]) \
            and ("that" in _before
                 or "for" in _before):
        return True
    if any(t in ("been", "be", "is", "are", "was",
                 "were", "get", "gets", "got")
           for t in _before) and any(
            t.endswith("ing") for t in _before):
        return True
    if any(t in ("supposed", "expected", "meant",
                 "required", "obliged", "tasked",
                 "assigned", "charged", "entrusted")
           for t in _before):
        return True
    # governor: last verb form before the complement
    # whose intervening material is adjunct-shaped
    # (PP/adverb/addressee chunks, any preposition:
    # attachment decides, preposition identity does
    # not). Intervening finite verb or subject
    # pronoun starts a new clause: no governor.
    def _verb_form(k):
        t = toks[k]
        if t in VERB_LEMMAS:
            return t, "bare"
        if t.endswith("ing") and len(t) > 4:
            lem = _verb_lemma_at(toks, k)
            if lem:
                return lem, "gerund"
        for cand in base_forms(t):
            if cand in VERB_LEMMAS and cand != t:
                if t.endswith("ed") or t.endswith("en"):
                    return cand, "participle"
                if t.endswith("s"):
                    return cand, "inflected"
        return None, None
    _np_prev = {"the", "a", "an", "this", "that",
                "these", "those", "my", "our", "your",
                "his", "her", "their", "its", "each",
                "every", "any", "some", "no", "one",
                "two", "three", "four", "five", "six",
                "seven", "eight", "nine", "ten"}
    _preps_all = {"in", "on", "at", "by", "for",
                  "with", "from", "into", "over",
                  "under", "through", "across",
                  "along", "against", "between",
                  "among", "amid", "amongst", "within",
                  "without", "beyond", "behind",
                  "beside", "before", "after", "upon",
                  "onto", "toward", "towards", "about",
                  "around", "off", "out", "per", "via",
                  "given", "despite", "during"}
    def _np_internal(k):
        # a verb-shaped token right after a determiner,
        # numeral, possessive or preposition is a noun
        # phrase head ("the hives", "two seasons",
        # "amid the hives"), never the clause predicate
        return k > 0 and (toks[k - 1] in _np_prev
                          or toks[k - 1] in _preps_all
                          or toks[k - 1].isdigit())
    _gov = None
    for k in range(_wh_idx - 1, -1, -1):
        _lem, _form = _verb_form(k)
        if not _lem or _np_internal(k):
            continue
        _mid = toks[k + 1:_wh_idx]
        if len(_mid) > 7:
            continue
        if any(_verb_form(k + 1 + i)[0]
               and not _np_internal(k + 1 + i)
               and toks[k + 1 + i] not in (
                   "out", "up", "on", "off", "in")
               for i in range(len(_mid))):
            continue
        if any(t in ("she", "he", "they", "we",
                     "you", "it") for t in _mid):
            continue
        _gov = (k, _lem, _form)
        break
    if _gov is None:
        return True  # UNPROVED: no governor proved
    _gk, _glem, _gform = _gov
    if _glem in _plugs or toks[_gk] in _plugs:
        return True
    if _gform == "gerund":
        return True
    # Proof of assertion (defaults inversion): the
    # embedding governor must be a KNOWN assertion-
    # transparent predicate -- factive hole (know /
    # realise / discover / regret / notice /
    # understand), achievement of settled knowledge
    # (establish / prove / confirm / determine), or
    # exposition of settled content (explain /
    # describe / show / clarify / state / document /
    # record / answer / see / check / investigate /
    # tell). An UNKNOWN governor is UNPROVED and
    # defaults to mention, whatever its subject or
    # inflection: debate/guess/ponder-class verbs
    # (open class, never list-decided) cannot mint.
    _assertive = {"know", "realise", "realize",
                  "discover", "regret", "notice",
                  "understand", "establish", "prove",
                  "confirm", "determine", "explain",
                  "describe", "show", "clarify",
                  "state", "document", "record",
                  "answer", "see", "check",
                  "investigate", "tell", "find"}
    if _glem not in _assertive:
        # epistemic-unknown framing is a question,
        # not mere mention: "the question remains
        # how...", "it remains unclear how..."
        if any(t in ("question", "mystery",
                     "unknown", "unclear", "remains",
                     "remain", "curious")
               for t in _before):
            return True
        # unknown governor: complement is MENTIONED
        # (unproved assertion), but a declarative
        # subject+governor clause is not thereby a
        # question -- mention and interrogative mood
        # are different verdicts
        return "mention"
    # Temporal/adjunct scope, structurally: material
    # before a pronoun subject that is not a mere
    # adverb is an adjunct frame ("by the time she
    # establishes...", "the moment she...", "as
    # she...", "insofar as she...") -- a filter whose
    # establishing event is not proved to have
    # occurred under a present-tense governor, so the
    # complement is mentioned. A past participle
    # governor proves the event occurred and the
    # adjunct merely locates it in time.
    if _gform != "participle":
        for _pi in range(1, _gk):
            if toks[_pi] in ("she", "he", "they", "we",
                             "it", "you") and any(
                    t not in _AUX
                    for t in toks[:_pi]):
                # any adjunct material before the
                # pronoun subject -- adverb included --
                # is a frame scoping the governor
                # (immediately/directly she establishes
                # = as-soon-as subordinate in one
                # reading); assertion is unproved and
                # defaults to mention. Subject-first
                # order (she immediately establishes)
                # proves assertion. Named tradeoff:
                # clearly-she-establishes mentions.
                return True
        # sentence-initial subordinator frame over a
        # present governor is a filter, not assertion
        if toks and toks[0] in (
                "as", "if", "unless", "lest", "provided",
                "providing", "although", "though",
                "whereas", "since", "because") and \
                _gk > 1:
            return True
    # imperative marker over a bare governor
    if _gform == "bare" and "please" in _before:
        return True
    # subject NP: tokens before the governor, minus
    # auxiliaries/adverbs; assertion needs an
    # explicit subject in subject position
    _subj_span = [t for t in toks[:_gk]
                  if t not in _AUX
                  and not _is_adverb(t)
                  and t not in ("has", "have", "had",
                                "been", "be")]
    if not _subj_span:
        return True  # imperative / subjectless
    if _gform in ("inflected", "participle"):
        # indicative governor + explicit subject +
        # no scope blocker above = PROVED assertion.
        # Participle needs perfect auxiliary.
        if _gform == "participle" and any(
                t in ("is", "are", "was", "were",
                      "be", "been", "get", "gets",
                      "got") for t in toks[:_gk]) \
                and not any(
                t in ("has", "have", "had")
                for t in toks[:_gk]):
            return True  # passive, not past tense
        return False
    # bare lemma governor: assertion only with
    # proved indicative subject agreement --
    # pronoun they/we, determiner-led plural NP,
    # or bare single-token plural subject. A
    # modified bare plural NP (fellow/dear/
    # experienced growers) is vocative-ambiguous:
    # UNPROVED, mentioned. you/all subjects are
    # address, not assertion.
    _subj = _subj_span[-1]
    if _subj in ("they", "we"):
        return False
    # vocative scope, structurally: a bare plural
    # subject under a first/second-person possessive
    # ("my friends establish...") or after a leading
    # discourse adverb ("now friends establish...")
    # is address-ambiguous -- imperative vocative and
    # indicative subject share the surface, so
    # assertion is UNPROVED and defaults to mention.
    # Third-person/demonstrative determiners and a
    # subject-first bare plural prove indicative.
    if _subj_span and _subj_span[0] in (
            "my", "our", "your"):
        return True
    if toks and _is_adverb(toks[0]) and \
            len(_subj_span) == 1:
        return True
    if _subj in ("you", "all", "everyone",
                 "everybody", "someone", "somebody",
                 "anyone", "anybody"):
        return True
    _det = {"the", "a", "an", "this", "that",
            "these", "those", "my", "our", "your",
            "his", "her", "their", "its", "each",
            "every", "any", "some", "no"}
    if _subj.endswith("s") and _subj not in (
            "this", "its", "all"):
        if len(_subj_span) == 1:
            return False
        if _subj_span[0] in _det:
            return False
        return True
    return True


def _is_question(s):
    """Interrogative mood asserts nothing: "how can a farmer
    protect crops when rain is uncertain?" stored rain --cause-->
    farmer, and "build confidence when exams are near" stored
    exams --cause--> confidence -- the when-clause of a question
    is framing, not a causal claim, yet skeletons quoted both as
    lived arrows. A declarative sentence in the same text still
    asserts ("customers left because prices rose. How...?"), and
    a when-conditional with a plain subject still claims a
    mechanism ("when rain falls, crops grow"). Indirect forms
    ("tell me whether...", "I wonder if...", "please explain
    how...") are questions too, question mark or not."""
    s = str(s or "").strip().lower()
    toks = re.findall(r"[a-z']+", s)
    if not toks:
        return False
    if _INDIRECT_Q.search(s):
        return True
    if _indirect_question_grammar(toks):
        return True
    # raw label forms whose colon/number tokenisation
    # drops (Mahnoor F8 r4): any short label + colon,
    # a numbered item, step N:, or a vocative name +
    # comma, followed by an imperative verb lemma
    # governing a wh clause. A third-person verb after
    # the label (step 1 lists how...) is an assertion.
    _lab = re.match(
        r"\s*(?:\d+\s*[.)]\s*|"
        r"(?:[a-z][a-z-]*\s+){0,2}[a-z][a-z-]*"
        r"(?:\s+\d+)?\s*:\s*|"
        r"step\s+\d+\s+|"
        r"[a-z][a-z-]*\s*,\s*)"
        r"(?:please\s+)?(.+)$", s)
    if _lab:
        _rest = re.findall(r"[a-z']+", _lab.group(1))
        _r0 = _skip_adverbs(_rest, 0)
        if _verb_lemma_at(_rest, _r0) and \
                _wh_after_verb(_rest, _r0):
            return True
    if toks[0] in _AUX:
        return True
    if toks[0] in _WH and (
            len(toks) > 1 and toks[1] in _AUX | {"to"}
            or any(t in _AUX for t in toks[1:4])):
        return True
    return False

def is_question_text(text):
    """Whole-text question check for provenance hygiene
    (correction supersession): a text whose sentences are
    all interrogative -- direct, indirect, or marked --
    asserts no belief a correction could supersede. A
    declarative sentence beside a question still asserts,
    so mixed text is not a question."""
    raw = str(text or "").strip()
    if not raw:
        return False
    sents = [s.strip() for s in
             re.findall(r"[^.!?\n]+[.!?]?", raw)
             if s.strip(" .!?")]
    if not sents:
        return False
    def _q(sent):
        if sent.endswith("?"):
            return True
        _t = re.findall(r"[a-z']+", sent.lower())
        if _indirect_question_grammar(_t) == "mention":
            return False
        return _is_question(sent.rstrip(".!"))
    return all(_q(s) for s in sents)

def extract_relations(text, from_request=False):
    """Return [(a, rel, b, evidence)] from lived text, arrows
    oriented as the sentence orients them. Question sentences
    contribute no arrows: asking about a condition is not
    evidence the condition causes anything. Inside a request,
    a when/if clause is problem framing around a desired
    outcome ("build confidence when exams are near" stored
    exams --cause--> confidence), not an asserted mechanism;
    because/since and causal verbs in a request do assert, so
    only the conditional markers are dropped there."""
    out, seen = [], set()
    def add(a, rel, b):
        if a and b and a != b and (a, rel, b) not in seen:
            seen.add((a, rel, b))
            out.append((a, rel, b, (text or "")[:200]))
    for sent in re.findall(r"[^.!?;\n]+[.!?;]?",
                           (text or "").lower()):
        s = sent.strip().rstrip(".!;").strip()
        if not s or sent.strip().endswith("?"):
            continue
        if _is_question(s):
            # assertion is per-proposition: an
            # independent declarative clause beside a
            # wh clause still mints, on either side of
            # it (customers stopped coming because
            # prices rose, how do I win them back --
            # the because clause asserts, the question
            # mints nothing)
            _mixed = re.split(
                r",\s*(?:and\s+|but\s+)?|;\s*",
                s)
            _decl = [c.strip() for c in _mixed
                     if c and c.strip()
                     and not _is_question(c.strip())]
            if not _decl:
                continue
            s = ", ".join(_decl)
        # hypothetical / conditional / desired statements
        # mint NO relations (Mahnoor fix 6 + re-audit 6):
        # mood, not the wished-for noun, decides -- "wish
        # for a cellar that prevents mould", "hope to build
        # a beacon that holds a lamp", "want a hoop that
        # holds staves", "unless the sluice prevents
        # flooding" are wishes/conditions whatever concrete
        # object they name, not lived structure. The guard
        # is clause-scoped so soft factual assertions are
        # not killed with them: a because/since reason, a
        # though/although concession, an independent
        # ", and/but" clause, or a plain clause before the
        # desired one still asserts ("smoke calms bees,
        # though beekeepers want a hive that prevents
        # stings"; "want calm bees, and smoke calms bees").
        # A conditional's main clause is contingent, so it
        # drops with its condition. Noun uses stay factual:
        # "hope helps patients", "the council provided a
        # tank that holds water", "the bridge needs repair"
        # and "farmers need rain" (a stated precondition,
        # not a wished-for object) all still extract; only
        # need + indefinite object + function clause
        # ("need a channel that carries water") is desire.
        if re.search(r"\b(?:hypothetically|suppose|"
                     r"supposing|imagine|imagining|"
                     r"would|could|might)\b", s):
            continue
        _cond = re.compile(
            r"\b(?:unless|if|whether|in case|only if|"
            r"even if|as long as|on condition that|"
            r"in the event that|assuming|provided that|"
            r"providing that)\b"
            r"|^\s*(?:provided|providing|were|had)\b[^,]*,"
            r"|,\s*(?:provided|providing)\b")
        _desire = re.compile(
            r"\bwant(?:s|ed|ing)?\b"
            r"|\b(?:wish|wishes|wished|hope|hopes|hoped)\s+"
            r"(?:for|to|that|upon|the|a|an|it|they|we|he|"
            r"she|you|there)\b"
            r"|\b(?:wishing|hoping)\b"
            r"|\bdesired\b"
            r"|\bdesir(?:e|es|ing)\s+(?:a|an|the|to|that|for)\b"
            r"|\b(?:long|longs|longed|longing|yearn|yearns|"
            r"yearned)\s+for\b"
            r"|\bcrav(?:e|es|ed|ing)\b"
            r"|\bdream(?:s|ed|ing)?\s+(?:of|about)\b"
            r"|\bseek(?:s|ing)?\b|\bsought\b"
            r"|\baim(?:s|ed|ing)?\s+(?:to|for)\b"
            r"|\bintend(?:s|ed|ing)?\s+to\b"
            r"|\bplan(?:s|ned|ning)?\s+to\b"
            r"|\b(?:looking|searching|hunting)\s+for\b"
            r"|\bneed(?:s|ed)?\s+an?\s+\w+(?:\s+\w+)?\s+"
            r"(?:that|which|to)\b"
            r"|\bneed(?:s|ed)?\s+to\b"
            r"|\bin need of\s+an?\b"
            r"|\b(?:wish|hope|desire|dream|aim|goal)\s+"
            r"(?:is|was)\b"
            r"|\b(?:hopefully|ideally)\b")
        _whether_only = bool(
            _cond.search(s)) and not re.search(
            r"\b(?:unless|if|in case|only if|"
            r"even if|as long as|assuming|"
            r"provided|providing)\b", s)
        if (_cond.search(s) and not _whether_only) \
                or _desire.search(s):
            _has_cond = bool(_cond.search(s))
            _parts = re.split(
                r"(,?\s*\b(?:because|since|though|although|"
                r"whereas|while)\b|,\s*(?:and|but)\b)", s)
            _kept = []
            for _i in range(0, len(_parts), 2):
                _seg = _parts[_i].strip(" ,")
                _delim = _parts[_i - 1] if _i else ""
                if not _seg or _cond.search(_seg) \
                        or _desire.search(_seg):
                    continue
                _kind = re.search(
                    r"\b(because|since|though|although|"
                    r"whereas|while|and|but)\b", _delim)
                _kind = _kind.group(1) if _kind else ""
                if _kind in ("because", "since", "though",
                             "although", "whereas"):
                    _kept.append(_seg)
                elif _has_cond:
                    continue  # contingent main clause
                elif _kind in ("and", "but", "while"):
                    # an indefinite noun phrase after ", and"
                    # is still part of the wished-for list,
                    # not an independent assertion
                    if not re.match(r"(?:a|an|that|which|to)\b",
                                    _seg):
                        _kept.append(_seg)
                elif _i == 0:
                    _kept.append(_seg)
            s = ", ".join(_kept)
            if not s:
                continue
        # leading subordinate clause: "because/when/if/without B, A"
        m = re.match(r"(because|since|when|if|without|thanks to|"
                     r"due to)\b(.+?),(.+)$", s)
        if m:
            if m.group(1) != "if" and not (
                    from_request
                    and m.group(1) in ("when", "if")):
                add(_first(m.group(2)), "cause",
                    _main_target(m.group(3)))
            s = m.group(3)  # main clause may carry more markers
        # "A because/since/when B": B is the cause/condition.
        # An if-clause is conditional, not causal: it mints
        # nothing (the main clause may still assert its own
        # stated verbs below, outside the if span).
        m = re.search(r"\b(because|since|when)\b", s)
        if m and not (from_request
                      and m.group(1) in ("when", "if")):
            add(_first(s[m.end():]), "cause", _main_target(s[:m.start()]))
        # "A therefore/so B": A is the cause
        m = re.search(r"\b(?:therefore|thus|hence|so that|so)\b", s)
        if m and _concepts(s[:m.start()]):
            add(_first(s[:m.start()]), "cause", _first(s[m.end():]))
        # causal verbs: subject (last concept before) -> object
        for m in _CAUSAL_VERB.finditer(s):
            if re.search(r"\b(?:not|never|n't|no longer|"
                         r"cannot|can't)\b\s*(?:\w+\s+)?$",
                         s[max(0, m.start() - 24):m.start()]):
                continue
            # Infinitive = desired outcome, not an asserted
            # mechanism: "give one concrete idea to reduce
            # missed appointments" minted idea --opposite-->
            # appointments, labelled asker-stated, from the
            # instruction frame alone. Co-occurrence inside a
            # request is not a stated relation.
            if re.search(r"\bto\s*$", s[:m.start()]):
                continue
            subject = _last(s[:m.start()])
            verb = m.group(1).split()[0]
            # Agreement: a base-form verb after a singular subject
            # is not a verb there -- it is an adjective/noun in
            # keyword soup ("low confidence calm practice" stored
            # confidence --cause--> practice, because "calm" is in
            # the causal list for "music calms fear"). A real base
            # form needs a plural subject ("farmers reduce waste",
            # "people build trust"); a singular subject would take
            # the -s form. -s forms are kept regardless: subject
            # detection is approximate ("studying in short sessions
            # prevents boredom" -- the subject is the gerund).
            if subject and not verb.endswith("s"):
                plural = subject in ("people", "children", "men",
                                     "women") or (
                    subject.endswith("s")
                    and not subject.endswith(("ss", "us", "is")))
                if not plural:
                    continue
            # prevent/block/reduce is negative causation: storing it
            # as cause teaches "stage fear so curiosity follows"
            rel = ("opposite" if m.group(1).startswith(
                ("prevent", "block", "reduce")) else "cause")
            add(subject, rel, _head(s[m.end():]))
        # similarity, not preference: copula/comma like, similar to,
        # same as, or bare like with a full clause before it
        m = re.search(r"\b(?:similar to|same as)\b", s) or \
            re.search(r"\b(?:is|are|was|were|feels|looks|acts|seems)"
                      r"\s+like\b", s) or \
            re.search(r",\s*like\b", s)
        if m:
            add(_last(s[:m.start()]), "similar", _first(s[m.end():]))
        else:
            m = re.search(r"\blike\b", s)
            if m and len(_concepts(s[:m.start()])) >= 2:
                add(_last(s[:m.start()]), "similar",
                    _first(s[m.end():]))
        # opposition: first concept of the clause vs what follows
        m = re.search(r"\b(?:but|unlike|instead of|rather than)\b", s)
        if m:
            add(_first(s[:m.start()]), "opposite",
                _first(s[m.end():]))
        # part/whole: head noun is last concept of the noun phrase
        m = re.search(r"\b(?:part of|inside|within)\b", s)
        if m:
            tail = " ".join(s[m.end():].split()[:4])
            add(_last(s[:m.start()]), "part", _last(tail))
        # property/class: "X is a tool", "X has Y",
        # "X are stretchy/transparent/heavy" -- copula
        # adjectives are stated properties of the object,
        # the ingredients a creative task is seeded with
        m = re.search(r"\b(?:is an?|has|have)\b", s)
        if m:
            add(_last(s[:m.start()]), "property",
                _first(s[m.end():]))
        m = re.search(
            r"\b(?:is|are|was|were)\s+(?:very\s+|so\s+)?"
            r"([a-z][a-z-]{3,})\b", s)
        # physical property words only: "exams are near"
        # and "rent is high" are framing, not properties
        # of an object a creative task can use
        _prop = m.group(1) if m else ""
        if _prop and (_prop in (
                "transparent", "opaque", "heavy", "light",
                "rough", "smooth", "sticky", "flexible",
                "rigid", "porous", "waterproof", "airtight",
                "sharp", "blunt", "soft", "hard", "brittle",
                "elastic", "magnetic", "hollow", "solid",
                "stretchy", "absorbent", "reflective",
                "conductive", "insulating", "flammable",
                "edible", "toxic", "fragile", "durable")
                or _prop.endswith((
                    "ous", "ful", "less", "ive", "able",
                    "ible", "icky", "etchy"))):
            add(_last(s[:m.start()]), "property", _prop)
        # typed mechanism relations (Zoya, mechanism
        # retrieval): a source pool of connected structure
        # needs more than cause/opposite -- precondition
        # (requires), function (used-for), containment
        # (holds/stores), flow (feeds), transformation
        # (turns into) and protection (protects Y from Z)
        # are stated relations with named arguments, kept
        # with their evidence sentence as provenance. A
        # negated verb asserts the opposite and mints
        # nothing here.
        def _negated_before(pos):
            before = s[max(0, pos - 24):pos]
            return bool(re.search(
                r"\b(?:not|never|no longer|n't|cannot|can't|can not)\b\s*"
                r"(?:\w+\s+)?$", before))
        for pat, rel in (
                (r"\b(?:requires|require|needs|need)\b",
                 "requires"),
                (r"\b(?:holds|hold|stores|store|contains|"
                 r"contain|carries|carry)\b", "has"),
                (r"\b(?:feeds|feed|flows into|flow into)\b",
                 "feeds"),
                (r"\b(?:signals|signal|warns|warn|"
                 r"attracts|attract)\b", "cause"),
                (r"\b(?:repels|repel)\b", "opposite"),
                (r"\b(?:turns into|turn into|becomes|"
                 r"become|converts into|convert into)\b",
                 "transforms")):
            for m in re.finditer(pat, s):
                if _negated_before(m.start()):
                    continue
                # infinitive desired outcome, not asserted
                if re.search(r"\bto\s*$", s[:m.start()]):
                    continue
                _obj = _head(s[m.end():])
                if _obj is None and rel == "requires":
                    # "bridge needs repair because...": the
                    # object is a verb-noun the concept
                    # filter drops; take the stated word
                    # itself, never a noun from the next
                    # clause
                    _w = re.match(
                        r"\s*(?:the\s+|a\s+|an\s+)?"
                        r"([a-z][a-z-]{2,})\b",
                        s[m.end():])
                    if _w and _w.group(1) not in (
                            "because", "since", "when",
                            "without", "more", "less"):
                        _obj = _w.group(1)
                add(_last(s[:m.start()]), rel, _obj)
        m = re.search(r"\bused for\b", s)
        if m and not _negated_before(m.start()):
            add(_last(s[:m.start()]), "used-for",
                _head(s[m.end():]))
        # affordance verbs stated in property givens:
        # resisting is prevention, absorbing/gripping is
        # containment -- without these, seeded property
        # systems extract no typed structure at all
        for pat, rel in (
                (r"\b(?:resists|resist|repels|repel)\b",
                 "prevents"),
                (r"\b(?:absorbs|absorb|soaks|soak|grips|"
                 r"grip|seals|seal)\b", "has")):
            for m in re.finditer(pat, s):
                if _negated_before(m.start()):
                    continue
                if re.search(r"\bto\s*$", s[:m.start()]):
                    continue
                add(_last(s[:m.start()]), rel,
                    _head(s[m.end():]))
        m = re.search(r"\bprotects?\b(.+?)\bfrom\b(.+)$", s)
        if m and not _negated_before(m.start()):
            # protection is prevention of the threat. The
            # protected thing is the beneficiary, NOT an
            # effect: minting protector--cause-->protected
            # ("guard cause residents") teaches a false
            # arrow. Beneficiary rides in evidence only.
            add(_last(s[:m.start()]), "prevents",
                _head(m.group(2)))
    return out[:10]

def detect_correction(text):
    """A stated correction superseding an earlier belief.

    Returns {assertion, negated} or None. Only explicit
    correction language counts -- a plain new fact that
    merely disagrees is a contradiction to keep both sides
    of, not a supersession. The assertion is the corrected
    claim in the speaker's own words (marker stripped); the
    negated fragment, when stated, names what it replaces.
    """
    raw = " ".join(str(text or "").split()).strip()
    if not raw or raw.endswith("?"):
        return None
    low = raw.lower()
    assertion = None
    m = re.match(r"correction\s*[:,\-]\s*(.+)$", low)
    if m:
        assertion = m.group(1)
    if assertion is None:
        # label construction (round5 cycle3): a label
        # word + colon/dash whose morphology derives to
        # a revision stem marks supersession, whatever
        # the inflection -- nominalisation (amendment:,
        # retraction:, revision:), participle (revised:,
        # amended:, retracted:, corrected:, adjusted -),
        # bare revision verb (update:), Latin -tum/-dum
        # and its -a plural (erratum:, errata:,
        # corrigenda:), or re- + content-verb participle/
        # nominalisation (reworded:, rephrased -,
        # redrafted:, reissued:). The derivation is
        # morphological: suffix stripping (-ed/-en/-ing/
        # -ment/-ion/-a) to a revision-class stem, not a
        # list of label spellings. A nominalisation of
        # any other verb counts only when the assertion
        # itself carries a supersession marker, so
        # note:/question:/warning:/reminder: labels stay
        # ordinary.
        m = re.match(r"([a-z]{3,})\s*[:\-]\s*(.+)$", low)
        if m:
            label, rest = m.group(1), m.group(2)
            revision = {
                "correct", "amend", "retract", "revise",
                "alter", "modify", "update", "change",
                "replace", "withdraw", "supersede",
                "override", "rectify", "emend", "adjust",
                "repeal", "revoke", "annul", "rescind",
                "abridge", "annotate", "append"}
            derived = set()
            for suf in ("ication", "ation", "ition",
                        "tion", "sion", "ion", "ment",
                        "ance", "ence", "ure", "tum",
                        "dum", "al", "ing", "ed", "en",
                        "a"):
                if label.endswith(suf) and \
                        len(label) - len(suf) >= 3:
                    stem = label[:-len(suf)]
                    derived |= {stem, stem + "e",
                                stem + "y"}
                    if len(stem) > 3 and \
                            stem[-1] == stem[-2]:
                        derived.add(stem[:-1])
            if label.endswith("n") and len(label) >= 6:
                derived.add(label[:-1])  # withdrawn
            nominalised = bool(derived & VERB_LEMMAS) or \
                label.endswith(("tum", "dum"))
            supersession = bool(re.search(
                r"\b(?:wrong|incorrect|false|not|"
                r"no longer|instead|actually|replaces|"
                r"supersedes)\b", rest))
            # Latin -a plural of a -tum/-dum stem
            latin_plural = label.endswith("a") and \
                len(label) >= 6 and \
                (label[:-1] + "um").endswith(
                    ("tum", "dum"))
            # re- + content-verb stem + revision suffix
            re_content = False
            if label.startswith("re") and \
                    len(label) >= 7:
                content = {
                    "word", "phrase", "draft", "issue",
                    "print", "write", "type", "draw",
                    "plan", "schedule", "book", "name",
                    "title", "state", "formulate",
                    "publish", "release", "version"}
                re_derived = set()
                for stem in derived:
                    if stem.startswith("re"):
                        re_derived |= {
                            stem[2:], stem[2:] + "e"}
                re_content = bool(re_derived & content)
            if label in revision or \
                    derived & revision or \
                    label.endswith(("tum", "dum")) or \
                    latin_plural or re_content or \
                    (nominalised and supersession):
                assertion = rest
    if assertion is None:
        m = re.search(
            r"\b(?:that|this|it)\s+(?:was|is)\s+"
            r"(?:wrong|incorrect|false)\b[\s,;:.\-]*(.+)$",
            low)
        if m:
            assertion = m.group(1)
    if assertion is None:
        m = re.search(
            r"\bi\s+was\s+wrong\b[\s,;:.\-]*(.+)$", low)
        if m:
            assertion = m.group(1)
    if assertion is None:
        m = re.search(r"\bactually[\s,]+(.+?)\s+instead\b",
                      low)
        if m:
            assertion = m.group(1)
    negated = ""
    if assertion is None:
        # "the capital is not Northgate, it is Southfield":
        # reconstruct the corrected claim from its subject
        m = re.match(
            r"(.+?)\s+is\s+not\s+([^,;.]+)[,;]\s*"
            r"(?:it\s+is|it's|its)\s+(.+)$", low)
        if m:
            assertion = f"{m.group(1)} is {m.group(3)}"
            negated = m.group(2).strip()
    if not assertion:
        return None
    # nested marker inside the assertion ("correction: that
    # was wrong, X") strips to the claim itself
    assertion = re.sub(
        r"^(?:that|this|it)\s+(?:was|is)\s+"
        r"(?:wrong|incorrect|false)\b[\s,;:.\-]*",
        "", assertion).strip(" .")
    if len(assertion.split()) < 3:
        return None
    if not negated:
        m = re.search(r"\bnot\s+([^,;.]+)", assertion)
        if m:
            negated = m.group(1).strip()
        else:
            m = re.search(r"\binstead\s+of\s+([^,;.]+)",
                          assertion)
            if m:
                negated = m.group(1).strip()
    return {"assertion": assertion, "negated": negated}


# ---- phrase concepts: modifier+head units and negations ----
# Single words lose the unit the sentence actually built: "happy
# students" and "sad students" light the same node, "protects
# crops" is two loose words, and "not fear but trust" must yield
# an opposite pair, never a broken token node like "not". Pure
# function of the text: no DB, no state.
_PLAIN_ADJECTIVES = set(
    "small big large little young old new good bad free safe unsafe "
    "regular main warm cold kind brave honest proud strong weak "
    "fresh shy daily early late ready sure certain able possible "
    "available important different whole single recent current "
    "deep high low full empty open quiet loud soft hard bright "
    "dark clean dirty rich poor busy calm sad glad sick afraid "
    "sorry wet hot cool fast slow quick shallow narrow wide "
    "thick thin tall short long".split())
_ADJ_SUFFIXES = ("ous", "ful", "less", "ive", "al", "ic")
# -ly words that are adjectives, not adverbs ("quickly students"
# is no phrase; "lonely students" is)
_LY_ADJECTIVES = {"daily", "weekly", "monthly", "yearly", "early",
                  "lonely", "friendly", "lovely", "lively"}
# Transitive verbs whose noun sense hides them from NON_NOUN
# ("teaches students", "read books"): in front of a concept
# object they are the verb of a verb+object unit.
_ACTION_VERBS = set(
    "teach teaches visit visits offer offers greet greets meet "
    "meets watch watches read reads write writes sing sings play "
    "plays love loves give gives take takes bring brings keep "
    "keeps find finds show shows tell tells ask asks answer "
    "answers learn learns".split())
_NEGATIONS = {"not", "no", "never", "without"}
# Determiners/quantifiers modify grammar, not meaning: "other
# students" is not a phrase concept worth a node.
_DETERMINERS = set(
    "other another same each every any some such own several many "
    "much few all both either neither".split())

def _adjective_ish(word):
    if (len(word) < 3 or word in _PRED_STOP or is_meta(word)
            or word in _DETERMINERS or word in _NEGATIONS):
        return False
    if word in _PLAIN_ADJECTIVES or word in _LY_ADJECTIVES:
        return True
    if word.endswith("ly"):
        return False  # adverb: quickly, slowly, really
    if len(word) >= 5 and word.endswith(_ADJ_SUFFIXES):
        return True
    if len(word) >= 4 and word.endswith("y") \
            and word not in _ACTION_VERBS:
        return True  # happy, angry, daily; also noun compounds
        # (family home) -- a real English modifier+head unit
    # participle adjectives: tired/scared/worried students
    return word in NON_NOUN and word.endswith(("ed", "en"))

def _verb_ish(word):
    if word in _REL_VERBS or word in _ACTION_VERBS:
        return True  # helps/makes are meta words but real verbs
    if (len(word) < 3 or word in _PRED_STOP or is_meta(word)
            or word in _DETERMINERS or word in _NEGATIONS
            or word.endswith("ly")):
        return False
    if _adjective_ish(word):
        return False
    # Inflected forms are absent from NON_NOUN (protects/visited/
    # offered); their bases decide, and a bare inflection that is
    # not itself a concept noun is a verb in front of an object.
    # Plural concept nouns (students practice) stay subjects.
    if base_forms(word) & NON_NOUN:
        return True
    return (len(word) > 4 and word.endswith(("s", "ed", "ing"))
            and not is_concept(word))

def phrase_concepts(text):
    """Modifier+head units and negation pairs in one text.

    Returns {"phrases": [{"phrase", "kind", "head", "modifier"}],
    "negations": [{"a", "b"}]}. kind is "adj_noun" (happy
    students) or "verb_object" (protects crops); adj_noun wins
    when a pair reads both ways. A negation yields an opposite
    pair only against an explicit contrast ("not fear but
    trust"); a bare absence ("without money") states no
    opposition and yields none, so "not" itself never becomes
    a node. At most 8
    phrases, deduped, stopwords/meta skipped."""
    cleaned = (text or "").lower().replace("n't", " not")
    phrases, negations = [], []
    seen_phrases, seen_negations = set(), set()

    def concept_at(toks, i):
        return (0 <= i < len(toks) and len(toks[i]) >= 3
                and is_concept(toks[i]))

    def head_concept(toks, start, end):
        """First concept head in toks[start:end]: an adjective-ish
        concept in front of another concept is its modifier, not
        the head ("but deep confidence" contrasts confidence,
        not deep -- deep carries a noun sense)."""
        for k in range(start, min(len(toks), end)):
            if concept_at(toks, k):
                if _adjective_ish(toks[k]) \
                        and concept_at(toks, k + 1):
                    continue
                return toks[k]
        return None

    for sent in re.split(r"[.!?;\n]+", cleaned):
        toks = re.findall(r"[a-z][a-z-]*", sent)
        for i in range(len(toks) - 1):
            mod, head = toks[i], toks[i + 1]
            if not concept_at(toks, i + 1):
                continue
            if _adjective_ish(mod):
                kind = "adj_noun"
            elif _verb_ish(mod):
                kind = "verb_object"
            else:
                continue
            key = (kind, mod, head)
            if key in seen_phrases or len(phrases) >= 8:
                continue
            seen_phrases.add(key)
            phrases.append({"phrase": f"{mod} {head}", "kind": kind,
                            "head": head, "modifier": mod})
        for i, tok in enumerate(toks):
            if tok not in _NEGATIONS or len(negations) >= 4:
                continue
            pair = None
            if "but" in toks[i + 1:]:
                j = toks.index("but", i + 1)
                negated = [toks[k] for k in range(i + 1, j)
                           if concept_at(toks, k)]
                contrast = head_concept(toks, j + 1, j + 6)
                if negated and contrast:
                    # head of the negated phrase is its last
                    # concept ("not stage fear but confidence")
                    pair = (negated[-1], contrast)
            # No fallback partner: a bare negation states an
            # absence, not an opposition. Pairing the negated
            # concept with the nearest preceding concept minted
            # money --opposite--> appointments from "...reduce
            # missed appointments without spending much money"
            # and water --opposite--> rain from "rain does not
            # save water" -- co-occurrence dressed as a stated
            # relation, then stored corroborated. Only the
            # explicit "not X but Y" contrast above is an
            # opposition the text actually states.
            if pair and pair[0] != pair[1] \
                    and pair not in seen_negations:
                seen_negations.add(pair)
                negations.append({"a": pair[0], "b": pair[1]})
    return {"phrases": phrases, "negations": negations}

def proper_evidence(text):
    """Orthographic evidence per word: (capitalised, lowercase) counts.

    A coined/proper name (a team, brand, person) is not a concept the
    mind may build ideas on, however often it recurs -- but case is
    only evidence when it is informative: sentence-initial capitals
    prove nothing, Title-Case headlines capitalise everything, and a
    word also written lowercase in the same text is a common noun
    being emphasised. CamelCase (JagMind, YouTube) is name evidence
    anywhere. Lexicon words are everyday concepts, never names."""
    cap, lower = Counter(), Counter()
    sentences = re.split(r"[.!?;\n]+|\s->\s", text or "")
    all_toks = [t for s in sentences
                for t in re.findall(r"[A-Za-z][A-Za-z'-]*", s)]
    title_case = (len(all_toks) > 4 and
                  sum(t[0].isupper() for t in all_toks)
                  / len(all_toks) >= 0.5)
    for s in sentences:
        for i, t in enumerate(re.findall(r"[A-Za-z][A-Za-z'-]*", s)):
            w = t.lower()
            if len(w) < 3 or w in FIELD_LEXICON or is_meta(w):
                continue
            camel = any(c.isupper() for c in t[1:])
            if camel or (t[0].isupper() and not t.isupper()
                         and i > 0 and not title_case):
                cap[w] += 1
            elif t.islower():
                lower[w] += 1
    # A capitalised NAME SPAN is evidence even at a sentence
    # start, where a lone capital proves nothing: "Sankt
    # Ruprecht an der Raab is a market town" taught sankt and
    # the foreign article der as education concepts, and the
    # sense thought quoted them as new words. Two or more
    # capitalised non-lexicon tokens joined only by lowercase
    # name connectors (an der / de / von / van / of ...) form
    # one bearer name; every token in the span, connectors
    # included, is name material, not a concept. Title-Case
    # text still proves nothing, and a lone sentence-initial
    # capital ("Zebra ...", "Customers love ...") is untouched.
    if not title_case:
        _connectors = {"an", "der", "den", "dem", "des", "de",
                       "di", "du", "le", "la", "von", "van",
                       "of", "the", "ten", "ter", "am", "im",
                       "zu", "zum", "zur", "und", "e", "y"}
        for s in sentences:
            toks = re.findall(r"[A-Za-z][A-Za-z'-]*", s)
            spans = []
            cur, cur_caps = [], 0
            for t in toks:
                w = t.lower()
                is_cap = (t[0].isupper() and not t.isupper()
                          and len(w) >= 3
                          and w not in FIELD_LEXICON
                          and not is_meta(w))
                if is_cap:
                    cur.append(w); cur_caps += 1
                elif w in _connectors and cur_caps:
                    cur.append(w)
                else:
                    if cur_caps >= 2:
                        spans.append(cur)
                    cur, cur_caps = [], 0
            if cur_caps >= 2:
                spans.append(cur)
            for span in spans:
                # trailing connectors belong to the sentence,
                # not the name ("... Raab of Styria" keeps of
                # out only when nothing capitalised follows)
                while span and span[-1] in _connectors:
                    span.pop()
                for w in span:
                    if w in FIELD_LEXICON or is_meta(w):
                        continue
                    cap[w] += 1
                    if lower.get(w):
                        lower[w] -= 1
                        if lower[w] <= 0:
                            del lower[w]
    return cap, lower

def proper_nouns(text):
    """Words this text alone marks as names: capitalised as a name
    and never written lowercase here."""
    cap, lower = proper_evidence(text)
    return {w for w in cap if not lower.get(w)}

def capitalised_evidence(text):
    """(capitalised, lowercase) counts including sentence-initial
    capitals. proper_evidence ignores initials because they prove
    nothing alone -- but a headline name evades demotion exactly
    there ("Allan visited Shaw...", "Haywood opened..."), while a
    common noun the mind actually lives with also turns up
    lowercase somewhere. Callers combine this with lived support
    and commonness: capitalised-only + barely lived + not a common
    hub is name evidence; one lowercase mention rehabilitates.
    Title-Case text capitalises everything and proves nothing."""
    cap, lower = Counter(), Counter()
    sentences = re.split(r"[.!?;\n]+|\s->\s", text or "")
    all_toks = [t for s in sentences
                for t in re.findall(r"[A-Za-z][A-Za-z'-]*", s)]
    title_case = (len(all_toks) > 4 and
                  sum(t[0].isupper() for t in all_toks)
                  / len(all_toks) >= 0.5)
    for s in sentences:
        for t in re.findall(r"[A-Za-z][A-Za-z'-]*", s):
            w = t.lower()
            if len(w) < 3 or w in FIELD_LEXICON or is_meta(w):
                continue
            camel = any(c.isupper() for c in t[1:])
            if camel or (t[0].isupper() and not t.isupper()
                         and not title_case):
                cap[w] += 1
            elif t.islower():
                lower[w] += 1
    return cap, lower

# Place/surname morphology: -wood/-shire/-burgh/-ville/-thorpe
# endings name a place or a family far more often than a concept
# (haywood, wiltshire, oldham is -ham). Morphology alone never
# demotes -- callers require low lived support and rarity too,
# so a lived/common word wearing the ending stays a concept.
_NAME_SUFFIXES = ("ingham", "ington", "chester", "caster",
                  "minster", "borough", "thorpe", "shire",
                  "burgh", "ville", "wood", "worth", "ford",
                  "ley", "ham")
def name_morphology(word):
    w = str(word or "").lower()
    if w in FIELD_LEXICON or w in SEED_WORDS:
        return False
    return any(w.endswith(suf) and len(w) - len(suf) >= 3
               for suf in _NAME_SUFFIXES)

# How much mechanism a relation type actually specifies, best
# first: a cause/block/requirement transfers; a category label
# (isa) barely does. Canonical here so the store's fetch ranking
# and deep_mind's structure gate agree: 92% of book relations are
# vague company-keeping (related/similar/isa/kind/context/manner/
# derived), so a fetch ranked by weight alone returns only vague
# rows and the specific arrows never reach a skeleton.
REL_SPECIFICITY = {
    # intervention: a deliberate act with a known outcome is the
    # most specific arrow the mind owns -- directed, not company
    "intervention": 0,
    "cause": 0, "opposite": 0, "blocked-by": 0, "requires": 1,
    "used-for": 1, "capable": 2, "goal": 2, "desires": 2,
    "causes-desire": 2, "entails": 2, "symbol": 2,
    "created-by": 2, "receives": 2, "part": 3, "has": 3,
    "has-part": 3, "subevent": 3, "similar": 3,
    "location": 4, "near": 4, "property": 4,
    "isa": 5, "kind": 5, "co_observed": 7}
VAGUE_RELS = {"related", "context", "derived", "manner",
              "isa", "kind", "co_observed"}
