"""Divergent candidates + convergent structural scoring.

Generation reads the workspace broadcast (ENRICH happens before
GENERATE in mind.tick): episodes, feelings, prediction and goal
seed and bias every candidate. Three real modes sit beside the
graph walks -- recall (rebuild an episode with its feeling tag),
social (simulate a known person), imagine (scene from episode
words + current needs) -- and deep_mind's idea skeletons
(bisociation / inversion / constraint-relax / recombination) are
generation methods the free-thinking loop uses for itself, not
only for agent tasks.

Every thought has a form (analogy / cause / warning / question /
plan), evidence and a consequence. There is no fixed sentence
template: form is chosen by method + need, wording by evidence.
Cause-form thoughts cite directed intervention edges when they
exist; without one the form honestly downgrades to question.
"""
import difflib, random, re
from functools import lru_cache
from commonsense import coherence, groundedness, graph_path, sanity
from meaning import (FIELD_LEXICON, NON_CONCEPT, SEED_WORDS,
                     base_forms, book_lexicon,
                     capitalised_evidence, is_concept,
                     is_name_only, name_morphology)
from pos_lexicon import NON_NOUN, PROPER_ONLY

_KNOWN_WORDS = None
def _known_word(word):
    """meaning.is_lexicon_word, with the lexicon union built
    once: the original rebuilds a ~30k set per call, which
    made per-material name verdicts a tick bottleneck."""
    global _KNOWN_WORDS
    if _KNOWN_WORDS is None:
        _KNOWN_WORDS = (set(FIELD_LEXICON) | SEED_WORDS
                        | NON_CONCEPT | NON_NOUN | PROPER_ONLY
                        | book_lexicon())
    w = (word or "").lower()
    if not w:
        return False
    variants = {w, w + "s"} | set(base_forms(w))
    if "-" in w:
        variants |= set(w.split("-"))
    return bool(variants & _KNOWN_WORDS)
from predict import STOP as _STOP

# ---- English-only gate (shared by every surface) ----
# The mind thinks in English only. Non-English input is refused
# BEFORE ingestion with the exact unsupported-language message;
# no non-English token may reach a chain/focus/association.
# Strong markers are Roman-Hindi words with no ordinary English
# use; weak markers (chai is strong by owner ruling; lag/main/
# log are ordinary English) only count in company.
_NON_ENGLISH_STRONG = set(
    "aaj abhi accha acchi aap aati aurat baap baarish barish "
    "baithe batao bhi bohot chahta chahti chai chahiye doston "
    "dukaan duniya gaya gayi ghar grahak hai hain hoga hogi "
    "hota hoti hua hui kaise kaisa kaisi karna karte karta "
    "karti karo karu karke khana ladka ladki leke logon mausam "
    "mera meri milta milti mohabbat mujhe nahi naukri paani "
    "padhai paise paisa peene peena peeyun raha rahi rahe "
    "sakta sakti seekhna shaam subah tera teri thanda thandi "
    "toh tum udhaar wala wali wale woh yeh zindagi bina bolna "
    "bahut kabhi kahan kyun".split())
_NON_ENGLISH_WEAK = set(
    "lag mann main kal din log sab kuch dil kaam raat dost maa "
    "bacha baccha ek do ka ki ke ko me mein se par ne ye wo jo "
    "mat kab kaun hum".split())
NON_ENGLISH_TOKENS = _NON_ENGLISH_STRONG | _NON_ENGLISH_WEAK


def detect_non_english(text):
    """Return 'hindi'/'hinglish'/'non-english' or None (English).

    Script first (Devanagari or other non-Latin), then Roman
    Hinglish markers. A single strong marker in a short input,
    two anywhere, or a weak-marker cluster all refuse."""
    text = str(text or "")
    letters = [c for c in text if c.isalpha()]
    if letters:
        deva = sum(1 for c in letters if "\u0900" <= c <= "\u097f")
        if deva >= 2:
            return "hindi"
        non_latin = sum(1 for c in letters if ord(c) > 0x24F)
        if non_latin / len(letters) > 0.25:
            return "non-english"
    toks = re.findall(r"[a-z]+", text.lower())
    if not toks:
        return None
    strong = [t for t in toks if t in _NON_ENGLISH_STRONG]
    weak = [t for t in toks if t in _NON_ENGLISH_WEAK]
    if len(strong) >= 2:
        return "hinglish"
    if len(strong) == 1 and (len(toks) <= 8
                              or len(strong) / len(toks) >= 0.1):
        return "hinglish"
    if len(strong) + len(weak) >= 3:
        return "hinglish"
    if len(weak) >= 2 and len(weak) / len(toks) >= 0.3:
        return "hinglish"
    return None


def unsupported_message(lang):
    """The exact refusal every surface returns, verbatim."""
    return (f"unsupported language ({lang}): mind thinks "
            "in English only; calling agent must translate "
            "the task to English and retry, then translate "
            "the answer back")


_BOILERPLATE = ("committing before testing",
                "worst cause is still a structural prior",
                "structural prior")
_OLD_TEMPLATE = re.compile(
    r"connects to .* through .* That path is the evidence")


@lru_cache(maxsize=1024)
def _norm_text(t):
    return " ".join(re.sub(r"[^a-z0-9 ]", "",
                           str(t or "").lower()).split())


# ---- question-form material: an ask is not a memory ----
# A question episode (agent-ask/agent-task ingestion, or any
# interrogative sentence) asserts nothing: quoting it back as
# "in that memory, how do magnets attract iron, because..."
# pollutes the own-thought stream with the asker's words. Only
# a declarative sentence from an episode may become thought
# material (sentence-first: the first statement sentence, with
# any trailing interrogative clause cut); a pure question
# yields no gist at all, however it was sourced. Old live
# episodes are caught by form, new ones also by source mark.
_QUESTION_START = set(
    "how why what when where who whom whose which can could "
    "does do did is are was were should would will shall "
    "may might".split())
_REQUEST_START = set(
    "help build design create make give tell explain describe "
    "list write find show suggest".split())
_REQUEST_SOURCES = {"agent-task", "agent-ask", "request"}
_EMBEDDED_Q = re.compile(
    r"[,;]\s+(?:how|why|what|when|where|who|which)\b", re.I)
# an interrogative clause embedded in a declarative sentence
# (after a comma/colon/memory marker, sentence ending ".") is
# an echoed ask; a clause in a sentence ending "?" is the
# mind's own question form ("If mid vanished, would a find
# another road to b?") and stays legal
_QUESTION_ECHO = re.compile(
    r"(in that memory|that memory|memory names|[,;:])\s*"
    r"(?:how|why|what|when|where|who|which|can|could|does|"
    r"do|should|would)\b",
    re.I)


def question_echo(text):
    """True if text embeds an interrogative clause as if it
    were a remembered statement (the ask-echo defect)."""
    text = str(text or "")
    for m in _QUESTION_ECHO.finditer(text):
        if "memory" in m.group(1).lower():
            return True
        end = re.search(r"[.!?]", text[m.start():])
        if end and text[m.start() + end.start()] == ".":
            return True
    return False


def _is_question_sentence(sentence):
    s = str(sentence or "").strip()
    if not s:
        return False
    if s.endswith("?"):
        return True
    toks = re.findall(r"[a-z]+", s.lower())
    return bool(toks) and toks[0] in _QUESTION_START


def statement_gist(text, source=None):
    """First declarative sentence of an episode, or "".

    Interrogative sentences are skipped, an embedded trailing
    question clause is cut from a statement that carries one
    ("students fear exams, how to help" -> the fear clause),
    and an imperative request sentence from a request source
    is the asker's instruction, not a lived statement."""
    for sentence in re.split(r"(?<=[.!?])\s+",
                             str(text or "").strip()):
        s = sentence.strip()
        if not s or _is_question_sentence(s):
            continue
        cut = _EMBEDDED_Q.search(s)
        if cut and len(s[:cut.start()].split()) >= 3:
            s = s[:cut.start()]
        toks = re.findall(r"[a-z]+", s.lower())
        if not toks:
            continue
        if source in _REQUEST_SOURCES \
                and toks[0] in _REQUEST_START:
            continue
        gist = whole_clause(s, 170)
        if gist:
            return gist
    return ""


def asked_episode(episode):
    """Episode is a question, by source mark or by form."""
    e = episode or {}
    if str(e.get("source") or "") == "agent-ask":
        return True
    text = str(e.get("text") or "").strip()
    return bool(text) and not statement_gist(
        text, e.get("source")) and any(
            _is_question_sentence(s)
            for s in re.split(r"(?<=[.!?])\s+", text))


def emit_gate(thought, recent_texts=(), recent_chains=()):
    """THE emit gate, one for tick/own-thought/imagine/think/
    ask/task. A thought may emit only if: coherence>=0.5,
    evidence is one provenanced path/episode citing BOTH
    connection tokens (analogy endpoints included), no weak/
    field/structural prior dressed as a headline (an honest
    question may name its prior), no boilerplate/template/
    clipped headline, failure recipe only with lived
    corroboration, no STOP/non-English chain token, and not a
    near-duplicate (difflib>=0.85) of a recent thought."""
    t = thought or {}
    text = str(t.get("text") or "")
    low = text.lower()
    ev = str(t.get("evidence") or "")
    ev_low = ev.lower()
    chain = [str(w).lower() for w in t.get("chain") or []]
    conn = [str(c).lower() for c in t.get("connection") or []]
    reasons = []
    if float(t.get("coherence") or 0) < 0.5:
        reasons.append("coherence<0.5")
    if len(conn) >= 2 and not all(c in ev_low for c in conn[:2]):
        reasons.append("evidence misses a connection token")
    if any(m in ev_low for m in ("no grounded path", "weak prior",
                                 "field-prior", "no lived structure",
                                 "[ungrounded]")):
        reasons.append("ungrounded evidence")
    lived = "[lived" in ev_low or "lived episode" in ev_low \
        or "failure-memory" in ev_low
    if t.get("form") != "question" and "structural prior" in ev_low:
        reasons.append("structural prior headline")
    for phrase in _BOILERPLATE:
        if phrase in low and not (lived and phrase
                                  == "committing before testing"):
            reasons.append(f"boilerplate: {phrase}")
    if "failure recipe" in low and not lived:
        reasons.append("failure recipe without lived corroboration")
    if _OLD_TEMPLATE.search(text):
        reasons.append("old template")
    if text.rstrip().endswith(("...", "…")):
        reasons.append("clipped headline")
    if set(chain) & _STOP:
        reasons.append("stopword in chain")
    if set(chain) & _NON_ENGLISH_STRONG:
        reasons.append("non-english token in chain")
    # proper-name/name-field chain words (annotated by the
    # generator, which owns field/social knowledge) are junk
    # material unless socially lived; an embedded interrogative
    # clause is an echoed ask, never an own thought
    if t.get("name_chain") or t.get("name_text"):
        reasons.append("proper-name junk chain")
    # field-coherence gate: a chain hopping fields at every step
    # on single-headline adjacency (turkey/company/education) is
    # juxtaposition, not a thought, however strong the episode
    # pair score made it look. Absent annotation (older payloads)
    # is not judged here.
    _fc = t.get("field_coherence")
    if _fc is not None and float(_fc) < 0.5:
        reasons.append("field-incoherent chain")
    if question_echo(text):
        reasons.append("question-echo thought")
    if t.get("sanity_flags"):
        reasons.append("sanity flags")
    nt = _norm_text(text)
    ntoks = set(nt.split())
    from collections import Counter as _Counter
    nchars = _Counter(nt)
    def _is_dup(r):
        rn = _norm_text(r)
        rtoks = set(rn.split())
        if ntoks and rtoks and len(ntoks & rtoks) \
                / len(ntoks | rtoks) < 0.2:
            return False
        # char-multiset bound (= difflib quick_ratio) computed
        # directly: SequenceMatcher construction per recent
        # thought dominated emit-gate cost. Exact ratio only
        # when the bound can pass 0.85; no decision changes.
        rchars = _Counter(rn)
        bound = (2 * sum((nchars & rchars).values())
                 / max(1, len(nt) + len(rn)))
        return bound >= 0.85 and difflib.SequenceMatcher(
            None, nt, rn).ratio() >= 0.85
    if nt and any(_is_dup(r) for r in recent_texts if r):
        reasons.append("duplicate of recent thought")
    if chain and [list(c) for c in recent_chains].count(chain):
        reasons.append("duplicate chain")
    return {"ok": not reasons, "reasons": reasons}

NEED_WORDS = {"seek": ["curiosity", "question", "learn"],
              "safety": ["safety", "calm"],
              "play": ["play", "joy", "imagine"],
              "care": ["care", "people", "love"],
              "calm": ["calm", "rest", "sleep"],
              "rage": ["question", "learn"],
              "grief": ["remember", "care", "people"]}
# homeostasis need -> deep_mind root need vocabulary
ROOT_NEED = {"seek": "competence", "safety": "security",
             "play": "play", "care": "care", "calm": "calm",
             "rage": "autonomy", "grief": "care"}
def _clip(text, n):
    """Whole-clause clip (see whole_clause below): the old
    word-boundary clip + ellipsis severed clauses mid-thought
    and every surface quoting it inherited the fragment."""
    return whole_clause(text, n)

# Words a complete clause never ends on. Stored facts and gists
# were hard-clipped upstream ("sell crops to a", "because there
# is no"), and headline composition then quoted the fragment as
# if it were a sentence. whole_clause is the one repair every
# headline surface shares: cut only at a clause boundary, then
# strip any dangling tail the stored text already carried.
_DANGLING_END = set(
    "a an the to of for with and or but because so when while "
    "that than into from by at on in is are was were be been "
    "being no not their its his her each instead before after "
    "until as if there here very more most other another same "
    "such which who whom whose where can could will would "
    "shall should may might must do does did have has had "
    "having then".split())
_SUBORDINATE_START = set(
    "because when while so that and but or if until before "
    "after instead than as which who where".split())

def _trim_dangling(text):
    text = " ".join(str(text or "").split())
    text = text.replace("...", " ").replace("…", " ")
    text = " ".join(text.split())
    while text:
        # an unmatched opening parenthesis is a truncated aside
        if text.count("(") > text.count(")"):
            text = text[:text.rfind("(")].rstrip(" ,;:")
            continue
        if text.count('"') % 2:
            text = text.replace('"', "", 1) \
                if text.rfind('"') == 0 else \
                text[:text.rfind('"')] + text[text.rfind('"') + 1:]
            text = " ".join(text.split())
            continue
        closed = text.endswith(")")
        core = text[:-1].rstrip() if closed else text
        core = core.rstrip(".,;:!?-–—> ")
        if not core:
            return ""
        toks = core.split()
        last = toks[-1].strip("'\"()[]").lower()
        if last in _DANGLING_END or last in ("--", "->", "-->"):
            text = " ".join(toks[:-1])
            continue
        # a short subordinate tail with no room for its own
        # predicate ("... , because prices") is a fragment of
        # the clause it hangs from: drop the tail, keep the
        # complete main clause before it
        seg_at = max(core.rfind(", "), core.rfind("; "))
        if seg_at > 0:
            seg = core[seg_at + 2:].split()
            if seg and seg[0].strip("'\"").lower() \
                    in _SUBORDINATE_START and len(seg) <= 4:
                text = core[:seg_at]
                continue
        return core + (")" if closed else "")
    return ""

def whole_clause(text, limit=None):
    """Text cut to whole clauses only: never an ellipsis, never
    a dangling conjunction/article/preposition ending, never a
    subordinate clause severed from its predicate. With a limit,
    the cut lands on the latest clause boundary inside it (a
    sentence end, a semicolon/comma, or just before a
    subordinating conjunction, which leaves the main clause
    complete) instead of mid-clause at a word boundary."""
    text = " ".join(str(text or "").split())
    text = text.replace("...", " ").replace("…", " ")
    text = " ".join(text.split())
    if limit and len(text) > limit:
        cut = text[:limit]
        best = -1
        for floor in (30, 12):
            for sep in (". ", "; ", ", ", " because ", " when ",
                        " while ", " so that ", " instead ",
                        " until ", " before ", " after ", " -- "):
                at = cut.rfind(sep)
                if at > best and at >= floor:
                    best = at
            if best > 0:
                break
        if best > 0:
            text = cut[:best]
        else:
            text = cut.rsplit(" ", 1)[0] if " " in cut else cut
    return _trim_dangling(text)


FORM_BY_METHOD = {"recall": "cause", "social": "warning",
                  "imagine": "plan", "bisociation": "analogy",
                  "inversion": "warning",
                  "constraint-relax": "plan",
                  "recombination": "plan", "blend": "analogy",
                  "scene": "analogy", "incubation": "question",
                  "walk": "question", "wander": "question"}


def predicted_form(cand, need=None):
    """The form thought() will actually emit for a candidate,
    as far as selection can know before composing: walk form
    follows the need, recall under seek sometimes asks, social
    warns only on low trust, and an inversion without grounded
    failure evidence honestly downgrades to a question. Form
    fatigue scored on the method label alone (walk=question,
    inversion=warning) fatigued the wrong forms and let the
    real question share run to four fifths of all thoughts."""
    method = (cand or {}).get("method") or (cand or {}).get("kind")
    if method in ("walk", "incubation", "wander"):
        return {"seek": "question", "safety": "warning",
                "play": "analogy", "care": "analogy",
                "calm": "plan", "rage": "warning",
                "grief": "question"}.get(need, "question")
    if method == "recall":
        if need == "seek" and hash(
                tuple((cand or {}).get("chain") or [])) % 2:
            return "question"
        return "cause"
    if method == "social":
        trust = ((cand or {}).get("person") or {}).get("trust", 0.5)
        return "warning" if trust < 0.5 else "question"
    if method == "inversion":
        causes = ((cand or {}).get("skeleton") or {}).get(
            "failure_causes") or []
        grounded = [c for c in causes
                    if c.get("source") in (
                        "failure-memory", "relation",
                        "request-relation", "book-relation")
                    and c.get("evidence")]
        return "warning" if grounded else "question"
    if method == "blend" and need == "safety":
        return "warning"
    return FORM_BY_METHOD.get(method, "question")


class Generator:
    def __init__(self, store, rng=None):
        self.store = store
        self.rng = rng or random.Random()
        self.incubation = None
        # recent-thought material memory: episodes, people and
        # associate words just used are fatigued, so generation
        # rotates to fresh material instead of re-emitting the
        # same chain in new wording (semantic suppression).
        self._recent_material = []
        # bounded caches: coherence/graph-path/neighbours are the
        # tick bottleneck (BFS over DB neighbours per chain pair);
        # entries expire by evaluate-call age as the graph learns
        self._cache_age = 0
        self._coh_cache = {}
        self._path_cache = {}
        self._nb_cache = {}
        # socially-lived names (people table), refreshed by age:
        # the one exception to proper-name demotion
        self._people_cache = (-10 ** 9, set())
        # capitalised-in-source evidence + material verdicts,
        # refreshed when new episodes land (see _capitalised)
        self._cap_cache = (-10 ** 9, -1, {}, {})
        self._material_cache = {}
        self._degree_cache = {}

    def _neighbours(self, word, limit=30):
        hit = self._nb_cache.get(word)
        if hit and self._cache_age - hit[0] < 300:
            return hit[1][:limit]
        nbs = self.store.neighbours(word, limit=limit)
        if len(self._nb_cache) > 600:
            self._nb_cache.clear()
        self._nb_cache[word] = (self._cache_age, nbs)
        return nbs

    def _fatigue(self, key):
        return self._recent_material.count(key)

    def _remember_material(self, keys):
        self._recent_material = (
            self._recent_material + [k for k in keys if k])[-90:]

    # ---------- proper-name demotion ----------
    # Name/junk/chunk/coined-field words are labels sensed in
    # passing (a village headline's Ledesma/Cogolla/Rioja),
    # not concepts the mind may think with. They are stripped
    # from candidate material at generation time -- not merely
    # rejected at the gate, which would starve the pool into
    # silent fallbacks on the same chain. The exception is a
    # socially lived person: a name in the people table, or
    # the person an episode was actually lived with.
    _NAME_FIELDS = {"name", "junk", "chunk", "coined"}
    _WORLD_OK = {"world", "people", "water", "food"}

    @classmethod
    def _junk_field(cls, word, field):
        """Name-field, or world-field sensed label: a sentence-
        initial proper name evades capitalisation evidence and
        lands in the news 'world' field (Ledesma), which the
        associate path already treats as junk (meaning.is_junk).
        Own thoughts use the same line."""
        if field in cls._NAME_FIELDS:
            return True
        return field == "world" \
            and str(word or "").lower() not in cls._WORLD_OK

    def _social_names(self):
        age, names = self._people_cache
        if self._cache_age - age < 200:
            return names
        names = set()
        for p in self._people():
            names.update(re.findall(
                r"[a-z]+", str(p.get("name") or "").lower()))
        self._people_cache = (self._cache_age, names)
        return names

    def _capitalised(self):
        """(capitalised, lowercase) evidence over recent episodes,
        sentence-initial capitals included. Refreshed when the
        episode count moves, checked at most every ~10 evaluate
        ages (about a tick), so a fresh headline name is demoted
        before it can headline a thought."""
        age, count, cap, lower = self._cap_cache
        if self._cache_age - age < 10:
            return cap, lower
        try:
            now = self.store.episode_count()
        except Exception:
            now = count
        if now != count or self._cache_age - age >= 200:
            from collections import Counter
            cap, lower = Counter(), Counter()
            try:
                eps = self.store.recent_episodes(400)
            except Exception:
                eps = []
            for e in eps:
                c, l = capitalised_evidence(e.get("text"))
                cap.update(c); lower.update(l)
            self._material_cache.clear()
        self._cap_cache = (self._cache_age, now, cap, lower)
        return cap, lower

    def _degree(self, word):
        hit = self._degree_cache.get(word)
        if hit and self._cache_age - hit[0] < 200:
            return hit[1]
        try:
            degree = self.store.degrees([word]).get(word, 0)
        except Exception:
            degree = len(self._neighbours(word, limit=30))
        if len(self._degree_cache) > 4000:
            self._degree_cache.clear()
        self._degree_cache[word] = (self._cache_age, degree)
        return degree

    def _hard_name(self, w, node, lived, degree):
        """Name evidence proper, any tier: junk/world field,
        proper-only book lemma (shaw), capitalised in source and
        never lowercase (Allan/Haywood/Levant headline names --
        one lowercase lived mention rehabilitates, a common hub
        or everyday lexicon word is never exiled by a capital),
        or place/surname morphology on a barely-lived rare word."""
        if self._junk_field(w, node.get("field")):
            return True
        if w in FIELD_LEXICON or w in SEED_WORDS:
            return False
        if is_name_only(w):
            return True
        cap, lower = self._capitalised()
        if cap.get(w) and not lower.get(w) \
                and (degree < 34 or lived <= 2):
            return True
        return (name_morphology(w) and lived <= 2 and degree < 24)

    def _material_junk(self, w, tier="chain"):
        """Own-thought material verdict, tiered by surface.

        chain: the strictest line -- hard names, non-concepts
        (chartered/save/careful grammar junk), rare/name leaves
        in any field (non-everyday, lived <=2, degree <24, plus
        name evidence: unknown word, book leaf, or inflated
        visits/support; a common hub, an everyday lexicon/seed
        word, a thrice-lived word or a known concept lived
        once stays), and words whose neighbours are mostly
        name junk themselves.
        gist: a quoted sentence may keep its verbs/adjectives,
        but not headline names or rare leaves.
        text: composed wording is scanned for hard names and
        the tightest rare leaves, so ordinary clause words are
        never exiled but junk mentions still fail.
        Socially lived people and explicit anchors are exempted
        by the caller through allow, never here."""
        key = (w, tier)
        hit = self._material_cache.get(key)
        if hit and self._cache_age - hit[0] < 200:
            return hit[1]
        if " " in w:  # phrase node: junk modifier poisons it
            verdict = any(self._material_junk(tok, tier)
                          for tok in w.split())
            self._material_cache[key] = (self._cache_age, verdict)
            return verdict
        node = self.store.node(w)
        if not node:
            # chain material must exist in memory; an unknown
            # word in composed/quoted text is ordinary English
            verdict = tier == "chain" and w not in SEED_WORDS \
                and w not in FIELD_LEXICON
        else:
            lived = node.get("lived_support") or 0
            degree = self._degree(w)
            verdict = self._hard_name(w, node, lived, degree)
            everyday = w in FIELD_LEXICON or w in SEED_WORDS
            if not verdict and not everyday and lived <= 2 \
                    and degree < 24:
                # Rare/name material, regardless of field: a
                # barely-lived (<=2 episodes), low-degree
                # (<24, no common hub) word is a sensed label,
                # not thought material, when it also carries
                # name evidence -- it is in no lexicon at all
                # (watthana/amphoe/costello/helene/harlan/
                # kenneth), it is a rare book leaf (pallette),
                # or its visits/support are inflated far past
                # its lived evidence by circular own thoughts
                # (sai/pallette live). The old line required
                # book source or the education field, so
                # life/health/art/people-field labels escaped.
                # A known English concept merely lived once
                # (kelp beside brine) is real new material and
                # stays; everyday lexicon/seed words, common
                # hubs and thrice-lived words always stay.
                # Composed text uses a tighter degree line so
                # ordinary clause words that happen to be nodes
                # are not exiled, while a rival/neighbour
                # mention of the same junk still fails.
                name_evidence = (
                    not _known_word(w)
                    or node.get("source") in
                    ("conceptnet", "wordnet")
                    or (node.get("visits") or 0) >= 6
                    or (node.get("support") or 0) >= lived + 4)
                if name_evidence:
                    verdict = tier in ("chain", "gist") \
                        or degree < 12
                if verdict and tier == "text" and not lived \
                        and (node.get("visits") or 0) < 6:
                    # Never sensed, never circulated: a book
                    # node that merely shares its spelling with
                    # ordinary composed English (trusts, lives,
                    # names, feelings) is not name junk in the
                    # mind's own wording. Exiling it killed
                    # every social/imagine/scene thought at the
                    # gate and starved form diversity into
                    # question fallbacks. Sensed junk (lived or
                    # visit-inflated: sai/pallette) stays junk;
                    # chain material stays strict either way.
                    verdict = False
                if verdict and tier in ("gist", "text") \
                        and lived >= 2 and _known_word(w) \
                        and (node.get("visits") or 0) < 6 \
                        and (node.get("support") or 0) < lived + 4:
                    # A known English word actually lived twice
                    # in lowercase (friends beside people/trust)
                    # is ordinary material; capitalised-only
                    # evidence, an unknown spelling, or visits/
                    # support inflated past lived evidence
                    # (sai/pallette circular junk) keeps the
                    # rare-leaf verdict.
                    cap, lower = self._capitalised()
                    if lower.get(w) and not (
                            cap.get(w) and not lower.get(w)):
                        verdict = False
            if not verdict and tier == "chain":
                if not is_concept(w):
                    verdict = True
                elif not everyday and lived <= 2 \
                        and degree < 24:
                    nbs = self._neighbours(w, limit=12)
                    if len(nbs) >= 3:
                        cap, lower = self._capitalised()
                        junk_nb = sum(
                            1 for n in nbs
                            if self._junk_field(n["name"],
                                                n.get("field"))
                            or is_name_only(n["name"])
                            or (n["name"] not in FIELD_LEXICON
                                and n["name"] not in SEED_WORDS
                                and not _known_word(n["name"]))
                            or (cap.get(n["name"])
                                and not lower.get(n["name"])))
                        verdict = junk_nb * 2 >= len(nbs)
        if len(self._material_cache) > 4000:
            self._material_cache.clear()
        self._material_cache[key] = (self._cache_age, verdict)
        return verdict

    def _is_name_word(self, word, allow=(), tier="chain"):
        w = str(word or "").lower()
        if not w or w in allow or w in self._social_names():
            return False
        if " " in w and all(tok in allow or tok
                            in self._social_names()
                            for tok in w.split()):
            return False
        return self._material_junk(w, tier)

    def _clean_chain(self, chain, allow=()):
        allow = {str(a).lower() for a in allow if a}
        return [w for w in chain or []
                if not self._is_name_word(w, allow)]

    @staticmethod
    def _person_allow(cand):
        allow = set()
        allow.update(str(a).lower()
                     for a in (cand or {}).get("allow") or [])
        person = (cand or {}).get("person") or {}
        allow.update(re.findall(
            r"[a-z]+", str(person.get("name") or "").lower()))
        ep = (cand or {}).get("episode") or {}
        allow.update(re.findall(
            r"[a-z]+", str(ep.get("person") or "").lower()))
        return allow

    def _gist_name_words(self, gist, allow=()):
        """Name words a quoted gist would smuggle into a thought
        even with a clean chain (headline names, rare leaves)."""
        return [w for w in dict.fromkeys(
                    re.findall(r"[a-z]+", str(gist or "").lower()))
                if self._is_name_word(w, allow, tier="gist")]

    # ---------- field coherence ----------
    _SEED_FIELD = {"curiosity": "mind", "question": "education",
                   "wonder": "mind", "safety": "feelings",
                   "calm": "feelings", "play": "life",
                   "joy": "feelings", "love": "feelings",
                   "care": "feelings", "trust": "feelings",
                   "hunger": "life", "food": "life",
                   "sleep": "life", "dream": "mind",
                   "rest": "life", "people": "life",
                   "talk": "life", "listen": "life",
                   "see": "mind", "hear": "mind",
                   "world": "general", "learn": "education",
                   "remember": "mind", "imagine": "mind"}
    _GLUE = {"general", "life", "feelings", "mind", "people"}

    def _field_of(self, word):
        w = str(word or "").lower()
        return (FIELD_LEXICON.get(w) or self._SEED_FIELD.get(w)
                or (self.store.node(w) or {}).get("field")
                or "general")

    def _pair_coherent(self, a, b):
        """One chain step keeps field company when: same field,
        a general word, an everyday/seed glue word crossing into
        a domain (trust beside a shop, curiosity beside an
        exam), or a crossing the mind has actually lived twice
        on both sides with a lived edge/episode between them.
        A stored glue field alone earns nothing -- turkey
        (stored life) beside company is a headline juxtaposition,
        not glue, until living earns the crossing."""
        fa, fb = self._field_of(a), self._field_of(b)
        if fa == fb or "general" in (fa, fb):
            return True
        for w, f in ((a, fa), (b, fb)):
            if f in self._GLUE and (w in FIELD_LEXICON
                                    or w in SEED_WORDS):
                return True
        na, nb = self.store.node(a) or {}, self.store.node(b) or {}
        if (na.get("lived_support") or 0) >= 2 \
                and (nb.get("lived_support") or 0) >= 2:
            try:
                e = self.store.edge_weight(a, b) \
                    or self.store.edge_weight(b, a)
            except Exception:
                e = None
            if e and e.get("lived"):
                return True
            try:
                return bool(self.store.episode_pair(a, b))
            except Exception:
                return False
        return False

    def field_coherence(self, chain):
        chain = [str(w).lower() for w in chain or []]
        if len(chain) < 2:
            return 0.0
        pairs = [self._pair_coherent(a, b)
                 for a, b in zip(chain, chain[1:])]
        return round(sum(pairs) / len(pairs), 3)

    def _lived_common(self, word):
        """Preference score: lived-thrice, everyday/seed words
        and common hubs outrank rare leaves as thought material."""
        w = str(word or "").lower()
        node = self.store.node(w) or {}
        lived = node.get("lived_support") or 0
        everyday = w in FIELD_LEXICON or w in SEED_WORDS
        degree = self._degree(w) if node else 0
        score = 0.0
        if lived >= 3:
            score += 1.2
        elif lived:
            score += 0.3
        if everyday:
            score += 0.9
        if degree >= 24:
            score += 0.7
        elif degree >= 12:
            score += 0.25
        if not everyday and lived <= 2 and degree < 24:
            # rare label that slipped in via an allow/anchor:
            # circular visits/support are not grounding
            score -= 0.8
            if (node.get("visits") or 0) >= 10:
                score -= 0.3
        return score

    def _statement_episodes(self, episodes):
        """Episodes carrying a declarative sentence: the only
        episodes recall/scene/imagine may quote or borrow from
        as lived material. Question episodes still teach words
        and edges at ingestion; they never echo as thoughts."""
        return [e for e in episodes
                if statement_gist(e.get("text"), e.get("source"))]

    # ---------- provenanced evidence (FIX5) ----------
    def _path_evidence(self, a, b, path):
        """One graph path, source-tagged lived/book by its edges,
        citing both endpoints. No path -> honestly ungrounded."""
        if not path or a not in path or b not in path:
            return f"[ungrounded] no grounded path yet for {a} and {b}"
        lived = []
        for x, y in zip(path, path[1:]):
            e = None
            try:
                e = self.store.edge_weight(x, y)
            except Exception:
                pass
            lived.append(bool(e and e.get("lived")))
        tag = ("lived graph path" if lived and all(lived)
               else "book graph path" if not any(lived)
               else "lived+book graph path")
        return f"[{tag}] {' -> '.join(path)}"

    def _episode_evidence(self, e, a, b):
        """One episode, id + source tag, citing both tokens.
        Only its declarative sentence may be quoted: a question
        episode is tagged asked (never lived) and its wording
        withheld, and a gist carrying headline names is not
        quoted either -- provenance without the junk."""
        src = str(e.get("source") or "lived")
        gist = statement_gist(e.get("text"), src)
        if src in ("conceptnet", "wordnet"):
            kind = "book"
        elif not gist and asked_episode(e):
            kind = "asked"
        else:
            kind = "lived"
        eid = e.get("id")
        id_part = f" #{eid}" if eid is not None else ""
        allow = re.findall(r"[a-z]+",
                           str(e.get("person") or "").lower())
        if gist and not self._gist_name_words(gist, allow):
            return (f"[{kind} episode{id_part} via {src}] "
                    f"\"{_clip(gist, 130)}\" holds {a} and {b}")
        return (f"[{kind} episode{id_part} via {src}] "
                f"holds {a} and {b}")

    def _evidence_for(self, cand, a, b, path):
        """Single provenanced source: the candidate's episode if
        it truly holds both tokens, else one graph path."""
        e = cand.get("episode")
        if e and a in (e.get("words") or []) \
                and b in (e.get("words") or []):
            return self._episode_evidence(e, a, b)
        return self._path_evidence(a, b, path)

    # ---------- material helpers ----------
    def _walk(self, start, steps=4, allow=()):
        chain = [start]
        cur = start
        for _ in range(steps - 1):
            nbs = [n for n in self._neighbours(cur)
                   if n["name"] not in chain
                   and n["name"] not in _NON_ENGLISH_STRONG
                   and not self._is_name_word(n["name"], allow)]
            if not nbs:
                break
            # field-coherent steps first, then lived/common
            # material: a walk that hops fields through rare
            # leaves is the turkey/company nonsense chain
            coherent = [n for n in nbs
                        if self._pair_coherent(cur, n["name"])]
            if coherent:
                nbs = coherent
            nbs.sort(key=lambda n: -(
                n.get("weight", 0)
                + 0.35 * self._lived_common(n["name"])
                - 0.60 * self._fatigue(n["name"])
                + self.rng.uniform(0, 0.25)))
            cur = self.rng.choice(nbs[:5])["name"]
            chain.append(cur)
        return chain

    def _best_window(self, words):
        """Episode window that is field-coherent and fresh: the
        old fatigue-only window quoted headline juxtapositions
        (turkey/company/education/talks) as recall chains."""
        if len(words) <= 3:
            return words[:5]
        best, best_key = None, None
        for start in range(len(words) - 2):
            for end in range(start + 3,
                             min(len(words), start + 5) + 1):
                win = words[start:end]
                # coherence first, then rotate away from fatigued
                # material so the same episode does not headline
                # the same window (and wording) every recall
                key = (self.field_coherence(win) >= 0.5,
                       self.field_coherence(win)
                       - 0.22 * sum(self._fatigue(w) for w in win)
                       + self.rng.uniform(0, 0.20),
                       len(win))
                if best_key is None or key > best_key:
                    best, best_key = win, key
        return best or words[:5]

    def _fresh_material(self, limit=30):
        """Random graph material, lived/common first: random
        corpus leaves are where name junk entered own thoughts."""
        rows = [r["name"] for r in
                self.store.random_nodes(limit=limit * 3)
                if r["name"] not in _NON_ENGLISH_STRONG
                and not self._is_name_word(r["name"])]
        rows = list(dict.fromkeys(rows))
        rows.sort(key=lambda w: -(
            0.7 * self._lived_common(w) - 2.2 * self._fatigue(w)
            + self.rng.uniform(0, 1.6)))
        return rows[:limit]

    def _episodes(self, broadcast):
        # Broadcast carries only the freshest few episodes; when
        # those are sensed headline junk (name-polluted news),
        # recall/scene/imagine starved entirely and every tick
        # fell back to a question. Widen to the recent lived
        # pool behind the broadcast so clean memories remain
        # reachable; fatigue scoring still rotates among them.
        eps = []
        mem = (broadcast or {}).get("memory") or {}
        for e in mem.get("episodes_full") or []:
            eps.append(e)
        try:
            eps += self.store.recent_episodes(30)
        except Exception:
            pass
        seen, out = set(), []
        for e in eps:
            key = e.get("id")
            if key is None:
                key = str(e.get("text") or "")[:80]
            if key in seen or not e.get("words"):
                continue
            seen.add(key)
            out.append(e)
        return out

    def _people(self):
        fn = getattr(self.store, "people_list", None)
        if fn:
            try:
                return fn(20)
            except Exception:
                pass
        try:
            rows = self.store.db.execute(
                "SELECT * FROM people ORDER BY interactions DESC "
                "LIMIT 20").fetchall()
            return [dict(r) for r in rows]
        except Exception:
            return []

    def _directed(self, words):
        fn = getattr(self.store, "directed_edges", None)
        if fn:
            try:
                return fn(words, limit=6)
            except Exception:
                return []
        return []

    # ---------- modes ----------
    def _recall_cand(self, broadcast, need, anchor=None,
                     exclude=()):
        eps = self._episodes(broadcast)
        if not eps:
            return None
        if anchor:
            hit = [e for e in eps if anchor in (e.get("words") or [])]
            if not hit:
                try:
                    hit = self.store.recall(anchor, limit=3)
                except Exception:
                    hit = []
            if hit:
                eps = hit
        # only statement episodes are recall material: a pure
        # question episode has no gist to remember, quoting it
        # is the ask-echo defect
        eps = self._statement_episodes(eps)
        if exclude:
            eps = [e for e in eps
                   if str(e.get("text", ""))[:60] not in exclude]
        if not eps:
            return None
        # prefer an episode touching the current need words, but
        # fatigue episodes just recalled: same memory on loop is
        # the duplicate source, fresh material must win. An
        # episode whose gist carries headline names (sensed
        # news) is skipped for the next-best clean memory --
        # cleaning only the chain would still quote the names.
        want = set(NEED_WORDS.get(need, []))
        def _ep_score(e):
            return (1.2 * len(want & set(e["words"]))
                    - 2.6 * self._fatigue("ep:" + str(e.get("text", ""))[:60])
                    + self.rng.uniform(0, 0.9))
        e = None
        for cand_e in sorted(eps, key=_ep_score, reverse=True):
            allow = re.findall(
                r"[a-z]+",
                str(cand_e.get("person") or "").lower())
            gist = statement_gist(cand_e.get("text"),
                                  cand_e.get("source"))
            if not self._gist_name_words(gist, allow):
                e = cand_e
                break
        if e is None:
            return None
        allow = re.findall(r"[a-z]+",
                           str(e.get("person") or "").lower())
        words = [w for w in self._clean_chain(e["words"], allow)
                 if self.store.node(w)
                 and w not in _NON_ENGLISH_STRONG]
        # window rotation: the same episode can honestly yield
        # different chains (different sub-moments), fatigued by
        # how often its opening word was used recently -- but
        # only field-coherent windows may headline
        chain = self._best_window(words)
        if len(chain) < 2:
            return None
        feeling = e.get("emotion") or (
            (broadcast or {}).get("emotion") or {}).get("feelings", "")
        return {"kind": "recall", "method": "recall", "chain": chain,
                "episode": e, "feeling_tag": feeling}

    def _social_cand(self, broadcast, need):
        people = self._people()
        if not people:
            return None
        p = max(people[:8], key=lambda q: (
            q.get("trust", 0.5) + q.get("affection", 0.5)
            - 0.9 * self._fatigue("person:" + str(q.get("name")))
            + self.rng.uniform(0, 0.3)))
        eps = []
        fn = getattr(self.store, "person_episodes", None)
        if fn:
            try:
                eps = fn(p["name"], 3)
            except Exception:
                eps = []
        words = []
        for e in eps:
            words += [w for w in (e.get("words") or [])
                      if self.store.node(w)]
        chain = list(dict.fromkeys(
            words[:3] + ["trust", "care"]))[:5]
        # the person themselves may stay (socially lived);
        # other headline names in their episodes may not
        allow = re.findall(r"[a-z]+",
                           str(p.get("name") or "").lower())
        chain = [w for w in self._clean_chain(chain, allow)
                 if self.store.node(w)
                 and w not in _NON_ENGLISH_STRONG] or ["people"]
        return {"kind": "social", "method": "social", "chain": chain,
                "person": p, "episode": eps[0] if eps else None}

    def _imagine_cand(self, broadcast, need, seeds, exclude=()):
        # borrow only from statement episodes: a scene staged
        # on an asker's question words is echo, not imagination
        eps = [e for e in self._statement_episodes(
                   self._episodes(broadcast))
               if str(e.get("text", ""))[:60] not in exclude]
        base = []
        base_ep = None
        if eps:
            base_ep = max(eps, key=lambda e: (
                -1.6 * self._fatigue("ep:" + str(e.get("text", ""))[:60])
                + self.rng.uniform(0, 0.7)))
            allow = re.findall(
                r"[a-z]+",
                str(base_ep.get("person") or "").lower())
            base = [w for w in self._clean_chain(
                        base_ep["words"], allow)
                    if self.store.node(w)
                    and w not in _NON_ENGLISH_STRONG][:3]
        need_words = sorted(
            [w for w in NEED_WORDS.get(need, []) if self.store.node(w)],
            key=lambda w: self._fatigue(w))
        chain = list(dict.fromkeys(base + need_words + seeds[:1]))[:5]
        if len(chain) < 2:
            chain = self._walk(seeds[0], 4) if seeds else chain
        if len(chain) < 2:
            return None
        return {"kind": "imagine", "method": "imagine",
                "chain": chain, "need": need, "episode": base_ep}

    def _skeleton_cands(self, seeds, need, broadcast):
        """deep_mind skeletons as free-thinking generation methods."""
        try:
            from deep_mind import idea_skeletons
        except Exception:
            return []
        if not seeds:
            return []
        anchor = seeds[0]
        assoc, seen = [], set()
        for s in seeds[:3]:
            for nb in self._neighbours(s, limit=12):
                w = nb["name"]
                if w in seen or w in seeds \
                        or w in _NON_ENGLISH_STRONG \
                        or self._is_name_word(w, seeds):
                    continue
                seen.add(w)
                node = self.store.node(w) or {}
                assoc.append({
                    "word": w, "field": node.get("field", "general"),
                    "strength": round(min(1.0, nb.get("weight", 1) / 3), 3),
                    "why": f"linked to {s} in lived memory"})
        # fatigued associates yield: the same top-strength slate
        # every tick is what made skeleton headlines repeat;
        # lived/common and field-coherent associates lead, so a
        # skeleton chain is not built on rare leaves
        assoc.sort(key=lambda a: -(
            a["strength"] + 0.3 * self._lived_common(a["word"])
            + (0.1 if self._pair_coherent(anchor, a["word"])
               else 0.0)
            - 0.35 * self._fatigue(a["word"])
            + self.rng.uniform(0, 0.15)))
        assoc = assoc[:8]
        if not assoc:
            return []
        memories = []
        for e in self._statement_episodes(
                self._episodes(broadcast))[:6]:
            gist = statement_gist(e.get("text"),
                                  e.get("source"))
            allow = re.findall(
                r"[a-z]+", str(e.get("person") or "").lower())
            if gist and not self._gist_name_words(gist, allow):
                memories.append(
                    {"gist": gist[:160],
                     "source": e.get("source", "lived")})
        rel_by_word = {}
        try:
            for r in self.store.relations_for(
                    [a["word"] for a in assoc] + seeds, limit=40):
                # uncorroborated book arrows never drive a thought,
                # and neither do arrows touching name junk
                if r.get("source") == "book" and not r.get("corroborated"):
                    continue
                if self._is_name_word(r["a"], seeds) \
                        or self._is_name_word(r["b"], seeds):
                    continue
                rel_by_word.setdefault(r["a"], []).append(r)
                rel_by_word.setdefault(r["b"], []).append(r)
        except Exception:
            rel_by_word = {}
        root = {"object": anchor, "action": "change",
                "real_need_underneath": ROOT_NEED.get(need, "competence"),
                "constraints": [], "constraints_inferred": True}
        try:
            skels = idea_skeletons(
                f"free thought about {anchor}", seeds, root, assoc,
                memories, rel_by_word)
        except Exception:
            return []
        out = []
        for idx, sk in enumerate(skels):
            # Each skeleton method walks a rotated associate
            # slice: four methods on the identical top-3 chain
            # meant repeat suppression killed three forms
            # (analogy/warning/plan) as duplicates of whichever
            # won first, concentrating emits in one form.
            head = [a["word"] for a in assoc[:2]]
            tail = assoc[(2 + idx) % len(assoc)]["word"] \
                if len(assoc) > 2 else None
            rot = head + ([tail] if tail and tail not in head
                          else [])
            chain = [anchor] + rot
            out.append({"kind": sk["method"], "method": sk["method"],
                        "chain": list(dict.fromkeys(chain))[:5],
                        "skeleton": sk})
        return out

    # ---------- candidate pool ----------
    def candidates(self, seed_words, goal_words=(), n=5,
                   broadcast=None, activity=None, need=None,
                   method_bias=None, anchored=False, anchor_words=(),
                   light=False, recent_forms=()):
        broadcast = broadcast or {}
        contrib = broadcast.get("contributions") or broadcast
        # ENRICH material: prediction + episodes bias the seeds
        pred = (contrib.get("prediction") or {}).get("expected") or []
        seeds = [w for w in list(seed_words) + list(pred[:2])
                 if self.store.node(w)
                 and w not in _NON_ENGLISH_STRONG
                 and not self._is_name_word(w)]
        if not seeds:
            seeds = self._fresh_material(limit=30)[:6]
        need = need or (contrib.get("goal") or {}).get("need")
        bias = method_bias or {}

        pool = []
        # Several distinct memories/scenes, not one candidate
        # per mode: in a small lived graph the single recall,
        # scene and imagine chains repeat within a few ticks,
        # repeat suppression then rejects the whole slate and
        # the tick falls back to a question. Distinct-episode
        # variants keep cause/plan/analogy material fresh.
        _anchor0 = anchor_words[0] if anchored and anchor_words \
            else None
        _seen_eps = set()
        for _ in range(3 if not light else 2):
            try:
                c = self._recall_cand(contrib, need, _anchor0,
                                      exclude=_seen_eps)
            except Exception:
                c = None
            if not c:
                break
            pool.append(c)
            _seen_eps.add(str(c["episode"].get("text", ""))[:60])
        try:
            c = self._social_cand(contrib, need)
        except Exception:
            c = None
        if c:
            pool.append(c)
        _seen_eps = set()
        for _ in range(2):
            try:
                c = self._imagine_cand(contrib, need, seeds,
                                       exclude=_seen_eps)
            except Exception:
                c = None
            if not c:
                break
            pool.append(c)
            if c.get("episode"):
                _seen_eps.add(
                    str(c["episode"].get("text", ""))[:60])
        # anchored thought: structure/walks grow from the anchor's
        # own neighbourhood, not from prediction filler words
        anchor = anchor_words[0] if (anchored and anchor_words
                                     and anchor_words[0]
                                     not in _NON_ENGLISH_STRONG
                                     and not self._is_name_word(
                                         anchor_words[0])
                                     and self.store.node(anchor_words[0])) else None
        if not light:
            pool += self._skeleton_cands(
                [anchor] if anchor else seeds, need, contrib)
        # graph walks / blend / scene / incubation stay in the pool
        start = anchor or (self.rng.choice(seeds) if seeds else "curiosity")
        pool.append({"kind": "walk", "method": "walk",
                     "chain": self._walk(start, self.rng.randint(3, 5))})
        # second walk/blend from fatigued-rotated material: one
        # candidate per method starved the emit gate into repeats
        fresh = self._fresh_material(limit=30)
        for _fs in fresh[:3]:
            pool.append({"kind": "walk", "method": "walk",
                         "chain": self._walk(_fs,
                                             self.rng.randint(3, 5))})
        others = self._fresh_material(limit=30)
        other = others[0] if others else start
        for _a, _b in [(start, other)] + [
                (fresh[i], others[(i + 1) % len(others)])
                for i in range(min(2, len(fresh)))
                if others]:
            path, _s = graph_path(self.store, _a, _b)
            pool.append({"kind": "blend", "method": "blend",
                         "chain": path or [_a, _b]})
        eps = self._statement_episodes(self._episodes(contrib))
        _scene_eps = sorted(eps, key=lambda e: -(
            -2.6 * self._fatigue("ep:" + str(e.get("text", ""))[:60])
            + self.rng.uniform(0, 0.9)))[:3]
        for ep in _scene_eps:
            _allow = re.findall(
                r"[a-z]+", str(ep.get("person") or "").lower())
            if self._gist_name_words(
                    statement_gist(ep.get("text"),
                                   ep.get("source")), _allow):
                continue
            _ws = [w for w in self._clean_chain(ep["words"], _allow)
                   if self.store.node(w)
                   and w not in _NON_ENGLISH_STRONG]
            ws = self._best_window(_ws)
            if len(ws) >= 3:
                pool.append({"kind": "scene", "method": "scene",
                             "chain": ws, "episode": ep})
        if getattr(self, "incubation", None):
            pool.append({"kind": "incubation", "method": "incubation",
                         "chain": list(self.incubation)})

        # selection: activity match + learned method success bias
        act_method = {"social": "social", "imagine": "imagine",
                      "reflect": "recall", "explore": "blend",
                      "wander": "walk", "blend": "blend"}.get(activity)
        _forms20 = list(recent_forms[-20:])
        def rank(c):
            r = bias.get(c["method"], 0.0)
            if c["method"] == act_method:
                r += 0.35
            if c["method"] in ("recall", "social", "imagine"):
                r += 0.12  # real modes must not starve
            # form fatigue at selection time, on the predicted
            # emitted form: a slate stacked with the dominant
            # form cannot cap it later, however it is scored
            _fc = _forms20.count(predicted_form(c, need))
            r -= 0.04 * _fc
            if len(_forms20) >= 10 and _fc == 0:
                r += 0.15
            # material already fatigued sinks in the slate
            r -= 0.05 * sum(self._fatigue(w)
                            for w in c.get("chain") or [])
            return r + self.rng.uniform(0, 0.18)
        # final demotion sweep: blend paths and incubation
        # chains can still route through name nodes; strip
        # them here (socially-lived person excepted) so no
        # candidate reaching evaluation carries junk material.
        # Then the field-coherence gate: an incoherent chain is
        # repaired to its best coherent contiguous subchain or
        # dropped, never evaluated as a thought candidate.
        for c in pool:
            if anchored and anchor_words:
                c["allow"] = list(anchor_words)
            c["chain"] = self._clean_chain(
                c.get("chain") or [], self._person_allow(c))
        pool = [c for c in pool if len(c.get("chain") or []) >= 2
                and not (set(c["chain"]) & _NON_ENGLISH_STRONG)]
        coherent_pool = []
        for c in pool:
            if self.field_coherence(c["chain"]) >= 0.5:
                coherent_pool.append(c)
                continue
            best = None
            for i in range(len(c["chain"])):
                for j in range(i + 2, len(c["chain"]) + 1):
                    sub = c["chain"][i:j]
                    if self.field_coherence(sub) >= 0.5 and (
                            best is None or len(sub) > len(best)):
                        best = sub
            if best and not (anchored and anchor_words
                             and not set(best) & set(anchor_words)):
                c["chain"] = best
                coherent_pool.append(c)
        if coherent_pool:
            pool = coherent_pool
        else:
            # never fall back to incoherent material: walk
            # field-coherent lived/common ground instead
            starts = ([anchor] if anchor else []) + seeds \
                + self._fresh_material(limit=30)[:6] \
                + ["curiosity", "people", "trust"]
            pool = []
            for s in dict.fromkeys(starts):
                if not s or self._is_name_word(s, anchor_words):
                    continue
                chain = self._walk(s, 4, allow=anchor_words)
                chain = self._clean_chain(chain, anchor_words)
                if len(chain) >= 2 and \
                        self.field_coherence(chain) >= 0.5 and \
                        not (anchored and anchor_words and
                             not set(chain) & set(anchor_words)):
                    pool.append({"kind": "walk", "method": "walk",
                                 "chain": chain,
                                 "allow": list(anchor_words)})
                if len(pool) >= 3:
                    break
        if anchored and anchor_words:
            # an explicit seed is a directed thought: candidates
            # must touch it, else recall/imagine drift unrelated
            touch = [c for c in pool
                     if set(c["chain"]) & set(anchor_words)]
            if touch:
                pool = touch
        pool.sort(key=lambda c: -rank(c))
        # Slate keeps form diversity first, then method
        # diversity, then the rest by rank; identical chains
        # from different modes are one thought, not three.
        out, used_forms, used_methods, used_chains = [], set(), set(), set()
        for _pass in range(3):
            for c in pool:
                if len(out) >= n or c in out:
                    continue
                _chain_key = tuple(c.get("chain") or [])
                if _chain_key in used_chains and _pass < 2:
                    continue
                _form = predicted_form(c, need)
                if _pass == 0 and _form in used_forms:
                    continue
                if _pass == 1 and c["method"] in used_methods:
                    continue
                out.append(c)
                used_forms.add(_form)
                used_methods.add(c["method"])
                used_chains.add(_chain_key)
        out = out[:n]
        keys = []
        for c in out:
            if c.get("episode"):
                keys.append("ep:" + str(c["episode"].get("text", ""))[:60])
            if c.get("person"):
                keys.append("person:" + str(c["person"].get("name")))
            keys += list(c.get("chain") or [])
        self._remember_material(keys)
        return out

    # ---------- evaluation ----------
    def evaluate(self, cand, goal_words=(), recent_chains=(),
                 need=None, broadcast=None, method_bias=None,
                 recent_forms=()):
        chain = cand["chain"]
        self._cache_age += 1
        _key = tuple(chain)
        _hit = self._coh_cache.get(_key)
        if _hit and self._cache_age - _hit[0] < 300:
            coh, paths, ground = _hit[1], _hit[2], _hit[3]
        else:
            coh, paths = coherence(self.store, chain)
            ground = groundedness(self.store, chain)
            if len(self._coh_cache) > 600:
                self._coh_cache.clear()
            self._coh_cache[_key] = (self._cache_age, coh, paths, ground)
        fields = {(self.store.node(w) or {}).get("field", "general")
                  for w in chain}
        recent = {w for c in recent_chains for w in c}
        # semantic suppression: chain-set similarity to recent
        # thoughts, not just word overlap -- same material in new
        # wording is still a repeat and must score down
        cset = set(chain)
        max_jac = 0.0
        same_ends = 0
        for rc in recent_chains:
            rset = set(rc)
            if rset:
                max_jac = max(max_jac, len(cset & rset)
                              / max(1, len(cset | rset)))
            if len(rc) >= 2 and len(chain) >= 2 \
                    and {rc[0], rc[-1]} == {chain[0], chain[-1]}:
                same_ends += 1
        novelty = round(min(1, .5 * len(fields) / max(1, len(chain))
                            + .5 * (1 - len(set(chain) & recent)
                                    / max(1, len(chain))) + .1), 3)
        novelty = round(max(0.0, novelty - 0.45 * max_jac), 3)
        # near-duplicate guard, widened: half a chain re-used
        # is already the repeat the emit gate later rejects,
        # so it must sink in scoring before selection wastes
        # the tick on it and falls back to a question
        repeat_penalty = (0.55 * max(0.0, max_jac - 0.25)
                          + min(0.20, 0.06 * same_ends))
        # form fatigue on the predicted emitted form, share-
        # based: a form filling recent ticks yields steeply
        # once it passes two fifths, an absent form is pulled
        # back in (all six must stay alive, none may dominate)
        form = predicted_form(cand, need)
        _forms20 = list(recent_forms[-20:])
        form_count = _forms20.count(form)
        form_penalty = min(0.18, 0.02 * form_count)
        if form_count >= 8:
            form_penalty += min(0.30, 0.05 * (form_count - 7))
        if len(_forms20) >= 3 and _forms20[-3:] == [form] * 3:
            form_penalty += 0.10
        if len(recent_forms) >= 10 and form_count == 0:
            form_penalty -= 0.09
        goals = set(goal_words) | set(NEED_WORDS.get(need, []))
        value = round(len(set(chain) & goals) / max(1, len(goals)), 3) \
            if goals else .3
        value = round(min(1, value + .25), 3)
        # broadcast match: chain touching enriched material scores up
        contrib = (broadcast or {}).get("contributions") or broadcast or {}
        lit = set((contrib.get("prediction") or {}).get("expected") or [])
        for e in (contrib.get("memory") or {}).get("episodes_full") or []:
            lit |= set(e.get("words") or [])
        bmatch = len(set(chain) & lit) / max(1, len(chain)) if lit else 0
        bias = (method_bias or {}).get(cand.get("method"), 0.0)
        # defence in depth: any name-field word that reached
        # evaluation (direct candidate, stale incubation) sinks
        # the candidate below clean material; socially lived
        # person names are exempt
        _allow = self._person_allow(cand)
        name_penalty = 0.35 * sum(
            1 for w in chain if self._is_name_word(w, _allow))
        fcoh = self.field_coherence(chain)
        # lived/common material preferred over rare leaves, and
        # field-incoherent chains sink below coherent ones even
        # when a direct candidate bypassed the pool gate
        material = sum(self._lived_common(w) for w in chain) \
            / max(1, len(chain))
        score = round(max(0, min(1, .36 * coh + .22 * ground
                                 + .16 * novelty + .14 * value
                                 + .12 * bmatch + bias
                                 + .04 * material
                                 - .25 * max(0.0, 0.5 - fcoh)
                                 - repeat_penalty - form_penalty
                                 - name_penalty)), 3)
        return {**cand, "coherence": coh, "groundedness": ground,
                "novelty": novelty, "value": value, "score": score,
                "paths": paths, "broadcast_match": round(bmatch, 3),
                "field_coherence": fcoh,
                "repeat_similarity": round(max_jac, 3)}

    # ---------- evidence-derived composition ----------
    # No fixed sentence frame with swapped nouns: each thought
    # is assembled from clauses built out of the actual evidence
    # of that moment (episode wording, path edges and their
    # lived/book status, field crossings, weakest link weight,
    # feeling tag, person trust/affection, skeleton structure
    # source, failure-cause source), ordered by the salience of
    # those facts. Method/form labels only guide the search;
    # wording derives from content and construction varies by
    # evidence type.
    def _sentence(self, text, limit=170):
        """First whole sentence(s) up to limit; never a _clip
        truncation with an ellipsis in a headline."""
        return whole_clause(text, limit)

    def _facts(self, chain, path):
        fields = {w: (self.store.node(w) or {}).get("field",
                                                    "general")
                  for w in chain}
        edges = []
        for x, y in zip(path or [], (path or [])[1:]):
            try:
                e = self.store.edge_weight(x, y) \
                    or self.store.edge_weight(y, x)
            except Exception:
                e = None
            edges.append((x, y, (e or {}).get("weight") or 0.0,
                          bool(e and e.get("lived"))))
        weakest = min(edges, key=lambda e: e[2]) if edges else None
        crossings = [(x, fields.get(x), fields.get(y))
                     for x, y, _w, _l in edges
                     if fields.get(x) != fields.get(y)]
        lived_frac = (sum(1 for e in edges if e[3])
                      / len(edges)) if edges else 0.0
        return {"fields": fields, "edges": edges,
                "weakest": weakest, "crossings": crossings,
                "lived_frac": lived_frac}

    @staticmethod
    def _assemble(clauses):
        """Join fact clauses; connector choice follows clause
        kinds (contrast/cause/sequence), not a fixed frame."""
        out = ""
        for kind, text in clauses:
            text = text.strip().rstrip(".")
            if not text:
                continue
            if not out:
                out = text[0].upper() + text[1:]
            elif kind == "contrast":
                out += f", but {text}"
            elif kind == "cause":
                out += f", because {text}"
            elif kind == "question":
                out += f". {text[0].upper() + text[1:]}?"
            else:
                out += f"; {text}"
        if out and not out.endswith("?"):
            out += "."
        return out

    def thought(self, cand, need=None):
        _allow = self._person_allow(cand)
        chain = [w for w in self._clean_chain(cand["chain"],
                                              _allow)
                 if w not in _STOP
                 and w not in _NON_ENGLISH_STRONG]
        if len(chain) < 2:
            # nothing clean left: keep the original so the
            # gate can reject it by name, never emit it
            chain = [w for w in cand["chain"]
                     if w not in _STOP
                     and w not in _NON_ENGLISH_STRONG] \
                or cand["chain"]
        method = cand.get("method") or cand.get("kind") or "walk"
        a, b = chain[0], chain[-1]
        mid = chain[1] if len(chain) > 1 else a
        _pk = (a, b)
        _phit = self._path_cache.get(_pk)
        if _phit and self._cache_age - _phit[0] < 300:
            path, s = _phit[1], _phit[2]
        else:
            path, s = graph_path(self.store, a, b)
            if len(self._path_cache) > 600:
                self._path_cache.clear()
            self._path_cache[_pk] = (self._cache_age, path, s)
        if path and any(self._is_name_word(w, _allow)
                        for w in path[1:-1]):
            # a route through headline names is not evidence a
            # thought may quote; only a direct edge survives
            try:
                direct = self.store.edge_weight(a, b) \
                    or self.store.edge_weight(b, a)
            except Exception:
                direct = None
            path = [a, b] if direct else None
        if not path and len(chain) > 2:
            ok = True
            for x, y in zip(chain, chain[1:]):
                try:
                    e = self.store.edge_weight(x, y) \
                        or self.store.edge_weight(y, x)
                except Exception:
                    e = None
                if not e:
                    ok = False
                    break
            if ok:
                path = list(chain)
        ev_path = " -> ".join(path) if path else f"{a} -> {b}"
        facts = self._facts(chain, path)
        fields, weakest = facts["fields"], facts["weakest"]
        weak = weakest[1] if weakest else mid
        weak_w = weakest[2] if weakest else 0.0
        directed = [d for d in self._directed(chain)
                    if not self._is_name_word(d.get("a"), _allow)
                    and not self._is_name_word(d.get("b"), _allow)]
        form = FORM_BY_METHOD.get(method, "question")
        if method in ("walk", "incubation"):
            form = {"seek": "question", "safety": "warning",
                    "play": "analogy", "care": "analogy",
                    "calm": "plan", "rage": "warning",
                    "grief": "question"}.get(need, "question")
        if need == "safety" and method == "blend":
            form = "warning"
        if need == "seek" and method == "recall" \
                and hash(tuple(chain)) % 2:
            form = "question"
        evidence = self._evidence_for(cand, a, b, path)
        connection = [a, b]
        consequence = ""
        text = ""
        _recall_gist = ""
        if method == "recall" and cand.get("episode"):
            _recall_gist = statement_gist(
                cand["episode"].get("text"),
                cand["episode"].get("source"))
            if self._gist_name_words(_recall_gist, _allow):
                _recall_gist = ""
        if method == "recall" and cand.get("episode") \
                and _recall_gist:
            e = cand["episode"]
            tag = cand.get("feeling_tag") or ""
            evidence = self._episode_evidence(e, a, b) \
                + (f" (feeling then: {tag})" if tag else "")
            gist = self._sentence(_recall_gist, 110)
            gist = gist[0].lower() + gist[1:] if gist else ""
            others = [w for w in self._clean_chain(
                          e.get("words") or [], _allow)
                      if w not in (a, b)]
            other = others[0] if others else mid
            memory = ("fact", f"in that memory, {gist}")
            feeling = ("fact", f"{tag} was attached to {b} then") \
                if tag and tag != "safety" else None
            if form == "question":
                ask = ("question",
                       f"does {b} still carry that meaning, "
                       f"or has {other} changed it since")
                clauses = [memory, ask] if not feeling else \
                    [feeling, memory, ask]
                consequence = (f"Answering tells me whether {b} "
                               f"still weighs what it weighed "
                               f"beside {other}.")
            else:
                form = "cause"
                present = ("cause",
                           f"{b} still arrives with {other} "
                           f"beside it in my mind")
                clauses = [memory, present] if not feeling else \
                    [feeling, memory, present]
                consequence = (f"Expect the old feeling at {b} "
                               f"first, then check whether the "
                               f"present earns it.")
            text = self._assemble([c for c in clauses if c])
        elif method == "social" and cand.get("person"):
            p = cand["person"]
            trust = p.get("trust", 0.5)
            aff = p.get("affection", 0.5)
            inter = p.get("interactions", 0)
            ep_words = [w for w in self._clean_chain(
                            (cand.get("episode") or {}).get(
                                "words") or [], _allow)
                        if w not in (a, b)]
            other = ep_words[0] if ep_words else mid
            form = "warning" if trust < 0.5 else "question"
            trust_clause = ("fact",
                f"{p['name']} trusts me at {trust:.2f} after "
                f"{inter} exchanges")
            aff_clause = ("fact",
                f"affection sits at {aff:.2f}, "
                + ("warm enough to ask plainly" if aff > 0.6
                   else "not warm enough to assume"))
            if form == "warning":
                risk = ("contrast",
                        f"pushing for {b} through {a} now could "
                        f"cost more trust than it gains")
                clauses = [trust_clause, risk, aff_clause] \
                    if trust < 0.35 else [aff_clause, trust_clause,
                                          risk]
                consequence = (f"Repair before request: one kept "
                               f"promise around {other} first.")
            else:
                ask = ("question",
                       f"would {p['name']} hear {b} as care "
                       f"through {a}, or as a request")
                clauses = [trust_clause, ask] if aff <= 0.6 else \
                    [aff_clause, trust_clause, ask]
                consequence = (f"Asking through {a} keeps the "
                               f"door open; assuming closes it.")
            text = self._assemble(clauses)
        elif method == "imagine":
            form = "plan"
            need_name = cand.get("need") or need or "seek"
            stages = " then ".join(chain)
            ep = cand.get("episode") or {}
            ep_other = [w for w in self._clean_chain(
                            ep.get("words") or [], _allow)
                        if w not in chain]
            scene = ("fact", f"stage {stages}"
                     + (f", crossing from {fields.get(a)} "
                        f"into {fields.get(b)}"
                        if fields.get(a) != fields.get(b)
                        else ""))
            feed = ("fact", f"the {need_name} need is what "
                            f"this scene is really feeding")
            gap = ("contrast", f"if {b} does not follow {mid}, "
                               f"the gap names the missing piece")
            clauses = [scene, feed, gap]
            if ep:
                borrow = ("fact",
                          f"the scene borrows "
                          f"{ep_other[0] if ep_other else a} "
                          f"from a lived moment beside {a}")
                clauses.insert(0, borrow)
            # construction follows the driving need: seeking
            # leads with the test, rage with the gap, play
            # with the scene itself
            if need_name == "seek":
                clauses = [gap, scene, feed] + \
                    ([borrow] if ep else [])
            elif need_name == "rage":
                clauses = [feed, gap, scene]
            elif need_name in ("safety", "calm"):
                clauses = [feed, scene, gap]
            text = self._assemble(clauses)
            consequence = (f"Run the smallest version through "
                           f"{mid}; failure there is information, "
                           f"not defeat.")
        elif cand.get("skeleton"):
            sk = cand["skeleton"]
            src = str(sk.get("structure_source") or "")
            consequence = (f"First step: {sk.get('first_step', '')} "
                           f"Risk: {sk.get('risk', '')}")
            if method == "inversion":
                causes = sk.get("failure_causes") or []
                grounded = [c for c in causes
                            if c.get("source") in (
                                "failure-memory", "relation",
                                "request-relation", "book-relation")
                            and c.get("evidence")]
                lived_causes = [c for c in grounded
                                if c.get("source") in (
                                    "failure-memory", "relation")]
                if grounded:
                    worst = grounded[0]
                    form = "warning"
                    tag = ("lived" if lived_causes else "book")
                    evidence = (f"[{tag} failure evidence: "
                                f"{worst.get('source')}] "
                                f"{self._sentence(worst.get('evidence'), 150)} "
                                f"joins {a} and {b}")
                    label = self._sentence(worst.get("label"), 90)
                    ev_gist = self._sentence(
                        worst.get("evidence"), 110)
                    if worst.get("source") == "failure-memory":
                        clauses = [
                            ("fact", f"memory names the failure: "
                                     f"{ev_gist}"),
                            ("fact", f"{label} sits between {a} "
                                     f"and {b}"),
                            ("fact", f"deal with it before "
                                     f"reaching for {b}")]
                    else:
                        clauses = [
                            ("fact", f"the arrow in memory is "
                                     f"{ev_gist}"),
                            ("contrast", f"{label} blocks {a} "
                                         f"before {b} can hold"),
                            ("fact", f"remove that block first, "
                                     f"then retest {b}")]
                    text = self._assemble(clauses)
                    consequence = (
                        f"First step: {self._sentence(worst.get('removal') or sk.get('first_step'), 130)}. "
                        f"Risk: {sk.get('risk', '')}")
                else:
                    form = "question"
                    evidence = (self._path_evidence(a, b, path)
                                + "; no lived failure evidence yet, "
                                  "structural prior only")
                    clauses = [
                        ("fact", f"memory holds {ev_path}"),
                        ("contrast", f"no failure in it names "
                                     f"where {a} breaks toward {b}"),
                        ("question", f"is {weak} the fragile "
                                     f"step, or only a guess")]
                    if facts["lived_frac"] < 0.5:
                        clauses.insert(1, ("fact",
                            "most of that path is book knowledge, "
                            "not lived"))
                    text = self._assemble(clauses)
                    consequence = (f"Observe or test {weak} small; "
                                   f"a real failure or success "
                                   f"would earn a warning.")
            else:
                core = self._sentence(sk.get("core_concept"), 150)
                why = self._sentence(sk.get("why_it_works"), 150)
                clauses = []
                if src == "relation":
                    clauses.append(("fact",
                        f"a lived arrow around {a} gives "
                        f"this its structure"))
                core_clause = ("fact",
                               core[0].lower() + core[1:]
                               if core else core)
                crossing_clause = None
                if fields.get(a) != fields.get(b):
                    crossing_clause = ("fact",
                        f"it crosses from {fields.get(a)} "
                        f"into {fields.get(b)} at {mid}")
                # clause order follows the evidence: a field
                # crossing leads when the structure is only a
                # prior, the core leads when memory grounds it
                if crossing_clause and src in (
                        "structural-prior", "field-prior",
                        "association", ""):
                    clauses += [crossing_clause, core_clause]
                else:
                    clauses.append(core_clause)
                    if crossing_clause:
                        clauses.append(crossing_clause)
                if why and not any(p in why.lower()
                                   for p in _BOILERPLATE):
                    clauses.append(("cause",
                                    why[0].lower() + why[1:]))
                clauses.append(("fact",
                    f"it serves {sk.get('who_it_serves', 'people')}"))
                # One clause from the strongest path fact of this
                # moment (weakest link, lived/book mix, route
                # length, familiarity of the anchor), placed by
                # its salience: skeleton wording now varies with
                # the evidence state, not only with the core text.
                _node_a = self.store.node(a) or {}
                _visits = _node_a.get("visits") or 0
                _fact_cands = []
                if weakest and weak_w < 0.35:
                    _fact_cands.append((0.5 - weak_w, (
                        "contrast",
                        f"the {weak} step carries the least "
                        f"weight on that path, {weak_w:.2f}")))
                if facts["edges"] and facts["lived_frac"] >= 0.75:
                    _fact_cands.append((
                        facts["lived_frac"] - 0.4, (
                            "fact",
                            "most steps on that path are lived, "
                            "not read")))
                elif facts["edges"] and facts["lived_frac"] <= 0.25:
                    _fact_cands.append((0.35, (
                        "contrast",
                        "that path is mostly book knowledge, so "
                        "the transfer is unproven")))
                if path and len(path) >= 5:
                    _fact_cands.append((0.3, (
                        "fact",
                        f"the route passes through {mid} before "
                        f"it reaches {b}")))
                if _visits == 0:
                    _fact_cands.append((0.28, (
                        "fact", f"{a} is still new to me")))
                elif _visits >= 20:
                    _fact_cands.append((0.28, (
                        "fact",
                        f"{a} is familiar ground by now")))
                if _fact_cands:
                    _sal, _clause = max(_fact_cands,
                                        key=lambda c: c[0])
                    if _sal >= 0.45:
                        clauses.insert(0, _clause)
                    else:
                        clauses.insert(len(clauses) - 1, _clause)
                text = self._assemble(clauses)
                if src:
                    evidence = (self._evidence_for(cand, a, b, path)
                                + f" (skeleton structure: {src})")
        elif form == "cause" or directed:
            if directed:
                d = directed[0]
                form = "cause"
                connection = [d["a"], d["b"]]
                evidence = (f"[lived intervention edge] {d['a']} => "
                            f"{d['b']} (weight {d.get('weight')}, "
                            f"deliberate action before outcome)")
                strength = ("strong" if (d.get("weight") or 0) >= 1.5
                            else "modest")
                text = self._assemble([
                    ("fact", f"when I deliberately did {d['a']}, "
                             f"{d['b']} followed"),
                    ("fact", f"that {strength} intervention edge "
                             f"is earned causation, not "
                             f"co-occurrence"),
                    ("fact", f"{d['a']} is a lever I can pull "
                             f"again")])
                consequence = (f"Pull {d['a']} when {d['b']} is "
                               f"wanted; watch for the same outcome.")
            else:
                form = "question"
        if not text:
            # generic forms assembled from path facts: weakest
            # edge, field crossings, lived/book mix, chain length
            crossing = facts["crossings"][0] \
                if facts["crossings"] else None
            bookish = facts["lived_frac"] < 0.5
            if form == "warning":
                clauses = []
                if weakest and not weakest[3]:
                    clauses.append(("fact",
                        f"{weak} is only book knowledge on the "
                        f"way from {a} to {b}"))
                elif weakest and weak_w < 0.8:
                    clauses.append(("fact",
                        f"the {weakest[0]} to {weak} step is "
                        f"thin, weight {weak_w:.2f}"))
                else:
                    clauses.append(("fact",
                        f"{a} reaches {b} through {ev_path}"))
                if crossing:
                    clauses.append(("fact",
                        f"the crossing from {crossing[1]} into "
                        f"{crossing[2]} happens at {crossing[0]}"))
                clauses.append(("contrast",
                    f"leaning on {b} before {weak} is tested "
                    f"risks the whole chain"))
                text = self._assemble(clauses)
                consequence = (f"Strengthen {weak} before "
                               f"leaning on {b}.")
            elif form == "analogy":
                clauses = []
                if fields.get(a) != fields.get(b):
                    clauses.append(("fact",
                        f"{a} lives in {fields.get(a)}, {b} in "
                        f"{fields.get(b)}, and {mid} joins them"))
                    clauses.append(("fact",
                        f"borrowing how {a} reaches {mid} could "
                        f"move {b} the same way"))
                else:
                    clauses.append(("fact",
                        f"{a}, {mid} and {b} share the "
                        f"{fields.get(a)} field"))
                    clauses.append(("fact",
                        f"the move from {a} to {mid} turned once "
                        f"more may reach {b}"))
                if bookish:
                    clauses.append(("contrast",
                        "the path is mostly book knowledge, so "
                        "the transfer is unproven"))
                text = self._assemble(clauses)
                consequence = (f"Try the borrowed move through "
                               f"{mid} once, small, and see if "
                               f"{b} answers.")
            elif form == "plan":
                steps = path or chain
                clauses = [("fact",
                    " then ".join(steps) if len(steps) > 2 else
                    f"start at {a}, earn {b}")]
                if weakest:
                    clauses.append(("fact",
                        f"test {weak} early, where the path is "
                        f"thinnest at weight {weak_w:.2f}"))
                clauses.append(("contrast",
                    f"stop if {b} does not move; each stage "
                    f"can end the plan honestly"))
                text = self._assemble(clauses)
                consequence = (f"Each step either firms the path "
                               f"or shows where it was imagined.")
            else:
                form = "question"
                clauses = [("fact",
                    f"memory holds {ev_path}")]
                if bookish:
                    clauses.append(("contrast",
                        "that contact is mostly book knowledge, "
                        "not lived cause"))
                clauses.append(("question",
                    f"does {mid} truly carry {a} toward {b}, "
                    f"or does {weak} move both"))
                text = self._assemble(clauses)
                consequence = (f"A deliberate test around {a} "
                               f"would separate cause from "
                               f"coincidence.")
        if not all(w.lower() in evidence.lower()
                   for w in connection[:2]):
            evidence = self._evidence_for(cand, connection[0],
                                          connection[1], path)
        # gate annotations: name material that survived every
        # demotion above must fail emit -- chain words, a
        # capitalised proper name mid-sentence, or a hard-name
        # token smuggled into composed text by a skeleton core,
        # a phrase node or quoted evidence (chartered company)
        _name_chain = [w for w in chain
                       if self._is_name_word(w, _allow)]
        _name_text = [w.lower() for w in re.findall(
                          r"(?<=[a-z,;] )[A-Z][a-z]{2,}\b", text)
                      if w.lower() not in _allow
                      and w.lower() not in self._social_names()]
        _name_text += [w for w in dict.fromkeys(
                           re.findall(r"[a-z]+", text.lower()))
                       if w not in _name_text
                       and self._is_name_word(w, _allow,
                                              tier="text")]
        return {"text": text, "form": form, "method": method,
                "connection": connection, "evidence": evidence,
                "consequence": consequence,
                "coherence": cand["coherence"],
                "groundedness": cand["groundedness"],
                "novelty": cand["novelty"], "score": cand["score"],
                "chain": chain, "relational": True,
                "causal": form == "cause",
                "directed_edges": directed,
                "name_chain": _name_chain,
                "name_text": _name_text,
                "field_coherence": self.field_coherence(chain),
                "sanity_flags": sanity(text)}
