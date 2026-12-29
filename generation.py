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

# ---- number-aware composition grammar ----
# Chain words arrive in whatever number the evidence stored
# them (cows, customers, people, business, news); every verb,
# possessive, count noun and article the composer puts next
# to one is conjugated from that word's own morphology at
# composition time, never from a fixed singular frame.
_PLURAL_IRREG = {"people", "children", "men", "women", "feet",
                 "teeth", "geese", "mice", "oxen", "data"}
_SINGULAR_S = {"news", "series", "species", "physics",
               "mathematics", "economics", "politics",
               "business", "status", "analysis", "basis",
               "crisis", "chaos", "lens", "canvas", "gas"}


def _head_word(word):
    toks = re.findall(r"[a-z]+(?:-[a-z]+)*",
                      str(word or "").lower())
    return toks[-1].split("-")[-1] if toks else ""


def is_plural(word):
    """Morphological number of a (possibly multi-word) subject:
    irregular plurals, -ies/-es/-s plurals whose singular is a
    known word, against singular -s mass/abstract nouns."""
    w = _head_word(word)
    if not w:
        return False
    if w in _PLURAL_IRREG:
        return True
    if w in _SINGULAR_S or w.endswith(("ss", "us", "is")):
        return False
    if len(w) > 4 and w.endswith("ies"):
        return _known_word(w[:-3] + "y")
    if len(w) > 4 and w.endswith(
            ("ses", "xes", "zes", "ches", "shes")):
        return _known_word(w[:-2]) or _known_word(w[:-1])
    if len(w) > 3 and w.endswith("s"):
        return _known_word(w[:-1]) or _known_word(w[:-2])
    return False


_IRREG_VERB = {"is": "are", "was": "were", "has": "have",
               "does": "do", "isn't": "aren't"}


def agree(subject, verb):
    """Third-person-singular verb phrase conjugated for the
    subject's number: agree('cows', 'is') -> 'are',
    agree('customers', 'causes') -> 'cause',
    agree('people', 'is used for') -> 'are used for'.
    A compound subject (list/tuple or 'x and y') is plural."""
    if isinstance(subject, (list, tuple, set)):
        _subs = [s for s in subject if s]
        plural = len(_subs) != 1 or (
            bool(_subs) and is_plural(_subs[0]))
    elif " and " in str(subject or ""):
        plural = True
    else:
        plural = is_plural(subject)
    if not plural:
        return verb
    head, _, rest = str(verb).partition(" ")
    if head in _IRREG_VERB:
        head = _IRREG_VERB[head]
    elif head in ("can", "could", "would", "should", "will",
                  "may", "might", "must"):
        pass
    elif len(head) > 4 and head.endswith("ies"):
        head = head[:-3] + "y"
    elif head.endswith(("sses", "xes", "zes", "ches", "shes")):
        head = head[:-2]
    elif head.endswith("s") and not head.endswith("ss"):
        head = head[:-1]
    return head + (" " + rest if rest else "")


def possessive(word):
    """friends -> friends', people -> people's, rain -> rain's."""
    w = str(word or "")
    if is_plural(w) and w.lower().endswith("s"):
        return w + "'"
    return w + "'s"


def plural_noun(noun):
    w = str(noun or "")
    if w in ("leaf",):
        return "leaves"
    if len(w) > 2 and w.endswith("y") \
            and w[-2] not in "aeiou":
        return w[:-1] + "ies"
    if w.endswith(("s", "x", "z", "ch", "sh")):
        return w + "es"
    return w + "s"


def count_noun(n, noun):
    """count_noun(1, 'visit') -> '1 visit'; (0/2) -> 'visits'."""
    return f"{n} {noun if n == 1 else plural_noun(noun)}"


def _felt_band(w):
    """An edge weight as it is felt, not as it is stored:
    the same bands _edge_clause scores by. A mind does not
    think 'firm at 1.57'; it thinks the step holds."""
    w = float(w)
    if w < 0.05:
        return "near zero"
    if w < 0.2:
        return "barely there"
    if w < 0.35:
        return "thin"
    if w < 0.8:
        return "even"
    if w < 1.4:
        return "past even"
    if w < 2.2:
        return "firm"
    return "very strong"


def _company_phrase(n):
    """A degree as company width: how crowded the ground
    around a word feels, not how many rows the scan counted."""
    n = int(n)
    if n <= 0:
        return "no company"
    if n == 1:
        return "a single neighbour"
    if n <= 3:
        return "thin company"
    if n <= 7:
        return "some company"
    if n <= 15:
        return "wide company"
    return "crowded company"


# Stored field labels are graph metadata, not thought
# language: "evening (business)" tells the reader how the
# node is filed, not what the mind is thinking. The field
# stays in structured evidence; the sentence keeps the word.
_FIELD_TAGS = ("tech|cyber|business|people|mind|life|nature|"
               "health|feelings|science|general|sport|art|"
               "education|world|chunk|coined")


def verbalize_stats(text):
    """Emit-boundary verbalisation: internal measurements
    (edge weights, degrees, scan counts, fatigue tallies,
    coherence/groundedness scores) reach a thought sentence
    only as the qualitative band they fall in -- the number
    stays in evidence fields, where bookkeeping belongs.
    Quoted episode/task text is lived wording and is never
    rewritten. Small counts of named things (shared
    neighbours, candidate causes, three steps) are concrete
    and stay."""
    if not text:
        return text
    parts = re.split(r"('[^']*')", str(text))
    return "".join(p if i % 2 else _verbalize_plain(p)
                   for i, p in enumerate(parts))


def _verbalize_plain(t):
    def band(m, g=1):
        return _felt_band(m.group(g))

    # graph metadata never reaches the reader as jargon:
    # a parenthetical field tag is dropped (any real
    # qualifier sharing the parenthesis stays), a degree
    # asymmetry is said as reach, and the top weight band
    # is felt strength, not saturation. Quoted lived text
    # is split out before this and never rewritten.
    t = re.sub(r"\((" + _FIELD_TAGS + r"),\s*",
               "(", t)
    t = re.sub(r"\s*\((" + _FIELD_TAGS + r")\)", "", t)
    t = re.sub(
        r"\b([A-Za-z][A-Za-z-]*) (is|are) a hub beside "
        r"([A-Za-z][A-Za-z-]*)\b",
        lambda m: (m.group(1) + " "
                   + ("reach" if m.group(2) == "are"
                      else "reaches")
                   + " much further than " + m.group(3)), t)
    t = re.sub(r"\bsaturated step\b", "very strong step", t)
    t = re.sub(r"\bis saturated\b", "is very strong", t)
    t = re.sub(r"\bsaturated\b", "very strong", t)

    # whole-phrase shapes first, where a bare swap would
    # break the verb or duplicate the qualifier
    t = re.sub(r"\b(\d+) neighbours scanned around both ends "
               r"share no word\b",
               "the company scanned around both ends shares "
               "no word", t)
    t = re.sub(r"\bstep (\d+) of (\d+) thinnest\b",
               lambda m: ("thinnest at its "
                          + ("opening" if m.group(1) == "1"
                             else "closing"
                             if m.group(1) == m.group(2)
                             else "middle") + " step"), t)
    t = re.sub(r"\bstep (\d+) of (\d+)\b",
               lambda m: ("the opening step"
                          if m.group(1) == "1"
                          else "the closing step"
                          if m.group(1) == m.group(2)
                          else "a middle step"), t)
    t = re.sub(r"\((\d+) of (\d+) steps lived\)",
               lambda m: ("(all lived)"
                          if m.group(1) == m.group(2)
                          else "(none lived)"
                          if m.group(1) == "0"
                          else "(lived in part)"), t)
    t = re.sub(r"\((\d+) lived\)",
               lambda m: ("(not lived)" if m.group(1) == "0"
                          else "(lived in part)"), t)
    t = re.sub(r"\bat all \d+ steps\b", "at every step", t)
    t = re.sub(r"\((\d+) of (\d+) steps\)",
               lambda m: ("(at the opening of the route)"
                          if m.group(1) == "1"
                          else "(at the close of the route)"
                          if m.group(1) == m.group(2)
                          else "(mid-route)"), t)
    t = re.sub(r"\(\d+ recent thoughts\)", "(often lately)", t)
    t = re.sub(r"\breturning \d+ times\b", "returning often", t)
    t = re.sub(r"\bleaf of \d+\b", "leaf", t)
    t = re.sub(r"\bfound (\d+) neighbours\b",
               lambda m: "found " + _company_phrase(m.group(1)), t)
    t = re.sub(r"\baround (\w+) only 0\b", r"around \1 none", t)
    t = re.sub(r"\b(\d+)% along\b",
               lambda m: ("early along" if int(m.group(1)) < 40
                          else "late along"
                          if int(m.group(1)) > 60
                          else "midway along"), t)
    t = re.sub(r"\b(\d+) lived supports?\b",
               lambda m: ("repeated lived support"
                          if int(m.group(1)) > 1
                          else "a little lived support"), t)
    # bare support tally: "area--covers, saturated, support 11"
    # and "(life, support 9)" / "lived with support 9" -- the
    # count is bookkeeping, its depth is the felt part
    t = re.sub(r"\bsupport (\d+)\b",
               lambda m: ("deep support"
                          if int(m.group(1)) > 5
                          else "repeated support"
                          if int(m.group(1)) > 1
                          else "a little support"), t)
    t = re.sub(r"\b(visits|neighbours|company) against (\d+)\b",
               lambda m: (m.group(1) + " against "
                          + _company_phrase(m.group(2))), t)
    t = re.sub(r", (\w+) only (\d+)(?=[.,;])",
               lambda m: (", " + m.group(1) + " only "
                          + ("a few" if int(m.group(2)) <= 7
                             else "some")), t)
    t = re.sub(r"\b(\d+) visits?\b",
               lambda m: ("a single visit"
                          if m.group(1) == "1"
                          else "repeated visits"), t)
    # degree as company width
    t = re.sub(r"\b(\d+) and (\d+) neighbours\b",
               lambda m: (_company_phrase(m.group(1)) + " and "
                          + _company_phrase(m.group(2))), t)
    t = re.sub(r"\b(\d+) neighbours\b",
               lambda m: _company_phrase(m.group(1)), t)
    t = re.sub(r"\bcompany hang\b", "company hangs", t)
    t = re.sub(r"(against \w+'s) (\d+)\b",
               lambda m: (m.group(1) + " "
                          + _company_phrase(m.group(2))), t)
    t = re.sub(r"\((\d+)\)",
               lambda m: "(" + _company_phrase(m.group(1)) + ")", t)
    # bare degree after a field tag: "(business, 31)"
    t = re.sub(r"\((\w+), (\d+)\)",
               lambda m: ("(" + m.group(1) + ", "
                          + _company_phrase(m.group(2)) + ")"), t)
    # bare degree facing a hub: "facing hub in life with 31;"
    t = re.sub(r"\bwith (\d+);",
               lambda m: "with " + _company_phrase(m.group(1)) + ";",
               t)
    # scores on their own scales
    t = re.sub(r"\b([Cc]oherence|[Gg]roundedness) (\d+\.\d+)",
               lambda m: (m.group(1) + ", "
                          + _felt_band(m.group(2)) + ","), t)
    t = re.sub(r"\b(trust|affection) (?:at )?(\d+\.\d+)",
               lambda m: (m.group(1) + " "
                          + ("high" if float(m.group(2)) >= 0.65
                             else "low"
                             if float(m.group(2)) < 0.4
                             else "middling")), t)
    t = re.sub(r"\ba gap of (\d+\.\d+)",
               lambda m: ("a wide gap"
                          if float(m.group(1)) >= 0.08
                          else "a narrow gap"), t)
    t = re.sub(r"\b\d+\.\d+ apart is too close\b",
               "so near is too close", t)
    t = re.sub(r"\bonly (\d+\.\d+) behind\b", "only just behind", t)
    t = re.sub(r"\bloses to \d+\.\d+ by \d+\.\d+\b",
               "loses by a wide margin", t)
    # edge weights as felt bands
    t = re.sub(r"\bonly (\d+\.\d+), near zero\b", "near zero", t)
    t = re.sub(r"\bsteps (\d+\.\d+) and (\d+\.\d+)\b",
               lambda m: ("steps, both " + band(m)
                          if band(m) == band(m, 2)
                          else "steps, " + band(m) + " and "
                          + band(m, 2)), t)
    t = re.sub(r"\basks its (\d+\.\d+) to\b",
               lambda m: "asks its " + band(m) + " step to", t)
    t = re.sub(r"\bstep's (\d+\.\d+)",
               lambda m: "step's strength, " + band(m), t)
    t = re.sub(r"\b(firm|thin|even|very strong|past even) "
               r"step at (\d+\.\d+)",
               lambda m: _felt_band(m.group(2)) + " step", t)
    t = re.sub(r"\bis firm at (\d+\.\d+)",
               lambda m: "is " + band(m), t)
    t = re.sub(r"\b(firm|thin|even|very strong|past even) "
               r"at \d+\.\d+", r"\1", t)
    t = re.sub(r"\b\d+\.\d+, (thin|past even|very strong|"
               r"near zero)\b", r"\1", t)
    t = re.sub(r"\bat only (\d+\.\d+)(?=\s+[a-z])",
               lambda m: ", " + band(m) + ",", t)
    t = re.sub(r"\bat only (\d+\.\d+)",
               lambda m: ", " + band(m), t)
    t = re.sub(r"\bat (\d+\.\d+)(?=\s+[a-z])",
               lambda m: ", " + band(m) + ",", t)
    t = re.sub(r"\bat (\d+\.\d+)",
               lambda m: ", " + band(m), t)
    t = re.sub(r"\bonly (\d+\.\d+)\b",
               lambda m: ("only " + band(m)
                          if float(m.group(1)) < 0.35
                          else "only so far"), t)
    t = re.sub(r"\bweight (\d+\.\d+)",
               lambda m: band(m), t)
    # any decimal still standing is a measurement; say its band
    t = re.sub(r"\b(\d+\.\d+)\b", lambda m: band(m), t)
    # tidy punctuation the swaps can leave behind
    t = re.sub(r",\s*([,;.\)])", r"\1", t)
    t = re.sub(r"\(\s*,\s*", "(", t)
    t = re.sub(r"\s+([,;.\)])", r"\1", t)
    t = re.sub(r"\bfirm, very strong\b", "very strong", t)
    t = re.sub(r",\s*$", "", t)
    return t


def article(word):
    """a/an from the following word's opening sound."""
    w = _head_word(word)
    if w.startswith(("hour", "honest", "heir")):
        return "an"
    return "an" if w[:1] in "aeiou" else "a"


# ---- chain/text faithfulness ----
# Every content noun a thought mentions must trace to its own
# evidence: the chain/path, the episode it quotes, a typed
# relation's endpoints, a directed edge, the person, the
# material/alternative neighbour it searched, or measured
# state (fields, weights, visits). Material borrowed from
# elsewhere -- a skeleton core naming lightning over a
# bill/money chain -- is dropped at composition, and any
# foreign noun that still reaches the text is annotated so
# the emit gate stays honestly silent instead of emitting it.
# The words below are the composer's own grammar/state
# vocabulary (route, step, hub, its verbs), not content: they
# describe the evidence structure, they import no topic.
_COMPOSITION_WORDS = frozenset(
    "route routes step steps chain chains neighbour neighbours "
    "neighbourhood neighbourhoods hub hubs leaf leaves field "
    "fields crossing crossings visit visits support supports "
    "lived read reading ground grounds moment moments memory "
    "memories claim claims coherence groundedness weight "
    "weights opening closing middle start end arrival "
    "familiarity fatigue novelty trust affection exchange "
    "exchanges interaction interactions failure failures cause "
    "causes candidate candidates structure structures prior "
    "priors evidence relation relations arrow arrows side "
    "sides scan scanned mirror mirrors hinge hinges pull "
    "pattern patterns thing things way ways place places "
    "grounded ungrounded unvisited well-trodden read-only "
    "causes requires entails resembles opposes carries keeps "
    "sits stands reaches breaks fails hangs answers mirrors "
    "thins stops joins separates rests stays arrives lends "
    "shows scans meets follows crosses gives sends means "
    "comes corroborate deliver hand change mean keep answer "
    "fail break join reach carry get set settle decide watch "
    "test find put ask listen strengthen separate weaken "
    "weakens earned deliberate deliberately doing followed "
    "following present unreachable thin firm very strong "
    "settled novel fresh nearest missing shared direct "
    "deliberate test tests warning plan analogy splits came "
    "borrowed carrying attached coloured colored standing "
    "returning scanned joining meeting crossing giving "
    "sending taking making keeping holding sitting reaching "
    "breaking failing answering mirroring thinning stopping "
    "separating resting staying arriving lending showing "
    "following handing changing meaning getting settling "
    "deciding watching testing finding putting asking "
    "listening strengthening weakening borrowed unjoined "
    "unrouted stranded rerouted unreachable proven unproven "
    "remembered forgotten measured counted weighed come "
    "stand meet registers thought thoughts wrong far "
    "survives survives earns earn decides decide "
    "coincidence seam pair company bridge drop drops begin "
    "begins real gap gaps weaker weakest firmest thinnest "
    "add adds second backs backing attach attaches meeting "
    "swing swings lean leans leaning evenly lopsided "
    "balanced quiet crowd crowds bunch bunches cliff "
    "cluster clusters spread gathered shortfall close "
    # competition composer's own meta-vocabulary: claims
    # passing through shared concepts, links weakening, a
    # shared chain word -- structure words, not topics
    "pass passes link links share shares word words "
    # inflections agree() actually emits for plural subjects
    # and measured comparisons (cross/holds/times/lands/
    # pulls/firms were missing while crosses/holding/pull
    # were listed, so a thought whose route crossed fields
    # or whose material kept returning failed the gate on
    # the composer's own grammar -- whichever method's
    # wording happened to avoid those verbs won the tick,
    # whatever the deficits steered toward)
    "cross hold holds times land lands pulls firms least "
    "simulated simulation branch branches branching fragment "
    "fragments perspective perspectives belief beliefs absent "
    "provenance episode episodes recurring material no not never "
    "closer further beyond look looks inside outside "
    "shorter longer stronger direction directions outside "
    "scene scenes".split())


def content_nouns(text):
    """Topic-bearing nouns in text: concept words that are
    neither stopwords nor the composer's state/grammar
    vocabulary. Quoted episode wording is judged against the
    episode's own tokens by the caller, not exempted here."""
    out = []
    for w in re.findall(r"[a-z]+", str(text or "").lower()):
        # a lone letter is a possessive fragment ("route's"
        # -> s), never a topic a thought could smuggle in
        if len(w) < 2 or w in _STOP or w in _COMPOSITION_WORDS:
            continue
        if is_concept(w) and w not in out:
            out.append(w)
    return out


def trace_words(*sources):
    """Allowed vocabulary from evidence sources: each source
    is a word, a phrase/text, or an iterable of them; every
    token enters with its morphological variants so crops in
    the chain licenses crop in the text and vice versa."""
    allowed = set()
    for src in sources:
        if not src:
            continue
        if isinstance(src, str):
            toks = re.findall(r"[a-z]+", src.lower())
        else:
            toks = []
            for item in src:
                toks += re.findall(r"[a-z]+",
                                   str(item or "").lower())
        for w in toks:
            allowed.add(w)
            allowed.update(base_forms(w))
            allowed.add(w + "s")
    return allowed


def unfaithful_words(text, allowed):
    """Content nouns in text with no trace in allowed."""
    return [w for w in content_nouns(text)
            if w not in allowed
            and not (set(base_forms(w)) & allowed)]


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
# Unambiguous English function words (none is a weak marker).
# Weak markers are ordinary English too (main/me/do/log/par),
# so a weak cluster only refuses when the input carries no
# English function-word evidence of its own; otherwise a long
# English task mentioning a main road and "me" twice was
# misread as Hinglish and refused before thinking.
_ENGLISH_FUNCTION = set(
    "the and how can with from for not what when why you your "
    "my is are on in to of a an it by or if but will would "
    "should have has this that there their they we i only "
    "almost every more no yes".split())


def detect_non_english(text):
    """Return 'hindi'/'hinglish'/'non-english' or None (English).

    Script first (Devanagari or other non-Latin), then Roman
    Hinglish markers. A single strong marker in a short input,
    two anywhere, or a dense weak-marker cluster with no
    English function words all refuse."""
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
    # Weak markers alone never refuse English: they are common
    # English words, repeats (me ... me) are not new evidence,
    # and any English function word outweighs them. Only a
    # dense cluster of distinct weak markers with no English
    # function word at all reads as Roman Hinglish.
    english_fn = sum(1 for t in toks if t in _ENGLISH_FUNCTION)
    if english_fn == 0:
        if len(set(strong) | set(weak)) >= 3 and \
                (len(strong) + len(weak)) / len(toks) >= 0.25:
            return "hinglish"
        if len(set(weak)) >= 2 and len(weak) / len(toks) >= 0.3:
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
        # ", do not include ..." is a negated declarative, not
        # an embedded question; same for does/can/should/would
        # followed by not/n't or a bare adverb.
        _tail = text[m.end():m.end() + 24].lower()
        if re.match(r"\s+(not|n't|never|still|also)\b", _tail):
            continue
        if "memory" in m.group(1).lower():
            return True
        # declarative relative clause (", where general
        # turns into feelings") is not an embedded
        # question; an interrogative inverts or fronts an
        # auxiliary (", where do magnets go")
        _wh = re.search(
            r"(how|why|what|when|where|who|which|can|"
            r"could|does|do|should|would)\s*$",
            text[:m.end()].lower())
        if _wh and _wh.group(1) in ("where", "when"):
            _next = re.match(r"\s+([a-z']+)", _tail)
            if _next and _next.group(1) not in (
                    "do", "does", "did", "can", "could",
                    "should", "would", "is", "are", "was",
                    "were", "will", "has", "have", "i",
                    "you", "he", "she", "it", "we",
                    "they"):
                continue
        # sentence end, ignoring decimal points in numbers
        # ("reach pump at 0.00, or stop?") which are not ends
        end = re.search(r"(?<!\d)[.!?]|[.!?](?!\d)",
                        text[m.start():])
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


def episode_gist(episode):
    """Declarative gist of an episode, or "" when faded.

    Honest forgetting at the wording surface: a faded
    episode's verbatim text is no longer retrievable, so no
    thought may quote it as remembered material. Its gist
    words (the slower meaning trace) may still steer the
    chain; the exact sentence may not."""
    e = episode or {}
    if e.get("faded"):
        return ""
    return statement_gist(e.get("text"), e.get("source"))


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
    near-duplicate (difflib>=0.85) of a recent thought. A
    competition form is exempt from duplicate-chain: its
    chain is the contested one, already thought by
    definition; its wording is still duplicate-checked."""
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
    if t.get("unfaithful"):
        reasons.append("unfaithful content: "
                       + ", ".join(t["unfaithful"][:4]))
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
    # a competition saying's chain is the contested chain by
    # definition -- it has necessarily been thought before,
    # and its novelty is the conflict, judged by its wording
    # above, not by chain novelty
    if chain and t.get("form")!="competition" \
            and [list(c) for c in recent_chains].count(chain):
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


_CAUSAL_MARKERS = frozenset(
    "because therefore thus hence consequently".split())


def _gist_is_causal(gist):
    """An episode that itself states a consequence ('rain
    helps crops because water reaches fields') is cause
    evidence; a bare co-occurrence memory is not."""
    toks = set(re.findall(r"[a-z]+", str(gist or "").lower()))
    return bool(toks & _CAUSAL_MARKERS) or " so " in \
        f" {str(gist or '').lower()} "


def evidence_form(facts, path, directed=(), method=None,
                  need=None):
    """Form from the evidence type actually gathered, not
    from the method label or a quota: a directed intervention
    or a causal typed arrow is a cause claim; an opposition
    arrow is a warning; a similarity arrow or a grounded
    field crossing is an analogy; no route at all is a
    question (the gap is the evidence); a firm all-lived
    route under seek is a plan to use/test it, not a
    manufactured question. Returns None when the evidence
    is neutral and the method/need default should stand."""
    if directed:
        return "cause"
    rels = {r.get("rel") for r in (facts or {}).get(
        "relations") or []}
    if rels & {"opposite", "blocked-by"}:
        return "warning"
    if rels & {"cause", "requires", "entails",
               "causes-desire"}:
        return "cause"
    if rels & {"similar", "isa", "kind"}:
        return "analogy"
    facts = facts or {}
    weakest = facts.get("weakest")
    weak_w = weakest[2] if weakest else 0.0
    if not path:
        if method in ("walk", "wander", "incubation") \
                and need in ("seek", "grief", None):
            return "question"
        return None
    if facts.get("crossings") and facts.get("lived_frac", 0) > 0 \
            and need in ("seek", "play", "care"):
        return "analogy"
    if weakest and weak_w < 0.05 \
            and need in ("safety", "rage"):
        return "warning"
    if need == "seek" and facts.get("lived_frac", 0) >= 0.99 \
            and weak_w >= 0.85 and len(path) >= 3:
        return "plan"
    return None


def predicted_form(cand, need=None):
    """The form thought() will actually emit for a candidate,
    as far as selection can know before composing: evidence
    the candidate already carries (directed edges, typed
    relations, a causal episode gist, grounded failure)
    drives the form the same way thought() lets gathered
    evidence drive it; method/need is only the neutral
    default. Form fatigue scored on the method label alone
    (walk=question, inversion=warning) fatigued the wrong
    forms and let the real question share run away."""
    cand = cand or {}
    method = cand.get("method") or cand.get("kind")
    if cand.get("directed_edges"):
        return "cause"
    rels = {r.get("rel") for r in cand.get("relations") or []
            if isinstance(r, dict)}
    if rels & {"opposite", "blocked-by"}:
        return "warning"
    if rels & {"cause", "requires", "entails", "causes-desire"}:
        return "cause"
    if rels & {"similar", "isa", "kind"}:
        return "analogy"
    if method in ("walk", "incubation", "wander"):
        return {"seek": "question", "safety": "warning",
                "play": "analogy", "care": "analogy",
                "calm": "plan", "rage": "warning",
                "grief": "question"}.get(need, "question")
    if method == "recall":
        if need == "seek":
            ep = cand.get("episode") or {}
            gist = episode_gist(ep)
            return "cause" if _gist_is_causal(gist) \
                else "question"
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



# ---- narrative identity: life story from lived episodes ----
# McAdams & McLean (2013): narrative identity is the internalised,
# evolving life story integrating reconstructed past and imagined
# future. Habermas & Bluck (2000): global coherence is temporal,
# biographical, causal and thematic. Here nothing is narrated
# that was not lived: chapters are sequential clusters of stored
# episodes, turning points are scored from measured change
# (lexical surprise against prior episodes + recorded need-
# emotion change + source/person change), identity claims exist
# only where episode provenance supports them, and every story
# line is a verbatim episode text. No chapter heading, claim or
# line is a fixed frame with nouns swapped in: headings are the
# cluster's own recurring words, claims are counts over named
# episode ids, contradictions name both sides' episodes.
_LIFE_NEG={"not","never","no","cannot","cant","wont","without",
           "fails","failed","stopped","refused"}
_LIFE_OPPOSED=[("curiosity","caution"),("playfulness","caution"),
               ("playfulness","sadness"),
               ("playfulness","frustration"),
               ("curiosity","sadness"),("loneliness","playfulness")]

def _life_words(ep):
    ws=ep.get("words") or re.findall(
        r"[a-z][a-z-]*",str(ep.get("text") or "").lower())
    return [w for w in dict.fromkeys(
        str(w).lower() for w in ws)
        if len(w)>2 and w not in _STOP]

def compose_life_story(episodes,max_chapters=8):
    """Compose chapters/claims/contradictions ONLY from the
    episodes given (chronological or not; sorted here by
    ts/id). Request/ask episodes are the asker's words, not
    this mind's life, and are excluded with the count named."""
    eps=[]; excluded=0
    for e in episodes or []:
        if not isinstance(e,dict) or not str(
                e.get("text") or "").strip():
            continue
        if e.get("source") in ("agent-task","agent-ask"):
            excluded+=1; continue
        eps.append(e)
    eps.sort(key=lambda e:(float(e.get("ts") or 0),
                           int(e.get("id") or 0)))
    if not eps:
        return {"status":"low_confidence","episodes":0,
                "excluded_request_episodes":excluded,
                "chapters":[],"identity_claims":[],
                "contradictions":[],"turning_points":[],
                "story_lines":[],
                "reason":"no lived episodes to narrate from"}
    wordsets=[set(_life_words(e)) for e in eps]
    # turning-point score per episode, from measured change
    turns=[]
    for i,e in enumerate(eps):
        if i==0:
            turns.append({"episode_id":e.get("id"),"score":0.0,
                          "components":{}}); continue
        prior=wordsets[max(0,i-12):i]
        jac=max((len(wordsets[i]&p)/max(1,len(wordsets[i]|p))
                 for p in prior),default=0.0)
        surprise=1.0-jac
        emo=1.0 if (e.get("emotion") and eps[i-1].get("emotion")
                    and e["emotion"]!=eps[i-1]["emotion"]) else 0.0
        src=1.0 if e.get("source")!=eps[i-1].get("source") else 0.0
        per=1.0 if (e.get("person") or None)!=(
            eps[i-1].get("person") or None) else 0.0
        score=round(.55*surprise+.25*emo+.10*src+.10*per,4)
        turns.append({"episode_id":e.get("id"),"score":score,
                      "components":{
                          "lexical_surprise":round(surprise,4),
                          "need_emotion_change":emo,
                          "from_emotion":eps[i-1].get("emotion"),
                          "to_emotion":e.get("emotion"),
                          "source_change":src,
                          "person_change":per}})
    # sequential clustering: a chapter breaks where measured
    # change is high, or where the episode shares almost no
    # vocabulary with the running chapter and change is real.
    clusters=[[0]]
    for i in range(1,len(eps)):
        cur=clusters[-1]
        theme=set()
        for j in cur: theme|=wordsets[j]
        overlap=(len(wordsets[i]&theme)
                 /max(1,len(wordsets[i]))) if wordsets[i] else 0
        if len(cur)>=2 and (turns[i]["score"]>=0.62 or
                            (len(cur)>=3 and overlap<0.08
                             and turns[i]["score"]>=0.45)):
            clusters.append([i])
        else:
            cur.append(i)
    while len(clusters)>max(1,int(max_chapters)):
        k=min(range(len(clusters)-1),
              key=lambda x:len(clusters[x])+len(clusters[x+1]))
        clusters[k:k+2]=[clusters[k]+clusters[k+1]]
    chapters=[]; chapter_of={}
    for ci,idxs in enumerate(clusters):
        for j in idxs: chapter_of[j]=ci
        counts={}
        for j in idxs:
            for w in wordsets[j]: counts[w]=counts.get(w,0)+1
        theme=[w for w,_ in sorted(
            counts.items(),key=lambda kv:(-kv[1],kv[0]))
            if counts[w]>=2][:5] or [w for w,_ in sorted(
            counts.items(),key=lambda kv:(-kv[1],kv[0]))][:3]
        best=max(idxs,key=lambda j:turns[j]["score"])
        chapters.append({
            "index":ci,
            "heading":" · ".join(theme),
            "theme_words":theme,
            "episode_ids":[eps[j].get("id") for j in idxs],
            "episodes":[{"id":eps[j].get("id"),
                         "text":eps[j].get("text"),
                         "source":eps[j].get("source"),
                         "person":eps[j].get("person"),
                         "emotion":eps[j].get("emotion"),
                         "ts":eps[j].get("ts")} for j in idxs],
            "sources":sorted({str(eps[j].get("source"))
                              for j in idxs
                              if eps[j].get("source")}),
            "people":sorted({str(eps[j].get("person"))
                             for j in idxs
                             if eps[j].get("person")}),
            "emotions":{e:sum(1 for j in idxs
                              if eps[j].get("emotion")==e)
                        for e in sorted({eps[j].get("emotion")
                                         for j in idxs
                                         if eps[j].get("emotion")})},
            "turning_point":(turns[best]
                             if turns[best]["score"]>=0.62
                             else None)})
    # identity claims: recurrence with provenance, or nothing.
    # A word/person/emotion must recur across episodes (and, for
    # a theme word, across chapters or sources) before it may
    # be called part of who this mind has been.
    claims=[]
    word_eps={}
    for j,ws in enumerate(wordsets):
        for w in ws: word_eps.setdefault(w,[]).append(j)
    for w,js in sorted(word_eps.items(),
                       key=lambda kv:(-len(kv[1]),kv[0])):
        chs={chapter_of[j] for j in js}
        srcs={eps[j].get("source") for j in js}
        if len(js)>=3 and (len(chs)>=2 or len(srcs)>=2):
            ids=[eps[j].get("id") for j in js]
            claims.append({
                "kind":"recurring_theme","subject":w,
                "episode_ids":ids,"episodes":len(js),
                "chapters":sorted(chs),
                "sources":sorted(str(s) for s in srcs if s),
                "claim":(f"{w} recurs in {len(js)} lived "
                         f"episodes {ids} across "
                         f"{len(chs)} chapter(s)")})
        if len(claims)>=8: break
    for field,kind in (("person","recurring_person"),
                       ("emotion","recurring_need_emotion")):
        groups={}
        for j,e in enumerate(eps):
            if e.get(field): groups.setdefault(
                e[field],[]).append(j)
        for val,js in sorted(groups.items(),
                             key=lambda kv:-len(kv[1])):
            if len(js)>=3 and not (
                    kind=="recurring_need_emotion"
                    and len(js)>0.8*len(eps)):
                ids=[eps[j].get("id") for j in js]
                claims.append({
                    "kind":kind,"subject":val,
                    "episode_ids":ids,"episodes":len(js),
                    "chapters":sorted({chapter_of[j]
                                       for j in js}),
                    "claim":(f"{val} is recorded in "
                             f"{len(js)} lived episodes {ids}")})
    # contradictions, named with both sides' provenance:
    # (a) shared vocabulary affirmed in one episode, negated
    # in another; (b) one theme word lived under opposed
    # need-emotions. Neither side is smoothed away.
    contradictions=[]
    for a in range(len(eps)):
        for b in range(a+1,len(eps)):
            shared=wordsets[a]&wordsets[b]
            if len(shared)<2: continue
            na=bool(set(re.findall(r"[a-z']+",
                    str(eps[a].get("text") or "").lower()))
                    &_LIFE_NEG)
            nb=bool(set(re.findall(r"[a-z']+",
                    str(eps[b].get("text") or "").lower()))
                    &_LIFE_NEG)
            if na!=nb:
                contradictions.append({
                    "kind":"negation",
                    "shared_words":sorted(shared),
                    "episode_ids":[eps[a].get("id"),
                                   eps[b].get("id")],
                    "texts":[eps[a].get("text"),
                             eps[b].get("text")]})
            if len(contradictions)>=6: break
        if len(contradictions)>=6: break
    for e1,e2 in _LIFE_OPPOSED:
        for w,js in word_eps.items():
            j1=[j for j in js if eps[j].get("emotion")==e1]
            j2=[j for j in js if eps[j].get("emotion")==e2]
            if j1 and j2:
                contradictions.append({
                    "kind":"opposed_need_emotions",
                    "subject":w,"emotions":[e1,e2],
                    "episode_ids":[eps[j].get("id")
                                   for j in j1+j2],
                    "texts":[eps[j].get("text")
                             for j in j1+j2]})
                break
    # coherence, measured (Habermas & Bluck's dimensions that
    # this store can honestly score): thematic = mean
    # within-chapter vocabulary overlap; causal linkage =
    # share of episodes sharing a word with the previous one;
    # temporal = chapters/episodes in recorded order.
    within=[]
    for idxs in clusters:
        for x in range(len(idxs)):
            for y in range(x+1,len(idxs)):
                u=wordsets[idxs[x]]|wordsets[idxs[y]]
                within.append(len(wordsets[idxs[x]]
                                  &wordsets[idxs[y]])
                              /max(1,len(u)))
    linked=sum(1 for i in range(1,len(eps))
               if wordsets[i]&wordsets[i-1])
    coherence={
        "thematic":round(sum(within)/len(within),4)
                   if within else 0.0,
        "causal_linkage":round(linked/max(1,len(eps)-1),4)
                         if len(eps)>1 else 0.0,
        "temporal_order":"recorded ts/id order",
        "episodes_covered":len(eps)}
    story_lines=[]
    for ch in chapters:
        story_lines.append({"chapter":ch["index"],
                            "heading":ch["heading"],
                            "episode_ids":ch["episode_ids"]})
        for ep in ch["episodes"]:
            story_lines.append({"chapter":ch["index"],
                                "episode_id":ep["id"],
                                "line":ep["text"]})
    return {"status":"ok" if len(eps)>=3 else "low_confidence",
            "episodes":len(eps),
            "excluded_request_episodes":excluded,
            "chapters":chapters,
            "identity_claims":claims,
            "contradictions":contradictions,
            "turning_points":[t for t in turns
                              if t["score"]>=0.62],
            "coherence":coherence,
            "story_lines":story_lines,
            "grounding":("every line is a verbatim stored "
                         "episode; every claim lists its "
                         "episode ids; nothing narrated was "
                         "not lived")}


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
        # recent composition kinds: the mind fatigues on its
        # own clause structure too, so a repeated chain does
        # not re-emit the identical skeleton -- second and
        # fill slots yield to other evidence kinds after use,
        # while the provenance headline stays stable
        self._recent_atom_kinds = []
        self._recent_atom_skeletons = []
        # bounded caches: coherence/graph-path/neighbours are the
        # tick bottleneck (BFS over DB neighbours per chain pair);
        # entries expire by evaluate-call age as the graph learns
        self._cache_age = 0
        self._coh_cache = {}
        self._path_cache = {}
        self._facts_cache = {}
        self._nb_cache = {}
        # socially-lived names (people table), refreshed by age:
        # the one exception to proper-name demotion
        self._people_cache = (-10 ** 9, set())
        # capitalised-in-source evidence + material verdicts,
        # refreshed when new episodes land (see _capitalised)
        self._cap_cache = (-10 ** 9, -1, {}, {})
        self._material_cache = {}
        self._degree_cache = {}
        # episodic specificity carryover (Madore & Schacter):
        # recently emitted detailed recall/scene raises the
        # internal-detail budget of the next simulation;
        # other emitted thoughts let it decay. Horizon is
        # set by the imagine surface for one call.
        self.specificity = 0.0
        self.sim_horizon_days = None
        self.last_simulation = None

    def note_emitted(self, thought):
        """Specificity induction from lived behaviour: an
        emitted recall/scene (internal episodic detail just
        recollected) primes richer next simulation; any
        other emitted thought decays the carryover."""
        method = (thought or {}).get("method")
        chain = (thought or {}).get("chain") or []
        # Madore specificity cycle (round 39): an imagine
        # emission that actually bound lived fragments is
        # detailed episodic construction, so it primes the
        # next simulation like recall/scene; a schematic
        # imagine with no fragments does not.
        _sim_frags = ((thought or {}).get("simulation")
                      or {}).get("fragments") or []
        if method == "imagine" and _sim_frags and chain:
            method = "scene"
        if method in ("recall", "scene") and chain:
            gain = 0.5 * min(1.0, len(chain) / 5.0)
            self.specificity = min(
                1.0, self.specificity
                + gain * (1.0 - self.specificity))
        else:
            self.specificity *= 0.7
        sim = (thought or {}).get("simulation")
        if sim:
            self.last_simulation = sim
        return self.specificity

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

    _FN_WORDS = frozenset(
        ("the a an and or but if then so because before "
        "after through into from with without beside "
        "near at in on of to for is are was were be "
        "been it its this that these those i my we "
        "our you your they their he she his her what "
        "who whom whose which where when while until "
        "unless how why does do did would could should "
        "can will shall may might must not no nor only "
        "still yet already once more most least very "
        "than as like unlike against toward towards "
        "upon within between among across behind "
        "beyond under over per via therefore thus "
        "hence however instead rather whether either "
        "neither both each every any some none all "
        "same other another there here").split())

    @classmethod
    def _atom_skeleton(cls, text):
        return " ".join(
            t if t in cls._FN_WORDS or t in ".?!;:" else "_"
            for t in re.findall(
                r"[a-z]+|\d+(?:\.\d+)?|[.?!;:]",
                str(text or "").lower()))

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

    # Instruction/meta modifiers polluted into the graph by
    # task phrasing ("make it concrete", "a specific example")
    # are not concepts a chain can think through: clinic ->
    # concrete -> practice is vocabulary leakage, not a path.
    # They are stripped from chain material like name junk,
    # unless the caller anchored on the word itself.
    _META_CHAIN_WORDS = {
        "concrete", "specific", "particular", "actual",
        "literally", "basically", "simply", "merely",
        "generally", "typically", "example", "examples",
        "instance", "instances"}

    def _clean_chain(self, chain, allow=()):
        allow = {str(a).lower() for a in allow if a}
        return [w for w in chain or []
                if not self._is_name_word(w, allow)
                and (str(w).lower() in allow
                     or str(w).lower()
                     not in self._META_CHAIN_WORDS)]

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
                if episode_gist(e)]

    # ---------- provenanced evidence (FIX5) ----------
    def _path_evidence(self, a, b, path):
        """One graph path, source-tagged lived/book by its edges,
        citing both endpoints. No path -> honestly ungrounded."""
        if not path or a not in path or b not in path:
            fa = (self.store.node(a) or {}).get("field") or "general"
            fb = (self.store.node(b) or {}).get("field") or "general"
            return (f"[ungrounded] no grounded path yet for "
                    f"{a} ({fa}) and {b} ({fb})")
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
        gist = "" if e.get("faded") else \
            statement_gist(e.get("text"), src)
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
        words = [w for w in (e.get("words") or [])
                 if w not in (a, b)]
        tail = (f"-- {a} and {b} among its "
                f"{len(e.get('words') or [])} words"
                + (f", beside {', '.join(words[:3])}"
                   if words else ""))
        if gist and not self._gist_name_words(gist, allow):
            return (f"[{kind} episode{id_part} via {src}] "
                    f"\"{_clip(gist, 130)}\" {tail}")
        return f"[{kind} episode{id_part} via {src}] {tail}"

    def _episode_atom_text(self, gist, focus, companions,
                           overlap, tag=None):
        """An episode atom composed from the episode's own
        geometry, not the whole gist quoted verbatim every
        time the same moment resurfaces: the quoted window
        is centred on the focus word's actual position in
        the gist and widens with how much of the chain the
        episode holds, so the same episode reached through
        a different word -- or holding more of the chain --
        quotes a different span; companions and the feeling
        tag ride only as measured. A short gist is quoted
        whole, since there the span is the moment."""
        g = self._sentence(gist, 110)
        g = g[0].lower() + g[1:] if g else g
        toks = g.split()
        low = [re.sub(r"[^a-z]", "", t.lower()) for t in toks]
        pos = low.index(focus) if focus in low else None
        if pos is None:
            for w in overlap:
                if w in low:
                    pos = low.index(w)
                    break
        if pos is not None and len(toks) > 7:
            radius = 2 + min(3, len(overlap))
            lo, hi = max(0, pos - radius), min(
                len(toks), pos + radius + 1)
            frag = " ".join(toks[lo:hi]).strip(",;")
            where = ("at its opening" if lo == 0
                     else "at its close" if hi == len(toks)
                     else f"at word {pos + 1} of {len(toks)}")
            text = f"'{frag}'"
            if companions:
                text += (f" -- {focus} {agree(focus, 'was')} "
                         f"there {where}, with "
                         + " and ".join(companions))
            else:
                text += (f" -- {focus} {agree(focus, 'sits')} "
                         f"{where} in that moment")
        else:
            text = f"'{g}'"
            if companions:
                text += (f" -- {focus} {agree(focus, 'was')} "
                         f"there with "
                         + " and ".join(companions))
            elif focus:
                text += (f" -- {focus} {agree(focus, 'was')} "
                         f"in that moment")
        if tag and tag != "safety":
            text += f", {tag} attached then"
        return text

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

    # ---------- person model / episodic simulation ----------
    # Theory of mind, grounded: a known person's beliefs and
    # wants are read out of the episodes actually lived with
    # them (the clause after a want/believe verb in that
    # episode's own wording, recurring words across their
    # episodes, feeling tags), each carrying its episode id
    # as provenance. Nothing is attributed without an episode
    # behind it, and a different lived history with the same
    # person builds a different model, chain and thought.
    _WANT_VERBS = {"wants", "want", "wishes", "wish", "hopes",
                   "hope", "needs", "need", "prefers", "prefer",
                   "loves", "likes", "seeks", "seek"}
    _BELIEF_VERBS = {"believes", "believe", "thinks", "think",
                     "knows", "know", "expects",
                     "expect", "feels", "feel", "trusts"}
    def _person_model(self, person, episodes):
        name = str((person or {}).get("name") or "")
        allow = re.findall(r"[a-z]+", name.lower())
        wants, beliefs = [], []
        from collections import Counter as _Counter
        recurring = _Counter(); emotions = _Counter()
        provenance = []
        for e in episodes or []:
            if e.get("id") is not None:
                provenance.append(e["id"])
            if e.get("emotion"):
                emotions[e["emotion"]] += 1
            words = [w for w in self._clean_chain(
                        e.get("words") or [], allow)
                     if w not in allow]
            recurring.update(set(words))
            toks = re.findall(r"[a-z]+",
                              str(e.get("text") or "").lower())
            for i, tok in enumerate(toks):
                kind = ("wants" if tok in self._WANT_VERBS
                        else "beliefs"
                        if tok in self._BELIEF_VERBS else None)
                if not kind:
                    continue
                negated = any(t in ("not", "never", "no")
                              for t in toks[max(0, i - 2):i])
                obj = []
                for t in toks[i + 1:i + 9]:
                    if t in ("and", "but", "because", "when",
                             "while", "so", "that", "to"):
                        if obj:
                            break
                        continue
                    if t in _STOP or t in allow:
                        continue
                    if self.store.node(t) and \
                            not self._is_name_word(t, allow):
                        obj.append(t)
                    if len(obj) >= 3:
                        break
                if obj:
                    entry = {"words": obj, "verb": tok,
                             "episode_id": e.get("id"),
                             "source": e.get("source"),
                             "negated": negated}
                    sink = wants if kind == "wants" else beliefs
                    if entry not in sink:
                        sink.append(entry)
        recurring_list = [
            {"word": w, "episodes": n}
            for w, n in recurring.most_common(6) if n >= 2]
        perspective = None
        for entry in wants + beliefs:
            for w in entry["words"]:
                perspective = w
                break
            if perspective:
                break
        if perspective is None and recurring_list:
            perspective = recurring_list[0]["word"]
        return {"person": name,
                "trust": (person or {}).get("trust", 0.5),
                "affection": (person or {}).get(
                    "affection", 0.5),
                "interactions": (person or {}).get(
                    "interactions", 0),
                "wants": wants[:4], "beliefs": beliefs[:4],
                "recurring": recurring_list,
                "emotions": dict(emotions),
                "provenance_episodes": provenance,
                "perspective_word": perspective}

    def _fragment_words(self, episode, prefer, limit,
                        keep=()):
        """Words borrowed from one lived episode, in the
        episode's own order, preferring anchor/need/shared
        material -- a fragment, not the whole memory."""
        allow = re.findall(
            r"[a-z]+",
            str(episode.get("person") or "").lower())
        # keep: stated seed words present in the episode
        # are fragment material even when the graph holds
        # no node for them (novel-seed rescue, round 49);
        # dropping them manufactured bound=0 by construction
        _keep = set(keep or ())
        words = [w for w in self._clean_chain(
                    episode.get("words") or [], allow)
                 if (self.store.node(w) or w in _keep)
                 and " " not in w
                 and w not in _NON_ENGLISH_STRONG]
        if not words:
            return []
        scored = sorted(
            range(len(words)),
            key=lambda i: (-(2.0 if words[i] in prefer else 0.0)
                           - 0.3 * self._lived_common(words[i])
                           + 0.4 * self._fatigue(words[i])))
        picked = sorted(scored[:limit])
        return [words[i] for i in picked]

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
            gist = episode_gist(cand_e)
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

    def _social_cand(self, broadcast, need, exclude=()):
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
                eps = fn(p["name"], 12)
            except Exception:
                eps = []
        # the person model is built from every episode lived
        # with them, before any one moment is chosen to stage
        model = self._person_model(p, eps)
        usable = [e for e in eps
                  if str(e.get("text", ""))[:60] not in exclude]
        allow = re.findall(r"[a-z]+",
                           str(p.get("name") or "").lower())
        want = set(NEED_WORDS.get(need, []))
        def _ep_score(e):
            return (1.2 * len(want & set(e.get("words") or []))
                    - 2.6 * self._fatigue(
                        "ep:" + str(e.get("text", ""))[:60])
                    + self.rng.uniform(0, 0.9))
        for e in sorted(usable, key=_ep_score, reverse=True):
            words = [w for w in self._clean_chain(
                        e.get("words") or [], allow)
                     if self.store.node(w)
                     and w not in _NON_ENGLISH_STRONG]
            chain = self._best_window(words)
            if len(chain) >= 2:
                # perspective-taking steers the chain itself:
                # the person's own want/belief word joins when
                # it keeps field company with the staged
                # moment, so what they want changes what the
                # mind simulates, not only how it is worded
                persp = model.get("perspective_word")
                if persp and persp not in chain and \
                        self._pair_coherent(chain[-1], persp):
                    chain = (chain[:4] + [persp]
                             if len(chain) >= 5
                             else chain + [persp])
                return {"kind": "social", "method": "social",
                        "chain": chain, "person": p,
                        "person_model": model, "episode": e}
        chain = sorted(
            [w for w in NEED_WORDS.get(need, [])
             if self.store.node(w)],
            key=lambda w: self._fatigue(w))
        persp = model.get("perspective_word")
        if persp and persp not in chain:
            chain = chain[:4] + [persp]
        if len(chain) < 2:
            return None
        return {"kind": "social", "method": "social",
                "chain": chain[:5], "person": p,
                "person_model": model,
                "episode": eps[0] if eps else None}

    def _imagine_cand(self, broadcast, need, seeds,
                      exclude=(), anchor=None, anchor_words=(),
                      seed_ledger=None):
        """Episodic simulation: a future scene recombined
        from fragments of distinct lived episodes, steered
        by the pressing need, with one counterfactual branch
        -- a graph neighbour of a fragment word that neither
        fragment episode actually contained. The candidate is
        labelled simulated, never lived, and carries each
        fragment's episode provenance. An explicit seed
        anchors the scene: it heads the chain and fragment
        choice prefers episodes that lived beside it."""
        # Cue-driven fragment retrieval (round 39, Schacter
        # & Addis constructive simulation; Tulving cue
        # diagnosticity): a seeded imagine retrieves by the
        # seed ledger's own words over ALL episodes via
        # store.recall, not only the 30 most recent. The
        # recent pool stays as fallback material. Recall
        # calls are capped: one ledger cue plus at most
        # three per-uncovered-role cues.
        _ledger = seed_ledger or {}
        _retrieval = "recent"
        _cue_eps = []
        if _ledger:
            _denom = list(_ledger.get("seed_words") or [])
            _anchors_l = list(
                _ledger.get("seed_words_used") or anchor_words)
            try:
                _cue_eps = self.store.recall(
                    " ".join(_denom), limit=8,
                    context_words=_anchors_l) or []
            except Exception:
                _cue_eps = []
            _stmt = self._statement_episodes(_cue_eps)
            # per-role cues whenever a ledger role is
            # uncovered by the current pool, not only
            # when the pool is small (round 49: a joined
            # query returning 3+ object episodes never
            # retrieved the sole place episode)
            _role_words = [w for w in (
                [_ledger.get("place"),
                 _ledger.get("entity")]
                + list(_ledger.get("objects") or []))
                if w]
            _covered = set()
            for _e in _stmt:
                _covered |= set(_e.get("words") or [])
            _extra = 0
            for _rw in _role_words:
                if _extra >= 3:
                    break
                if _rw in _covered:
                    continue
                try:
                    _more = self.store.recall(
                        _rw, limit=4,
                        context_words=_anchors_l) or []
                except Exception:
                    _more = []
                if _more:
                    _cue_eps += _more
                    _extra += 1
                    for _me in _more:
                        _covered |= set(
                            _me.get("words") or [])
            if _cue_eps:
                _retrieval = "cue"
        _wall_clauses = list(_ledger.get("wall_clauses") or [])
        _wall_heads = {c.get("head") for c in _wall_clauses
                       if c.get("head")}
        _wall_span_words = set()
        for _c in _wall_clauses:
            if _c.get("kind") in ("without", "no", "never"):
                _wall_span_words |= set(
                    _c.get("span_words") or [])
        def _wall_blocked(e):
            _ws = set(e.get("words") or [])
            if _ws & _wall_span_words:
                return True
            for _c in _wall_clauses:
                _head = _c.get("head")
                _cond = set(_c.get("condition_words") or [])
                # a conditional wall is violated by material
                # using the restricted head without any of
                # its stated condition present
                if (_c.get("condition") and _head in _ws
                        and not (_ws & _cond)):
                    return True
            return False
        _pool = list(_cue_eps) + self._episodes(broadcast)
        _seen_ids, _dedup = set(), []
        for _e in _pool:
            _k = _e.get("id")
            if _k is None:
                _k = str(_e.get("text") or "")[:80]
            if _k in _seen_ids:
                continue
            _seen_ids.add(_k)
            _dedup.append(_e)
        eps = [e for e in self._statement_episodes(_dedup)
               if str(e.get("text", ""))[:60] not in exclude
               and str(e.get("source") or "")
               not in ("agent-task", "agent-ask")
               and not _wall_blocked(e)]
        if _ledger and not eps:
            _retrieval = "none" if not _cue_eps else _retrieval
        anchor = anchor if (anchor and self.store.node(anchor)
                            and not self._is_name_word(anchor)) \
            else None
        need_words = sorted(
            [w for w in NEED_WORDS.get(need, [])
             if self.store.node(w)],
            key=lambda w: self._fatigue(w))
        need_word = need_words[0] if need_words else None
        # Anchor contact (round 21): a seeded simulation's
        # fragments must actually touch the seed -- a seed
        # word itself or a graph neighbour of one. Dressing
        # unrelated lived fragments as the seed scene was
        # the drift defect (beekeeper -> farmer/farm/food).
        # No contact anywhere: build the honest schematic
        # scene from the seed words and their own neighbours
        # with fragments empty, or abstain fast when the
        # seed is not even in the graph.
        _seed_nodes = [w for w in dict.fromkeys(
            list(anchor_words) + ([anchor] if anchor else []))
            if self.store.node(w)
            and not self._is_name_word(w)]
        _contact = set(_seed_nodes)
        for _w in _seed_nodes:
            for _nb in self._neighbours(_w, limit=12):
                _contact.add(_nb["name"])
        # Stated-in-seed anchors (round 39, source
        # monitoring): seed elements the graph does not
        # hold are stageable as stated material, never
        # claimed as lived memory. A novel seed is the
        # most human imagining case; silence was the
        # defect, an honest staged schematic is the floor.
        _stated = [w for w in dict.fromkeys(anchor_words)
                   if w not in _seed_nodes]
        if _ledger:
            _contact |= set(anchor_words)
        _novel_contact = bool(anchor_words) and any(
            set(e.get("words") or []) & set(anchor_words)
            for e in eps)
        if (anchor_words and not _seed_nodes
                and not _novel_contact):
            if not _ledger:
                return None
            _chain = list(dict.fromkeys(anchor_words))[:7]
            if len(_chain) < 1:
                return None
            return {"kind": "imagine", "method": "imagine",
                    "chain": _chain, "need": need,
                    "episode": None,
                    "simulation": {
                        "label": "simulated", "lived": False,
                        "fragments": [], "need": need,
                        "need_word": need_word,
                        "counterfactual": None,
                        "anchor": anchor,
                        "anchor_contact": False,
                        "retrieval": _retrieval,
                        "stated_seed": _stated,
                        "seed_words": list(anchor_words),
                        "detail": {
                            "internal": [],
                            "external": list(_chain),
                            "internal_count": 0,
                            "external_count": len(_chain),
                            "ratio": 0.0,
                            "budget_per_fragment": 0,
                            "specificity_carryover": round(
                                self.specificity, 4),
                            "horizon_days":
                                self.sim_horizon_days,
                            "temporal_distance": None},
                        "scene_slots": {
                            "who": ([_ledger.get("entity")]
                                    if _ledger.get("entity")
                                    else []),
                            "what": list(
                                _ledger.get("objects") or []),
                            "where": ([_ledger.get("place")]
                                      if _ledger.get("place")
                                      else []),
                            "when_episode_ids": [],
                            "feeling": []},
                        "value": {
                            "valence": 0.0, "likelihood": 0.0,
                            "uncertainty": 1.0,
                            "steering_value": 0.0}}}
        if _seed_nodes and eps and not any(
                set(e.get("words") or []) & _contact
                for e in eps):
            _chain = list(dict.fromkeys(
                list(anchor_words) + _seed_nodes))[:6] \
                if _ledger else list(_seed_nodes[:3])
            for _w in _seed_nodes:
                for _nb in self._neighbours(_w, limit=24):
                    _n = _nb["name"]
                    if (_n not in _chain and " " not in _n
                            and _n not in _NON_ENGLISH_STRONG
                            and not self._is_name_word(_n)
                            and self.store.node(_n)):
                        _chain.append(_n)
                    if len(_chain) >= 7:
                        break
                if len(_chain) >= 7:
                    break
            if len(_chain) < 2:
                return None
            return {"kind": "imagine", "method": "imagine",
                    "chain": _chain[:7], "need": need,
                    "episode": None,
                    "simulation": {
                        "label": "simulated", "lived": False,
                        "fragments": [], "need": need,
                        "need_word": need_word,
                        "counterfactual": None,
                        "anchor": anchor,
                        "anchor_contact": False,
                        "retrieval": _retrieval,
                        "stated_seed": _stated,
                        "seed_words": _seed_nodes,
                        "detail": {
                            "internal": [],
                            "external": list(_chain[:7]),
                            "internal_count": 0,
                            "external_count": len(_chain[:7]),
                            "ratio": 0.0,
                            "budget_per_fragment": 0,
                            "specificity_carryover": round(
                                self.specificity, 4),
                            "horizon_days":
                                self.sim_horizon_days,
                            "temporal_distance": None},
                        "scene_slots": {
                            "who": [], "what": list(_chain[:7]),
                            "where": [],
                            "when_episode_ids": [],
                            "feeling": []},
                        "value": {
                            "valence": 0.0, "likelihood": 0.0,
                            "uncertainty": 1.0,
                            "steering_value": 0.0}}}
        if not eps:
            chain = self._walk(anchor or (seeds[0] if seeds
                                          else "curiosity"), 4)
            if anchor and anchor not in chain:
                chain = [anchor] + chain[:3]
            if len(chain) < 2:
                return None
            return {"kind": "imagine", "method": "imagine",
                    "chain": chain, "need": need,
                    "episode": None,
                    "simulation": {"label": "simulated",
                                   "lived": False,
                                   "fragments": [],
                                   "need": need,
                                   "need_word": need_word,
                                   "counterfactual": None,
                                   "anchor": anchor,
                                   "detail": {
                                       "internal": [],
                                       "external": list(chain),
                                       "internal_count": 0,
                                       "external_count":
                                           len(chain),
                                       "ratio": 0.0,
                                       "budget_per_fragment": 0,
                                       "specificity_carryover":
                                           round(
                                               self.specificity,
                                               4),
                                       "horizon_days":
                                           self.sim_horizon_days,
                                       "temporal_distance": None},
                                   "scene_slots": {
                                       "who": [], "what": [],
                                       "where": [],
                                       "when_episode_ids": [],
                                       "feeling": []},
                                   "value": {
                                       "valence": 0.0,
                                       "likelihood": 0.0,
                                       "uncertainty": 1.0,
                                       "steering_value": 0.0}}}
        # Construction budget (round 25): score only the
        # top-12 fragments by cheap contact/need overlap.
        # Scoring every statement episode, then up to 64
        # edge lookups per fragment pair, made seeded
        # imagine seconds-scale before any scene existed
        # (Addis et al. 2007: construction is the cheap
        # phase, elaboration the optional one).
        if len(eps) > 12:
            _need_set = set(need_words)
            _ranked = sorted(eps, key=lambda e: -(
                2 * len(set(e.get("words") or []) & _contact)
                + len(set(e.get("words") or []) & _need_set)
                - 1.6 * self._fatigue(
                    "ep:" + str(e.get("text", ""))[:60])))
            eps = _ranked[:12]
            # coverage-aware eviction (round 49): the sole
            # supplier of a stated role (e.g. the only place
            # episode among many object episodes) must not
            # be truncated away before role coverage runs
            _role_ws = [w for w in (
                [_ledger.get("place"), _ledger.get("entity")]
                + list(_ledger.get("objects") or [])
                + ([_ledger.get("time")]
                   if isinstance(_ledger.get("time"), str)
                   else [])) if w]
            _protected = []
            for _rw in _role_ws:
                _sup = [e for e in _ranked
                        if _rw in set(e.get("words") or [])]
                if len(_sup) == 1:
                    _protected.append(_sup[0])
            for _sup0 in _protected:
                if not any(e is _sup0 for e in eps):
                    for _i in range(len(eps) - 1, -1, -1):
                        if not any(eps[_i] is _p
                                   for _p in _protected):
                            eps[_i] = _sup0
                            break
        # Every seed anchor steers fragment choice (round
        # 39): previously only the first anchor earned
        # preference, so later seed roles were dropped by
        # construction (event indexing: Zwaan & Radvansky
        # dimensions tracked separately).
        _role_map = {}
        if _ledger:
            if _ledger.get("place"):
                _role_map["place"] = _ledger["place"]
            if _ledger.get("entity"):
                _role_map["entity"] = _ledger["entity"]
            for _ow in _ledger.get("objects") or []:
                _role_map["object:" + _ow] = _ow
            if isinstance(_ledger.get("time"), str):
                _role_map["time"] = _ledger["time"]
        prefer = (set(need_words) | set(anchor_words)
                  | set(_role_map.values())
                  | ({anchor} if anchor else set()))
        def _frag_score(e, other_words=()):
            words = set(e.get("words") or [])
            # distance-to-anchor cost: a fragment touching
            # neither seed word nor seed neighbour is drift
            # material, priced below any touching fragment
            _dist = (0.0 if not _seed_nodes else
                     -2.0 if not (words & _contact) else
                     0.6 * len(words & set(_seed_nodes)))
            return (_dist
                    + 1.4 * len(words & prefer)
                    + 0.8 * len(words & set(other_words))
                    - 1.6 * self._fatigue(
                        "ep:" + str(e.get("text", ""))[:60])
                    + self.rng.uniform(0, 0.5))
        _edge_memo = {}
        frag_a = max(eps, key=lambda e: _frag_score(e))
        rest = [e for e in eps if e is not frag_a
                and e.get("id") != frag_a.get("id")]
        frag_b = None
        if rest:
            # second fragment: shared material with the first
            # (the narrative thread) plus id distance, so the
            # scene spans lived time instead of restaging one
            # moment twice
            def _b_score(e):
                dist = abs((e.get("id") or 0)
                           - (frag_a.get("id") or 0))
                # a bridge the graph actually holds between
                # the two fragments: recombination across a
                # real edge coheres, across nothing it is
                # juxtaposition the gate rightly refuses
                bridge = 0.0
                for x in (frag_a.get("words") or [])[:6]:
                    for y in (e.get("words") or [])[:6]:
                        if x == y:
                            bridge = max(bridge, 0.6)
                            continue
                        _key = (x, y)
                        if _key not in _edge_memo:
                            try:
                                _edge_memo[_key] = (
                                    self.store.edge_weight(x, y)
                                    or self.store.edge_weight(y, x))
                            except Exception:
                                _edge_memo[_key] = None
                        _e = _edge_memo[_key]
                        if _e:
                            bridge = max(
                                bridge,
                                min(1.0, _e.get("weight") or 0))
                _shared_n = len(set(e.get("words") or [])
                                & set(frag_a.get("words")
                                      or []))
                return (_frag_score(e, frag_a.get("words") or [])
                        + 1.5 * bridge
                        - 0.35 * max(0, _shared_n - 2)
                        + 0.05 * min(10, dist))
            frag_b = max(rest, key=_b_score)
        frag_c = None
        _frag_roles = {}
        _frag_touched = {}
        _frag_continuity = {}
        def _source_kind(e):
            _src = str(e.get("source") or "lived")
            if _src in ("conceptnet", "wordnet"):
                return "book"
            if not episode_gist(e) and asked_episode(e):
                return "asked"
            return "lived"
        if _ledger and _role_map:
            # Role-coverage selection (round 39): greedy
            # cover of distinct ledger roles first, then
            # event-indexing continuity, cue diagnosticity
            # and a held bridge; two fragments from one
            # role restaged is not recombination (Schacter
            # & Addis: distinct episodes, flexibly bound).
            _nb_memo = {}
            def _roles_supplied(e):
                # role word itself in the episode: the only
                # tier that may claim "supplies" / bind
                # (round 49; neighbour contact was claimed
                # as role supply, disagreeing with fidelity)
                _ws = set(e.get("words") or [])
                return [_role for _role, _rw
                        in _role_map.items() if _rw in _ws]
            def _roles_touched(e):
                # neighbour contact: retrieval evidence only,
                # never binding, never verbalised as supply
                _ws = set(e.get("words") or [])
                _out = []
                for _role, _rw in _role_map.items():
                    if _rw in _ws:
                        continue
                    if _rw not in _nb_memo:
                        _nb_memo[_rw] = {
                            n["name"] for n in
                            self._neighbours(_rw, limit=16)}
                    if _ws & _nb_memo[_rw]:
                        _out.append(_role)
                return _out
            _roles_of = _roles_supplied
            def _continuity(e, chosen_words):
                _ws = set(e.get("words") or [])
                _dims = []
                _roles = _roles_of(e)
                if "place" in _roles:
                    _dims.append("space")
                if "entity" in _roles or e.get("person"):
                    _dims.append("entity")
                if "time" in _roles:
                    _dims.append("time")
                if chosen_words and _ws & chosen_words:
                    _dims.append("causation")
                if need_word and need_word in _ws:
                    _dims.append("intentionality")
                if e.get("emotion"):
                    _dims.append("feeling")
                return _dims
            _chosen, _covered = [], set()
            def _near_dup(e):
                # near-identical gist/word-set fragments are
                # one fragment restaged, not recombination
                # across distinct episodes (round 49)
                _ws = set(e.get("words") or [])
                _g = " ".join(str(
                    e.get("text") or "").lower().split())
                for _ce in _chosen:
                    _cw = set(_ce.get("words") or [])
                    if _ws and _cw and len(_ws & _cw) / \
                            max(1, len(_ws | _cw)) >= 0.75:
                        return True
                    _cg = " ".join(str(
                        _ce.get("text") or "").lower().split())
                    if _g and _g == _cg:
                        return True
                return False
            _pool_eps = [e for e in eps
                         if set(e.get("words") or [])
                         & _contact or _roles_of(e)
                         or _roles_touched(e)]
            while len(_chosen) < 3 and _pool_eps:
                _pool_eps = [e for e in _pool_eps
                             if not _near_dup(e)]
                if not _pool_eps:
                    break
                _chosen_words = set()
                for _ce in _chosen:
                    _chosen_words |= set(
                        _ce.get("words") or [])
                def _cov_score(e):
                    _new = [r for r in _roles_of(e)
                            if r not in _covered]
                    _diag = e.get("recall_score")
                    _diag = (min(1.0, float(_diag))
                             if isinstance(_diag, (int, float))
                             else 0.2 * len(
                                 set(e.get("words") or [])
                                 & set(anchor_words)))
                    _bridge = 0.0
                    if _chosen_words:
                        if set(e.get("words") or []) \
                                & _chosen_words:
                            _bridge = 0.6
                    return (2.0 * len(_new)
                            + 0.3 * len([
                                r for r in _roles_touched(e)
                                if r not in _covered])
                            + 1.0 * len(_continuity(
                                e, _chosen_words))
                            + _diag + _bridge
                            + (0.0 if _source_kind(e) == "lived"
                               else -1.5)
                            - 1.6 * self._fatigue(
                                "ep:" + str(
                                    e.get("text", ""))[:60])
                            + self.rng.uniform(0, 0.3))
                _best_e = max(_pool_eps, key=_cov_score)
                _new_roles = [r for r in _roles_of(_best_e)
                              if r not in _covered]
                if len(_chosen) >= 2 and not _new_roles:
                    break
                _chosen.append(_best_e)
                _covered |= set(_roles_of(_best_e))
                _pool_eps = [e for e in _pool_eps
                             if e is not _best_e
                             and e.get("id")
                             != _best_e.get("id")]
            if _chosen:
                frag_a = _chosen[0]
                frag_b = _chosen[1] if len(_chosen) > 1 else None
                frag_c = _chosen[2] if len(_chosen) > 2 else None
                _cw = set()
                for _ce in _chosen:
                    _frag_roles[id(_ce)] = _roles_of(_ce)
                    _frag_touched[id(_ce)] = \
                        _roles_touched(_ce)
                    _frag_continuity[id(_ce)] = _continuity(
                        _ce, _cw)
                    _cw |= set(_ce.get("words") or [])
        _frag_eps = [e for e in (frag_a, frag_b, frag_c) if e]
        _word_counts = {}
        for _e in _frag_eps:
            for _w in set(_e.get("words") or []):
                _word_counts[_w] = _word_counts.get(_w, 0) + 1
        shared = sorted(w for w, n in _word_counts.items()
                        if n >= 2)
        prefer |= set(shared)
        # Detail budget per fragment: temporal distance
        # schematises (Trope & Liberman construal level --
        # far futures keep gist, near keep incidental
        # detail) while specificity carryover from recent
        # detailed recall adds internal detail back
        # (Madore & Schacter). No horizon + no carryover
        # keeps the old budget of 2 exactly.
        import math as _math
        _horizon = self.sim_horizon_days
        if _horizon is None:
            _distance = 0.5
        else:
            _distance = min(1.0, max(0.0,
                _math.log10(1.0 + max(0.0, float(_horizon)))
                / _math.log10(366.0)))
        _budget = 1 + int((1.0 - _distance)
                          + 1.5 * self.specificity + 0.5)
        _budget = max(1, min(3, _budget))
        if _ledger:
            # seeded detail budget 3-5 words per fragment:
            # the old ceiling starved internal detail even
            # when lived material existed (Levine internal
            # detail is what fidelity measures)
            _budget = max(3, min(5, _budget + 2))
        words_a = self._fragment_words(
            frag_a, prefer, _budget, keep=anchor_words)
        words_b = (self._fragment_words(
                       frag_b,
                       (prefer - set(words_a))
                       | set(shared[:1]), _budget,
                       keep=anchor_words)
                   if frag_b else [])
        words_c = (self._fragment_words(
                       frag_c,
                       (prefer - set(words_a) - set(words_b))
                       | set(shared[:1]), _budget,
                       keep=anchor_words)
                   if frag_c else [])
        frag_words = list(dict.fromkeys(
            words_a + words_b + words_c))
        if anchor and anchor not in frag_words:
            # anchor lived beside a fragment word, or heads
            # the scene as the seed it was asked to imagine
            frag_words = [anchor] + frag_words
        # counterfactual branch: neighbour of a fragment word
        # (or the anchor) absent from every fragment episode
        episode_words = set()
        for _e in _frag_eps:
            episode_words |= set(_e.get("words") or [])
        branch = None
        _branch_srcs = list(dict.fromkeys(
            frag_words + ([anchor] if anchor else [])
            + sorted(episode_words)
            + ([need_word] if need_word else [])
            + _seed_nodes))
        # one hop beyond: when anchor-contact fragments
        # cover the whole neighbourhood, the counterfactual
        # branch lives beside a neighbour, still absent
        # from every fragment episode
        _branch_srcs = list(dict.fromkeys(_branch_srcs))[:16]
        _branch_srcs += [nb["name"] for src in list(_branch_srcs)
                         for nb in self._neighbours(src, limit=4)
                         if " " not in nb["name"]]
        _branch_srcs = list(dict.fromkeys(_branch_srcs))[:32]
        for src in list(dict.fromkeys(_branch_srcs)):
            for nb in self._neighbours(src, limit=8):
                w = nb["name"]
                if w in episode_words or w in frag_words \
                        or w in anchor_words \
                        or w in _wall_heads \
                        or w in _wall_span_words \
                        or " " in w or w == need_word \
                        or w in _NON_ENGLISH_STRONG \
                        or self._is_name_word(w, [anchor] if anchor else ()) \
                        or not self.store.node(w):
                    continue
                score = ((nb.get("weight") or 0)
                         + 0.4 * self._lived_common(w)
                         - 0.5 * self._fatigue(w)
                         + (0.5 if self._pair_coherent(src, w)
                            else -0.5)
                         + self.rng.uniform(0, 0.2))
                if branch is None or score > branch[0]:
                    branch = (score, {"from": src, "word": w,
                                      "weight": round(
                                          nb.get("weight") or 0, 3),
                                      "lived_edge": bool(
                                          nb.get("lived")),
                                      "in_fragment_episodes": False})
        branch = branch[1] if branch else None
        chain = list(frag_words)
        for w in (need_word, branch["word"] if branch else None):
            if w and w not in chain:
                chain.append(w)
        if _ledger and len(chain) > 7:
            # seeded chain cap 7, trim protects bound seed
            # words and fragment internal words before
            # need/branch steering words (round 39: the
            # old trim ate exactly the internal detail)
            _protected = [w for w in chain
                          if w in frag_words
                          or w in anchor_words]
            _rest = [w for w in chain
                     if w not in _protected]
            chain = (_protected + _rest)[:7]
        elif len(chain) > 5 and not _ledger:
            # keep anchor, need and branch; trim fragment
            # middles, never the scene's steering words
            keep = []
            for w in chain:
                if w in (anchor, need_word,
                         branch["word"] if branch else None) \
                        or len(keep) < 3:
                    keep.append(w)
            chain = keep[:5]
            for w in (need_word,
                      branch["word"] if branch else None):
                if w and w not in chain:
                    chain[-1] = w
        if anchor and anchor not in chain:
            chain = [anchor] + chain[:(6 if _ledger else 4)]
        if len(chain) < 2:
            return None
        # Order/subset the scene by the adjacency the
        # graph/episodes actually hold: every subset that
        # keeps a word from each fragment (and the anchor
        # first) is scored on its consecutive pair support,
        # so a fragment word that would strand the chain
        # stays in the simulation's provenance and text
        # without breaking the chain's coherence. Fragment
        # order alone left the join between fragments
        # unrouted and coherence under the emit gate.
        import itertools as _it
        _pool = list(dict.fromkeys(chain))
        def _pair(x, y):
            try:
                _e = (self.store.edge_weight(x, y)
                      or self.store.edge_weight(y, x))
            except Exception:
                _e = None
            _score = 0.0
            if _e:
                _w = _e.get("weight") or 0
                _score = max(_score, _w / (_w + 0.4))
                if _e.get("lived"):
                    _score = max(_score, 0.55)
            try:
                if self.store.episode_pair(x, y):
                    _score = max(_score, 0.72)
            except Exception:
                pass
            if not _score and self._pair_coherent(x, y):
                _score = 0.1
            return _score
        _adj = {(x, y): _pair(x, y)
                for x in _pool for y in _pool if x != y}
        _branch_word = branch["word"] if branch else None
        _best = None
        if _ledger and len(_pool) > 5:
            # seeded scenes keep their fragment internal
            # words (trim protection above); ordering is a
            # greedy adjacency walk from the anchor instead
            # of subset search that would drop internals
            # for coherence and cost factorial time
            _ordered = [anchor] if anchor in _pool else []
            _left = [w for w in _pool if w not in _ordered]
            if not _ordered and _left:
                _ordered = [_left.pop(0)]
            while _left:
                _cur = _ordered[-1]
                _nxt = max(_left, key=lambda w: (
                    _adj.get((_cur, w), 0.0)
                    - 0.02 * self._fatigue(w)))
                _ordered.append(_nxt)
                _left.remove(_nxt)
            _best = (0.0, _ordered)
        for _size in range(3, len(_pool) + 1) if not _best else ():
            for _subset in _it.combinations(_pool, _size):
                if anchor and anchor not in _subset:
                    continue
                if words_a and not set(_subset) & set(words_a):
                    continue
                if words_b and not set(_subset) & set(words_b):
                    continue
                if words_c and not set(_subset) & set(words_c):
                    continue
                # need/branch words are a bonus, not a
                # requirement: forcing an unrouted steering
                # word into the chain collapsed coherence
                # and the emit gate rejected every scene
                _rest = [w for w in _subset if w != anchor]
                for _perm in _it.permutations(_rest):
                    _cand_chain = (([anchor] if anchor else [])
                                   + list(_perm))
                    _avg = (sum(_adj[(x, y)] for x, y in
                                zip(_cand_chain,
                                    _cand_chain[1:]))
                            / max(1, len(_cand_chain) - 1))
                    _score = (2.0 * _avg + 0.02 * _size
                              + (0.08 if need_word in _subset
                                 else 0.0)
                              + (0.08 if _branch_word in _subset
                                 else 0.0)
                              - 0.02 * sum(
                                  self._fatigue(w)
                                  for w in _subset))
                    if _best is None or _score > _best[0]:
                        _best = (_score, _cand_chain)
        if _best:
            chain = _best[1]
        fragments = []
        for e, ws in ((frag_a, words_a), (frag_b, words_b),
                      (frag_c, words_c)):
            if e is None:
                continue
            _roles_e = _frag_roles.get(id(e), [])
            _focus = next(
                (_role_map[r] for r in _roles_e
                 if _role_map.get(r) in ws),
                ws[0] if ws else anchor)
            _gist_e = self._sentence(episode_gist(e), 110)
            fragments.append({
                "episode_id": e.get("id"),
                "source": e.get("source"),
                "source_kind": _source_kind(e),
                "person": e.get("person"),
                "emotion": e.get("emotion"),
                "words": ws,
                "roles_bound": _roles_e,
                "roles_supplied": list(_roles_e),
                "roles_touched": _frag_touched.get(
                    id(e), []),
                # all seed words, not only capped anchors:
                # a dropped seed word inside a lived
                # episode is bound material, and fidelity
                # must agree with roles_supplied
                "episode_seed_words": [
                    w for w in (_ledger.get("seed_words")
                                or anchor_words)
                    if w in set(e.get("words") or [])],
                "internal_words": [w for w in ws
                                   if w not in anchor_words],
                "continuity": _frag_continuity.get(id(e), []),
                # verbalisation material: the episode's own
                # gist window centred on the role word this
                # fragment binds (round 39)
                "atom": self._episode_atom_text(
                    _gist_e, _focus,
                    [w for w in ws if w != _focus][:2],
                    [w for w in ws if w in anchor_words]),
                "gist": _gist_e})
        # Internal vs external detail accounting
        # (Autobiographical Interview): chain words borrowed
        # from a lived fragment episode are internal
        # (episodic) detail; need/branch/anchor words no
        # fragment contained are external (semantic) detail.
        # A scene built mostly from external detail is
        # schematic, however fluent, and prices lower.
        _internal = [w for w in chain if w in episode_words]
        _external = [w for w in chain
                     if w not in episode_words]
        _ratio = (len(_internal)
                  / max(1, len(_internal) + len(_external)))
        _who = sorted({str(e.get("person")) for e in _frag_eps
                       if e.get("person")})
        _feel = sorted({str(e.get("emotion")) for e in _frag_eps
                        if e.get("emotion")})
        _where = [w for w in _internal
                  if (self.store.node(w) or {}).get("field")
                  in ("place", "location", "world")]
        # Simulation value prices the candidate in ranking:
        # detail-weighted, valence-tagged, likelihood-
        # discounted prospection; high uncertainty flips a
        # positive prospect back toward immediacy instead
        # of always favouring the simulated future.
        _pos = {"joy", "happy", "happiness", "love", "calm",
                "hope", "pride", "relief", "content"}
        _neg = {"fear", "sad", "sadness", "anger", "grief",
                "shame", "anxiety", "pain", "rage"}
        _valence = (sum(1 for f in _feel if f in _pos)
                    - sum(1 for f in _feel if f in _neg))
        _valence = max(-1.0, min(1.0, _valence * 0.5
                                 + (0.3 if need_word in chain
                                    else 0.0)))
        _likelihood = min(1.0, 0.3
                          + 0.4 * min(1.0, len(shared) / 2.0)
                          + (0.3 if branch
                             and branch.get("lived_edge")
                             else 0.0))
        _uncertainty = min(1.0, (1.0 - _ratio)
                           + (0.2 if not frag_b else 0.0))
        _value = (_valence * _likelihood * _ratio
                  - 0.2 * _uncertainty
                  * (1.0 if _valence > 0 else 0.0))
        simulation = {"label": "simulated", "lived": False,
                      "fragments": fragments,
                      "shared_words": shared,
                      "need": need, "need_word": need_word,
                      "counterfactual": branch,
                      "anchor": anchor,
                      "anchor_contact": bool(
                          not _seed_nodes or (
                              (set(frag_a.get("words") or [])
                               | set((frag_b or {}).get(
                                   "words") or []))
                              & _contact)),
                      "seed_words": _seed_nodes,
                      "detail": {
                          "internal": _internal,
                          "external": _external,
                          "internal_count": len(_internal),
                          "external_count": len(_external),
                          "ratio": round(_ratio, 4),
                          "budget_per_fragment": _budget,
                          "specificity_carryover": round(
                              self.specificity, 4),
                          "horizon_days": _horizon,
                          "temporal_distance": round(
                              _distance, 4)},
                      "retrieval": _retrieval,
                      "stated_seed": _stated,
                      "roles_bound": sorted({
                          r for f in fragments
                          for r in f.get("roles_bound") or []}),
                      "roles_touched": sorted({
                          r for f in fragments
                          for r in f.get("roles_touched")
                          or []}),
                      "scene_slots": {
                          "who": _who or (
                              [_ledger.get("entity")]
                              if _ledger.get("entity")
                              and any("entity" in (
                                  f.get("roles_bound") or [])
                                  for f in fragments)
                              else []),
                          "what": list(dict.fromkeys(
                              words_a + words_b + words_c)),
                          "where": _where or (
                              [_ledger.get("place")]
                              if _ledger.get("place")
                              and any("place" in (
                                  f.get("roles_bound") or [])
                                  for f in fragments)
                              else []),
                          "when_episode_ids": [
                              e.get("id") for e in _frag_eps],
                          "feeling": _feel},
                      "value": {
                          "valence": round(_valence, 4),
                          "likelihood": round(_likelihood, 4),
                          "uncertainty": round(
                              _uncertainty, 4),
                          "steering_value": round(_value, 4)},
                      "narrative_span_episodes": (
                          max(e.get("id") or 0
                              for e in _frag_eps)
                          - min(e.get("id") or 0
                                for e in _frag_eps)
                          if len(_frag_eps) > 1 else 0)}
        return {"kind": "imagine", "method": "imagine",
                "chain": chain, "need": need,
                "episode": frag_a, "episodes": list(_frag_eps),
                "simulation": simulation}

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
                    "word": w, "field": node.get("field") or "general",
                    "strength": round(min(1.0, nb.get("weight", 1) / 3), 3),
                    "why": (f"{w} ({node.get('field') or 'general'}) "
                            f"beside {s} at "
                            f"{nb.get('weight') or 0:.2f}, "
                            f"{'lived' if nb.get('lived') else 'read-only'}")})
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
            gist = episode_gist(e)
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
    def _record_bonus(self, chain, procs=None, refs=None):
        """Procedural/reflection memory steering selection.

        A candidate whose chain overlaps a procedure with a
        good outcome record bids up; overlap with a
        failure-prone procedure bids down (known limitations
        are a risk flag, not decoration). Reflection overlap
        bids up by its confidence. Returns (bonus,
        procedure_support, reflection_support) with the
        supporting record ids, so the influence is auditable.
        """
        words = {str(w).lower() for w in (chain or []) if w}
        if not words:
            return 0.0, [], []
        if procs is None:
            try:
                procs = self.store.procedures_for(words, 5)
            except Exception:
                procs = []
        if refs is None:
            try:
                refs = self.store.reflections_for(words, 5)
            except Exception:
                refs = []
        bonus = 0.0
        proc_support = []
        for pr in procs or []:
            overlap = len(words & set(pr.get("words") or []))
            if overlap < 2:
                continue
            succ = int(pr.get("success_count") or 0)
            fail = int(pr.get("failure_count") or 0)
            reliability = (succ + 1.0) / (succ + fail + 2.0)
            b = (0.08 * min(1.0, overlap / 4.0)
                 * float(pr.get("confidence") or 0.5)
                 * (2.0 * reliability - 1.0))
            bonus += b
            proc_support.append({
                "id": pr.get("id"), "name": pr.get("name"),
                "overlap": overlap,
                "confidence": pr.get("confidence"),
                "success_count": succ,
                "failure_count": fail,
                "bonus": round(b, 4)})
        ref_support = []
        for rf in refs or []:
            overlap = len(words & set(
                rf.get("scope_words") or []))
            if overlap < 2:
                continue
            b = (0.04 * min(1.0, overlap / 3.0)
                 * float(rf.get("confidence") or 0.5))
            bonus += b
            ref_support.append({
                "id": rf.get("id"), "overlap": overlap,
                "confidence": rf.get("confidence"),
                "evidence_ids": rf.get("evidence_ids"),
                "bonus": round(b, 4)})
        return (round(max(-0.08, min(0.12, bonus)), 4),
                proc_support, ref_support)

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
        # social gets distinct-episode variants like recall
        # and imagine: one candidate built from one moment
        # starved the mode -- repeat suppression rejected
        # that single chain and the tick had no other social
        # material to bid with, however pressing care was
        _seen_eps = set()
        for _ in range(3 if not light else 2):
            try:
                c = self._social_cand(contrib, need,
                                      exclude=_seen_eps)
            except Exception:
                c = None
            if not c:
                break
            pool.append(c)
            if c.get("episode"):
                _seen_eps.add(
                    str(c["episode"].get("text", ""))[:60])
        _seen_eps = set()
        for _ in range(2):
            try:
                c = self._imagine_cand(
                    contrib, need, seeds,
                    exclude=_seen_eps, anchor=_anchor0,
                    anchor_words=(list(anchor_words)
                                  if anchored else ()))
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
                    episode_gist(ep), _allow):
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
        _rec_words = set(seeds) | set(goal_words or ()) | {
            w for c in pool for w in (c.get("chain") or [])}
        try:
            _procs = self.store.procedures_for(_rec_words, 8)
        except Exception:
            _procs = []
        try:
            _refs = self.store.reflections_for(_rec_words, 8)
        except Exception:
            _refs = []
        def rank(c):
            r = bias.get(c["method"], 0.0)
            if c["method"] == act_method:
                r += 0.35
            if c["method"] in ("recall", "social", "imagine"):
                r += 0.12  # real modes must not starve
            _sim = c.get("simulation") or {}
            if len(_sim.get("fragments") or []) >= 2:
                r += 0.06  # recombined lived fragments
            # prospection prices selection: a detailed,
            # likely, positively-valenced simulation bids
            # up; an uncertain schematic one bids down
            r += 0.25 * ((_sim.get("value") or {})
                         .get("steering_value") or 0.0)
            _pm = c.get("person_model") or {}
            if _pm.get("wants") or _pm.get("beliefs"):
                r += 0.05  # provenanced perspective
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
            # procedural/reflection records steer selection:
            # proven procedure overlap bids up, failure-prone
            # overlap bids down, before the noise term
            _rb, _ps, _rs = self._record_bonus(
                c.get("chain") or [], _procs, _refs)
            if _ps or _rs:
                c["procedure_support"] = _ps
                c["reflection_support"] = _rs
                c["record_bonus"] = _rb
            r += _rb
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
        fields = {(self.store.node(w) or {}).get("field") or "general"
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
        _sim = cand.get("simulation") or {}
        _pm = cand.get("person_model") or {}
        _ground_bonus = (
            0.03 if len(_sim.get("fragments") or []) >= 2
            and _sim.get("counterfactual") else
            0.015 if _sim.get("fragments") else 0.0) + (
            0.03 if (_pm.get("wants") or _pm.get("beliefs"))
            else 0.0)
        _rec_bonus, _proc_sup, _ref_sup = \
            self._record_bonus(chain)
        score = round(max(0, min(1, .36 * coh + .22 * ground
                                 + _ground_bonus
                                 + .16 * novelty + .14 * value
                                 + .12 * bmatch + bias
                                 + .04 * material + _rec_bonus
                                 - .25 * max(0.0, 0.5 - fcoh)
                                 - repeat_penalty - form_penalty
                                 - name_penalty)), 3)
        return {**cand, "coherence": coh, "groundedness": ground,
                "novelty": novelty, "value": value, "score": score,
                "paths": paths, "broadcast_match": round(bmatch, 3),
                "field_coherence": fcoh,
                "procedure_support": _proc_sup,
                "reflection_support": _ref_sup,
                "record_bonus": _rec_bonus,
                "repeat_similarity": round(max_jac, 3)}

    # ---------- working-memory slate ----------
    def _chunk_related(self, a, b):
        """Two candidates chunk together when long-term memory
        already treats their material as one unit: they share
        a chain associate, come from the same lived episode
        or person, or a stored edge joins an associate of one
        to an associate of the other. Same method alone does
        NOT chunk -- a strategy is not an associate, and
        chunking by label would let one mode fill the slate
        while calling itself one item."""
        ca = [str(w).lower() for w in a.get("chain") or []]
        cb = [str(w).lower() for w in b.get("chain") or []]
        if set(ca) & set(cb):
            return True
        ea = str((a.get("episode") or {}).get("text", ""))[:60]
        eb = str((b.get("episode") or {}).get("text", ""))[:60]
        if ea and ea == eb:
            return True
        pa = str((a.get("person") or {}).get("name", ""))
        pb = str((b.get("person") or {}).get("name", ""))
        if pa and pa == pb:
            return True
        for x in ca:
            for y in cb:
                try:
                    if self.store.edge_weight(x, y) \
                            or self.store.edge_weight(y, x):
                        return True
                except Exception:
                    return False
        return False

    def focus_slate(self, cands, capacity=4, chunk_size=3):
        """The focus of attention holds `capacity` CHUNKS, not
        `capacity` candidates (Cowan: about four chunks,
        three to five). Candidates arrive ranked; each is
        admitted if it chunks with material already held
        (related associates ride in the same slot, up to
        `chunk_size` per chunk so one knot cannot swallow
        the slate) or if a chunk slot is still free.
        Unrelated candidates beyond capacity are not held --
        they are counted as dropped, never silently compared
        anyway, so chunking measurably changes how many
        candidates the mind can consider at once: a slate of
        mutually related material holds more thoughts than a
        slate of strangers at the same capacity."""
        capacity = max(1, int(capacity))
        chunks = []          # list of lists of candidates
        slate, dropped = [], 0
        for cand in cands or []:
            home = None
            for chunk in chunks:
                if len(chunk) >= chunk_size:
                    continue
                if any(self._chunk_related(cand, held)
                       for held in chunk):
                    home = chunk
                    break
            if home is None and len(chunks) < capacity:
                home = []
                chunks.append(home)
            if home is None:
                dropped += 1
                continue
            home.append(cand)
            slate.append(cand)
            cand["wm_chunk"] = chunks.index(home)
        info = {"capacity_chunks": capacity,
                "chunks_used": len(chunks),
                "chunk_sizes": [len(c) for c in chunks],
                "held": len(slate), "dropped": dropped,
                "chunk_chains": [[list(c.get("chain") or [])
                                   for c in chunk]
                                  for chunk in chunks]}
        return slate, info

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
        _key = (tuple(chain), tuple(path or []))
        _hit = self._facts_cache.get(_key)
        if _hit and self._cache_age - _hit[0] < 60:
            return _hit[1]
        facts = self._facts_uncached(chain, path)
        if len(self._facts_cache) > 600:
            self._facts_cache.clear()
        self._facts_cache[_key] = (self._cache_age, facts)
        return facts

    def _facts_uncached(self, chain, path):
        # field is never None in a thought: a stored NULL field
        # and a route word outside the chain both read as the
        # general ground, not as a leaked Python value
        fields = {w: ((self.store.node(w) or {}).get("field")
                      or "general")
                  for w in dict.fromkeys(
                      list(chain) + list(path or []))}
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
        strongest = max(edges, key=lambda e: e[2]) if edges else None
        crossings = [(x, fields.get(x), fields.get(y))
                     for x, y, _w, _l in edges
                     if fields.get(x) != fields.get(y)]
        lived_frac = (sum(1 for e in edges if e[3])
                      / len(edges)) if edges else 0.0
        # typed relations among the route's own words: relation
        # type + direction are composition evidence, not labels
        words = list(dict.fromkeys(list(chain) + list(path or [])))
        relations = []
        try:
            wset = set(words)
            relations = [r for r in
                         self.store.typed_relations(words)
                         if r.get("a") in wset
                         and r.get("b") in wset][:12]
        except Exception:
            relations = []
        try:
            degrees = self.store.degrees(words) or {}
        except Exception:
            degrees = {}
        nodes = {}
        for w_ in words:
            try:
                nodes[w_] = self.store.node(w_) or {}
            except Exception:
                nodes[w_] = {}
            if w_ not in fields:
                fields[w_] = nodes[w_].get("field") or "general"
        return {"fields": fields, "edges": edges,
                "weakest": weakest, "strongest": strongest,
                "crossings": crossings,
                "lived_frac": lived_frac,
                "relations": relations, "nodes": nodes,
                "degrees": degrees}

    # ---------- evidence-atom composition ----------
    # A thought is assembled from atoms: single facts of this
    # moment (a typed relation and its direction, an edge's
    # weight and lived/read status, a field crossing and where
    # it sits in the route, an episode's actual wording and
    # feeling tag, a person's trust/affection/interaction
    # counts, a skeleton's core/why/beneficiary, the weakest
    # step's position, familiarity counts, coherence against
    # groundedness). Atom salience is computed from those
    # values, so which atoms appear, in what order, with which
    # qualifiers, is decided by the evidence structure -- the
    # same chain with different evidence composes a different
    # construction, and different evidence shares nothing
    # beyond grammar and relation verbs. Form (question /
    # warning / plan / analogy / cause) only chooses the final
    # move made on the assembled atoms; it supplies no wording
    # of its own. There are no sentence frames, canned tails
    # or phrase lists to rotate: remove an atom's fact and its
    # clause disappears with it.
    _REL_VERB = {
        "cause": "causes", "requires": "requires",
        "used-for": "is used for", "capable": "can do",
        "goal": "aims at", "desires": "wants",
        "causes-desire": "makes one want",
        "entails": "entails", "symbol": "stands for",
        "created-by": "is created by", "receives": "receives",
        "part": "is part of", "has-part": "has as a part",
        "has": "has", "subevent": "includes",
        "similar": "resembles", "location": "is found in",
        "near": "sits near", "property": "carries",
        "isa": "is a kind of", "kind": "is a kind of",
        "opposite": "opposes", "blocked-by": "is blocked by",
        "intervention": "was done deliberately before",
    }

    def _rel_between(self, facts, x, y):
        """Typed relation on edge x-y, as (rel, flipped) or
        None. Direction is evidence: a stored b--cause-->x
        reads backwards along the chain and the clause says
        so by swapping subject and object."""
        for r in facts.get("relations") or []:
            if r.get("a") == x and r.get("b") == y:
                return r.get("rel"), False
            if r.get("a") == y and r.get("b") == x:
                return r.get("rel"), True
        return None

    def _edge_clause(self, facts, edge, idx, total):
        """One route step as a clause built from its relation
        type/direction, weight band, lived/read status, field
        crossing and its position in the route, endpoint
        degree/visit contrast and recent fatigue. Qualifiers
        are scored by how far each fact sits from neutral and
        only the salient ones are kept, in salience order --
        so a near-zero opening crossing into a hub and a thin
        closing step between leaves share no skeleton, and
        the same step re-weighted or re-positioned composes
        a different clause."""
        x, y, w, lived = edge
        fields = facts["fields"]
        fx, fy = fields.get(x), fields.get(y)
        degrees = facts.get("degrees") or {}
        dx, dy = degrees.get(x) or 0, degrees.get(y) or 0
        vx = (facts["nodes"].get(x) or {}).get("visits") or 0
        vy = (facts["nodes"].get(y) or {}).get("visits") or 0
        fat = max(self._fatigue(x), self._fatigue(y))
        # (salience, qualifier): weight band is scored by
        # distance from the even band, crossing by where in
        # the route it falls, degree/visit contrast by ratio
        quals = []
        if w < 0.05:
            quals.append((0.95, f"only {w:.2f}, near zero"))
        elif w < 0.2:
            quals.append((0.8, f"only {w:.2f}"))
        elif w < 0.35:
            quals.append((0.62, f"{w:.2f}, thin"))
        elif w < 0.8:
            quals.append((0.3, f"{w:.2f}"))
        elif w < 1.4:
            quals.append((0.42, f"{w:.2f}, past even"))
        elif w < 2.2:
            quals.append((0.68, f"firm at {w:.2f}"))
        else:
            quals.append((0.9, f"very strong at {w:.2f}"))
        if fx and fy and fx != fy:
            frac = (idx + 1) / max(1, total)
            if total > 2:
                where = ("at the opening" if idx == 0
                         else "at the close"
                         if idx == total - 1
                         else f"{frac:.0%} along")
                quals.append((0.55 + 0.3 * abs(frac - 0.5),
                              f"{fx} giving way to {fy} "
                              f"{where}"))
            else:
                quals.append((0.55,
                              f"{fx} giving way to {fy}"))
        if total > 2:
            if idx == 0:
                quals.append((0.5, "the opening step"))
            elif idx == total - 1:
                quals.append((0.5, "the closing step"))
            else:
                quals.append((0.34 + 0.05 * idx,
                              f"step {idx + 1} of {total}"))
        if max(dx, dy) >= 8 and max(dx, dy) >= 2 * max(1, min(dx, dy)):
            hub, leaf = (x, y) if dx >= dy else (y, x)
            # degree asymmetry said as reach, scaled by the
            # measured ratio -- not as graph jargon
            _ratio = max(dx, dy) / max(1, min(dx, dy))
            _reach = ("far beyond" if _ratio >= 4
                      else "much further than"
                      if _ratio >= 2.5 else "further than")
            quals.append((0.48 + 0.02 * min(12, abs(dx - dy)),
                          f"{hub} {agree(hub, 'reaches')} "
                          f"{_reach} {leaf}"))
        elif 0 < max(dx, dy) <= 2:
            quals.append((0.44, "both ends are nearly leaves"))
        if max(vx, vy) >= 10 and max(vx, vy) >= 3 * max(1, min(vx, vy)):
            seen, fresh = (x, y) if vx >= vy else (y, x)
            quals.append((0.46,
                          f"{seen} {agree(seen, 'is')} well visited, {fresh} {agree(fresh, 'is')} not"))
        if fat >= 7:
            hot = x if self._fatigue(x) >= self._fatigue(y) else y
            quals.append((0.34 + 0.03 * min(6, fat - 4),
                          f"{hot} {agree(hot, 'keeps')} returning {fat} times lately"))
        rel = self._rel_between(facts, x, y)
        kind = "lived" if lived else "read-only"
        # lived/read is a qualifier only when the route mixes
        # the two or this step is read-only; an all-lived
        # route says so once, in its own atom
        mixed = 0.01 < facts.get("lived_frac", 0) < 0.99
        if rel and rel[0] in self._REL_VERB:
            verb = self._REL_VERB[rel[0]]
            subj, obj = (y, x) if rel[1] else (x, y)
            core = f"{subj} {agree(subj, verb)} {obj}"
            if mixed or not lived:
                quals.append((0.58 if not lived else 0.4,
                              "lived" if lived
                              else "read, not lived"))
        elif fx and fy and fx != fy:
            core = f"{x} and {y} cross {fx} into {fy}"
            quals = [q for q in quals
                     if "giving way" not in q[1]]
            if total > 1:
                frac = (idx + 1) / total
                quals.append((0.52,
                              "opening crossing" if idx == 0
                              else "closing crossing"
                              if idx == total - 1
                              else f"crossing {frac:.0%} along"))
            if mixed or not lived:
                quals.append((0.58 if not lived else 0.4, kind))
        elif w < 0.05:
            core = f"the {kind} {x}--{y} step is barely there"
            quals = [q for q in quals if "near zero" not in q[1]]
            quals.append((0.7, f"only {w:.2f}"))
        elif w < 0.35:
            core = f"the {kind} {x}--{y} step barely registers"
        elif w >= 1.4:
            core = f"the {kind} {x}--{y} step holds"
        elif total > 2 and idx == 0:
            core = f"the route opens {x}--{y}"
            quals = [q for q in quals
                     if q[1] != "the opening step"]
            if mixed or not lived:
                quals.append((0.4, kind))
        elif total > 2 and idx == total - 1:
            core = f"the route closes {x}--{y}"
            quals = [q for q in quals
                     if q[1] != "the closing step"]
            if mixed or not lived:
                quals.append((0.4, kind))
        else:
            core = f"{x} {agree(x, 'meets')} {y}"
            if mixed or not lived:
                quals.append((0.58 if not lived else 0.4, kind))
        # keep the qualifiers the evidence makes salient:
        # always the weight, plus any rival within reach of
        # it; a flat step keeps one, an extreme step several
        quals.sort(key=lambda q: -q[0])
        keep = [q[1] for q in quals
                if q[0] >= max(0.52, quals[0][0] - 0.28)][:2] \
            if quals else []
        if keep:
            core += " (" + ", ".join(keep) + ")"
        return core

    # How the candidate was produced and which need is
    # driving decide which evidence is foreground: a walk
    # traversed its steps in order, a blend merged fields, a
    # seek is hunting the gap, play is drawn to what holds.
    # These weights only re-rank atoms; every atom's wording
    # still comes from its own fact, so the same chain under
    # walk/play and blend/seek headlines different evidence
    # in a different order -- structure follows provenance,
    # not a per-method frame.
    _METHOD_KIND = {
        "walk": {"step": 0.2, "route": 0.14, "search": 0.05,
                 "field": -0.07, "crossing": -0.02},
        "wander": {"step": 0.18, "route": 0.12, "hub": 0.06,
                   "field": -0.05},
        "incubation": {"step": 0.14, "route": 0.1,
                       "coherence": 0.08, "field": -0.04},
        "blend": {"field": 0.26, "crossing": 0.2,
                  "livedmix": 0.12, "asymmetry": 0.14,
                  "step": -0.09, "route": -0.04},
        "bisociation": {"field": 0.24, "crossing": 0.22,
                        "asymmetry": 0.12, "step": -0.08},
        "recombination": {"field": 0.18, "crossing": 0.14,
                          "livedmix": 0.1, "step": -0.05},
        "scene": {"field": 0.16, "episode": 0.1,
                  "asymmetry": 0.1, "step": -0.05},
        "imagine": {"field": 0.12, "hub": 0.1, "episode": 0.08,
                    "asymmetry": 0.1, "step": -0.04},
        "recall": {"episode": 0.12, "familiarity": 0.14,
                   "livedmix": 0.1, "search": -0.06},
        "social": {"episode": 0.1, "familiarity": 0.08,
                   "livedmix": 0.06},
        "inversion": {"search": 0.12, "coherence": 0.12,
                      "crossing": 0.1, "fatigue": 0.06},
        "constraint-relax": {"search": 0.1, "coherence": 0.1,
                             "crossing": 0.08},
    }
    _NEED_KIND = {
        "seek": {"search": 0.14, "coherence": 0.12,
                 "crossing": 0.06},
        "play": {"hub": 0.1, "field": 0.08, "fatigue": -0.08,
                 "search": -0.05},
        "safety": {"crossing": 0.12, "coherence": 0.08,
                   "search": 0.06},
        "care": {"livedmix": 0.12, "episode": 0.1,
                 "familiarity": 0.06},
        "calm": {"route": 0.08, "livedmix": 0.06,
                 "fatigue": -0.05},
        "rage": {"search": 0.08, "crossing": 0.06},
        "grief": {"episode": 0.12, "familiarity": 0.08,
                  "livedmix": 0.08},
    }

    def _modulate(self, ctx, atoms):
        """Re-rank atoms by provenance (method) and drive
        (need), scaled by each atom's own salience so a
        strong fact still outranks a weak favoured one.
        Polarity is evidence too: seek/safety foreground the
        gap atoms, play/calm what already holds."""
        mw = self._METHOD_KIND.get(ctx.get("method") or "", {})
        nw = self._NEED_KIND.get(ctx.get("need") or "", {})
        need = ctx.get("need")
        out = []
        for sal, pol, text, kind in atoms:
            w = mw.get(kind, 0.0) + nw.get(kind, 0.0)
            if need in ("seek", "safety", "rage") and pol < 0:
                w += 0.07
            elif need in ("play", "calm") and pol > 0:
                w += 0.07
            out.append((sal + w * (0.4 + sal), pol, text, kind))
        return out

    def _atoms(self, ctx):
        """Salience-scored fact atoms for this moment.
        Returns [(salience, polarity, text, kind)]; polarity
        +1 supports the claim, -1 is the gap/risk in it.
        Salience is a continuous function of the measured
        fact (weight deviation, degree ratio, fatigue count,
        crossing position, lived transition point, coherence
        gap), never a per-kind constant, so inclusion and
        order move with the evidence."""
        facts, chain, path = ctx["facts"], ctx["chain"], ctx["path"]
        a, b, mid = ctx["a"], ctx["b"], ctx["mid"]
        fields = facts["fields"]
        atoms = []
        edges = facts["edges"]
        weakest, strongest = facts["weakest"], facts["strongest"]
        degrees = facts.get("degrees") or {}
        # route shape: length, and whether the route the
        # graph actually holds matches the chain that was
        # proposed -- a shortcut, a detour and a chain with
        # no route under its middle are different claims
        if path and len(path) >= 4:
            lived_n = sum(1 for e in edges if e[3])
            atoms.append((0.3 + 0.05 * len(path)
                          + 0.1 * abs(facts["lived_frac"] - 0.5),
                          0, f"the route from {path[0]} to "
                             f"{path[-1]} passes through "
                             + ", ".join(path[1:-1])
                             + f", with {lived_n} of "
                               f"{count_noun(len(edges), 'step')} "
                               f"lived", "route"))
        elif path and len(path) == 3:
            through = path[1]
            atoms.append((0.38 + 0.04 * min(
                              6, degrees.get(through) or 0),
                          0, f"{a} {agree(a, 'reaches')} {b} only through "
                             f"{through}", "route"))
        if path and len(chain) > 2 and len(path) != len(chain):
            if len(path) < len(chain):
                atoms.append((0.44 + 0.06 * (len(chain) - len(path)),
                              1, f"the route {a} to {b} is "
                                 f"shorter than the chain "
                                 f"through {mid}", "route"))
            else:
                atoms.append((0.44 + 0.05 * (len(path) - len(chain)),
                              -1, f"reaching {b} from {a} takes "
                                  f"{len(path) - 1} steps, past "
                                  f"{mid} and further", "route"))
        if not path and len(chain) > 2:
            pos = chain.index(mid) if mid in chain else 1
            fm = fields.get(mid, "general")
            fa_, fb_ = fields.get(a), fields.get(b)
            if fm not in (fa_, fb_):
                shape = (f"{mid} ({fm}) {agree(mid, 'sits')} between {a} and "
                         f"{b} in the chain with no route "
                         f"under it")
            elif pos <= 1:
                shape = (f"{mid} {agree(mid, 'follows')} {a} in the chain, "
                         f"but nothing carries it on to {b}")
            else:
                shape = (f"{mid} {agree(mid, 'stands')} {pos} steps into the "
                         f"chain toward {b}, unrouted")
            atoms.append((0.5 + 0.05 * len(chain), -1, shape,
                          "route"))
        # every route step, salience from how much it deviates:
        # the weakest and strongest steps carry the thought,
        # middling steps stay silent unless the route is short.
        # Position matters: a weak opening step strands the
        # whole route, a weak closing step only the arrival.
        for idx, edge in enumerate(edges):
            w = edge[2]
            sal = 0.22 + abs(w - 0.8)
            if weakest and edge is weakest:
                sal += 0.5 + 0.12 * (1 - idx / max(1, len(edges)))
            if strongest and edge is strongest and len(edges) > 1:
                sal += 0.26 + 0.1 * (idx / max(1, len(edges)))
            if edge[3] != (edges[idx - 1][3] if idx else edge[3]):
                sal += 0.14  # lived/read transition step
            pol = -1 if (weakest and edge is weakest
                         and w < 0.8) else 1
            atoms.append((sal, pol,
                          self._edge_clause(facts, edge, idx,
                                            len(edges)), "step"))
        # weight spread and its direction: a route that firms
        # up toward b argues differently from one that fades
        if len(edges) >= 2 and weakest and strongest \
                and strongest[2] - weakest[2] >= 0.45:
            wi = edges.index(weakest)
            si = edges.index(strongest)
            spread = strongest[2] - weakest[2]
            if wi < si:
                text = (f"the route firms from {weakest[0]}--"
                        f"{weakest[1]} at {weakest[2]:.2f} to "
                        f"{strongest[0]}--{strongest[1]} at "
                        f"{strongest[2]:.2f}")
                pol = 1
            else:
                text = (f"the route fades from {strongest[0]}--"
                        f"{strongest[1]} at {strongest[2]:.2f} "
                        f"to {weakest[0]}--{weakest[1]} at "
                        f"{weakest[2]:.2f}")
                pol = -1
            atoms.append((0.4 + 0.22 * min(1.5, spread), pol,
                          text, "route"))
        if not path and (ctx.get("gap")
                         or not (ctx.get("episode_atom")
                                 or ctx.get("skeleton")
                                 or ctx.get("directed")
                                 or ctx.get("person"))):
            atoms.extend(self._search_atoms(ctx))
        # field structure of the whole chain, grouped as it
        # actually falls: one group, two groups and a scatter
        # are three different constructions; salience grows
        # with how much of the chain the grouping explains
        groups = {}
        for w_ in chain:
            groups.setdefault(fields.get(w_, "general"),
                              []).append(w_)
        if len(groups) == 1:
            only = next(iter(groups))
            if only != "general" and len(chain) > 2:
                atoms.append((0.36 + 0.05 * len(chain), 1,
                              ", ".join(chain[:-1])
                              + f" and {chain[-1]} all sit in "
                                f"{only}", "field"))
        elif len(groups) >= 2:
            parts = [f"{', '.join(ws)} {agree(ws, 'sits')} "
                     f"in {f}"
                     for f, ws in groups.items()
                     if f != "general"]
            if len(parts) >= 2 and (len(groups) >= 3
                                    or len(chain) >= 4):
                atoms.append((0.34 + 0.11 * len(parts)
                              + 0.03 * len(chain), 0,
                              ", ".join(parts[:-1])
                              + f", and {parts[-1]}",
                              "field"))
            elif len(parts) == 2:
                (f1, w1), (f2, w2) = list(groups.items())[:2]
                atoms.append((0.4 + 0.05 * abs(len(w1) - len(w2)),
                              0, f"{', '.join(w1)} "
                                 f"{agree(w1, 'sits')} in {f1} "
                                 f"while {', '.join(w2)} "
                                 f"{agree(w2, 'sits')} in {f2}",
                              "field"))
        # crossings: count, and where the first/last falls --
        # an opening crossing colours everything after it, a
        # closing one only the arrival
        crossings = facts["crossings"]
        if crossings and edges:
            node, ff, tf = crossings[0]
            at = next((i for i, e in enumerate(edges)
                       if e[0] == node), 0)
            frac = (at + 1) / len(edges)
            if len(crossings) > 1:
                last = crossings[-1]
                atoms.append((0.52 + 0.09 * len(crossings), -1,
                              f"the route crosses fields "
                              f"{count_noun(len(crossings), 'time')}, "
                              f"from {node} ({ff} into {tf}) "
                              f"to {last[0]} ({last[1]} into "
                              f"{last[2]})", "crossing"))
            elif len(edges) > 1:
                where = ("right at the opening" if at == 0
                         else "only at the close"
                         if at == len(edges) - 1
                         else f"{frac:.0%} along the route")
                atoms.append((0.48 + 0.24 * abs(frac - 0.5), -1,
                              f"one crossing falls {where}, "
                              f"where {ff} turns into {tf} "
                              f"at {node}",
                              "crossing"))
        # lived/read mix: all, none, and -- the case that
        # used to be silent -- where along the route the
        # grounding runs out or arrives
        if edges and facts["lived_frac"] >= 0.99 and len(edges) > 1:
            atoms.append((0.42 + 0.05 * len(edges), 1,
                          f"all {len(edges)} steps are lived, "
                          f"none merely read", "livedmix"))
        elif edges and facts["lived_frac"] <= 0.01:
            atoms.append((0.58 + 0.04 * len(edges), -1,
                          f"no step from {a} to {b} is lived; "
                          f"the whole route is read", "livedmix"))
        elif len(edges) >= 2:
            trans = [i for i in range(1, len(edges))
                     if edges[i][3] != edges[i - 1][3]]
            lived_n = sum(1 for e in edges if e[3])
            if len(trans) == 1:
                i = trans[0]
                if edges[i - 1][3]:
                    text = (f"the route is lived as far as "
                            f"{edges[i][0]} and read-only "
                            f"from there to {b} "
                            f"({lived_n} of {len(edges)} steps)")
                    pol = -1
                else:
                    text = (f"the route is read-only until "
                            f"{edges[i][0]} and lived from "
                            f"there into {b} "
                            f"({lived_n} of {len(edges)} steps)")
                    pol = 1
                atoms.append((0.5 + 0.16 * abs(
                                  i / len(edges) - 0.5) * 2,
                              pol, text, "livedmix"))
            elif trans:
                atoms.append((0.46 + 0.06 * len(trans), -1,
                              f"lived and read steps alternate "
                              f"{len(trans)} times between {a} "
                              f"and {b}", "livedmix"))
        # familiarity gradient of the endpoints and weakest
        # node: salience from the visit count itself, shape
        # from its band; the most extreme one headlines
        _fam = []
        for w_ in dict.fromkeys([a, b, ctx.get("weak") or mid]):
            st = facts["nodes"].get(w_) or {}
            visits = st.get("visits") or 0
            lived_sup = st.get("lived_support") or 0
            if visits == 0 and not lived_sup:
                _fam.append((0.44, -1,
                             f"{w_} ({fields.get(w_, 'general')}) "
                             f"{agree(w_, 'is')} unvisited ground",
                             "familiarity"))
            elif visits >= 25:
                extra = (f", {count_noun(lived_sup, 'lived support')}"
                         if lived_sup else "")
                _fam.append((0.4 + 0.004 * min(60, visits), 1,
                             f"{w_} {agree(w_, 'is')} well-trodden ground "
                             f"({count_noun(visits, 'visit')}{extra})",
                             "familiarity"))
            elif visits <= 3 and lived_sup:
                _fam.append((0.38 + 0.05 * lived_sup, 1,
                             f"{w_} {agree(w_, 'has')} {count_noun(lived_sup, 'lived support')} "
                             f"behind only {count_noun(visits, 'visit')}", "familiarity"))
        if _fam:
            atoms.append(max(_fam, key=lambda t: t[0]))
        # endpoint asymmetry: degree and visit contrast
        # between the two ends the claim joins
        da, db = degrees.get(a) or 0, degrees.get(b) or 0
        va = (facts["nodes"].get(a) or {}).get("visits") or 0
        vb = (facts["nodes"].get(b) or {}).get("visits") or 0
        if max(da, db) >= 6 and max(da, db) >= 2.5 * max(1, min(da, db)):
            hub, leaf = (a, b) if da >= db else (b, a)
            atoms.append((0.42 + 0.03 * min(14, abs(da - db)), 0,
                          f"{hub} {agree(hub, 'carries')} {max(da, db)} "
                          f"neighbours against {possessive(leaf)} "
                          f"{min(da, db)}", "asymmetry"))
        elif max(va, vb) >= 12 and max(va, vb) >= 3 * max(1, min(va, vb)):
            seen, fresh = (a, b) if va >= vb else (b, a)
            atoms.append((0.44 + 0.004 * min(60, abs(va - vb)), 0,
                          f"{seen} {agree(seen, 'has')} {count_noun(max(va, vb), 'visit')} "
                          f"behind {'them' if is_plural(seen) else 'it'}, {fresh} only "
                          f"{min(va, vb)}", "asymmetry"))
        # hub/leaf shape, both ends scored: a hub facing a
        # leaf is the asymmetry atom above; a lone extreme
        # headlines with salience from its degree band
        _hub = []
        for w_ in dict.fromkeys([a, b]):
            deg = degrees.get(w_) or 0
            if deg >= 14:
                _hub.append((0.4 + 0.012 * min(30, deg), 0,
                             f"{w_} {agree(w_, 'is')} a hub here "
                             f"({deg} neighbours)", "hub"))
            elif deg == 0:
                _hub.append((0.52, -1,
                             f"{w_} {agree(w_, 'has')} no neighbours at all",
                             "hub"))
            elif deg <= 2:
                _hub.append((0.5 - 0.04 * deg, -1,
                             f"{w_} {agree(w_, 'is')} nearly a leaf "
                             f"({deg} neighbour"
                             f"{'' if deg == 1 else 's'})",
                             "hub"))
        if _hub:
            atoms.append(max(_hub, key=lambda t: t[0]))
        # fatigue: the most-returned chain word, from two
        # returns up, salience and shape from the count and
        # from whether it is an endpoint or the middle
        _fat = [(self._fatigue(w_), w_) for w_ in chain]
        _fat = [(n, w_) for n, w_ in _fat if n >= 3]
        if _fat:
            returns, w_ = max(_fat)
            where = ("at the start" if w_ == a
                     else "at the end" if w_ == b
                     else "in the middle")
            atoms.append((0.3 + 0.05 * min(6, returns), -1,
                          f"{w_} {agree(w_, 'keeps')} returning {where} "
                          f"({returns} recent thoughts)",
                          "fatigue"))
        # coherence against groundedness: salience is the
        # gap itself, shape its size band and direction
        coh, ground = ctx.get("coherence"), ctx.get("groundedness")
        if coh is not None and ground is not None:
            gap = coh - ground
            if abs(gap) >= 0.14 and (ground > 0.05 or coh < 0.6):
                if gap >= 0.4:
                    text = (f"coherence {coh:.2f} runs far "
                            f"ahead of groundedness "
                            f"{ground:.2f}")
                elif gap > 0:
                    text = (f"coherence {coh:.2f} against "
                            f"groundedness {ground:.2f}")
                elif gap <= -0.4:
                    text = (f"groundedness {ground:.2f} "
                            f"outruns coherence {coh:.2f} "
                            f"by a wide margin")
                else:
                    text = (f"groundedness {ground:.2f} "
                            f"against coherence {coh:.2f}")
                atoms.append((0.34 + 0.55 * abs(gap),
                              -1 if gap > 0 else 1, text,
                              "coherence"))
        # provenance guarantee: the evidence a method actually
        # gathered must exist as an atom even when the generic
        # fact atoms are silent about it. A blend merged two
        # materials -- if no field/crossing/asymmetry atom
        # fired (general fields, a two-word chain), the
        # meeting itself is composed from the endpoints'
        # measured contrast, strongest dimension leading. An
        # inversion without a skeleton searched for failure --
        # that search's result (no grounded cause, and where
        # the route would break first) is its headline atom,
        # not the same step atoms a walk would headline.
        _method = ctx.get("method") or ""
        if _method in ("blend", "bisociation",
                       "recombination", "scene") and not any(
                k in ("field", "crossing", "asymmetry")
                for _s, _p, _t, k in atoms):
            fa, fb = fields.get(a, "general"), fields.get(b, "general")
            va = (facts["nodes"].get(a) or {}).get("visits") or 0
            vb = (facts["nodes"].get(b) or {}).get("visits") or 0
            la = (facts["nodes"].get(a) or {}).get(
                "lived_support") or 0
            lb = (facts["nodes"].get(b) or {}).get(
                "lived_support") or 0
            dims = []
            if fa != fb:
                dims.append((0.72, "field",
                             f"{a} in {fa} {agree(a, 'meets')} {b} in {fb}"
                             + (f" at {mid}" if mid not in (a, b)
                                else ""),
                             f"{fa} against {fb}"))
            if va != vb:
                dims.append((0.34 + 0.05 * min(8, abs(va - vb)),
                             "visits",
                             f"{a} {agree(a, 'has')} "
                             f"{count_noun(va, 'visit')} behind "
                             f"{'them' if is_plural(a) else 'it'} "
                             f"against {vb} behind {b}",
                             f"{va} visit{'s' if va != 1 else ''} "
                             f"against {vb}"))
            if da != db:
                dims.append((0.34 + 0.03 * min(12, abs(da - db)),
                             "degree",
                             f"{a} {agree(a, 'carries')} {da} neighbours "
                             f"into the meeting, {b} {db}",
                             f"{da} against {db} neighbours"))
            if la != lb:
                dims.append((0.4 + 0.06 * min(6, abs(la - lb)),
                             "lived",
                             f"{a} {agree(a, 'has')} {count_noun(la, 'lived support')} "
                             f"where they meet, {b} {lb}",
                             f"{la} against {lb} lived supports"))
            if dims:
                dims.sort(key=lambda d: -d[0])
                core = dims[0][2]
                if len(dims) > 1 and dims[1][0] >= dims[0][0] - 0.3:
                    core += f" ({dims[1][3]})"
                sal = 0.52 + 0.3 * dims[0][0]
            elif mid not in (a, b):
                core = (f"{a} and {b} sit on the same {fa} "
                        f"ground through {mid}")
                sal = 0.56
            else:
                core = f"{a} and {b} sit on the same {fa} ground"
                sal = 0.54
            atoms.append((sal, 1 if path else -1, core, "field"))
        if _method == "inversion" and not ctx.get("skeleton"):
            weak = ctx.get("weak") or mid
            if weakest:
                w = weakest[2]
                if weak == b:
                    where = (f"arrival at {b} is where it "
                             f"breaks first, at {w:.2f}")
                elif weakest[0] == a:
                    where = (f"the route out of {a} breaks "
                             f"first at {weak}, {w:.2f}")
                else:
                    where = (f"{weak} {agree(weak, 'is')} where the {a}--{b} "
                             f"route breaks first, at {w:.2f}")
                where += (", lived" if weakest[3]
                          else ", read-only")
                if w < 0.2:
                    where += " and thin"
                elif w >= 1.0:
                    where += " and firm"
                atoms.append((0.98, -1,
                              f"no failure cause for {a}--{b} "
                              f"is grounded; {where}", "extra"))
            else:
                fa, fb = (fields.get(a, "general"),
                          fields.get(b, "general"))
                ground = (f"inside {fa} itself" if fa == fb
                          else f"between {fa} and {fb}")
                atoms.append((0.98, -1,
                              f"no failure on the {a}--{b} "
                              f"route is remembered {ground}, "
                              f"and no route joins them either",
                              "extra"))
        ep = ctx.get("episode_atom")
        if ep:
            atoms.append(ep if len(ep) == 4
                         else (ep[0], ep[1], ep[2], "episode"))
        for atom in ctx.get("extra_atoms") or []:
            atoms.append(atom if len(atom) == 4
                         else (atom[0], atom[1], atom[2], "extra"))
        return self._modulate(ctx, atoms)

    def _search_atoms(self, ctx):
        """Honest absence as separate search facts, each with
        its own salience: which endpoints, how much
        neighbourhood was scanned on each side and how
        lopsided that scan is, what the two sides share, and
        the closest route that does exist with its weight
        band. Clause shape follows the counts' bands (none /
        one / a few / many, balanced or one-sided), the
        endpoints' degree, visits and fatigue -- a scan that
        found nothing on either side is a different sentence
        from a wide scan on one side and a leaf on the
        other, never one canned no-path frame."""
        a, b = ctx["a"], ctx["b"]
        search = ctx.get("search") or {}
        na, nb = search.get("neighbours_a"), search.get("neighbours_b")
        common = search.get("common") or []
        closest = search.get("closest_path")
        facts = ctx["facts"]
        fields = facts["fields"]
        fa, fb = fields.get(a, "general"), fields.get(b, "general")
        degrees = facts.get("degrees") or {}
        atoms = []

        def _band(n):
            return (0 if n == 0 else 1 if n == 1
                    else 2 if n <= 3 else 3)

        if na is not None and nb is not None:
            ba, bb = _band(na), _band(nb)
            skew = abs(na - nb)
            sal = (0.66 + 0.05 * max(ba, bb)
                   + 0.03 * min(6, skew)
                   + (0.12 if not common and not closest else 0))
            # the scan's shape is thought; its counts are
            # evidence bookkeeping and stay out of the sentence
            if na == 0 and nb == 0:
                text = (f"neither {a} nor {b} {agree(b, 'has')} a "
                        f"neighbour to start from")
            elif na == 0 or nb == 0:
                empty, other = ((a, b) if na == 0 else (b, a))
                text = (f"{empty} {agree(empty, 'stands')} alone "
                        f"while {other} {agree(other, 'has')} company "
                        f"around it")
            elif na == nb:
                text = (f"{a} and {b} are evenly matched in "
                        f"the company around them")
            elif skew >= 3:
                wide, narrow = (a, b) if na > nb else (b, a)
                text = (f"{wide} {agree(wide, 'sits')} in wide "
                        f"company while {narrow} "
                        f"{agree(narrow, 'sits')} in thin company")
            elif ba != bb:
                wide, narrow = (a, b) if na > nb else (b, a)
                text = (f"the company around {wide} is wider "
                        f"than the thinner side around {narrow}")
            else:
                text = (f"{a} and {b} sit in company of "
                        f"much the same width")
            atoms.append((sal, -1, text, "search"))
        if common:
            shown = common[:3]
            verb = agree(shown[0] if len(shown) == 1 else shown, "neighbours")
            extra = (f", {len(common) - 3} more besides"
                     if len(common) > 3 else "")
            atoms.append((0.8 + 0.07 * min(4, len(common)), 1,
                          f"{', '.join(shown)} {verb} "
                          f"both {a} and {b}{extra}", "search"))
        elif na is not None and not closest:
            # overlap absence, shaped by field relation and
            # by how much was actually scanned to find none
            scanned = (na or 0) + (nb or 0)
            sal = 0.62 + 0.04 * min(8, scanned)
            if fa == fb and scanned >= 6:
                text = (f"inside {fa}, the company around "
                        f"{a} and the company around {b} "
                        f"share not one word")
            elif fa == fb:
                text = (f"inside {fa}, {possessive(a)} "
                        f"company and {possessive(b)} "
                        f"overlap nowhere")
            elif scanned <= 2:
                text = (f"thin company around {a} in {fa} "
                        f"and around {b} in {fb} finds no "
                        f"overlap")
            else:
                text = (f"{possessive(a)} {fa} neighbourhood "
                        f"and {possessive(b)} {fb} one "
                        f"meet nowhere")
            atoms.append((sal, -1, text, "search"))
        if closest and len(closest) == 2:
            try:
                _e = self.store.edge_weight(a, b) \
                    or self.store.edge_weight(b, a) or {}
            except Exception:
                _e = {}
            wgt = _e.get("weight") or 0
            lived = bool(_e.get("lived"))
            # compose from the scene geometry, ranked by how
            # far each dimension sits from neutral: degree
            # asymmetry, field crossing, scan skew, shared
            # neighbours, weight/lived band. The strongest
            # dimension is the core clause, the next is the
            # tail -- a firm lived crossing between a hub and
            # a leaf after a wide scan shares no skeleton
            # with a thin read step inside one field after a
            # thin scan, though both are "a direct step".
            da = degrees.get(a) or 0
            db = degrees.get(b) or 0
            hub, leaf = (a, b) if da >= db else (b, a)
            d_hub, d_leaf = max(da, db), min(da, db)
            scanned = (na or 0) + (nb or 0)
            dims = []
            if d_hub >= 8 and d_hub >= 2.5 * max(1, d_leaf):
                dims.append((0.9, "degree"))
            if fa != fb:
                dims.append((0.72, "field"))
            if na is not None and nb is not None \
                    and abs(na - nb) >= 4:
                dims.append((0.8, "scan"))
            if len(common) >= 2:
                dims.append((0.76, "common"))
            elif len(common) == 1:
                dims.append((0.6, "common"))
            if wgt < 0.2:
                dims.append((0.85, "weight"))
            elif wgt >= 1.4:
                dims.append((0.68, "weight"))
            elif not lived:
                dims.append((0.58, "weight"))
            dims.sort(key=lambda d: -d[0])
            lead = dims[0][1] if dims else "balanced"
            kind = "lived" if lived else "read-only"
            if lead == "degree":
                core = (f"{hub} {agree(hub, 'carries')} "
                        f"{d_hub} neighbours, yet the step "
                        f"to {leaf} registers {wgt:.2f} "
                        f"({kind})")
            elif lead == "field":
                core = (f"{a} ({fa}) {agree(a, 'reaches')} "
                        f"{b} ({fb}) in one {kind} step "
                        f"at {wgt:.2f}")
            elif lead == "scan":
                core = (f"{na} neighbours around {a} "
                        f"against {nb} around {b}, and one "
                        f"direct step at {wgt:.2f} ({kind})")
            elif lead == "common":
                core = (f"one direct {a}--{b} step at "
                        f"{wgt:.2f} ({kind}) stands beside "
                        f"{count_noun(len(common), 'shared neighbour')}")
            elif lead == "weight" and wgt < 0.2:
                core = (f"a direct {a}--{b} step inside "
                        f"{fa} barely registers at "
                        f"{wgt:.2f} ({kind})")
            elif lead == "weight" and wgt >= 1.4:
                core = (f"{a}--{b} inside {fa} is firm at "
                        f"{wgt:.2f} ({kind})")
            elif lead == "weight":
                core = (f"{a}--{b} inside {fa} is read at "
                        f"{wgt:.2f}, never lived")
            else:
                core = (f"a direct {a}--{b} step inside "
                        f"{fa} exists at {wgt:.2f} ({kind})")
            tails = {
                "degree": (f"{hub} carrying {d_hub} "
                           f"neighbours against "
                           f"{possessive(leaf)} {d_leaf}"),
                "field": f"{fa} into {fb} in that one step",
                "scan": (f"{na} scanned around {a}, "
                         f"{nb} around {b}"),
                "common": (f"{count_noun(len(common), 'shared neighbour')} "
                           f"beside it"),
                "weight": ("barely registering"
                           if wgt < 0.2 else
                           "firm, with no shared neighbour "
                           "beside it" if wgt >= 1.4
                           and not common else
                           "nothing lived beside it"
                           if not lived else
                           "lived, with no shared neighbour "
                           "beside it" if not common else
                           "lived beside shared ground"),
            }
            tail = next((tails[k] for _s, k in dims[1:]
                         if k != lead), None)
            if tail is None:
                if common:
                    tail = tails["common"]
                elif scanned >= 8:
                    tail = (f"{scanned} neighbours scanned "
                            f"around both ends share no "
                            f"word")
                elif na is not None and scanned <= 2:
                    tail = (f"only {scanned} neighbours "
                            f"scanned around both ends")
                elif fa != fb:
                    tail = tails["field"]
                else:
                    tail = tails["weight"]
            atoms.append((0.78 + 0.18 * abs(wgt - 0.8), 0,
                          f"{core}, {tail}", "search"))
        elif closest and len(closest) > 2:
            geo = self._route_geometry(closest)
            wi, wst = geo["weakest"]
            n = len(geo["steps"])
            if geo["lived_n"] == 0:
                text = (f"the nearest route, "
                        f"{' -> '.join(closest)}, is read at "
                        f"all {n} steps, thinnest "
                        f"{wst['x']}--{wst['y']} at "
                        f"{wst['w']:.2f}")
            elif wi == 0:
                text = (f"{closest[0]} reaches "
                        f"{closest[-1]} through "
                        + ", ".join(closest[1:-1])
                        + f", opening weakest at "
                          f"{wst['w']:.2f} "
                          f"({geo['lived_n']} of {n} steps "
                          f"lived)")
            elif wi == n - 1:
                text = (f"the route through "
                        + ", ".join(closest[1:-1])
                        + f" holds until {wst['x']}--"
                          f"{closest[-1]} at {wst['w']:.2f}, "
                          f"its thinnest step")
            else:
                text = (f"{' -> '.join(closest)} is the "
                        f"nearest route, step {wi + 1} of "
                        f"{n} thinnest at {wst['w']:.2f} "
                        f"({geo['lived_n']} lived)")
            atoms.append((0.72 + 0.05 * len(closest)
                          + 0.1 * abs(wst["w"] - 0.8), 0,
                          text, "search"))
        elif not common:
            # no route: shape from endpoint degree/fatigue --
            # a hub with no route is a stronger absence than
            # a leaf with none
            da, db = degrees.get(a) or 0, degrees.get(b) or 0
            fat = max(self._fatigue(a), self._fatigue(b))
            sal = 0.74 + 0.01 * min(16, max(da, db)) + 0.03 * min(4, fat)
            if max(da, db) >= 10:
                hub = a if da >= db else b
                other = b if hub == a else a
                text = (f"{hub} {agree(hub, 'carries')} "
                        f"{max(da, db)} neighbours and none "
                        f"of them reaches {other} within "
                        f"three steps")
            elif fat >= 3:
                hot = a if self._fatigue(a) >= self._fatigue(b) else b
                cold = b if hot == a else a
                text = (f"{hot} {agree(hot, 'keeps')} returning "
                        f"({fat} recent thoughts) while "
                        f"{cold} stays three steps out of "
                        f"reach")
            elif fa == fb and max(da, db) >= 4:
                text = (f"inside {fa}, {a} ({da} neighbours) "
                        f"and {b} ({db}) still share no "
                        f"route within three steps")
            elif fa == fb:
                text = (f"{a} and {b} sit in {fa} with "
                        f"{da} and {db} neighbours and no "
                        f"route between them")
            else:
                text = (f"three steps out of {a} in {fa} "
                        f"never land in {fb} beside {b}")
            atoms.append((sal, -1, text, "search"))
        if fa != fb and na is None:
            atoms.append((0.68, -1,
                          f"{a} sits in {fa}, {b} in {fb}, "
                          f"with nothing joining them yet",
                          "search"))
        return atoms

    @staticmethod
    def _join_clauses(clauses):
        """Join (polarity, text, is_question) clauses.
        Connector follows the polarity change between the
        facts and clause length; a question always stands as
        its own sentence so it can never read as an echoed
        ask inside a statement."""
        out = ""
        prev_pol = None
        for pol, text, is_q in clauses:
            text = " ".join(str(text or "").split()).rstrip(".")
            if not text:
                continue
            if not out:
                out = text[0].upper() + text[1:]
            elif is_q or len(text) > 95 or len(out) > 150:
                out += ". " + text[0].upper() + text[1:]
            elif prev_pol is not None and pol != prev_pol \
                    and pol < 0 and ", but " not in text:
                out += ", but " + text
            elif prev_pol is not None and pol != prev_pol \
                    and prev_pol < 0 and ", yet " not in text:
                out += ", yet " + text
            elif ", and " not in text and len(text) <= 95:
                out += ", and " + text
            else:
                out += "; " + text
            if is_q:
                out += "?"
            prev_pol = pol
        if out and not out.endswith("?"):
            out += "."
        return out

    def _final_move(self, ctx):
        """The form's move on the assembled atoms, worded
        from the gap/risk/sequence that the evidence actually
        presents. Returns (polarity, text, is_question)."""
        facts, form = ctx["facts"], ctx["form"]
        a, b, mid, weak = ctx["a"], ctx["b"], ctx["mid"], ctx["weak"]
        weakest, path = facts["weakest"], ctx["path"]
        weak_w = weakest[2] if weakest else 0.0
        alt = ctx.get("alternative")
        if form == "question" and ctx.get("method") == "inversion":
            # inversion asked how this breaks, not what joins
            # it: the question is shaped by the failure
            # evidence it actually found -- ungrounded causes
            # still standing, or where the route breaks first
            _causes = (ctx.get("skeleton") or {}).get(
                "failure_causes") or []
            if _causes:
                _labels=[str(c.get("label") or "")
                         for c in _causes if isinstance(c,dict)]
                _named=[l for l in _labels if l]
                if weakest and _named:
                    return (-1,
                            f"{len(_causes)} ungrounded causes "
                            f"stand over {a}--{b}, "
                            f"{_named[0]} among them; does "
                            f"the {weak} step at {weak_w:.2f} "
                            f"break before any of them is "
                            f"tested", True)
                if len(_causes)>=3:
                    return (-1,
                            f"with {len(_causes)} ungrounded "
                            f"causes and no lived failure "
                            f"between {a} and {b}, which "
                            f"cause is even reachable from "
                            f"{mid}", True)
                return (-1,
                        f"the ungrounded cause over {a}--{b} "
                        f"has no lived failure behind it; "
                        f"what breaks first, {a} or the "
                        f"cause itself", True)
            if weakest:
                if weak == b:
                    q = (f"if arrival at {b} {agree(b, 'fails')} at "
                         f"{weak_w:.2f}, {agree(a, 'is')} {a} stranded "
                         f"or rerouted")
                elif weakest[0] == a:
                    q = (f"if {weak} {agree(weak, 'gives')} way at "
                         f"{weak_w:.2f}, does anything else "
                         f"carry {a} toward {b}")
                else:
                    q = (f"if {weak} {agree(weak, 'breaks')} at "
                         f"{weak_w:.2f}, {agree(b, 'does')} {b} fail "
                         f"outright or reroute around it")
                if weak_w < 0.2:
                    q += ", thin as that step is"
                elif weak_w >= 1.0:
                    q += ", firm as it looks"
                elif not weakest[3]:
                    q += ", on a read-only step"
                return (-1, q, True)
            _fa = facts["fields"].get(a, "general")
            _fb = facts["fields"].get(b, "general")
            if _fa == _fb:
                return (-1,
                        f"what inside {_fa} would joining "
                        f"{a} to {b} through {mid} break "
                        f"first", True)
            return (-1,
                    f"what would joining {a} ({_fa}) to "
                    f"{b} ({_fb}) through {mid} break "
                    f"first", True)
        if form == "question":
            # choose the gap with the most evidence behind it:
            # an ungrounded route, a crossing, a book-only
            # path, a weak step with a rival explanation, an
            # episode companion, a person's reading
            gaps = []
            if not path:
                gaps.append((1.0, self._missing_question(ctx)))
            if facts["crossings"]:
                node, ff, tf = facts["crossings"][0]
                if node == a:
                    q = (f"{agree(b, 'does')} {b} ({tf}) keep what {a} "
                         f"({ff}) {agree(a, 'sends')} across at "
                         f"{weak_w:.2f}")
                elif node == b:
                    q = (f"what changes at {b} itself, "
                         f"where {ff} turns into {tf} "
                         f"({weak_w:.2f})")
                else:
                    q = (f"what of {a} survives {node}, "
                         f"where {ff} turns into {tf} "
                         f"before {b}")
                gaps.append((0.72, q))
            if facts["edges"] and facts["lived_frac"] <= 0.01:
                other = ctx.get("episode_other")
                _n=len(facts["edges"])
                _fa=facts["fields"].get(a,"general")
                _fb=facts["fields"].get(b,"general")
                if other:
                    q=(f"{other} once stood beside {a} lived, "
                       f"yet all {_n} steps to {b} are read; "
                       f"where does the lived ground run out")
                elif _fa!=_fb:
                    q=(f"the {_fa}--{_fb} route to {b} is "
                       f"read at every one of its {_n} steps, "
                       f"thinnest at {weak} ({weak_w:.2f}); "
                       f"which side gets lived first")
                elif _n==1:
                    q=(f"{a}--{b} inside {_fa} is a single "
                       f"read step at {weak_w:.2f}; what "
                       f"beside {a} would ground it")
                else:
                    q=(f"all {_n} steps from {a} to {b} "
                       f"inside {_fa} are read, thinnest at "
                       f"{weak} ({weak_w:.2f}); where does "
                       f"living this route start")
                gaps.append((0.8, q))
            if weakest:
                x, y = weakest[0], weakest[1]
                rel = self._rel_between(facts, x, y)
                if rel and rel[0] in self._REL_VERB:
                    subj, obj = (y, x) if rel[1] else (x, y)
                    _verb=self._REL_VERB[rel[0]]
                    _lived=bool(weakest[3])
                    if weak_w < 0.05:
                        q=(f"the arrow {subj} "
                           f"{agree(subj, _verb)} {obj} "
                           f"registers {weak_w:.2f}, near "
                           f"zero; {agree(subj, 'does')} {subj} "
                           f"{_verb} {obj} at all")
                    elif not _lived:
                        q=(f"in reading, {subj} "
                           f"{agree(subj, _verb)} {obj} at "
                           f"{weak_w:.2f}; what lived step "
                           f"backs that arrow toward {b}")
                    elif x == a:
                        q=(f"{a} {agree(a, _verb)} {obj} at "
                           f"{weak_w:.2f}, the route's "
                           f"thinnest step; {agree(b, 'does')} "
                           f"anything reach {b} through it")
                    elif y == b:
                        q=(f"arrival at {b} hangs on {subj} "
                           f"that {agree(subj, _verb)} {b} "
                           f"at {weak_w:.2f}; is that "
                           f"delivery or direction")
                    else:
                        q=(f"mid-route, {subj} "
                           f"{agree(subj, _verb)} {obj} at "
                           f"{weak_w:.2f}, thinnest on the "
                           f"way to {b}; what carries it")
                elif alt and alt not in (x, y):
                    q = (f"is the {x}--{y} step ({weak_w:.2f}) "
                         f"carrying {a} toward {b}, or is "
                         f"{alt} doing the work")
                elif x == a and y == b:
                    _degs=facts.get("degrees") or {}
                    _da,_db=_degs.get(a) or 0,_degs.get(b) or 0
                    _fa=facts["fields"].get(a,"general")
                    _fb=facts["fields"].get(b,"general")
                    _lived=bool(weakest[3])
                    if alt and alt not in (a,b):
                        q=(f"is {a}--{b} at {weak_w:.2f} "
                           f"({('lived' if _lived else 'read-only')}) "
                           f"doing the work, or is {alt} "
                           f"between them")
                    elif _fa!=_fb:
                        q=(f"the direct {_fa}--{_fb} step "
                           f"{a}--{b} registers {weak_w:.2f} "
                           f"({('lived' if _lived else 'read-only')}); "
                           f"what crosses with it")
                    elif max(_da,_db)>=8 and \
                            max(_da,_db)>=2.5*max(1,min(_da,_db)):
                        _hub,_leaf=((a,b) if _da>=_db else (b,a))
                        q=(f"{_hub} {agree(_hub, 'carries')} "
                           f"{max(_da,_db)} neighbours, yet "
                           f"the direct step to {_leaf} is "
                           f"{weak_w:.2f}; is {_leaf} reached "
                           f"or only neighboured")
                    elif not _lived:
                        q=(f"{a}--{b} inside {_fa} is read-only "
                           f"at {weak_w:.2f}; what beside {a} "
                           f"would make {b} answer lived")
                    elif weak_w<0.35:
                        q=(f"a lived {a}--{b} step at only "
                           f"{weak_w:.2f} inside {_fa} -- is "
                           f"that a meeting or a coincidence")
                    else:
                        q=(f"{a} and {b} meet lived at "
                           f"{weak_w:.2f} inside {_fa}, with "
                           f"{_da} and {_db} neighbours "
                           f"behind them; what tests that "
                           f"meeting")
                elif y == b:
                    q = (f"{agree(x, 'does')} {x} actually deliver {b}, "
                         f"registering {weak_w:.2f} "
                         f"({'lived' if weakest[3] else 'read-only'})")
                elif x == a:
                    q = (f"what {agree(a, 'does')} {a} hand to {y} at "
                         f"{weak_w:.2f} that {b} could use")
                else:
                    q = (f"what carries {a} past {x} to {y} "
                         f"when that step registers only "
                         f"{weak_w:.2f}")
                # qualifier only when the question itself
                # has not already named that geometry
                if weak_w < 0.05 and "near zero" not in q \
                        and "only" not in q:
                    q += f", {x}--{y} barely registering"
                elif weak_w >= 1.4 and "firm" not in q:
                    q += f", firm as {x}--{y} is"
                elif not weakest[3] and facts["lived_frac"] > 0.01 \
                        and "read" not in q:
                    q += f", {x}--{y} read-only"
                gaps.append((0.55 + max(0.0, 0.8 - weak_w), q))
            if ctx.get("person"):
                p = ctx["person"]
                _pm = ctx.get("person_model") or {}
                _wants = _pm.get("wants") or []
                _beliefs = _pm.get("beliefs") or []
                _rec = _pm.get("recurring") or []
                if _wants:
                    _ww = ", ".join(_wants[0]["words"])
                    _q = (f"would {p['name']}, who "
                          f"{agree(p['name'], _wants[0]['verb'] if _wants[0]['verb'].endswith('s') else _wants[0]['verb'] + 's')} "
                          f"{_ww} "
                          f"(episode "
                          f"#{_wants[0].get('episode_id')}), "
                          f"read {b} through {a} as bringing "
                          f"{_ww} closer, at trust "
                          f"{p.get('trust', 0.5):.2f}")
                elif _beliefs:
                    _bw = ", ".join(_beliefs[0]["words"])
                    _q = (f"does {b} look the same to "
                          f"{p['name']}, who "
                          f"{agree(p['name'], _beliefs[0]['verb'] if _beliefs[0]['verb'].endswith('s') else _beliefs[0]['verb'] + 's')} "
                          f"{_bw}, "
                          f"as it does through {a} here")
                elif _rec:
                    _q = (f"would {p['name']} meet {b} "
                          f"through {_rec[0]['word']}, which "
                          f"has lived beside them in "
                          f"{_rec[0]['episodes']} episodes, "
                          f"rather than through {a}")
                else:
                    _q = (f"would {p['name']} read {b} "
                          f"through {a} as care, at trust "
                          f"{p.get('trust', 0.5):.2f} and "
                          f"affection "
                          f"{p.get('affection', 0.5):.2f}")
                gaps.append(((1.05 if (_wants or _beliefs)
                              else 0.85), _q))
            if ctx.get("material_word") and path:
                x = ctx["material_word"]
                if x not in (a, b):
                    attach = ctx.get("material_attach")
                    fx = ctx.get("material_field")
                    fb = facts["fields"].get(b)
                    fa_ = facts["fields"].get(a)
                    deg = ctx.get("material_degree") or 0
                    _xb=self._edge_info(x,b)
                    _xa=self._edge_info(x,a)
                    if attach == "none":
                        if fx and fb and fx != fb and deg>=8:
                            q = (f"{x} ({fx}) {agree(x, 'carries')} "
                                 f"{deg} neighbours and none "
                                 f"reaches {b} ({fb}); which "
                                 f"comes closest")
                        elif fx and fb and fx != fb:
                            q = (f"what in {fx} would carry "
                                 f"{x} across to {b} in {fb}"
                                 + (f", past {a} in {fa_}"
                                    if fa_ != fb else
                                    f", where {a} also sits"))
                        elif deg >= 8:
                            q = (f"{x} {agree(x, 'has')} {deg} neighbours "
                                 f"inside {fx} and {b} is not "
                                 f"among them; where does the "
                                 f"chain break")
                        elif ctx.get("material_near") == b:
                            q = (f"{x} {agree(x, 'sits')} beside {b} at "
                                 f"{_xb['w']:.2f} with no step "
                                 f"back to {a}; is that "
                                 f"arrival or company")
                        else:
                            q = (f"{x} {agree(x, 'sits')} beside {a} at "
                                 f"{_xa['w']:.2f} and reaches "
                                 f"{b} nowhere; what step is "
                                 f"missing")
                    elif attach == "read":
                        q = (f"the {x}--{b} step is read-only "
                             f"at {_xb['w']:.2f} while {x} "
                             f"{agree(x, 'sits')} {_xa['w']:.2f} from "
                             f"{a}; which side gets lived")
                    elif attach == "episode":
                        q = (f"{x} {agree(x, 'was')} lived beside {a} "
                             f"once; {agree(x, 'does')} that moment "
                             f"reach {b} at {_xb['w']:.2f}, or "
                             f"stop at {a}")
                    elif attach == "lived":
                        q = (f"{x} {agree(x, 'reaches')} {b} lived at "
                             f"{_xb['w']:.2f} against the "
                             f"route's {weak_w:.2f} at {weak}; "
                             f"which carries {a} further")
                    else:
                        q = (f"{x} ({fx}, {deg} neighbours) "
                             f"{agree(x, 'touches')} the {a}--{b} "
                             f"chain from outside; where "
                             f"does it first touch")
                    gaps.append((0.74, q))
            if ctx.get("episode_other") and ctx.get("episode_atom"):
                other = ctx["episode_other"]
                tag = ctx.get("feeling_tag")
                _ob=self._edge_info(other,b)
                if tag and _ob["w"]>0:
                    q=(f"beside {other}, with {tag} attached, "
                       f"{b} registered {_ob['w']:.2f}; does "
                       f"it still, on the {a}--{b} route at "
                       f"{weak_w:.2f}")
                elif _ob["w"]>0:
                    q=(f"{other}--{b} stands at "
                       f"{_ob['w']:.2f} "
                       f"({('lived' if _ob['lived'] else 'read-only')}); "
                       f"is {b} the same beside {a}")
                elif tag:
                    q=(f"{tag} coloured {b} beside {other} "
                       f"once, with no step between them "
                       f"now; what carried that colour")
                else:
                    q=(f"{other} and {b} shared a moment "
                       f"and share no step now; what "
                       f"joined them then")
                gaps.append((0.78, q))
            if not gaps:
                gaps.append((0.5,
                             f"what joins {a} to {b} besides "
                             f"{mid}"))
            return (-1, max(gaps, key=lambda g: g[0])[1], True)
        if form == "warning":
            _crw = ctx.get("causal_relation")
            if _crw:
                _verb = self._REL_VERB.get(_crw.get("rel"),
                                           "causes")
                return (-1,
                        f"{_crw['a']} {agree(_crw['a'], _verb)} "
                        f"{_crw['b']}, so leaning on {b} "
                        f"without watching {_crw['a']} "
                        f"invites the effect blind", False)
            _or = ctx.get("opposition_relation")
            if _or:
                _verb = self._REL_VERB.get(_or.get("rel"),
                                           "opposes")
                return (-1,
                        f"{_or['a']} {agree(_or['a'], _verb)} "
                        f"{_or['b']}, so pressing {a} toward "
                        f"{b} pushes against that arrow",
                        False)
            if not path and not ctx.get("failure_label") \
                    and not ctx.get("person"):
                return (-1,
                        f"claiming {b} from {a} now would "
                        f"rest on {weak} alone, with no "
                        f"route under it", False)
            if ctx.get("failure_label"):
                return (-1,
                        f"until {ctx['failure_label']} is "
                        f"dealt with, {b} {agree(b, 'stays')} out of reach "
                        f"from {a}", False)
            if ctx.get("person") and \
                    (ctx["person"].get("trust", 0.5) < 0.5):
                p = ctx["person"]
                return (-1,
                        f"pressing {a} toward {b} now risks "
                        f"the {count_noun(p.get('interactions', 0), 'exchange')} "
                        f"behind trust "
                        f"{p.get('trust', 0.5):.2f}", False)
            if path and len(path) > 2 and weakest:
                if weak_w < 0.05:
                    return (-1,
                            f"{weak} at only {weak_w:.2f} {agree(weak, 'is')} "
                            f"nearly no step at all between "
                            f"{a} and {b}", False)
                if weakest[0] == a:
                    return (-1,
                            f"the route out of {a} hangs on "
                            f"{weak} at {weak_w:.2f}; lose it "
                            f"and {b} {agree(b, 'is')} unreachable", False)
                if weak == b:
                    return (-1,
                            f"arrival at {b} hangs on the "
                            f"last step, {weakest[0]}--{b} "
                            f"at {weak_w:.2f}", False)
                if 0.01 < facts["lived_frac"] < 0.99:
                    return (-1,
                            f"without {weak} at {weak_w:.2f} "
                            f"the lived and read halves of "
                            f"the {a}--{b} route separate",
                            False)
                return (-1,
                        f"without {weak} at {weak_w:.2f}, "
                        f"{a} and {b} separate", False)
            if path and len(path) == 2:
                fa = facts["fields"].get(a)
                fb = facts["fields"].get(b)
                lived = weakest[3] if weakest else False
                if fa and fb and fa != fb:
                    if weak_w < 0.05:
                        return (-1,
                                f"{a} ({fa}) to {b} ({fb}) "
                                f"rests on a single crossing "
                                f"at only {weak_w:.2f}, barely "
                                f"there", False)
                    if weak_w >= 1.0:
                        return (-1,
                                f"even firm at {weak_w:.2f}, "
                                f"the {fa} to {fb} crossing "
                                f"from {a} to {b} stands "
                                f"alone", False)
                    if not lived:
                        return (-1,
                                f"{a} ({fa}) to {b} ({fb}) "
                                f"rests on one read-only "
                                f"crossing at {weak_w:.2f}",
                                False)
                    return (-1,
                            f"{a} ({fa}) to {b} ({fb}) rests "
                            f"on this single crossing at "
                            f"{weak_w:.2f}", False)
                if weak_w >= 1.4:
                    return (-1,
                            f"one very strong step at "
                            f"{weak_w:.2f} is still the "
                            f"whole {a}--{b} claim", False)
                if weak_w >= 1.0:
                    return (-1,
                            f"one firm step at {weak_w:.2f} "
                            f"is still the whole {a}--{b} "
                            f"claim", False)
                if weak_w < 0.2:
                    return (-1,
                            f"the thin {a}--{b} step at "
                            f"{weak_w:.2f} carries the whole "
                            f"claim on its own", False)
                return (-1,
                        f"the {a}--{b} step at {weak_w:.2f} "
                        f"is the entire claim; nothing stands "
                        f"behind it", False)
            return (-1,
                    f"{b} {agree(b, 'rests')} on {weak} before {weak} {agree(weak, 'has')} "
                    f"earned it", False)
        if form == "plan":
            if not path:
                bridge = ctx.get("material_word") or mid
                seq = (f"{a} then test {b}"
                       if bridge in (a, b) else
                       f"{a} then test {bridge} then {b}")
                if bridge in (a, b):
                    return (1,
                            f"{seq}; a lived step there "
                            f"either grounds the {a}--{b} "
                            f"claim or the plan stops there",
                            False)
                return (1,
                        f"{seq}; {bridge} either becomes "
                        f"the missing route or the plan "
                        f"stops there", False)
            steps = list(path or ctx["chain"])
            # the test is inserted where the route is actually
            # thinnest, so the sequence's shape is the route's
            # shape, not a fixed staging frame
            if weakest and weak_w < 0.85 \
                    and weakest[1] in steps:
                at = steps.index(weakest[1])
                steps = (steps[:at]
                         + [f"test {weakest[1]} "
                            f"({weak_w:.2f})"]
                         + steps[at + 1:])
            seq = " then ".join(steps)
            need_word = ctx.get("need_word")
            if weakest and weak_w >= 0.85:
                if need_word:
                    tail = (f"{need_word} pulls and the "
                            f"thinnest step is {weak_w:.2f}; "
                            f"stop where {b} {agree(b, 'fails')} to answer")
                elif len(steps) <= 2:
                    tail = (f"one firm step at {weak_w:.2f}; "
                            f"if {b} {agree(b, 'does')} not answer, {a} "
                            f"was the wrong start")
                else:
                    tail = (f"thinnest step {weak_w:.2f}; "
                            f"stop where {b} {agree(b, 'fails')} to answer")
            elif weakest and weak == b:
                tail = (f"the arrival step is the thin one "
                        f"at {weak_w:.2f}; watch {b} itself")
            elif 0.01 < facts["lived_frac"] < 0.99:
                tail = (f"stop where the lived steps give "
                        f"out before {b}")
            else:
                tail = (f"stop where {b} {agree(b, 'fails')} to answer"
                        if not need_word else
                        f"{need_word} {agree(need_word, 'is')} the pull; stop where "
                        f"{b} {agree(b, 'fails')} to answer it")
            return (1, f"{seq}; {tail}", False)
        if form == "analogy" and ctx.get("method") in (
                "blend", "bisociation", "recombination"):
            # a blend's mirror is between the two materials it
            # merged, not a traversed step repeating: shaped
            # by their fields and measured contrast, and by
            # the need -- seek names what the mirror lacks,
            # play what it already carries
            fa = facts["fields"].get(a, "general")
            fb = facts["fields"].get(b, "general")
            va = (facts["nodes"].get(a) or {}).get("visits") or 0
            vb = (facts["nodes"].get(b) or {}).get("visits") or 0
            _degs = facts.get("degrees") or {}
            da, db = _degs.get(a) or 0, _degs.get(b) or 0
            if va != vb:
                _contrast = (f", {va} "
                             f"visit{'s' if va != 1 else ''} "
                             f"against {vb}")
            elif da != db:
                _contrast = f", {da} neighbours against {db}"
            else:
                _contrast = ""
            _seek = ctx.get("need") in ("seek", "safety", "rage")
            _hinge = mid if mid not in (a, b) else weak
            if not path:
                if fa != fb:
                    if _seek:
                        return (-1,
                                f"{a} ({fa}) and {b} ({fb}) "
                                f"mirror nothing yet; {_hinge} "
                                f"joins neither side"
                                f"{_contrast}", False)
                    return (0,
                            f"{_hinge} {agree(_hinge, 'is')} the only ground "
                            f"{a} ({fa}) and {b} ({fb}) "
                            f"share, unjoined as it is"
                            f"{_contrast}", False)
                if _seek:
                    return (-1,
                            f"inside {fa}, {a} and {b} "
                            f"still mirror nothing; no route "
                            f"joins them through {_hinge}"
                            f"{_contrast}", False)
                return (0,
                        f"{a} and {b} share {fa} ground "
                        f"around {_hinge}, mirror or not"
                        f"{_contrast}", False)
            if fa != fb:
                if _seek:
                    return (-1,
                            f"the {fa}--{fb} mirror stops "
                            f"at {_hinge}, where the step "
                            f"registers {weak_w:.2f}"
                            f"{_contrast}", False)
                return (1,
                        f"{_hinge} {agree(_hinge, 'carries')} {fa} into {fb} "
                        f"at {weak_w:.2f}, and {b} {agree(b, 'answers')} "
                        f"{a} from the far side"
                        f"{_contrast}", False)
            if _seek:
                return (-1,
                        f"inside {fa}, the mirror between "
                        f"{a} and {b} thins at {_hinge} "
                        f"({weak_w:.2f}){_contrast}", False)
            return (1,
                    f"{a} and {b} mirror inside {fa} "
                    f"through {_hinge} at {weak_w:.2f}"
                    f"{_contrast}", False)
        if form == "analogy":
            if not path:
                fa = facts["fields"].get(a)
                fb = facts["fields"].get(b)
                fm = facts["fields"].get(mid)
                degrees = facts.get("degrees") or {}
                da, db = degrees.get(a) or 0, degrees.get(b) or 0
                if fm and fm not in (fa, fb):
                    return (-1,
                            f"{mid} ({fm}) would be the "
                            f"mirror's hinge between {a} "
                            f"and {b} if a route joined "
                            f"them; none does", False)
                if max(da, db) >= 10 and \
                        max(da, db) >= 3 * max(1, min(da, db)):
                    hub = a if da >= db else b
                    return (-1,
                            f"{b} would mirror {a} if the "
                            f"hub {hub} reached across; "
                            f"within three steps it does "
                            f"not", False)
                where = (f"inside {fa}" if fa == fb
                         else f"across {fa} and {fb}")
                return (-1,
                        f"{b} would mirror {a} {where} if "
                        f"a route joined them; none does "
                        f"within three steps", False)
            parallel = ctx.get("parallel_relation")
            if parallel:
                x, rel, y = parallel
                verb = self._REL_VERB.get(rel, "is linked with")
                return (1,
                        f"{x} {agree(x, verb)} {y} the way {a} {agree(a, 'stands')} "
                        f"to {mid}, so {b} {agree(b, 'is')} the {y} of "
                        f"this side", False)
            edges = facts["edges"]
            if len(edges) >= 2 and mid != b:
                first, last = edges[0], edges[-1]
                if last[2] >= first[2]:
                    return (1,
                            f"{last[0]}--{last[1]} already "
                            f"registers {last[2]:.2f}, at "
                            f"least the {first[0]}--{first[1]} "
                            f"step's {first[2]:.2f}; {b} {agree(b, 'is')} "
                            f"where that repeat lands", False)
                return (1,
                        f"repeating {first[0]}--{first[1]} "
                        f"({first[2]:.2f}) at {last[0]} asks "
                        f"its {last[2]:.2f} to carry {b}",
                        False)
            fields = facts["fields"]
            fa, fb = fields.get(a), fields.get(b)
            w0 = edges[0][2] if edges else 0.0
            if fa and fb and fa != fb:
                return (1,
                        f"{a} in {fa} answering to {b} in "
                        f"{fb} {agree(b, 'is')} the analogy itself, "
                        f"registering {w0:.2f}", False)
            va = (facts["nodes"].get(a) or {}).get("visits") or 0
            vb = (facts["nodes"].get(b) or {}).get("visits") or 0
            return (1,
                    f"{a} ({va} visit{'s' if va != 1 else ''}) "
                    f"and {b} ({vb} visit{'s' if vb != 1 else ''}) "
                    f"mirror each other inside {fa} at "
                    f"{w0:.2f}", False)
        # cause: the directed/episode evidence is the claim;
        # name what follows from it with its own specifics
        if ctx.get("directed"):
            d = ctx["directed"]
            return (1,
                    f"{d['b']} following {d['a']} {agree(d['b'], 'was')} earned "
                    f"by doing, at weight "
                    f"{float(d.get('weight') or 0):.2f}, not "
                    f"by keeping company", False)
        _cr = ctx.get("causal_relation")
        if _cr:
            _verb = self._REL_VERB.get(_cr.get("rel"),
                                       "causes")
            return (1,
                    f"{_cr['a']} {agree(_cr['a'], _verb)} "
                    f"{_cr['b']}, and that arrow is the "
                    f"claim the {a}--{b} route rests on",
                    False)
        other = ctx.get("episode_other")
        if other and other not in ctx["chain"] and not (
                set(ctx.get("_chosen_kinds") or ())
                & {"extra", "episode"}):
            # companion named once, as company; when the body
            # already carried it, the close returns to the
            # chain's own ends
            tag = ctx.get("feeling_tag")
            return (1,
                    f"{b} still {agree(b, 'arrives')} with {other} beside "
                    f"it"
                    + (f" and {tag} attached" if tag else ""),
                    False)
        return (1, f"{a} {agree(a, 'is')} why {b} {agree(b, 'is')} in reach at all", False)

    def _edge_info(self, x, y):
        """Measured step between two words: weight, lived,
        endpoint fields/degrees -- the atoms a question
        about a missing or thin route is composed from."""
        try:
            e = (self.store.edge_weight(x, y)
                 or self.store.edge_weight(y, x) or {})
        except Exception:
            e = {}
        try:
            degs = self.store.degrees([x, y]) or {}
        except Exception:
            degs = {}
        return {"x": x, "y": y,
                "w": float(e.get("weight") or 0.0),
                "lived": bool(e.get("lived")),
                "fx": (self.store.node(x) or {}).get(
                    "field") or "general",
                "fy": (self.store.node(y) or {}).get(
                    "field") or "general",
                "dx": degs.get(x) or 0, "dy": degs.get(y) or 0}

    def _route_geometry(self, route):
        """Step-by-step geometry of a candidate route: each
        step's weight/lived/fields, where the weakest and
        strongest fall, how many steps are lived, where
        fields cross. Questions about the route are shaped
        by this geometry, so two routes that differ in any
        of it cannot share a question frame."""
        steps = [self._edge_info(route[i], route[i + 1])
                 for i in range(len(route) - 1)]
        if not steps:
            return {"steps": [], "weakest": None,
                    "strongest": None, "lived_n": 0,
                    "crossings": []}
        wi = min(range(len(steps)), key=lambda i: steps[i]["w"])
        si = max(range(len(steps)), key=lambda i: steps[i]["w"])
        return {"steps": steps, "weakest": (wi, steps[wi]),
                "strongest": (si, steps[si]),
                "lived_n": sum(1 for s in steps if s["lived"]),
                "crossings": [i for i, s in enumerate(steps)
                              if s["fx"] != s["fy"]]}

    def _missing_question(self, ctx):
        """The honest question when no route joins a to b,
        composed from the search geometry itself: the
        closest route's step weights/lived mix/weakest
        position/field crossings, the shared neighbours'
        measured pull toward each endpoint, or the fresh
        material's attachment, degree, field and fatigue.
        Different geometry builds a different question;
        there is no frame with the endpoints swapped in."""
        a, b, weak = ctx["a"], ctx["b"], ctx["weak"]
        search = ctx.get("search") or {}
        common = search.get("common") or []
        closest = search.get("closest_path")
        facts = ctx.get("facts") or {}
        fa = (facts.get("fields") or {}).get(a, "general")
        fb = (facts.get("fields") or {}).get(b, "general")
        if closest and len(closest) == 2:
            step = self._edge_info(a, b)
            w, lived = step["w"], step["lived"]
            x = ctx.get("material_word")
            if x and x not in (a, b):
                xa, xb = self._edge_info(x, a), self._edge_info(x, b)
                if xb["w"] > 0 and xa["w"] > 0:
                    return (f"{x} {agree(x, 'touches')} both ends "
                            f"({xa['w']:.2f} to {a}, {xb['w']:.2f} "
                            f"to {b}); {agree(x, 'does')} {x} carry "
                            f"anything across the direct step "
                            f"at {w:.2f}")
                near, far, wn = ((a, b, xa["w"]) if xa["w"] >= xb["w"]
                                 else (b, a, xb["w"]))
                return (f"{agree(x, 'does')} {x} at {wn:.2f} beside {near} "
                        f"say anything about {far}, or is the "
                        f"direct {a}--{b} step at {w:.2f} "
                        f"({('lived' if lived else 'read-only')}) "
                        f"on its own")
            if fa != fb:
                if not lived and w < 0.35:
                    return (f"{a} ({fa}) to {b} ({fb}) is a "
                            f"read-only crossing at only "
                            f"{w:.2f}; which side gets lived "
                            f"first")
                if lived and w >= 1.0:
                    # firm lived crossing, composed from
                    # its geometry: degree asymmetry across
                    # the crossing, weight band (past even /
                    # firm / saturated), shared neighbours
                    # and how much was scanned on each side
                    _na = search.get("neighbours_a")
                    _nb = search.get("neighbours_b")
                    _dx, _dy = step["dx"], step["dy"]
                    if max(_dx, _dy) >= 8 and \
                            max(_dx, _dy) >= 2.5 * max(
                                1, min(_dx, _dy)):
                        hub, leaf = ((a, b) if _dx >= _dy
                                     else (b, a))
                        return (
                            f"{hub} {agree(hub, 'carries')} "
                            f"{max(_dx, _dy)} neighbours "
                            f"across {fa}--{fb} at "
                            f"{w:.2f} lived; is {leaf} "
                            f"reached or only neighboured")
                    if w >= 2.2:
                        return (
                            f"{a}--{b} is very strong at "
                            f"{w:.2f} and lived, the only "
                            f"{fa}--{fb} crossing; what "
                            f"besides {a} crosses into {fb}")
                    if common:
                        return (
                            f"the {fa}--{fb} crossing "
                            f"{a}--{b} is lived at {w:.2f} "
                            f"beside "
                            f"{count_noun(len(common), 'shared neighbour')}; "
                            f"which of them crosses too")
                    if _na is not None and _nb is not None \
                            and abs(_na - _nb) >= 4:
                        return (
                            f"{_na} neighbours scanned "
                            f"around {a} in {fa} against "
                            f"{_nb} around {b} in {fb}, "
                            f"one lived crossing at "
                            f"{w:.2f}; where is the second")
                    if w >= 1.4:
                        return (
                            f"the {fa}--{fb} crossing "
                            f"{a}--{b} is lived and firm "
                            f"at {w:.2f}; what second "
                            f"crossing tests it")
                    return (
                        f"{a} ({fa}) meets {b} ({fb}) "
                        f"lived at {w:.2f}, just past "
                        f"even; what would firm that "
                        f"crossing")
                if max(step["dx"], step["dy"]) >= 8:
                    hub, leaf = ((a, b) if step["dx"] >= step["dy"]
                                 else (b, a))
                    return (f"{hub} {agree(hub, 'carries')} "
                            f"{max(step['dx'], step['dy'])} "
                            f"neighbours, yet its crossing "
                            f"to {leaf} registers {w:.2f}; "
                            f"is {leaf} reached or "
                            f"neighboured")
                return (f"the {fa}--{fb} crossing {a}--{b} "
                        f"registers {w:.2f} "
                        f"({('lived' if lived else 'read-only')}); "
                        f"what on either side backs it")
            if w < 0.2:
                return (f"a direct {a}--{b} step at only "
                        f"{w:.2f} inside {fa} -- what would "
                        f"make it more than a coincidence")
            if lived:
                _dx, _dy = step["dx"], step["dy"]
                if max(_dx, _dy) >= 8 and \
                        max(_dx, _dy) >= 2.5 * max(
                            1, min(_dx, _dy)):
                    hub, leaf = ((a, b) if _dx >= _dy
                                 else (b, a))
                    return (f"{hub} {agree(hub, 'carries')} "
                            f"{max(_dx, _dy)} neighbours "
                            f"inside {fa} and meets {leaf} "
                            f"lived at {w:.2f}; is {leaf} "
                            f"reached or neighboured")
                if w >= 1.4:
                    return (f"{a}--{b} inside {fa} is firm "
                            f"and lived at {w:.2f}; what "
                            f"besides {a} reaches {b}")
                if common:
                    return (f"{a} and {b} meet lived at "
                            f"{w:.2f} inside {fa} beside "
                            f"{count_noun(len(common), 'shared neighbour')}; "
                            f"which shared step tests it")
                return (f"{a} and {b} already meet lived at "
                        f"{w:.2f} inside {fa}; what second "
                        f"step would test that meeting")
            return (f"inside {fa}, {a}--{b} is read-only at "
                    f"{w:.2f}; where would living it start")
        if common:
            # each shared neighbour's measured pull to both
            # ends: balanced, lopsided toward a or b, lived
            # on one side only -- the question follows the
            # strongest asymmetry in that table
            rows = []
            for c in common[:4]:
                ca, cb = self._edge_info(c, a), self._edge_info(c, b)
                rows.append((c, ca, cb,
                             min(ca["w"], cb["w"]),
                             ca["w"] - cb["w"]))
            rows.sort(key=lambda r: -r[3])
            c0, ca0, cb0 = rows[0][0], rows[0][1], rows[0][2]
            lived_sides = sum(1 for _c, ca, cb, _m, _d in rows
                              for e in (ca, cb) if e["lived"])
            if len(rows) >= 3:
                spread = rows[0][3] - rows[-1][3]
                names = ", ".join(r[0] for r in rows[:3])
                if spread >= 0.4:
                    return (f"of {names}, {c0} pulls hardest "
                            f"to both ends ({ca0['w']:.2f} to "
                            f"{a}, {cb0['w']:.2f} to {b}); do "
                            f"the weaker shared neighbours add "
                            f"anything {c0} does not")
                return (f"{names} all touch both {a} and {b} "
                        f"within {spread:.2f} of each other; "
                        f"which of them has actually been "
                        f"lived beside either end")
            if len(rows) == 2:
                (c1, ca1, cb1, _m1, _d1) = rows[1]
                if (rows[0][4] > 0.25) != (rows[1][4] > 0.25) \
                        and abs(rows[0][4]) > 0.25 \
                        and abs(rows[1][4]) > 0.25:
                    return (f"{c0} leans toward "
                            f"{a if rows[0][4] > 0 else b} "
                            f"({ca0['w']:.2f} against "
                            f"{cb0['w']:.2f}) while {c1} leans "
                            f"the other way ({ca1['w']:.2f} "
                            f"against {cb1['w']:.2f}); where do "
                            f"they meet")
                return (f"{c0} touches {a} at {ca0['w']:.2f} "
                        f"and {b} at {cb0['w']:.2f}, {c1} at "
                        f"{ca1['w']:.2f} and {cb1['w']:.2f}; "
                        f"which pair of steps is a route and "
                        f"which is company")
            if ca0["lived"] != cb0["lived"]:
                lived_end = a if ca0["lived"] else b
                read_end = b if ca0["lived"] else a
                return (f"{c0} has been lived beside "
                        f"{lived_end} but only read beside "
                        f"{read_end} ({ca0['w']:.2f} against "
                        f"{cb0['w']:.2f}); what crosses that "
                        f"seam")
            if abs(rows[0][4]) >= 0.4:
                near = a if rows[0][4] > 0 else b
                far = b if near == a else a
                return (f"{c0} {agree(c0, 'sits')} {max(ca0['w'], cb0['w']):.2f} "
                        f"from {near} and only "
                        f"{min(ca0['w'], cb0['w']):.2f} from "
                        f"{far}; what carries it the rest of "
                        f"the way")
            return (f"{c0} touches {a} at {ca0['w']:.2f} and "
                    f"{b} at {cb0['w']:.2f}, evenly; is that "
                    f"a bridge or a shared neighbour")
        if closest and len(closest) > 2:
            geo = self._route_geometry(closest)
            steps = geo["steps"]
            wi, wst = geo["weakest"]
            si, sst = geo["strongest"]
            n = len(steps)
            route = " -> ".join(closest)
            if geo["lived_n"] == 0 and sst["w"] <= 0:
                return (f"the steps on {route} register "
                        f"nothing lived and nothing firm; "
                        f"which step exists at all")
            if geo["lived_n"] == 0:
                return (f"none of the {n} steps on {route} "
                        f"has been lived; the firmest, "
                        f"{sst['x']}--{sst['y']} at "
                        f"{sst['w']:.2f}, is still read-only "
                        f"-- where does living this route "
                        f"begin")
            if geo["lived_n"] == n and wst["w"] < 0.35:
                return (f"every step on {route} is lived, "
                        f"yet {wst['x']}--{wst['y']} registers "
                        f"only {wst['w']:.2f}; is the route "
                        f"real but thin, or thin because it "
                        f"is not one route")
            if wi == 0:
                return (f"the route to {b} opens weakest: "
                        f"{a}--{wst['y']} at {wst['w']:.2f} "
                        f"({('lived' if wst['lived'] else 'read-only')}), "
                        f"before {sst['x']}--{sst['y']} firms "
                        f"to {sst['w']:.2f}; does {a} really "
                        f"reach {wst['y']}")
            if wi == n - 1:
                return (f"{route} holds until the arrival: "
                        f"{wst['x']}--{b} registers "
                        f"{wst['w']:.2f} "
                        f"({('lived' if wst['lived'] else 'read-only')}) "
                        f"against {sst['w']:.2f} earlier; "
                        f"{agree(wst['x'], 'does')} {wst['x']} deliver {b} "
                        f"or only point at it")
            if geo["crossings"] and wi in geo["crossings"]:
                return (f"on {route} the weakest step is "
                        f"also the {wst['fx']}--{wst['fy']} "
                        f"crossing, {wst['x']}--{wst['y']} at "
                        f"{wst['w']:.2f}; what of {a} survives "
                        f"that crossing toward {b}")
            if sst["w"] - wst["w"] >= 0.8:
                return (f"{route} swings from "
                        f"{sst['x']}--{sst['y']} at "
                        f"{sst['w']:.2f} down to "
                        f"{wst['x']}--{wst['y']} at "
                        f"{wst['w']:.2f}, step {wi + 1} of "
                        f"{n}; what carries the route across "
                        f"that drop")
            return (f"step {wi + 1} of {n} on {route}, "
                    f"{wst['x']}--{wst['y']} at {wst['w']:.2f} "
                    f"({geo['lived_n']} of {n} steps lived), "
                    f"is where this route is thinnest; what "
                    f"would firm it")
        x = ctx.get("material_word") or weak
        if x and x not in (a, b) and x not in ctx["chain"] \
                and set(ctx.get("_chosen_kinds") or ()) \
                & {"extra", "episode"}:
            # the companion already had its clause in the
            # body; the question itself stays on the chain
            # ends and their measured contrast below
            x = None
        if x and x not in (a, b):
            deg = ctx.get("material_degree") or 0
            fx = ctx.get("material_field") or "general"
            near = ctx.get("material_near")
            attach = ctx.get("material_attach")
            fat = self._fatigue(x)
            if attach == "lived":
                far = b if near == a else a
                return (f"{x} {agree(x, 'has')} been lived beside "
                        f"{near or a}; {agree(x, 'does')} that reach "
                        f"extend to {far}, in {fb if far == b else fa}")
            if attach == "read":
                far = b if near == a else a
                return (f"{x} {agree(x, 'touches')} {far} only in "
                        f"reading; what beside {near or a} "
                        f"would make that step lived")
            if fat >= 3 and "fatigue" not in (
                    ctx.get("_chosen_kinds") or []):
                return (f"{x} {agree(x, 'keeps')} returning ({fat} "
                        f"recent thoughts) without joining "
                        f"{a} to {b}; what is it returning "
                        f"for")
            if deg >= 14:
                return (f"{x} ({fx}) {agree(x, 'carries')} {deg} "
                        f"neighbours and neither {a} nor {b} "
                        f"is reached through them; which "
                        f"neighbour comes closest")
            if fx not in (fa, fb):
                if fa == fb:
                    return (f"{x} arrives from {fx}, outside "
                            f"the {fa} ground {a} and {b} "
                            f"share; what in {fx} speaks to "
                            f"either end")
                return (f"{x} arrives from {fx}, outside "
                        f"{fa} and {fb} both; what in {fx} "
                        f"speaks to either end")
            if near:
                far = b if near == a else a
                return (f"{x} {agree(x, 'sits')} beside {near} in "
                        f"{fx}; what step from {x} would "
                        f"reach {far}")
            if deg:
                return (f"{x} ({fx}, {deg} neighbours) "
                        f"{agree(x, 'touches')} neither end yet; where "
                        f"does it first touch this chain")
            return (f"{x} ({fx}) {agree(x, 'is')} fresh material "
                    f"with no step to {a} or {b}; where "
                    f"would it attach")
        # no route, no shared neighbour, no material: the
        # endpoints' own measured contrast is the question
        degs = facts.get("degrees") or {}
        da, db = degs.get(a) or 0, degs.get(b) or 0
        na = search.get("neighbours_a")
        nb = search.get("neighbours_b")
        if fa != fb and max(da, db) >= 6:
            hub, leaf = (a, b) if da >= db else (b, a)
            return (f"{hub} {agree(hub, 'carries')} {max(da, db)} "
                    f"neighbours in "
                    f"{fa if hub == a else fb} and still "
                    f"none reaches {leaf} in "
                    f"{fb if hub == a else fa}; where is "
                    f"the gap")
        if na is not None and nb is not None and na + nb >= 4:
            return (f"{na} neighbours scanned around {a} and "
                    f"{nb} around {b} share nothing; what "
                    f"would have to appear on either side "
                    f"first")
        if fa == fb:
            if max(da, db) >= 2.5 * max(1, min(da, db)) \
                    and max(da, db) >= 5:
                hub, leaf = (a, b) if da >= db else (b, a)
                return (f"inside {fa}, {hub} {agree(hub, 'carries')} "
                        f"{max(da, db)} neighbours against "
                        f"{possessive(leaf)} {min(da, db)}, "
                        f"and still no route joins them; "
                        f"where does {possessive(hub)} reach "
                        f"stop")
            return (f"inside {fa} itself, {a} ({da} "
                    f"neighbours) and {b} ({db}) have no "
                    f"shared neighbour and no route; what "
                    f"between them is missing")
        if min(da, db) <= 2 and max(da, db) >= 6:
            hub, leaf = (a, b) if da >= db else (b, a)
            return (f"{leaf} {agree(leaf, 'is')} nearly a leaf in "
                    f"{fb if leaf == b else fa} "
                    f"({min(da, db)} neighbours) facing "
                    f"{hub} in {fa if hub == a else fb} "
                    f"with {max(da, db)}; what would "
                    f"{leaf} need to be reached")
        if na is not None and nb is not None and na != nb:
            wide, narrow = (a, b) if na > nb else (b, a)
            return (f"the scan around {wide} found "
                    f"{max(na, nb)} neighbours, around "
                    f"{narrow} only {min(na, nb)}, and "
                    f"nothing shared across {fa} and {fb}; "
                    f"which side is too thin to judge")
        return (f"{a} in {fa} ({da} neighbours) and {b} "
                f"in {fb} ({db}) share no neighbour and "
                f"no route; which side reaches across "
                f"first")

    def _consequence(self, ctx):
        """What follows, composed from the same specifics:
        the weakest step and its weight, the observable that
        would move, the person/directed/failure/skeleton
        content when that is the evidence."""
        a, b, mid, weak = ctx["a"], ctx["b"], ctx["mid"], ctx["weak"]
        weakest = ctx["facts"]["weakest"]
        weak_w = weakest[2] if weakest else 0.0
        sk = ctx.get("skeleton") or {}
        _allowed = ctx.get("allowed")
        if sk.get("first_step") and not (
                _allowed and unfaithful_words(
                    str(sk.get("first_step")) + " "
                    + str(sk.get("risk") or ""), _allowed)):
            first = self._sentence(sk["first_step"], 150)
            risk = self._sentence(sk.get("risk"), 130)
            if first and risk and risk.lower() not in first.lower():
                return (first[0].upper() + first[1:] + ". "
                        + risk[0].upper() + risk[1:] + ".")
            if first:
                return first[0].upper() + first[1:] + "."
        if ctx.get("failure_removal"):
            removal = self._sentence(ctx["failure_removal"], 150)
            if removal:
                label = ctx.get("failure_label")
                return (removal[0].upper() + removal[1:]
                        + (f"; {label} is the thing to clear "
                           f"before {b}." if label else "."))
        if ctx.get("directed"):
            d = ctx["directed"]
            return (f"Do {d['a']} again deliberately and watch "
                    f"{d['b']}; weight "
                    f"{float(d.get('weight') or 0):.2f} says "
                    f"it should follow.")
        if ctx.get("person"):
            p = ctx["person"]
            other = ctx.get("episode_other") or mid
            if p.get("trust", 0.5) < 0.5:
                return (f"One kept promise around {other} "
                        f"before asking {p['name']} for {b}; "
                        f"trust {p.get('trust', 0.5):.2f} is "
                        f"the number that has to move.")
            return (f"Ask {p['name']} through {a} and listen "
                    f"for whether {b} lands as care; affection "
                    f"{p.get('affection', 0.5):.2f} says the "
                    f"door is open.")
        if not ctx["path"] and not (ctx.get("episode_atom")
                                    or ctx.get("skeleton")
                                    or ctx.get("person")
                                    or ctx.get("directed")):
            search = ctx.get("search") or {}
            common = search.get("common") or []
            if common:
                _ca=self._edge_info(common[0],a)
                _cb=self._edge_info(common[0],b)
                if _ca["lived"] != _cb["lived"]:
                    _read_end=b if _ca["lived"] else a
                    return (f"Live the {common[0]}--{_read_end} "
                            f"step once; it is the read-only "
                            f"side of a shared neighbour "
                            f"({min(_ca['w'],_cb['w']):.2f} "
                            f"against {max(_ca['w'],_cb['w']):.2f}).")
                return (f"Put {common[0]} beside "
                        f"{a if _ca['w']<=_cb['w'] else b} "
                        f"once, its thinner side at "
                        f"{min(_ca['w'],_cb['w']):.2f}, and "
                        f"watch the other end move.")
            x = ctx.get("material_word") or weak
            _fx=ctx.get("material_field")
            _fa=ctx["facts"]["fields"].get(a,"general")
            if x not in (a,b) and _fx and _fx!=_fa:
                return (f"Bring {x} from {_fx} beside {a} "
                        f"in {_fa} once; until {x} touches "
                        f"the chain, {b} {agree(b, 'stays')} "
                        f"unreached.")
            if x not in (a,b):
                return (f"Put {x} beside {a} deliberately "
                        f"and watch {b}; no step joins them "
                        f"yet, so whatever moves is new "
                        f"ground.")
            return (f"Put {a} and {b} in one lived moment "
                    f"deliberately; they share no neighbour "
                    f"and no route to test instead.")
        form = ctx["form"]
        alt = ctx.get("alternative")
        if form == "question":
            if weakest and weak == a and a != b:
                return (f"Answering decides whether {a} "
                        f"hands anything to {weakest[1]} at "
                        f"{weak_w:.2f} that {b} can use.")
            if weakest and weak == b:
                return (f"Answering decides whether "
                        f"{weakest[0]} delivers {b} at "
                        f"{weak_w:.2f} or only points at it.")
            if alt and alt not in (a, b, weak):
                return (f"Answering separates {weak} "
                        f"({weak_w:.2f}) from {alt} as the "
                        f"thing carrying {a} toward {b}.")
            return (f"Answering decides whether {weak} at "
                    f"{weak_w:.2f} is a bridge or a "
                    f"coincidence on the way to {b}.")
        if form == "warning":
            if weak_w >= 0.85:
                return (f"Find a second route to {b} besides "
                        f"{a}--{b}; one step at {weak_w:.2f} "
                        f"is still one step.")
            return (f"Strengthen {weak} past {weak_w:.2f} "
                    f"before leaning any weight on {b}.")
        if form == "plan":
            if mid == b or weak == b:
                return (f"If {b} {agree(b, 'does')} not answer {a} at "
                        f"{weak_w:.2f}, the start was wrong, "
                        f"not the staging.")
            return (f"If {weak} {agree(weak, 'fails')} at {weak_w:.2f}, {b} "
                    f"needs a different bridge than {mid}; "
                    f"if it holds, the route firms.")
        if form == "analogy":
            if not ctx["path"]:
                _fa=ctx["facts"]["fields"].get(a,"general")
                _fb=ctx["facts"]["fields"].get(b,"general")
                if _fa!=_fb:
                    return (f"Put {a} ({_fa}) beside {b} "
                            f"({_fb}) once and watch whether "
                            f"the mirror answers across "
                            f"fields; no route tests it yet.")
                return (f"Put {a} and {b} together inside "
                        f"{_fa} once; the mirror between "
                        f"them has no route under it yet.")
            if mid == b:
                return (f"Put {a} beside {b} once and watch "
                        f"the {weak_w:.2f} step; a mirror "
                        f"that does not answer is only a "
                        f"resemblance.")
            return (f"Try the {a}--{mid} move once at {mid} "
                    f"and watch whether {b} {agree(b, 'answers')} the way "
                    f"{mid} did.")
        return (f"Watch {b} the next time {a} {agree(a, 'is')} present; "
                f"{weak} at {weak_w:.2f} is where the claim "
                f"will show itself.")

    def _missing_chain_clause(self, chain, missing):
        """Name chain nodes the assembled atoms left out, from
        their own geometry: position in the chain, field,
        degree, and the steps to their chain neighbours. A
        thought whose chain names nodes its text never
        mentions is unfaithful to its own material; the
        clause that repairs it is built from where the
        missing nodes actually sit, not a filler list."""
        fields = {w: self._field_of(w) for w in chain}
        try:
            degrees = self.store.degrees(chain) or {}
        except Exception:
            degrees = {}
        def _step(x, y):
            try:
                e = (self.store.edge_weight(x, y)
                     or self.store.edge_weight(y, x))
            except Exception:
                e = None
            return (e or {}).get("weight") or 0.0
        pos = [chain.index(w) for w in missing]
        contiguous = pos == list(range(pos[0], pos[0] + len(pos)))
        if len(missing) == 1:
            w = missing[0]; i = pos[0]
            deg = degrees.get(w) or 0
            prev_w = chain[i - 1] if i > 0 else None
            next_w = chain[i + 1] if i + 1 < len(chain) else None
            if prev_w and next_w:
                w1, w2 = _step(prev_w, w), _step(w, next_w)
                if w1 and w2:
                    return (f"{w} sits between {prev_w} and "
                            f"{next_w} in the chain, steps "
                            f"{w1:.2f} and {w2:.2f}")
                if w1 or w2:
                    held, loose = ((prev_w, next_w) if w1
                                   else (next_w, prev_w))
                    return (f"{w} in {fields[w]} holds to "
                            f"{held} at {max(w1, w2):.2f}, "
                            f"between {prev_w} and {next_w}, "
                            f"with no direct step "
                            f"on to {loose}")
                return (f"{w} stands between "
                        f"{prev_w} and {next_w} in the chain "
                        f"with no direct step to either")
            edge_w = prev_w or next_w
            return (f"{w} closes "
                    f"the chain beside {edge_w} at "
                    f"{_step(w, edge_w):.2f}")
        named = ", ".join(missing)
        if contiguous and 0 < pos[0] and \
                pos[-1] + 1 < len(chain):
            return (f"{named} run together "
                    f"between {chain[pos[0] - 1]} and "
                    f"{chain[pos[-1] + 1]}")
        span_fields = sorted({fields[w] for w in missing})
        if len(span_fields) == 1:
            return (f"{named} carry the {span_fields[0]} "
                    f"stretch of the chain")
        return (f"{named} mark the chain's crossings "
                f"through {', '.join(span_fields)}")

    def ensure_chain_named(self, text, chain):
        """Every chain node named in the text, or a geometry
        clause naming the missing ones appended. Used where
        a later surface (competition, fallback) replaces the
        composed text after _compose guaranteed it."""
        chain = [str(w).lower() for w in chain or [] if w]
        if not text or not chain:
            return text
        toks = set(re.findall(r"[a-z]+", text.lower()))
        missing = [w for w in dict.fromkeys(chain)
                   if not set(re.findall(r"[a-z]+", w)) <= toks]
        if not missing:
            return text
        # the clause carries raw step weights; it is appended
        # after the main text was verbalised, so verbalise it
        # here or decimals leak past the emit boundary
        clause = verbalize_stats(
            self._missing_chain_clause(chain, missing))
        return (text.rstrip() + " "
                + clause[0].upper() + clause[1:] + ".")

    def _compose(self, ctx):
        """Assemble body atoms by salience, guarantee both
        endpoints are named, append the form's final move.
        How many atoms headline is itself evidence-driven:
        a third atom joins when it stands close to the
        second, when the route is long enough to need its
        shape told, when coherence and groundedness disagree
        enough that the disagreement is part of the thought,
        or when the lived/read mix is transitional -- a
        thin, settled claim stays at two clauses."""
        avoid = ctx.get("avoid") or set()
        # chain fidelity: in a gap thought the off-chain
        # companion (material/episode extra) is company, not
        # the subject -- it ranks below the chain's own atoms
        # and at most one such clause is kept, so the chain
        # words stay the centre of their own thought
        _companion_kinds = (("extra", "episode")
                            if ctx.get("gap") else ())
        def _rank(atom):
            sal, _pol, text, _kind = atom
            if _kind in _companion_kinds:
                sal -= 0.3
            if avoid:
                toks = set(re.findall(r"[a-z]+", text.lower()))
                if toks:
                    sal -= 0.45 * len(toks & avoid) / len(toks)
            return -sal
        atoms = sorted(self._atoms(ctx), key=_rank)
        # de-duplicate identical texts, keep salience order;
        # also drop a second atom of the same kind when it
        # merely restates the first kind's fact at lower
        # salience, unless it is a route step (steps are the
        # sequence itself)
        # kind families: a field grouping and its crossing,
        # a hub label and the degree asymmetry behind it,
        # are one fact told twice -- only the stronger
        # telling headlines
        _family = {"crossing": "field", "hub": "asymmetry"}
        ranked, seen_text, seen_kind = [], set(), set()
        _companion_kept = 0
        for sal, pol, text, kind in atoms:
            if text in seen_text:
                continue
            if kind in _companion_kinds:
                if _companion_kept:
                    continue
                _companion_kept += 1
            fam = _family.get(kind, kind)
            if fam in seen_kind and kind not in ("step", "extra"):
                continue
            seen_text.add(text)
            seen_kind.add(fam)
            ranked.append((sal, pol, text, kind))
        budget = 2
        if len(ranked) >= 3:
            second, third = ranked[1][0], ranked[2][0]
            facts = ctx["facts"]
            coh, ground = (ctx.get("coherence"),
                           ctx.get("groundedness"))
            gap = (abs(coh - ground)
                   if coh is not None and ground is not None
                   else 0.0)
            mixed = 0.01 < facts.get("lived_frac", 0) < 0.99
            long_route = len(ctx.get("path") or []) >= 4
            if third >= 0.94 * second and third >= 0.6:
                budget = 3
            elif long_route and third >= 0.76 * second \
                    and third >= 0.42:
                budget = 3
            elif gap >= 0.25 and third >= 0.78 * second \
                    and third >= 0.42:
                budget = 3
            elif mixed and third >= 0.82 * second \
                    and third >= 0.45:
                budget = 3
            elif not ctx.get("path") and third >= 0.84 * second \
                    and third >= 0.5:
                # an absence with several measured sides
                # (scan, overlap, material) tells them all
                budget = 3
        # provenance grammar: how the candidate was produced
        # reserves the headline slots for the evidence that
        # production actually gathered, so a weak lived step
        # cannot swamp every method into the same two clauses.
        # A walk traversed steps -- traversal atoms headline,
        # in traversal order when the need is drawn to what
        # holds, weakest first when it hunts the gap. A blend
        # merged two materials -- the merge (field/crossing/
        # asymmetry) headlines, then the gap under seek or
        # what holds under play. An inversion searched for
        # failure -- the failure atom headlines, then the
        # route it sits on; recall/social/imagine headline
        # their episode/person/scene atom the same way.
        # Remaining budget fills by salience, fatigue-tilted.
        _method = ctx.get("method") or ""
        _need = ctx.get("need")
        _kind_counts = {}
        for _k in self._recent_atom_kinds:
            _kind_counts[_k] = _kind_counts.get(_k, 0) + 1
        _skel_counts = {}
        for _sk in self._recent_atom_skeletons:
            _skel_counts[_sk] = _skel_counts.get(_sk, 0) + 1
        _skel_cache = {}
        def _fatigue_penalty(atom):
            _sk = _skel_cache.get(atom[2])
            if _sk is None:
                _sk = self._atom_skeleton(atom[2])
                _skel_cache[atom[2]] = _sk
            return (0.15 * min(4, _kind_counts.get(atom[3], 0))
                    + 0.3 * min(3, _skel_counts.get(_sk, 0)))
        # slots are (kinds, kind_priority): a priority slot
        # takes its provenance kind first (failure extra over
        # a boosted search atom, episode over swamping steps)
        # and only then salience within that kind; a rank slot
        # takes the strongest atom among its kinds
        _slots = None
        if _method in ("walk", "wander", "incubation"):
            _slots = [(("step", "route", "search", "extra"),
                       False),
                      (("step", "route", "search", "extra",
                        "coherence", "crossing"), False)]
        elif _method == "blend":
            _second = (("search", "coherence", "extra",
                        "step", "route")
                       if _need in ("seek", "safety", "rage")
                       else ("livedmix", "familiarity", "hub",
                             "extra", "step", "field"))
            _slots = [(("field", "crossing", "asymmetry"),
                       False),
                      (_second, False)]
        elif _method in ("bisociation", "recombination",
                         "scene"):
            _slots = [(("extra", "episode", "field",
                        "crossing", "asymmetry"), True),
                      (("field", "crossing", "asymmetry",
                        "step", "search", "livedmix"), False)]
        elif _method in ("inversion", "constraint-relax"):
            _slots = [(("extra", "search", "coherence"), True),
                      (("step", "route", "field", "crossing"),
                       False)]
        elif _method == "recall":
            _slots = [(("episode", "familiarity", "livedmix"),
                       True),
                      (("step", "route", "livedmix",
                        "familiarity", "search"), False)]
        elif _method == "social":
            # both person stats are the provenance: trust and
            # affection headline before route facts
            _slots = [(("extra", "episode", "familiarity"),
                       True),
                      (("extra", "step", "route",
                        "familiarity", "livedmix"), True)]
        elif _method == "imagine":
            _slots = [(("episode", "extra", "field", "hub"),
                       True),
                      (("step", "route", "field", "livedmix",
                        "hub"), False)]
        if ctx.get("gap"):
            # a gap fallback's provenance is the failed search
            # itself -- material and absence atoms headline by
            # salience as before; forcing a generic field
            # clause second only concentrated gap skeletons
            # across unrelated chains. Inversion keeps its
            # failure headline over the search atoms: that
            # search is its provenance even in fallback.
            _slots = ([(("extra", "search", "coherence"),
                         True),
                        (("search", "step", "route",
                          "coherence"), False)]
                      if _method == "inversion" else None)
        if _slots:
            _pol_pref = (-1 if _need in ("seek", "safety",
                                         "rage")
                         else 1 if _need in ("play", "calm",
                                             "care")
                         else 0)
            _chosen_atoms, _used = [], set()
            for _si, (_kinds, _priority) in enumerate(_slots):
                _cands = [(i, at) for i, at in enumerate(ranked)
                          if at[3] in _kinds and i not in _used]
                if not _cands:
                    continue
                # second slot: need polarity tilts the pick
                # (seek takes the gap side, play what holds)
                def _score(ia, _si=_si):
                    # same avoid penalty ranked order applies:
                    # a slot must not re-headline material the
                    # caller asked to move away from. Second
                    # slot also fatigues on recently used
                    # clause kinds, so a repeated chain varies
                    # its structure while the provenance
                    # headline (slot one) stays stable
                    return -_rank(ia[1]) + (
                        0.18 * _pol_pref * ia[1][1]
                        - _fatigue_penalty(ia[1])
                        if _si == 1 else 0.0)
                if _priority:
                    _pick_i, _pick = min(
                        _cands,
                        key=lambda ia: (
                            _kinds.index(ia[1][3]),
                            -_score(ia)))
                else:
                    _pick_i, _pick = max(_cands, key=_score)
                _used.add(_pick_i)
                _chosen_atoms.append(_pick)
            while len(_chosen_atoms) < budget:
                _rest = [(i, at) for i, at in enumerate(ranked)
                         if i not in _used]
                if not _rest:
                    break
                _pick_i, _pick = max(
                    _rest,
                    key=lambda ia: -_rank(ia[1])
                    - _fatigue_penalty(ia[1]))
                _used.add(_pick_i)
                _chosen_atoms.append(_pick)
            if _method in ("walk", "wander", "incubation") \
                    and _need in ("play", "calm", "care"):
                # traversal order: step atoms re-seated in
                # chain/path position, other atoms keep
                # their slots
                _seq = list(ctx.get("path") or ctx["chain"])
                def _step_pos(atom):
                    _toks = [t for t in re.findall(
                        r"[a-z]+", atom[2].lower())
                        if t in _seq]
                    return min((_seq.index(t) for t in _toks[:2]),
                               default=len(_seq))
                _steps = sorted(
                    (at for at in _chosen_atoms
                     if at[3] == "step"), key=_step_pos)
                _it = iter(_steps)
                _chosen_atoms = [
                    next(_it) if at[3] == "step" else at
                    for at in _chosen_atoms]
        else:
            # no provenance slots (gap fallback, other
            # methods): headline by salience, remaining
            # clauses fatigue-tilted the same way
            _chosen_atoms = ranked[:1]
            _rest = list(enumerate(ranked[1:], start=1))
            while len(_chosen_atoms) < budget and _rest:
                _pick = max(
                    _rest,
                    key=lambda ia: -_rank(ia[1])
                    - _fatigue_penalty(ia[1]))
                _rest.remove(_pick)
                _chosen_atoms.append(_pick[1])
        ctx["_chosen_kinds"] = [kind for _s, _p, _t, kind
                                in _chosen_atoms]
        self._recent_atom_kinds = (
            self._recent_atom_kinds
            + ctx["_chosen_kinds"])[-120:]
        self._recent_atom_skeletons = (
            self._recent_atom_skeletons
            + [self._atom_skeleton(t)
               for _s, _p, t, _k in _chosen_atoms])[-300:]
        chosen = [(pol, text, False)
                  for _sal, pol, text, _kind in _chosen_atoms]
        body = " ".join(t for _p, t, _q in chosen).lower()
        if len(chosen) > 2 and any(
                e.lower() not in body
                for e in (ctx["a"], ctx["b"])):
            # the endpoint fact will take the third slot;
            # five clauses is a report, not a thought
            chosen.pop()
            body = " ".join(t for _p, t, _q in chosen).lower()
        for endpoint in (ctx["a"], ctx["b"]):
            if endpoint.lower() not in body:
                # name the missing endpoint with its own fact:
                # the route step touching it when there is one,
                # else its field/visit state -- not a filler
                edges = ctx["facts"]["edges"]
                touching = [(i, e) for i, e in enumerate(edges)
                            if endpoint in (e[0], e[1])]
                if touching:
                    i, e = touching[-1]
                    chosen.append((0, self._edge_clause(
                        ctx["facts"], e, i, len(edges)), False))
                else:
                    st = ctx["facts"]["nodes"].get(endpoint) or {}
                    field = ctx["facts"]["fields"].get(
                        endpoint, "general")
                    visits = st.get("visits") or 0
                    deg = (ctx["facts"].get("degrees") or {}
                           ).get(endpoint) or 0
                    if deg >= 10:
                        _other = ctx["b"] if endpoint == ctx["a"] else ctx["a"]
                        _odeg = (ctx["facts"].get("degrees")
                                 or {}).get(_other) or 0
                        if _odeg and deg >= 3 * _odeg:
                            note = (f"{endpoint} {agree(endpoint, 'reaches')} "
                                    f"{deg} neighbours in {field}, "
                                    f"over three times "
                                    f"{possessive(_other)} {_odeg}")
                        elif visits >= 10:
                            note = (f"{endpoint} in {field} "
                                    f"joins {deg} neighbours "
                                    f"across "
                                    f"{count_noun(visits, 'visit')}")
                        else:
                            note = (f"{deg} neighbours hang "
                                    f"off {endpoint} in "
                                    f"{field}, {possessive(_other)} "
                                    f"{_odeg} at the far end")
                    elif visits:
                        note = (f"{endpoint} {agree(endpoint, 'sits')} "
                                f"in {field} with "
                                f"{count_noun(visits, 'visit')} "
                                f"behind {'them' if is_plural(endpoint) else 'it'}")
                    else:
                        note = (f"{endpoint} {agree(endpoint, 'sits')} in {field}, "
                                f"unvisited")
                    chosen.append((0, note, False))
                body += " " + endpoint.lower()
        _final = self._final_move(ctx)
        _body_toks = set(re.findall(
            r"[a-z]+",
            (" ".join(t for _p, t, _q in chosen)
             + " " + _final[1]).lower()))
        _missing = [w for w in dict.fromkeys(ctx["chain"])
                    if not set(re.findall(
                        r"[a-z]+", str(w).lower()))
                    <= _body_toks]
        if _missing:
            chosen.append((0, self._missing_chain_clause(
                list(ctx["chain"]), _missing), False))
        chosen.append(_final)
        return self._join_clauses(chosen)

    def compose_gap(self, chain, form="question", silent=False,
                    episode=None, material=(), neighbour_rows=(),
                    coherence=None, groundedness=None,
                    allow=(), avoid=(), method=None, need=None):
        """Fallback/silent thought composed from the gap's own
        specifics: the fresh material near the chain and how
        it is actually attached (episode companion vs graph
        neighbour, weight, lived/read, field), what is
        missing between the endpoints (scanned neighbourhoods,
        shared words, closest route), and the chain's shape.
        Used by mind.tick when a grounded thought repeats or
        nothing grounded exists -- the honest low form is
        built from the search, not from a canned sentence."""
        chain = [w for w in chain if w]
        a, b = chain[0], chain[-1]
        mid = chain[1] if len(chain) > 1 else a
        # closest route + neighbourhood overlap: the search
        # specifics an honest silent thought must name
        from commonsense import graph_path as _gp
        try:
            closest, _strength = _gp(self.store, a, b)
        except Exception:
            closest = None
        if closest and (len(closest) < 2
                        or any(self._is_name_word(w, allow)
                               for w in closest[1:-1])):
            closest = None
        nb_a = {r["name"]: r for r in neighbour_rows
                if r.get("near") == a}
        nb_b = {r["name"]: r for r in neighbour_rows
                if r.get("near") == b}
        if not nb_a and not nb_b:
            for w, sink in ((a, nb_a), (b, nb_b)):
                try:
                    for r in self.store.neighbours(w, limit=12):
                        if not self._is_name_word(r["name"], allow):
                            sink[r["name"]] = r
                except Exception:
                    pass
        common = [w for w in nb_a if w in nb_b
                  and w not in chain]
        common.sort(key=lambda w: -(nb_a[w].get("weight") or 0)
                    - (nb_b[w].get("weight") or 0))
        path = closest if (closest and not silent) else None
        facts = self._facts(chain, path)
        material = [w for w in material if w not in chain]
        x = material[0] if material else (
            common[0] if common else mid)
        y = material[1] if len(material) > 1 else (
            common[1] if len(common) > 1 else x)
        extra = []
        ep_words = []
        gist = ""
        if episode:
            gist = episode_gist(episode)
            if gist and self._gist_name_words(gist, allow):
                gist = ""
            ep_words = [w for w in self._clean_chain(
                            episode.get("words") or [], allow)
                        if w not in chain]
        material_attach = None
        if x in ep_words:
            material_attach = "episode"
        if x in ep_words and gist:
            others = [w for w in ep_words if w != x][:2]
            overlap = [w for w in chain if w in ep_words]
            text = self._episode_atom_text(
                gist, x, others, overlap)
            extra.append((0.84 + 0.05 * len(others)
                          + 0.03 * len(overlap), 1, text,
                          "episode"))
        elif x in nb_a or x in nb_b:
            near = a if x in nb_a else b
            far = b if near == a else a
            row = (nb_a.get(x) or nb_b.get(x) or {})
            wgt = row.get("weight") or 0.0
            lived = bool(row.get("lived"))
            fx = (self.store.node(x) or {}).get("field") or "general"
            fnear = facts["fields"].get(near, "general")
            novelty = row.get("novelty")
            support = row.get("support") or 0
            visits = row.get("visits") or 0
            try:
                deg_x = (self.store.degrees([x]) or {}).get(x) or 0
            except Exception:
                deg_x = 0
            fat_x = self._fatigue(x)
            # every dimension of the attachment is scored by
            # its deviation from neutral; the strongest names
            # the core, rivals within reach ride as
            # qualifiers in salience order. A field-crossing
            # firm lived hub and a same-field thin read leaf
            # therefore compose different clauses, and the
            # same pair re-weighted composes a different one.
            dims = []
            if fx != fnear:
                dims.append((0.72, "field"))
            if wgt < 0.05:
                dims.append((0.9, "nearzero"))
            elif wgt < 0.2:
                dims.append((0.74, "thin"))
            elif wgt >= 2.2:
                dims.append((0.86, "saturated"))
            elif wgt >= 1.4:
                dims.append((0.7, "firm"))
            elif wgt >= 1.0:
                dims.append((0.52, "past-even"))
            if not lived:
                dims.append((0.68, "read"))
            if novelty is not None and novelty >= 0.7:
                dims.append((0.5 + novelty / 2, "novel"))
            elif novelty is not None and novelty < 0.3 and lived:
                dims.append((0.56, "settled"))
            if support >= 3:
                dims.append((0.5 + 0.05 * min(8, support),
                             "support"))
            if visits >= 8:
                dims.append((0.48 + 0.01 * min(30, visits),
                             "visits"))
            elif visits == 0 and lived:
                dims.append((0.6, "unvisited"))
            if deg_x >= 14:
                dims.append((0.52 + 0.01 * min(24, deg_x), "hub"))
            elif 0 < deg_x <= 2:
                dims.append((0.58, "leaf"))
            if fat_x >= 5:
                dims.append((0.36 + 0.04 * min(5, fat_x), "fatigue"))
            dims.sort(key=lambda d: -d[0])
            lead = dims[0][1] if dims else "met"
            side = "at the start" if near == a else "at the end"
            if lead == "field":
                # the crossing core carries the material's
                # degree geometry: a leaf crossing, a hub
                # crossing and a mid-degree crossing are
                # different scenes, not one frame
                if 0 < deg_x <= 2:
                    core = (f"{x} ({fx}, "
                            f"{count_noun(deg_x, 'neighbour')}) "
                            f"beside {near} ({fnear}) "
                            f"at {wgt:.2f}")
                elif deg_x >= 8:
                    core = (f"{x} ({fx}) beside {near} "
                            f"({fnear}) at {wgt:.2f}, "
                            f"{deg_x} neighbours behind {x}")
                elif support >= 2:
                    core = (f"{x} ({fx}, support {support}) "
                            f"beside {near} ({fnear}) "
                            f"at {wgt:.2f}")
                else:
                    core = (f"{x} ({fx}) beside {near} "
                            f"({fnear}) at {wgt:.2f}")
            elif lead == "nearzero":
                core = (f"{x} barely touches {near} "
                        f"at only {wgt:.2f}")
            elif lead in ("firm", "saturated"):
                core = f"the {x}--{near} step is firm at {wgt:.2f}"
            elif lead == "read":
                core = (f"{x} {agree(x, 'is')} read beside {near} "
                        f"at {wgt:.2f}, never lived")
            elif lead == "novel":
                core = (f"{x} (novelty {novelty:.2f}) beside "
                        f"{near} at {wgt:.2f}")
            elif lead == "support":
                core = (f"{x}--{near} at {wgt:.2f}, "
                        f"support {support}")
            elif lead == "visits":
                core = (f"{x}--{near} at {wgt:.2f}, "
                        f"{visits} visits behind {x}")
            elif lead == "unvisited":
                core = (f"{x} (unvisited) beside {near} "
                        f"at {wgt:.2f}")
            elif lead == "hub":
                try:
                    _deg_near = (self.store.degrees([near])
                                 or {}).get(near) or 0
                except Exception:
                    _deg_near = 0
                if _deg_near and deg_x >= 3 * _deg_near:
                    core = (f"{x} {agree(x, 'reaches')} {deg_x} "
                            f"neighbours against "
                            f"{possessive(near)} {_deg_near}, "
                            f"the step between them {wgt:.2f} "
                            f"({'lived' if lived else 'read-only'})")
                elif fx != fnear:
                    core = (f"{deg_x} neighbours in {fx} "
                            f"behind {x}, crossing to {near} "
                            f"in {fnear} at {wgt:.2f}")
                elif wgt < 0.35:
                    core = (f"{x} {agree(x, 'joins')} {deg_x} "
                            f"neighbours yet touches {near} "
                            f"at only {wgt:.2f}")
                else:
                    core = (f"beside {near} at {wgt:.2f}, {x} "
                            f"{agree(x, 'carries')} {deg_x} "
                            f"neighbours in {fx}")
            elif lead == "leaf":
                if support >= 1:
                    core = (f"{x}, "
                            f"{count_noun(deg_x, 'neighbour')} "
                            f"and support {support}, beside "
                            f"{near} at {wgt:.2f}")
                elif visits >= 1:
                    core = (f"{x} beside {near} at "
                            f"{wgt:.2f}, "
                            f"{count_noun(visits, 'visit')} "
                            f"behind a leaf of {deg_x}")
                else:
                    core = (f"{x} (nearly a leaf, "
                            f"{count_noun(deg_x, 'neighbour')}) "
                            f"beside {near} at {wgt:.2f}")
            elif lead == "fatigue":
                core = (f"{x} returns beside {near} "
                        f"at {wgt:.2f}")
            elif lead == "settled":
                core = f"{x}--{near} ({wgt:.2f}, settled)"
            elif lead == "thin":
                core = (f"the {x}--{near} step is thin "
                        f"at {wgt:.2f}")
            else:
                core = f"{x} and {near} have met at {wgt:.2f}"
            quals = []
            for score, dim in dims[1:]:
                if score < max(0.5, dims[0][0] - 0.3):
                    continue
                if dim == "field":
                    quals.append(f"{fx} against {fnear}")
                elif dim == "read":
                    quals.append("read-only")
                elif dim == "novel":
                    quals.append(f"novelty {novelty:.2f}")
                elif dim == "settled":
                    quals.append("settled")
                elif dim == "support":
                    quals.append("lived support behind it")
                elif dim == "visits":
                    quals.append("often visited")
                elif dim == "unvisited":
                    quals.append("unvisited")
                elif dim == "hub":
                    quals.append("wide company behind it")
                elif dim == "leaf":
                    # exact degree, and whether visits or
                    # support stand behind the leaf
                    if support >= 1:
                        quals.append("a leaf with lived "
                                     "support behind it")
                    elif visits >= 1:
                        quals.append("a visited leaf")
                    else:
                        quals.append("nearly a leaf")
                elif dim == "fatigue":
                    quals.append(f"returning {fat_x} times")
                elif dim in ("firm", "saturated", "past-even"):
                    quals.append("firm" if dim != "past-even"
                                 else "past even")
                elif dim in ("thin", "nearzero"):
                    quals.append("thin")
            if lived and lead != "read" and "read-only" not in quals:
                # lived is stated when it is not already the
                # core's implication and a qualifier slot is
                # free; a bare met-core always states it
                if lead in ("met", "field", "novel", "unvisited") \
                        or len(quals) < 2:
                    # lived mix in its own terms: support
                    # count, visit count, or a single lived
                    # step with neither behind it
                    if support >= 2:
                        quals.append(
                            f"lived with support {support}")
                    elif visits >= 3:
                        quals.append(
                            f"lived through "
                            f"{count_noun(visits, 'visit')}")
                    elif support == 1:
                        quals.append("lived once")
                    elif visits >= 1:
                        quals.append(
                            f"lived, "
                            f"{count_noun(visits, 'visit')}")
                    else:
                        quals.append("lived")
            if near == b and len(chain) > 2:
                quals.append(side)
            attach_core = core + (", " + quals[0]
                                  if quals else "")
            sal = 0.66 + 0.3 * (dims[0][0] if dims else 0.4)
            extra.append((sal, 1, attach_core, "extra"))
            # is the material attached to the far endpoint?
            try:
                far_edge = self.store.edge_weight(x, far) \
                    or self.store.edge_weight(far, x)
            except Exception:
                far_edge = None
            material_attach = ("none" if not far_edge else
                               "lived" if far_edge.get("lived")
                               else "read")
            if not far_edge:
                deg = deg_x or None
                ffar = (self.store.node(far) or {}).get(
                    "field") or "general"
                try:
                    deg_far = (self.store.degrees([far])
                               or {}).get(far) or 0
                except Exception:
                    deg_far = 0
                # absence composed from its geometry: the
                # material's degree band, the far end's
                # degree, shared neighbours between the
                # endpoints, and how firmly/lived the near
                # step holds -- a leaf beside a firm lived
                # step and a hub after a wide shared scan
                # are different absences
                if x == far:
                    attach = (f"the chain returns to {x} "
                              f"itself, "
                              f"{count_noun(deg or 0, 'neighbour')} "
                              f"and no second step to {near}")
                    sal2 = 0.8
                elif ffar != fx and deg and deg >= 8:
                    if common:
                        attach = (f"{count_noun(len(common), 'shared neighbour')} "
                                  f"join {a} and {b}, yet no step "
                                  f"runs from {x} in {fx} "
                                  f"({deg} neighbours) to {far} "
                                  f"in {ffar}")
                    elif deg_far >= 8:
                        attach = (f"{x} ({fx}, {deg} neighbours) "
                                  f"and {far} ({ffar}, "
                                  f"{deg_far}) face each other "
                                  f"with no step between them")
                    else:
                        attach = (f"of {possessive(x)} {deg} "
                                  f"neighbours in {fx}, not one "
                                  f"steps across to {far} "
                                  f"in {ffar}")
                    sal2 = 0.86
                elif ffar != fx and deg and deg <= 2:
                    attach = (f"{x} ({fx}) is a leaf of "
                              f"{deg} beside {near}; no step "
                              f"crosses to {far} ({ffar})")
                    sal2 = 0.8
                elif ffar != fx and wgt >= 1.0:
                    attach = (f"{x} holds {near} at "
                              f"{wgt:.2f} in {fx}, yet no "
                              f"step crosses to {far} "
                              f"({ffar})")
                    sal2 = 0.8
                elif ffar != fx:
                    attach = (f"{far} ({ffar}) has no step "
                              f"to {x} ({fx})"
                              + (f", read beside {near} at "
                                 f"{wgt:.2f}" if not lived
                                 else f", lived beside {near} "
                                      f"at {wgt:.2f}"))
                    sal2 = 0.8
                elif deg and deg >= 8:
                    if common:
                        attach = (f"though "
                                  f"{count_noun(len(common), 'shared neighbour')} "
                                  f"join {a} and {b}, {far} "
                                  f"stands outside "
                                  f"{possessive(x)} {deg} "
                                  f"neighbours")
                    elif wgt >= 1.0:
                        attach = (f"{x} holds {near} at "
                                  f"{wgt:.2f} and spreads to "
                                  f"{deg} neighbours, {far} "
                                  f"not among them")
                    else:
                        attach = (f"{far} is outside the {deg} "
                                  f"neighbours {x} {agree(x, 'has')}, "
                                  f"beside {near} at {wgt:.2f}")
                    sal2 = 0.82
                elif deg == 1:
                    attach = (f"{far} is outside the one "
                              f"neighbour {x} has, beside "
                              f"{near} at {wgt:.2f}")
                    sal2 = 0.74
                elif deg == 2 and lived:
                    attach = (f"{possessive(x)} two "
                              f"neighbours, lived beside "
                              f"{near}, do not include {far}")
                    sal2 = 0.76
                elif deg and deg_far >= 8:
                    attach = (f"{far} {agree(far, 'carries')} "
                              f"{deg_far} neighbours and "
                              f"none steps to {x} "
                              f"({count_noun(deg, 'neighbour')})")
                    sal2 = 0.78
                elif deg and common:
                    attach = (f"{count_noun(len(common), 'shared neighbour')} "
                              f"join {a} and {b}, yet {far} "
                              f"is not among "
                              f"{possessive(x)} {deg}")
                    sal2 = 0.77
                elif deg and wgt >= 1.0:
                    attach = (f"{x} holds {near} firmly at "
                              f"{wgt:.2f} and still does "
                              f"not reach {far} among its "
                              f"{deg} neighbours")
                    sal2 = 0.75
                elif deg and not lived:
                    attach = (f"{x} is read beside {near} "
                              f"at {wgt:.2f}; {far} is not "
                              f"among its {deg} neighbours")
                    sal2 = 0.74
                elif deg:
                    attach = (f"{far} {agree(far, 'is')} not among {possessive(x)} "
                              f"{deg} neighbours")
                    sal2 = 0.72 + 0.02 * deg
                else:
                    attach = f"{x} {agree(x, 'reaches')} {near} but not {far}"
                    sal2 = 0.76
                extra.append((sal2, -1, attach, "extra"))
            elif not far_edge.get("lived"):
                fw = far_edge.get("weight") or 0
                if fw >= 1.0:
                    attach = (f"{x}--{far} is firm at {fw:.2f} "
                              f"yet only read")
                elif fw < 0.2:
                    attach = (f"{x}--{far} is read-only and "
                              f"thin at {fw:.2f}")
                else:
                    attach = (f"{x}--{far} is read-only at "
                              f"{fw:.2f}")
                extra.append((0.68 + 0.2 * abs(fw - 0.8), -1,
                              attach, "extra"))
            else:
                fw = far_edge.get("weight") or 0
                if fw >= 1.0:
                    extra.append((0.7, 1,
                                  f"{x} also {agree(x, 'reaches')} {far} "
                                  f"firmly at {fw:.2f}, lived",
                                  "extra"))
                elif fw < 0.2:
                    extra.append((0.74, -1,
                                  f"{x} {agree(x, 'reaches')} {far} only "
                                  f"thinly, {fw:.2f} lived",
                                  "extra"))
        elif x != mid:
            fx = (self.store.node(x) or {}).get("field") or "general"
            try:
                deg_x = (self.store.degrees([x]) or {}).get(x) or 0
            except Exception:
                deg_x = 0
            fat_x = self._fatigue(x)
            if deg_x >= 14:
                _degs_ab = facts.get("degrees") or {}
                _dab = max(_degs_ab.get(a) or 0,
                           _degs_ab.get(b) or 0)
                if _dab and deg_x >= 2 * _dab:
                    text = (f"{x} in {fx} {agree(x, 'reaches')} "
                            f"{deg_x} neighbours, twice the "
                            f"wider end of {a}--{b} at {_dab}, "
                            f"and is the nearest fresh "
                            f"material to both")
                elif fat_x >= 2:
                    text = (f"{deg_x} neighbours behind {x} "
                            f"in {fx}, returning {fat_x} "
                            f"times near {a} and {b}")
                else:
                    text = (f"the nearest fresh material to "
                            f"{a} and {b} is {x} in {fx}, "
                            f"{deg_x} neighbours wide")
            elif fat_x >= 2:
                text = (f"{x} ({fx}) {agree(x, 'keeps')} returning near {a} "
                        f"and {b} ({fat_x} recent thoughts)")
            elif fx not in (facts["fields"].get(a),
                            facts["fields"].get(b)):
                text = (f"{x} ({fx}) {agree(x, 'is')} fresh material from "
                        f"outside both {a} and {b}")
            else:
                text = (f"{x} ({fx}) {agree(x, 'is')} the nearest fresh "
                        f"material to {a} and {b}")
            extra.append((0.74 + 0.01 * min(16, deg_x)
                          + 0.03 * min(4, fat_x), 0, text, "extra"))
        ctx = {"chain": chain, "path": path, "a": a, "b": b,
               "mid": mid, "form": form, "facts": facts,
               "weak": (facts["weakest"][1]
                        if facts["weakest"] else x),
               "alternative": y if y != x else (
                   common[0] if common else None),
               "material_word": x,
               "material_attach": material_attach,
               "material_field": (self.store.node(x) or {}).get(
                   "field") or "general",
               "material_degree": (self.store.degrees([x])
                                   or {}).get(x),
               "material_near": (a if x in nb_a else
                                 b if x in nb_b else None),
               "episode_other": x if x in ep_words else None,
               "coherence": coherence,
               "groundedness": groundedness,
               "search": {"neighbours_a": len(nb_a),
                          "neighbours_b": len(nb_b),
                          "common": common,
                          "closest_path": closest},
               "extra_atoms": extra, "gap": True,
               "method": method, "need": need,
               "avoid": set(avoid or ())}
        if silent:
            ctx["path"] = None
        # faithfulness, same trace rule as thought(): chain,
        # route, fields, the material/common neighbours the
        # search actually found and the quoted episode are
        # the only topics this text may name
        _allowed = trace_words(
            chain, path or [], closest or [],
            list(facts["fields"].values()), material, common,
            ep_words, gist, x, y)
        ctx["allowed"] = _allowed
        text = self._compose(ctx)
        _foreign = unfaithful_words(text, _allowed)
        if _foreign:
            ctx["avoid"] = set(ctx.get("avoid") or ()) \
                | set(_foreign)
            _retry = self._compose(ctx)
            if len(unfaithful_words(_retry, _allowed)) \
                    < len(_foreign):
                text = _retry
        # measurements leave as felt bands, not numbers
        return (verbalize_stats(text),
                verbalize_stats(self._consequence(ctx)))

    def compose_competition(self, thought, rival, cand_score,
                            rival_score, winner):
        """Belief competition composed from the two claims'
        actual overlap, score gap and quoted content: which
        concepts the rival shares, which it adds, how far
        apart the scores sit, and what weakens as a result."""
        chain = list(thought.get("chain") or [])
        rival_chain = list(rival.get("chain") or [])
        shared = [w for w in chain if w in rival_chain]
        rival_only = [w for w in rival_chain if w not in chain]
        gap = abs(rival_score - cand_score)
        conn = thought.get("connection") or chain[:1] + chain[-1:]

        def quote(text, n=110):
            text = " ".join(str(text or "").split())
            low = text.lower()
            if question_echo(text) or any(
                    s in low for s in ("committing before testing",
                                       "structural prior",
                                       "failure recipe")):
                bits = [str(rival.get("why") or "").strip()]
                bits += rival_chain[:3]
                return ", ".join(b for b in bits if b) \
                    or " and ".join(conn[:2])
            if len(text) <= n:
                return text
            cut = text[:n]
            for sep in (". ", "; ", ", "):
                if sep in cut:
                    return cut.rsplit(sep, 1)[0]
            return cut.rsplit(" ", 1)[0]

        rival_q = quote(rival.get("text", ""))
        overlap = (f"both claims pass through "
                   + ", ".join(shared)) if shared else \
            "the two claims share no chain word"
        extra = (f"; the older one also carries "
                 + ", ".join(rival_only[:3])) if rival_only else ""
        if winner == "rival":
            if gap >= 0.08:
                clauses = [
                    (1, f"'{rival_q}' stands at "
                        f"{rival_score:.2f}", False),
                    (-1, f"the new claim about "
                         f"{' and '.join(conn[:2])} reach "
                         f"only {cand_score:.2f}", False),
                    (0, overlap + extra, False),
                    (-1, f"a gap of {gap:.2f} weakens the "
                         f"new links until a deliberate test "
                         f"decides", False)]
            else:
                clauses = [
                    (1, f"'{quote(thought.get('text', ''))}'",
                     False),
                    (-1, f"'{rival_q}' sits at "
                         f"{rival_score:.2f} against "
                         f"{cand_score:.2f}", False),
                    (0, overlap + extra, False),
                    (0, f"{gap:.2f} apart is too close to "
                        f"settle; both stay standing until a "
                        f"test separates them", False)]
            contested = shared[0] if shared else (
                conn[0] if conn else "the link")
            consequence = (
                f"Test {contested} deliberately; whichever "
                f"claim survives at {max(cand_score, rival_score):.2f} "
                f"earns a directed edge.")
            return (verbalize_stats(
                        self._join_clauses(clauses)),
                    verbalize_stats(consequence))
        # candidate wins: a suffix clause for the thought,
        # composed from the rival's content and the gap
        weakened = " and ".join(
            f"{x}--{y}" for x, y in
            zip(rival_chain, rival_chain[1:])) or "its links"
        if gap >= 0.08:
            tail = (f"the older '{quote(rival.get('text', ''), 80)}' "
                    f"at {rival_score:.2f} loses to "
                    f"{cand_score:.2f} by {gap:.2f}, so "
                    f"{weakened} weaken")
        else:
            tail = (f"'{quote(rival.get('text', ''), 80)}' at "
                    f"{rival_score:.2f} is only {gap:.2f} "
                    f"behind {cand_score:.2f}; {weakened} "
                    f"stay under watch")
        return verbalize_stats(tail), None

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
        facts = self._facts(chain, path)
        weakest = facts["weakest"]
        weak = weakest[1] if weakest else mid
        directed = [d for d in self._directed(chain)
                    if not self._is_name_word(d.get("a"), _allow)
                    and not self._is_name_word(d.get("b"), _allow)]
        form = FORM_BY_METHOD.get(method, "question")
        if method in ("walk", "incubation", "wander"):
            form = {"seek": "question", "safety": "warning",
                    "play": "analogy", "care": "analogy",
                    "calm": "plan", "rage": "warning",
                    "grief": "question"}.get(need, "question")
        if need == "safety" and method == "blend":
            form = "warning"
        if need == "seek" and method == "recall":
            _ep0 = cand.get("episode") or {}
            form = "cause" if _gist_is_causal(statement_gist(
                _ep0.get("text"), _ep0.get("source"))) \
                else "question"
        evidence = self._evidence_for(cand, a, b, path)
        connection = [a, b]
        ctx = {"chain": chain, "path": path, "a": a, "b": b,
               "mid": mid, "form": form, "facts": facts,
               "weak": weak, "method": method, "need": need,
               "coherence": cand.get("coherence"),
               "groundedness": cand.get("groundedness"),
               "extra_atoms": []}
        # a rival explanation for the weakest step: a shared
        # neighbour of the endpoints, when one exists
        try:
            nb_a = {n["name"] for n in self._neighbours(a, 12)}
            nb_b = {n["name"] for n in self._neighbours(b, 12)}
            shared_nb = [w for w in nb_a & nb_b
                         if w not in chain
                         and not self._is_name_word(w, _allow)]
            if shared_nb:
                ctx["alternative"] = shared_nb[0]
                ctx["search"] = {"common": shared_nb}
        except Exception:
            pass
        # parallel relation for analogy: the same typed arrow
        # elsewhere on the chain's material
        if form == "analogy":
            for r in facts.get("relations") or []:
                if r.get("rel") in self._REL_VERB and \
                        r.get("a") in chain and \
                        r.get("b") not in chain and \
                        not self._is_name_word(r.get("b"), _allow):
                    ctx["parallel_relation"] = (
                        r["a"], r["rel"], r["b"])
                    break
        _recall_gist = ""
        if method == "recall" and cand.get("episode"):
            _recall_gist = episode_gist(cand["episode"])
            if self._gist_name_words(_recall_gist, _allow):
                _recall_gist = ""
        if method == "recall" and cand.get("episode") \
                and _recall_gist:
            e = cand["episode"]
            tag = cand.get("feeling_tag") or ""
            evidence = self._episode_evidence(e, a, b) \
                + (f" (feeling then: {tag})" if tag else "")
            others = [w for w in self._clean_chain(
                          e.get("words") or [], _allow)
                      if w not in (a, b)]
            other = others[0] if others else mid
            ctx["episode_other"] = other
            ctx["feeling_tag"] = tag or None
            overlap = [w for w in chain
                       if w in (e.get("words") or [])]
            ctx["episode_atom"] = (
                0.98, 1,
                self._episode_atom_text(
                    _recall_gist, other, others[1:3],
                    overlap, tag=tag or None))
            form = "question" if form == "question" else "cause"
            ctx["form"] = form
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
            ctx["form"] = form
            ctx["person"] = p
            ctx["episode_other"] = other
            # whichever of trust/affection deviates most from
            # neutral leads; the counts are the content
            stats = [(abs(trust - 0.5) + 0.2, 1 if trust >= 0.5 else -1,
                      f"{p['name']}'s trust sits at "
                      f"{trust:.2f} after {count_noun(inter, 'exchange')}"),
                     (abs(aff - 0.5),
                      1 if aff >= 0.5 else -1,
                      f"affection toward {p['name']} "
                      f"registers {aff:.2f}"
                      + (f", with {other} in our last "
                         f"shared moment" if ep_words else ""))]
            ctx["extra_atoms"] = [(0.7 + sal, pol, text)
                                  for sal, pol, text in stats]
            _pm = cand.get("person_model") or {}
            ctx["person_model"] = _pm
            _model_atoms = []
            for _entry in (_pm.get("wants") or [])[:1]:
                _ww = ", ".join(_entry["words"])
                _model_atoms.append((1.06, 1,
                    f"{p['name']} "
                    f"{agree(p['name'], _entry['verb'] if _entry['verb'].endswith('s') else _entry['verb'] + 's')} "
                    f"{'not ' if _entry.get('negated') else ''}"
                    f"{_ww} (episode "
                    f"#{_entry.get('episode_id')}), so {b} "
                    f"is read against that want"))
            for _entry in (_pm.get("beliefs") or [])[:1]:
                _bw = ", ".join(_entry["words"])
                _model_atoms.append((1.0, 0,
                    f"{p['name']} "
                    f"{agree(p['name'], _entry['verb'] if _entry['verb'].endswith('s') else _entry['verb'] + 's')} "
                    f"{_bw} "
                    f"(episode "
                    f"#{_entry.get('episode_id')}); {a} "
                    f"looks different from inside that "
                    f"belief"))
            _rec = _pm.get("recurring") or []
            if _rec:
                _model_atoms.append((0.92, 0,
                    f"{_rec[0]['word']} has lived beside "
                    f"{p['name']} in {_rec[0]['episodes']} "
                    f"episodes, more than any other word "
                    f"they share"))
            ctx["extra_atoms"] = _model_atoms + ctx["extra_atoms"]
            _prov = ", ".join(
                f"#{i}" for i in
                (_pm.get("provenance_episodes") or [])[:6])
            _want_txt = "; ".join(
                f"{e['verb']} {', '.join(e['words'])} "
                f"(episode #{e.get('episode_id')})"
                for e in (_pm.get("wants") or [])[:2])
            _belief_txt = "; ".join(
                f"{e['verb']} {', '.join(e['words'])} "
                f"(episode #{e.get('episode_id')})"
                for e in (_pm.get("beliefs") or [])[:2])
            evidence = (
                f"[person model: {p['name']}, episodes "
                f"{_prov or 'none'}] "
                + (f"wants: {_want_txt}; " if _want_txt else "")
                + (f"beliefs: {_belief_txt}; "
                   if _belief_txt else "")
                + f"trust {trust:.2f}, affection {aff:.2f} "
                  f"after {count_noun(inter, 'exchange')}; "
                  f"chain {a} -> {b} staged from the "
                  f"episodes above")
        elif method == "imagine":
            form = "plan"
            ctx["form"] = form
            need_name = cand.get("need") or need or "seek"
            sim = cand.get("simulation") or {}
            ctx["simulation"] = sim
            frags = sim.get("fragments") or []
            branch = sim.get("counterfactual")
            need_word = sim.get("need_word")
            ctx["need_word"] = need_word
            ep = cand.get("episode") or {}
            if frags:
                _fa = frags[0]
                _fb = frags[1] if len(frags) > 1 else None
                _wa = ", ".join(_fa.get("words") or [])
                _shared = sim.get("shared_words") or []
                if _fb and _shared:
                    _sim_text = (
                        f"a simulated scene, not a lived "
                        f"one: {_shared[0]} carries {_wa} "
                        f"from episode "
                        f"#{_fa.get('episode_id')} into "
                        f"{', '.join(_fb.get('words') or [])} "
                        f"from episode "
                        f"#{_fb.get('episode_id')}")
                elif _fb:
                    _sim_text = (
                        f"{_wa} from episode "
                        f"#{_fa.get('episode_id')} and "
                        f"{', '.join(_fb.get('words') or [])} "
                        f"from episode "
                        f"#{_fb.get('episode_id')} recombine "
                        f"into a simulated scene neither "
                        f"episode contained")
                elif sim.get("anchor"):
                    _sim_text = (
                        f"{sim['anchor']} anchors a "
                        f"simulated scene grown from episode "
                        f"#{_fa.get('episode_id')} ({_wa}), "
                        f"not a memory of that episode")
                else:
                    _sim_text = (
                        f"a simulated scene grows from "
                        f"episode #{_fa.get('episode_id')} "
                        f"({_wa}); it is imagined, not "
                        f"remembered")
                ctx["episode_atom"] = (0.98, 1, _sim_text)
                if branch:
                    _bw = branch.get("weight") or 0
                    if _bw >= 1.0:
                        _btext = (
                            f"{branch['word']} branches "
                            f"firmly off {branch['from']} at "
                            f"{_bw:.2f}, a step neither "
                            f"fragment episode took")
                    elif branch.get("lived_edge"):
                        _btext = (
                            f"the counterfactual step is "
                            f"{branch['from']} to "
                            f"{branch['word']} at {_bw:.2f}, "
                            f"lived elsewhere but absent "
                            f"from both fragments")
                    else:
                        _btext = (
                            f"{branch['word']} hangs off "
                            f"{branch['from']} at only "
                            f"{_bw:.2f} read-only, the "
                            f"scene's one un-lived step")
                    ctx["extra_atoms"].append((0.94, 0, _btext))
                if need_word:
                    ctx["extra_atoms"].append((0.82, 0,
                        f"{need_word} carries the "
                        f"{need_name} pull that steered "
                        f"this simulation"))
                _frag_ev = "; ".join(
                    f"episode #{f.get('episode_id')} via "
                    f"{f.get('source')} "
                    f"({', '.join(f.get('words') or [])})"
                    for f in frags)
                evidence = (
                    f"[simulated, not lived] fragments: "
                    f"{_frag_ev}; need {need_name} via "
                    f"{need_word}; "
                    + (f"counterfactual branch "
                       f"{branch['word']} beside "
                       f"{branch['from']} at "
                       f"{branch.get('weight') or 0:.2f}, "
                       f"absent from fragment episodes; "
                       if branch else
                       "no counterfactual branch found; ")
                    + f"chain {a} -> {b}")
            else:
                ep_other = [w for w in self._clean_chain(
                                ep.get("words") or [], _allow)
                            if w not in chain]
                if ep and ep_other:
                    gist = episode_gist(ep)
                    if gist and not self._gist_name_words(
                            gist, _allow):
                        g = self._sentence(gist, 100)
                        g = g[0].lower() + g[1:] if g else g
                        ctx["episode_atom"] = (
                            0.9, 1,
                            f"'{g}' {agree(ep_other[0], 'lends')} "
                            f"{ep_other[0]} to this scene")
                evidence = (
                    f"[simulated, not lived] no lived "
                    f"fragment yet; need {need_name}; "
                    f"chain {a} -> {b}")
        elif cand.get("skeleton"):
            sk = cand["skeleton"]
            src = str(sk.get("structure_source") or "")
            ctx["skeleton"] = sk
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
                    ctx["form"] = form
                    tag = ("lived" if lived_causes else "book")
                    evidence = (f"[{tag} failure evidence: "
                                f"{worst.get('source')}] "
                                f"{self._sentence(worst.get('evidence'), 150)} "
                                f"-- {a} and {b} are its ends")
                    label = self._sentence(worst.get("label"), 90)
                    ev_gist = self._sentence(
                        worst.get("evidence"), 110)
                    ctx["failure_label"] = label
                    ctx["failure_removal"] = worst.get("removal") \
                        or sk.get("first_step")
                    # the failure's own wording leads, its
                    # source decides the second atom
                    ctx["extra_atoms"].append((
                        0.99, -1,
                        f"{ev_gist[0].lower() + ev_gist[1:]}"
                        if ev_gist else label))
                    ctx["extra_atoms"].append((
                        0.9, -1,
                        f"{label} {agree(label, 'stands')} between {a} and {b} "
                        f"({worst.get('source')})"))
                else:
                    form = "question"
                    ctx["form"] = form
                    evidence = (self._path_evidence(a, b, path)
                                + "; no lived failure evidence yet, "
                                  "structural prior only")
                    ctx["extra_atoms"].append((
                        0.88, -1,
                        f"no failure on the {a}--{b} route "
                        f"is remembered; "
                        f"{len(causes)} candidate causes, "
                        f"none grounded"))
            else:
                core = self._sentence(sk.get("core_concept"), 150)
                why = self._sentence(sk.get("why_it_works"), 150)
                who = str(sk.get("who_it_serves") or "").strip()
                if core:
                    core_text = core[0].lower() + core[1:]
                    if who and who.lower() not in core.lower():
                        core_text += f", for {who}"
                    ctx["extra_atoms"].append(
                        (0.97, 1, core_text))
                if why and not any(p in why.lower()
                                   for p in _BOILERPLATE):
                    ctx["extra_atoms"].append(
                        (0.8, 1, why[0].lower() + why[1:]))
                if src == "relation":
                    rels = [r for r in facts.get("relations") or []
                            if r.get("rel") in self._REL_VERB]
                    if rels:
                        r = rels[0]
                        ctx["extra_atoms"].append((
                            0.86, 1,
                            f"the arrow {r['a']} "
                            f"{agree(r['a'], self._REL_VERB[r['rel']])} "
                            f"{r['b']} is what this borrows"))
                if src:
                    evidence = (self._evidence_for(cand, a, b, path)
                                + f" (skeleton structure: {src})")
        elif form == "cause" or directed:
            if directed:
                d = directed[0]
                form = "cause"
                ctx["form"] = form
                ctx["directed"] = d
                connection = [d["a"], d["b"]]
                evidence = (f"[lived intervention edge] {d['a']} => "
                            f"{d['b']} (weight {d.get('weight')}, "
                            f"deliberate action before outcome)")
                ctx["extra_atoms"].append((
                    0.99, 1,
                    f"doing {d['a']} deliberately came "
                    f"before {d['b']} followed"))
            else:
                form = "question"
                ctx["form"] = form
        # evidence drives form: a directed/causal arrow, an
        # opposition, a similarity/crossing or a bare gap
        # outranks the method/need default gathered above.
        # Social (person trust) and grounded-failure inversion
        # already carry their own evidence form and keep it.
        if method != "social" and not (
                method == "inversion"
                and ctx.get("failure_label")):
            _ef = evidence_form(facts, path, directed,
                                method, need)
            # strength order: a directed intervention is
            # lived proof and outranks plan/analogy defaults;
            # a typed causal/similarity arrow only replaces a
            # question default (the gap it answers), never a
            # warning/analogy/plan the method+need already
            # earned, and never an inversion's failure search
            _override = bool(_ef and _ef != form and (
                directed
                or (_ef == "warning"
                    and form in ("question", "analogy", "plan"))
                or (form == "question"
                    and method != "inversion")))
            if _override and not (
                    form == "warning" and _ef != "warning"
                    and not directed):
                form = _ef
                ctx["form"] = form
            for _r in facts.get("relations") or []:
                if form in ("cause", "warning") \
                        and _r.get("rel") in (
                        "cause", "requires", "entails",
                        "causes-desire"):
                    ctx.setdefault("causal_relation", _r)
                if form == "warning" and _r.get("rel") in (
                        "opposite", "blocked-by"):
                    ctx.setdefault("opposition_relation", _r)
            if directed and form == "cause" \
                    and not ctx.get("directed"):
                d = directed[0]
                ctx["directed"] = d
                connection = [d["a"], d["b"]]
                evidence = (f"[lived intervention edge] "
                            f"{d['a']} => {d['b']} (weight "
                            f"{d.get('weight')}, deliberate "
                            f"action before outcome)")
                ctx["extra_atoms"].append((
                    0.99, 1,
                    f"doing {d['a']} deliberately came "
                    f"before {d['b']} followed"))
        # faithfulness: the allowed vocabulary is this
        # thought's own evidence -- chain/path and their
        # fields, relation/directed endpoints, the quoted
        # episode's words, the person, the searched
        # alternative/material neighbour, the feeling tag,
        # grounded failure evidence. Borrowed atoms (a
        # skeleton core/why naming another topic) whose
        # content nouns do not trace there are dropped
        # before composition, not quoted and excused after.
        _ep = cand.get("episode") or {}
        _allowed = trace_words(
            chain, path or [], list(facts["fields"].values()),
            [r.get("a") for r in facts.get("relations") or []],
            [r.get("b") for r in facts.get("relations") or []],
            [d.get("a") for d in directed],
            [d.get("b") for d in directed],
            _ep.get("words") or [],
            episode_gist(_ep),
            (cand.get("person") or {}).get("name"),
            ctx.get("alternative"), ctx.get("material_word"),
            ctx.get("episode_other"), ctx.get("feeling_tag"),
            ctx.get("need_word"), ctx.get("failure_label"),
            # the driving need is measured state, like the
            # feeling tag: a thought serving care may name
            # care even when its chain reached the person
            # through promises and friends instead
            need, NEED_WORDS.get(need or "", []),
            ctx.get("failure_removal"),
            [w for f in (ctx.get("simulation") or {}).get(
                "fragments") or [] for w in f.get("words") or []],
            [f.get("gist") for f in (ctx.get("simulation")
                                     or {}).get("fragments")
             or []],
            ((ctx.get("simulation") or {}).get(
                "counterfactual") or {}).get("word"),
            ((ctx.get("simulation") or {}).get(
                "counterfactual") or {}).get("from"),
            [w for e in (ctx.get("person_model") or {}).get(
                "wants") or [] for w in e.get("words") or []],
            [w for e in (ctx.get("person_model") or {}).get(
                "beliefs") or [] for w in e.get("words") or []],
            [r.get("word") for r in (ctx.get("person_model")
                                     or {}).get("recurring")
             or []],
            (ctx.get("parallel_relation") or [None, None,
                                              None])[2],
            evidence)
        ctx["allowed"] = _allowed
        ctx["extra_atoms"] = [
            atom for atom in ctx.get("extra_atoms") or []
            if not unfaithful_words(atom[2], _allowed)]
        text = self._compose(ctx)
        _foreign = unfaithful_words(text, _allowed)
        if _foreign:
            # recompose steering away from the foreign
            # material; whatever still cannot trace is
            # annotated below and the emit gate refuses it
            ctx["avoid"] = set(ctx.get("avoid") or ()) \
                | set(_foreign)
            _retry = self._compose(ctx)
            if len(unfaithful_words(_retry, _allowed)) \
                    < len(_foreign):
                text = _retry
                _foreign = unfaithful_words(text, _allowed)
        consequence = self._consequence(ctx)
        if unfaithful_words(consequence, _allowed):
            consequence = (
                f"Watch {b} the next time {a} "
                f"{agree(a, 'is')} present; {weak} at "
                f"{(facts['weakest'][2] if facts['weakest'] else 0.0):.2f} "
                f"is where the claim will show itself.")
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
        text = verbalize_stats(text)
        consequence = verbalize_stats(consequence)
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
                "unfaithful": _foreign,
                "simulation": cand.get("simulation"),
                "person_model": cand.get("person_model"),
                "sanity_flags": sanity(text)}
