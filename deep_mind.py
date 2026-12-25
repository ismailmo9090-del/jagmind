"""Deep inner state: the mind thinks, the agent verbalizes.

Structural, no LLM: problem decomposition from task syntax +
constraints + need lexicon; memories scored by activation overlap;
associations carry relation type and evidence path; idea skeletons
transfer a remote associate's relation structure onto the task's
constraints (bisociation), invert named failure causes, and relax a
named constraint. Every claim cites its evidence (path, relation,
episode) so the agent can see WHY, not just four words.
"""
import re, time
from meaning import (is_junk, is_grounded, is_concept, same_variant,
                     is_name_only, SEED_FIELDS, SEED_WORDS, SEED_ACTS,
                     REQUEST_SOURCES, REL_SPECIFICITY, VAGUE_RELS,
                     FIELD_LEXICON)

# generic human-need lexicon: abstract need words only. Domain
# nouns (shop/farm/customers/exam) were removed: they made every
# business/farm task "security" and every exam task "safety"
# regardless of what the person actually needed. A need is now
# claimed only on abstract evidence, else "uncertain".
NEED_WORDS = {
    "security": "earn income budget cost price rent save debt loan "
                "afford broke salary wages",
    "safety": "fear scared afraid anxiety risk danger safe pain "
              "illness hurt falling",
    "competence": "learn skill practice improve understand teach "
                  "remember focus forget blank",
    "belonging": "friends lonely together trust welcome regulars "
                 "community talk conversation",
    "autonomy": "independent own control choice freedom trapped",
    "recognition": "known famous respect noticed reputation ignored",
    "care": "care child family support heal comfort grandmother "
            "grandfather mother father daughter son",
}
NEED_OF = {w: n for n, ws in NEED_WORDS.items() for w in ws.split()}
VERBS = set("get make stop start increase reduce improve earn grow "
            "prevent avoid build create find keep bring attract help reach "
            "prepare plan handle deal fix solve protect save pass score "
            "calm relax cope recover survive want need only sell buy "
            "show send pay teach write use check compare deliver "
            "order share upload download visit join post".split())
ADJ = set("small empty little big new more less daily free low high "
          "regular warm cold first last same other".split())

def _clip(s, n):
    """Whole-clause clip: quoted gists/mechanisms must never be
    severed mid-clause ("...stretch the") or end in ellipsis."""
    from generation import whole_clause
    return whole_clause(s, n)

def constraint_phrases(task):
    """Stated constraints, specific patterns first. "low budget"
    was missed (only "budget 500"/"low cost" matched), so the mind
    reported "none stated" for a task that stated its budget --
    and budget then seeded activation at full domain weight."""
    low = task.lower()
    constraints, spans = [], []
    # an amount needs a digit: "small budget, what..." matched
    # "budget," as a stated amount live; amount outranks the
    # qualifier phrase it overlaps ("small budget 500")
    # Access/audience walls define the task as surely as money:
    # "blind students, offline only" and "shy quiet child" were
    # extracted as no wall at all, so skeletons answered a
    # sighted, online, confident audience that was never asked
    # for. Coordinated negations are one wall stated whole:
    # the two-word cap truncated "without buying new books" to
    # "without buying new" and "without discounts and paid ads"
    # lost its second means. Number-word durations ("thirty
    # minutes a week", "in two weeks") bind like digit ones.
    _num = (r"(?:\d+|one|two|three|four|five|six|seven|eight|"
            r"nine|ten|fifteen|twenty|thirty|forty|fifty|sixty|"
            r"ninety|hundred)")
    for pat in (r"budget\s*(?:of\s*)?\d[\d,]*",
                r"(?:almost\s+no|no|low|small|tight|limited|little|"
                r"minimal|less|zero)\s+(?:daily\s+)?(?:budget|cost|"
                r"money|effort|time|rent|capital|investment)",
                r"\d[\d,]*\s*(?:rupees|rs|inr|\$)",
                r"\b(?:tomorrow|tonight|today|this week|this month)\b",
                r"\b(?:within|in)\s+" + _num +
                r"\s+(?:minutes?|hours?)\s+(?:a|per|each)\s+"
                r"(?:day|week|month)\b",
                r"\b(?:within|in)\s+" + _num +
                r"\s+(?:minutes?|hours?|days?|weeks?|months?)\b",
                r"\b" + _num +
                r"\s+(?:minutes?|hours?)\s+(?:a|per|each)\s+"
                r"(?:day|week|month)\b",
                r"\bdeadline\b",
                r"\b(?:costly|expensive|pricey|unaffordable|cheaply)\b",
                r"\b(?:uncertain|unreliable|unpredictable)\b",
                r"\b(?:difficult|too hard|very hard)\b",
                r"\boffline(?:\s+only)?\b",
                r"\b(?:blind|deaf|wheelchair|visually impaired|"
                r"hearing impaired)\b(?:\s+\w+)?",
                r"\b(?:shy|quiet|introverted|introvert|anxious|"
                r"nervous|elderly)"
                r"(?:\s+(?:shy|quiet|introverted|anxious|"
                r"nervous))?(?:\s+\w+)?",
                r"without\s+(?!(?:and|without)\b)\w+"
                r"(?:\s+(?!(?:and|without)\b)\w+){0,2}"
                r"(?:\s+and\s+(?:without\s+)?\w+"
                r"(?:\s+\w+){0,1})?",
                # inability / prohibition walls: "cannot
                # deliver", "can't offer discounts", "must
                # not use CCTV" stated no wall at all before,
                # so plans cheerfully delivered/discounted
                r"(?:cannot|can't|cant|can\s+not|unable\s+to|"
                r"must\s+not|not\s+allowed\s+to|never)"
                r"\s+\w+(?:\s+(?!(?:and|but|when|cannot|"
                r"can't|without)\b)\w+){0,2}",
                # audience aversion walls: "hates crowds and
                # loud noise", "sensitive to noise" define
                # the plan as surely as a budget
                r"(?:hates?|sensitive\s+to|allergic\s+to|"
                r"cannot\s+stand|can't\s+stand|"
                r"afraid\s+of\s+(?:crowds?|noise|dark|"
                r"loud\s+\w+))"
                r"\s+\w+(?:\s+(?:and\s+)?\w+){0,3}",
                r"\b(?:only|just)\s+(?:" + _num + r"|one|single)"
                r"\s+\w+(?:\s+\w+)?",
                r"\b(?:single|alone|solo|one)\s+"
                r"(?:staff|worker|mechanic|teacher|driver|"
                r"person|operator|hand)(?:\s+member)?\b",
                r"no\s+\w+(?:\s+\w+)?",
                r"\bsmall\b", r"\bempty\b", r"\bdaily\b", r"\bfree\b"):
        for m in re.finditer(pat, low):
            c = m.group(0).strip()
            # a wall phrase ends where the ask resumes: trim
            # trailing connectives/verbs the noun-phrase
            # patterns swallowed ("without discounts grow",
            # "blind and") -- the wall is what was stated,
            # not the clause after it
            _parts = c.split()
            while len(_parts) > 1 and (
                    _parts[-1] in ("and", "without", "in", "on",
                                   "for", "with", "the", "a",
                                   "when", "but", "so")
                    or (_parts[0] in ("without", "no",
                                       "cannot", "can't",
                                       "never")
                        and _parts[-1] in VERBS
                        and len(_parts) > 2)):
                _parts.pop()
            c = " ".join(_parts)
            # skip matches overlapping a more specific one
            # ("no budget" inside "almost no budget", "budget
            # 500" inside "small budget 500"): one wall, once
            if c == "small" and re.match(
                    r"\s+(?:budget|cost|money)\b", low[m.end():]):
                continue  # qualifier of a kept amount phrase
            if c not in constraints and not any(
                    m.start() < end and start < m.end()
                    for start, end in spans):
                constraints.append(c)
                spans.append((m.start(), m.end()))
    return constraints

def constraint_kind(c):
    """What kind of wall is this? Borrowing idle capacity answers a
    money wall; it is nonsense for a deadline ("relax 'tomorrow'")
    or for uncertainty, which wants hedges, not borrowing."""
    c = str(c or "").lower()
    if c.startswith("none stated"):
        return "inferred"
    if re.search(r"tomorrow|tonight|today|week|month|deadline|"
                 r"\b(?:\d+|one|two|three|four|five|six|seven|"
                 r"eight|nine|ten|fifteen|twenty|thirty|forty|"
                 r"fifty|sixty|ninety|hundred)\s+"
                 r"(?:minutes?|hours?|days?)\b|no time|little time", c):
        return "time"
    if re.search(r"offline|blind|deaf|wheelchair|impaired|"
                 r"without internet|no internet", c):
        return "access"
    if re.search(r"\b(?:shy|quiet|introvert|anxious|nervous|"
                 r"elderly|crowds?|noise|loud|sensitive|"
                 r"hates?|fears?|afraid|scared|allergic)\b", c):
        return "audience"
    if re.search(r"uncertain|unreliable|unpredictable|risk", c):
        return "uncertainty"
    if re.search(r"difficult|hard", c):
        return "difficulty"
    return "resource"

def constraint_label(root):
    """Constraint as skeletons may quote it. The inferred default
    is advice, not a stated wall: quoting "none stated; assume..."
    inside a mechanism made candidates read as template filler."""
    c = (root.get("constraints") or [""])[0]
    if root.get("constraints_inferred") or \
            str(c).startswith("none stated"):
        return "none stated"
    return c

# Problem-structure signature: what shape of problem is this,
# independent of its domain words. Retrieval matches signatures
# (goal class + constraint kinds + mechanism relations needed),
# so a case from another domain with the same shape can surface.
_GOAL_CLASSES = {
    "increase": "increase grow attract get more earn win build "
                "raise improve boost expand",
    "decrease": "reduce stop prevent avoid cut lose less control "
                "fix repair remove",
    "learn": "learn study practice remember understand teach "
             "prepare revise",
    "maintain": "keep stay regular consistent daily habit routine "
                "maintain stabilise stabilize smooth",
    "decide": "choose decide measure explain why how possible "
              "cross solve",
    "connect": "talk trust together friends family team welcome "
               "regulars repeat",
}
_GOAL_OF = {w: g for g, ws in _GOAL_CLASSES.items()
            for w in ws.split()}


def structure_signature(task, words):
    low = (task or "").lower()
    # Goal by vote, not first hit: a domain noun early in the
    # task ("bicycle repair shop... build repeat business")
    # is not the goal; the asked-for change is.
    from collections import Counter
    votes = Counter()
    for w in words:
        g = _GOAL_OF.get(w) or _GOAL_OF.get(w.rstrip("s"))
        if g:
            votes[g] += 1
    goals = [g for g, _ in votes.most_common()]
    constraints = constraint_phrases(task)
    kinds = sorted({constraint_kind(c) for c in constraints
                    if not c.startswith("none stated")})
    # mechanism relations this shape usually needs evidence about
    mech = []
    if "resource" in kinds:
        mech += ["used-for", "requires"]
    if "uncertainty" in kinds:
        mech += ["blocked-by", "cause"]
    if "time" in kinds:
        mech += ["requires", "subevent"]
    if goals and goals[0] in ("increase", "connect"):
        mech += ["causes-desire", "used-for"]
    if goals and goals[0] == "decrease":
        mech += ["blocked-by", "cause"]
    if goals and goals[0] == "learn":
        mech += ["requires", "capable"]
    return {"goal": goals[0] if goals else "open",
            "goals": goals, "constraint_kinds": kinds,
            "constraints": constraints,
            "mechanisms": sorted(set(mech))}


def abstract_structure(sig, root=None):
    """The problem with domain words stripped: the shape a
    cross-domain case must share to be a real analogy."""
    goal = sig.get("goal", "open")
    kinds = sig.get("constraint_kinds") or []
    mech = sig.get("mechanisms") or []
    parts = [f"goal: {goal}"]
    if kinds:
        parts.append("walls: " + ", ".join(kinds))
    if mech:
        parts.append("mechanism evidence needed: "
                     + ", ".join(mech))
    if root and root.get("real_need_underneath") not in (
            None, "uncertain"):
        parts.append("need underneath: "
                     + root["real_need_underneath"])
    return "; ".join(parts)


def problem_root(task, words, associations):
    # Most binding wall first: a deadline outranks difficulty
    # ("difficult exam tomorrow" is a time problem), uncertainty
    # outranks cost ("rain uncertain, irrigation costly" wants a
    # hedge before it wants borrowing).
    # access/audience walls bind first: a plan the named
    # people cannot use at all fails before cost or time
    # is even reached ("blind students, offline" answered
    # with a screen app is not a cheaper answer, it is none)
    _prio = {"access": 0, "audience": 0, "time": 1,
             "uncertainty": 2, "resource": 3,
             "difficulty": 4, "inferred": 5}
    constraints = sorted(constraint_phrases(task),
                         key=lambda c: _prio[constraint_kind(c)])
    inferred = not constraints
    if inferred:
        constraints = ["none stated"]
    # Need by weighted abstract evidence; a tie or no evidence is
    # "uncertain", never a default. Task words count double,
    # associates are weak corroboration only.
    from collections import Counter
    votes = Counter()
    for w in words:
        if w in NEED_OF:
            votes[NEED_OF[w]] += 2
    for a in associations:
        n = NEED_OF.get(a["word"])
        if n:
            votes[n] += 0.5
    ranked = votes.most_common()
    if ranked and (len(ranked) == 1
                   or ranked[0][1] > ranked[1][1]):
        real_need = ranked[0][0]
        needs = [n for n, _ in ranked]
    elif ranked:
        real_need = "uncertain"
        needs = [n for n, _ in ranked]
    else:
        real_need = "uncertain"
        needs = []
    _obj_verbs = VERBS | {"remember", "consolidate", "ask",
                          "persuade", "rebuild", "stay",
                          "return", "borrow", "lend",
                          "watch", "stage", "clear",
                          "secure"}
    nouns = [w for w in words if w not in _obj_verbs
             and w not in ADJ
             and not any(w.startswith(v) for v in VERBS)
             and not (w.endswith("ing")
                      and w[:-3] in _obj_verbs)]
    cwords = set(" ".join(constraints).split())
    verb = next((v for w in words for v in VERBS
                 if w.startswith(v)), "change")
    # Object = first noun AFTER the action verb ("farmer protect
    # crops" -> crops, not farmer); need-word nouns are fallback.
    _vi = next((i for i, w in enumerate(words)
                if w.startswith(verb)), -1)
    _after = [w for w in words[_vi + 1:] if w in nouns
              and w not in PEOPLE and w not in cwords]
    lever = (_after[0] if _after else next(
        (w for w in nouns
         if (w in NEED_OF or w.rstrip("s") in NEED_OF)
         and w not in PEOPLE and w not in cwords
         and w not in {"scared", "afraid", "fear", "anxiety"}),
        nouns[0] if nouns else (words[0] if words else "task")))
    # Hidden assumption composed from the vote margin, the
    # wall kind actually stated and the runner-up needs: a
    # tie, a clear need and a stated wall are different
    # assumptions, so they do not share one sentence frame.
    if inferred and real_need == "uncertain" and ranked:
        tied = "/".join(n for n, _ in ranked[:3])
        hidden = (f"{tied} tie ({ranked[0][1]:g} each) "
                  f"beside {_domain_phrase(words)}, no wall "
                  f"stated; {verb} '{lever}' assumes those "
                  f"needs move together")
    elif inferred and real_need == "uncertain":
        hidden = (f"no need word and no wall in "
                  f"{_domain_phrase(words)}; '{lever}' is "
                  f"named as the object to {verb} on task "
                  f"syntax alone")
    elif inferred:
        _margin = ranked[0][1] - (ranked[1][1]
                                  if len(ranked) > 1 else 0)
        if len(ranked) > 1 and _margin <= 0.5:
            hidden = (f"{real_need} {ranked[0][1]:g} barely "
                      f"over {ranked[1][0]} {ranked[1][1]:g} "
                      f"beside {_domain_phrase(words)}; "
                      f"{verb} '{lever}' assumes "
                      f"{ranked[1][0]} waits, wall unstated")
        elif len(ranked) > 1:
            hidden = (f"{real_need} leads "
                      f"{ranked[1][0]} by {_margin:g} beside "
                      f"{_domain_phrase(words)}, no wall "
                      f"stated; {verb} '{lever}' assumes "
                      f"cost/time does not bind first")
        else:
            hidden = (f"only {real_need} in the need vote "
                      f"({ranked[0][1]:g}) beside "
                      f"{_domain_phrase(words)}; {verb} "
                      f"'{lever}' with no wall stated "
                      f"assumes '{lever}' meets no second wall")
    elif real_need == "uncertain":
        kinds = "/".join(sorted({constraint_kind(c)
                                  for c in constraints}))
        hidden = (f"'{constraints[0]}' ({kinds}) is stated "
                  f"while the need vote "
                  + ("ties " + "/".join(
                      n for n, _ in ranked[:3])
                     if ranked else "is empty")
                  + f" beside {_domain_phrase(words)}; "
                    f"easing it assumes {verb} turns on "
                    f"'{lever}'")
    else:
        hidden = (f"{real_need} ({ranked[0][1]:g})"
                  + (f" ahead of {needs[1]}" if len(needs) > 1
                     else "")
                  + f" beside '{constraints[0]}' and "
                    f"{_domain_phrase(words)}: {verb} "
                    f"'{lever}' assumes the wall binds "
                    f"before {real_need}")
    return {
        "goal": _clip(task, 80),
        "action": verb, "object": lever,
        "constraints": constraints[:6],
        "constraints_inferred": inferred,
        "hidden_assumption": hidden,
        "real_need_underneath": real_need,
        "also_touches": needs[1:3],
    }

def _why_lit(direct, matched, act, episode, score):
    """Why an episode lit, from its own overlap: task anchors
    it shares vs associates that merely touched it, source,
    age and score -- not one 'lit via' label for every hit."""
    direct = sorted(direct, key=lambda w: -act.get(w, 0))
    via = sorted((w for w in matched if w not in direct),
                 key=lambda w: -act.get(w, 0))
    clauses = []
    if len(direct) >= 2:
        clauses.append((0.9, "shares task anchors "
                        + ", ".join(f"'{w}'" for w in direct[:3])
                        + (f" and {len(direct) - 3} more"
                           if len(direct) > 3 else "")))
    elif direct:
        clauses.append((0.8, f"anchored on '{direct[0]}'"))
    if via:
        clauses.append((0.4 + 0.1 * len(via),
                        f"{len(via)} lit associate"
                        f"{'s' if len(via) != 1 else ''} "
                        f"touch it ({', '.join(via[:3])})"))
    src = episode.get("source") or ""
    if src in REQUEST_SOURCES:
        clauses.append((0.55, f"{src} episode, a past "
                        f"request rather than lived fact"))
    elif src:
        clauses.append((0.35, f"{src} episode"))
    age_d = max(0.0, (time.time() - (episode.get("ts") or 0))
                / 86400)
    if age_d >= 30:
        clauses.append((0.3, f"{int(age_d)} days old"))
    elif age_d < 1:
        clauses.append((0.3, "from today"))
    clauses.append((min(score, 0.85),
                    f"overlap score {score:.2f}"))
    clauses.sort(key=lambda c: -c[0])
    return "; ".join(c[1] for c in clauses[:3])


# ---- memory relevance gate ----------------------------------
# An episode is evidence for THIS task only when it shares the
# task's own subject matter: >=2 strong domain anchors, or the
# single anchor the task is about sitting as the episode's own
# head subject, or a stated quantity the episode also names
# beside a domain anchor. One bridge word (trust beside an
# insurance pitch, customers beside a bakery, quiet beside a
# library) is contact, not relevance, and associate-only
# contact is circular -- associates lit by an episode cannot
# confirm that episode. Cross-domain structure keeps its own
# labelled channel (analogies with a stated mapping); it does
# not ride into memories/cases/headlines unlabelled. Internal
# episodes (the mind/agent attempting, instructed, reporting)
# are never task evidence unless the task itself is about
# that internal subject.
GENERIC_ANCHORS = {"morning", "evening", "day", "days", "time",
                   "people", "person", "home", "work", "way",
                   "thing", "place", "week", "weeks", "year",
                   "life", "world", "part", "kind", "today",
                   "tomorrow", "thing", "things"}
_META_SUBJECTS = {"agent", "assistant", "mind", "system",
                  "model", "jagmind", "prompt", "instruction",
                  "instructions", "internal"}
_META_ACTS = {"attempt", "attempted", "attempts",
              "instruction", "instructions", "prompt",
              "report", "reported", "reporting", "probe",
              "probed", "eval", "benchmark", "internal",
              "task", "tasks", "headline", "skeleton"}
_NUM_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3,
              "four": 4, "five": 5, "six": 6, "seven": 7,
              "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
              "twelve": 12, "thirteen": 13, "fourteen": 14,
              "fifteen": 15, "sixteen": 16, "seventeen": 17,
              "eighteen": 18, "nineteen": 19, "twenty": 20,
              "thirty": 30, "forty": 40, "fifty": 50,
              "sixty": 60, "seventy": 70, "eighty": 80,
              "ninety": 90, "hundred": 100, "thousand": 1000,
              "lakh": 100000, "million": 1000000,
              "crore": 10000000}

def number_values(text):
    """Quantities named in text, digits and number words
    alike: '100 per minute' and 'one hundred people' name
    the same stated quantity, and that quantity is a domain
    anchor a mechanism must answer to."""
    low = str(text or "").lower()
    vals = {int(m.replace(",", ""))
            for m in re.findall(r"\d[\d,]*", low)}
    toks = re.findall(r"[a-z]+", low)
    cur, seen = 0, False
    for t in toks + [""]:
        if t in _NUM_WORDS:
            v = _NUM_WORDS[t]
            if v >= 100:
                cur = (cur or 1) * v
            else:
                cur += v
            seen = True
        elif seen:
            if cur:
                vals.add(cur)
            cur, seen = 0, False
    return vals

def _anchor_forms(w):
    w = str(w or "").lower()
    return {w, w + "s", w.rstrip("s")}

def is_internal_episode(text, source="", task_anchors=()):
    """Meta material: the agent/mind/system attempting,
    instructed or reporting on itself. Such text is about
    the thinking, not about the world the task asks on, so
    it never surfaces as evidence -- unless the task's own
    anchors name that internal subject."""
    src = str(source or "").lower()
    anchors = {str(a).lower() for a in task_anchors or ()}
    if anchors & _META_SUBJECTS:
        return False
    # Stored tasks/asks are the asker's own prior wording,
    # never evidence for a later task: audit tasks reappeared
    # minutes later as memories/cases/counter-evidence and
    # headlined unrelated answers (self-contamination).
    # A declarative claim inside a task still teaches its
    # request-relation arrows; the episode text itself does
    # not surface. agent-report stays lived material unless
    # its text is meta (below).
    if src.startswith(("internal", "system", "meta",
                       "agent-ask")):
        return True
    if src.startswith(("agent-task", "request")):
        # ask-shaped stored tasks are contamination; a
        # declarative asker statement ("customers return
        # when welcome feels warm") is labelled request
        # material the learning loop legitimately recalls
        _low = str(text or "").strip().lower()
        if "?" in _low or re.match(
                r"(how|what|why|when|where|who|can|could|"
                r"should|plan|design|give|write|find|"
                r"help|improve|build|create|make|get|"
                r"stop|reduce|increase|teach|explain)\b",
                _low):
            return True
    toks = re.findall(r"[a-z]+", str(text or "").lower())
    if not toks:
        return False
    if any(t in _META_SUBJECTS for t in toks) and \
            any(t in _META_ACTS for t in toks):
        return True
    return "internal" in toks and any(
        t in _META_ACTS for t in toks)

_DERIV_SUFFIXES = (
    # -ion only, never -tion/-sion: revision must stem to
    # revis (as revise does), not revi
    "ions", "ion", "ness", "ments", "ment",
    "ities", "ity", "ances", "ance", "ences", "ence",
    "ables", "able", "ibles", "ible", "fully", "ful",
    "less", "ously", "ous", "ively", "ive", "ally", "ers",
    "er", "ors", "or", "ing", "edly", "ed", "ly", "es",
    "s", "e")

def _deriv_stem(word):
    """Derivational stem: one concept wearing a suffix --
    revise/revision, educate/education, teach/teacher,
    customer/customers share a stem; exam/example and
    discount/discourage do not. Exact-form anchor matching
    missed every nominalised mechanism ("steady daily
    revision" beside a revise task), so grounded episodes
    read as one-anchor contact and were dropped. One
    suffix only, and only when a real stem remains."""
    w = str(word or "").lower()
    for suf in _DERIV_SUFFIXES:
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[:-len(suf)]
    return w

def memory_relevance(text, source="", anchors=(), framing=(),
                     subject=(), task_text="", exclude=()):
    """Relevance verdict for one episode/case beside a task.

    anchors: the task's words in order. subject: what the
    task is about (root object/beneficiary, ask focus).
    exclude: means the task forbids ("without discounts"):
    a forbidden term is not domain evidence, so it never
    counts as a strong anchor -- counting it admitted the
    forbidden episode on its own banned word and inflated
    the anchor count until grounded non-forbidden episodes
    beside it failed the narrow-task rule below.
    Returns ok plus the shared strong anchors, any matched
    stated quantity, and whether the shared anchor heads
    the episode -- the evidence the verdict rests on."""
    toks = re.findall(r"[a-z]+", str(text or "").lower())
    tok_set = set(toks)
    # caller framing names constraint tokens; only resource
    # framing (budget/cost/idea...) is weak-anchor material.
    # A defining trait inside a wall ("without fear") stays
    # a strong anchor, or the anchor count shrinks until a
    # one-word bridge passes as a narrow task.
    framing_forms = set()
    for w in framing or ():
        if str(w).lower() in FRAMING_WORDS:
            framing_forms |= _anchor_forms(w)
    exclude_forms = set()
    for w in exclude or ():
        exclude_forms |= _anchor_forms(w)
    # constraint syntax is not content: operators rejoined
    # from a constraint phrase ("without" in "without
    # discounts", pluralised upstream to "withouts") must
    # never count as a strong anchor -- the fake anchor
    # alone pushed narrow tasks past the <=2 rule and
    # killed the grounded episodes beside the wall
    _operators = {"without", "with", "no", "never", "avoid",
                  "avoiding", "not", "free", "of", "from",
                  "more", "any", "low", "small", "daily",
                  "empty"}
    strong_anchors = []
    _strong_forms = set()
    for w in anchors or ():
        w = str(w or "").lower()
        # one anchor, one count: "discount" in the task words
        # and "discounts" rejoined from the constraint phrase
        # are the same anchor, not two -- the duplicate alone
        # pushed narrow tasks past the <=2 rule below
        if (w and is_concept(w)
                and w not in GENERIC_ANCHORS
                and w not in _operators
                and w.rstrip("s") not in _operators
                and w not in VERBS and w not in ADJ
                and not (_anchor_forms(w) & framing_forms)
                and not (_anchor_forms(w) & exclude_forms)
                and not (_anchor_forms(w) & _strong_forms)
                and _deriv_stem(w) not in
                {_deriv_stem(x) for x in strong_anchors}):
            strong_anchors.append(w)
            _strong_forms |= _anchor_forms(w)
    _tok_stems = {_deriv_stem(t) for t in tok_set}
    shared = [w for w in strong_anchors
              if _anchor_forms(w) & tok_set
              or _deriv_stem(w) in _tok_stems]
    generic_shared = [w for w in anchors or ()
                      if str(w).lower() in GENERIC_ANCHORS
                      and _anchor_forms(w) & tok_set]
    task_nums = number_values(task_text) if task_text else set()
    matched_nums = sorted(task_nums & number_values(text))
    internal = is_internal_episode(text, source, anchors)
    # episode head: its first content tokens, where its own
    # subject sits; a shared word buried in a subordinate
    # clause (trust low, inside an insurance pitch) is not
    # what the episode is about
    # head = subject phrase: concept tokens before the
    # first verb ("insurance agents pitch...", "quiet
    # library readers return..."); a shared word after the
    # verb is object/complement, not what it is about
    head = []
    for t in toks:
        if t in VERBS:
            break
        if is_concept(t):
            head.append(t)
        if len(head) >= 3:
            break
    head_shared = [w for w in shared
                   if _anchor_forms(w) & set(head)
                   or _deriv_stem(w) in
                   {_deriv_stem(t) for t in head}]
    # one anchor suffices only on a narrow task (<=2 strong
    # anchors) where that anchor heads the episode: on a
    # wider task a head-shared beneficiary carried a python
    # episode into an exam task on "students" alone, the
    # exam/fear anchors unnamed. On a two-anchor task the
    # anchors are the object and the people the outcome is
    # for, and either heading the episode makes it about
    # this task ("customers return when ... remembers
    # their name" beside a shop/customer task); requiring
    # the first/object anchor specifically killed exactly
    # the grounded alternatives a forbidden-means task
    # falls back on. Admission is evidence surfacing, not
    # headlining -- synthesis/candidate gates still need
    # two domain words before anything headlines as done.
    single_ok = bool(head_shared) and \
        len(strong_anchors) <= 2
    ok = (not internal) and (
        len(shared) >= 2
        or (len(shared) == 1 and single_ok)
        or (bool(matched_nums)
            and bool(shared or generic_shared)))
    return {"ok": ok, "shared": shared,
            "generic_shared": generic_shared,
            "numbers": matched_nums, "internal": internal,
            "head_shared": head_shared,
            "strong_anchors": strong_anchors}

def activated_memories(store, task, words, act, limit=3,
                       framing=(), subject=(), exclude=()):
    """Episodes relevant to this task, with why.

    Admission is the relevance gate (memory_relevance), not
    activation overlap: >=2 shared strong domain anchors, or
    the task's subject heading the episode, or a stated
    quantity matched beside a domain anchor. Associate-only
    contact and one bridge word no longer admit an episode,
    however strongly it lit, and internal/meta episodes
    never surface. Activation only ranks admitted episodes.
    """
    _framing_orig = set(framing)
    framing = set(framing) | {w + "s" for w in framing}
    anchors = {w for w in words if is_concept(w)}
    anchors |= {w + "s" for w in anchors}
    scored = []
    for e in store.recent_episodes(300):
        if e["text"].strip().lower() == task.strip().lower():
            continue
        # constraint tokens were stripped from words
        # upstream; they are defining anchors for relevance
        # (fear in "without fear"), so they rejoin here --
        # resource framing stays weak via the gate itself,
        # and a forbidden means never rejoins as an anchor:
        # it is the one thing the task said not to build on.
        # Only the original framing tokens rejoin, never
        # their pluralised forms: "offerings"/"withouts"
        # are fake concepts that inflated the anchor count.
        verdict = memory_relevance(
            e["text"], e.get("source"),
            list(words) + sorted(_framing_orig),
            framing=framing, subject=subject, task_text=task,
            exclude=exclude)
        if not verdict["ok"]:
            continue
        ewords = set(e.get("words") or [])
        matched = [w for w in ewords if act.get(w, 0) > 0.05]
        direct = anchors & ewords
        domain = set(verdict["shared"])
        strong = [w for w in matched if act.get(w, 0) > 0.25]
        # Associates tie-break with a capped contribution;
        # anchors decide (circularity guard, as before).
        echo = sum(act[w] for w in matched if w not in direct)
        score = (1.2 * len(domain)
                 + 0.9 * len(verdict["numbers"])
                 + 0.15 * len(direct & framing)
                 + min(0.3, 0.2 * echo))
        scored.append((score, matched, e, direct, domain,
                       strong, verdict))
    scored.sort(key=lambda x: -x[0])
    out, seen = [], set()
    from generation import whole_clause
    for score, matched, e, direct, domain, strong, verdict \
            in scored:
        # a gist is quoted as a clause downstream, so it must be
        # whole clauses, not a 70-char clip severed mid-thought
        # ("...stretch the"); the limit only picks the boundary
        gist = whole_clause(e["text"], 160)
        if gist in seen:
            continue
        seen.add(gist)
        # Confidence from what actually joins this episode to
        # the task: domain anchors in the gist itself earn it,
        # a matched stated quantity earns it, past-request
        # episodes earn less, and the connection names only
        # anchors the gist contains.
        _conn = [w for w in sorted(domain)
                 if _token_in(gist, w)][:3]
        _conf = round(min(0.9, 0.3 + 0.18 * len(_conn)
                          + 0.12 * len(verdict["numbers"])
                          + 0.05 * min(3, len(strong))
                          - (0.18 if e["source"]
                             in REQUEST_SOURCES else 0.0)), 3)
        out.append({
            "gist": gist, "source": e["source"],
            "when": time.strftime("%Y-%m-%d", time.gmtime(e["ts"])),
            "why_lit": _why_lit(direct, matched, act, e, score),
            "strength": round(min(1.0, score / 3), 3),
            "confidence": _conf,
            "shared_anchors": sorted(domain),
            "matched_numbers": verdict["numbers"]})
        if len(out) >= limit:
            break
    return out

META = {"variation","example","test","bench","sample"}
# Resource/constraint vocabulary describes HOW to solve, never WHAT
# an idea is built around -- in any task, not only the one that
# stated the constraint: "effort" (from empty-shop "low effort"
# episodes) and "budget" surfaced as tea-shop/empty-shop associates
# through shop co-occurrence alone.
FRAMING_WORDS = {"budget", "effort", "cost", "rent", "capital",
                 "investment",
                 # Request-frame nouns name what is being asked
                 # for, never idea material: "idea" slated on a
                 # live empty-shop task as an episode companion
                 # of "road" (every request episode contains it).
                 "idea", "suggestion", "tip", "method", "option",
                 "way"}
THREAT_WORDS = {"scared", "afraid", "fear", "anxiety", "anxious",
                "pain", "grief", "anger", "angry", "shame", "guilt",
                "lonely", "danger", "illness", "hunger"}

def _assoc_why(kind, word, field, act=None, anchor="",
               path=(), episodes=0, arrow=None, partners=0,
               node=None, task_fields=(), echo=False):
    """Why this associate is on the slate, composed from the
    evidence that put it there: activation magnitude and
    band, path length/endpoints, episode company count,
    bridge arrow and partner count, field relation to the
    task, and for fill the node's own lived/support/visit/
    connection/novelty record. Clauses exist only when
    their signal does and are ordered by that signal's
    strength here, so two associates admitted for different
    reasons -- or the same reason at different strength --
    do not share one label with nouns swapped. The kind is
    also carried structurally (why_kind/anchor on the
    association) so downstream never parses this text."""
    clauses = []  # (salience, contrast?, text)
    a = float(act) if act is not None else None
    if kind == "path" and path:
        hops = len(path) - 1
        if hops <= 1:
            ev = f"'{path[0]}' reaches '{word}' in one step"
        elif hops == 2:
            ev = (f"'{path[0]}' -> '{path[1]}' -> '{word}' "
                  f"is the route in")
        else:
            ev = (f"{hops} hops from '{path[0]}' through "
                  f"'{path[-2]}' land on '{word}'")
        clauses.append((0.9, False, ev))
    elif kind == "semantic":
        clauses.append((0.85, False,
                        f"shares lived contexts with "
                        f"'{anchor}' (meaning neighbour)"))
    elif kind == "companion":
        if episodes >= 4:
            ev = (f"kept company with '{anchor}' across "
                  f"{episodes} episodes")
        elif episodes == 1:
            ev = f"one episode beside '{anchor}'"
        else:
            ev = (f"lived beside '{anchor}' in "
                  f"{episodes} episodes")
        clauses.append((0.55 + 0.08 * min(episodes, 5),
                        False, ev))
    elif kind == "bridge" and arrow:
        rel = arrow.get("rel", "")
        if partners >= 2:
            ev = (f"{partners} task-side partners, nearest "
                  f"'{anchor}' by {arrow['a']} --{rel}--> "
                  f"{arrow['b']}")
        elif rel in ("cause", "causes", "intervention",
                     "solves", "prevents"):
            ev = (f"{arrow['a']} --{rel}--> {arrow['b']} "
                  f"pulls '{word}' in from '{anchor}'")
        else:
            ev = (f"distant {field} memory tied to "
                  f"'{anchor}' by {arrow['a']} --{rel}--> "
                  f"{arrow['b']}")
        clauses.append((0.8, False, ev))
    elif kind == "distant":
        n = node or {}
        lived = n.get("lived_support") or 0
        if word in SEED_WORDS and lived == 0:
            clauses.append((0.72, True,
                            f"'{word}' is seed vocabulary "
                            f"this task never lit"))
        elif lived >= 8:
            clauses.append((0.72, True,
                            f"'{word}' is deep {field} "
                            f"memory, lived {lived}, "
                            f"unreached by this task"))
        elif lived >= 4:
            clauses.append((0.7, True,
                            f"'{word}' lived {lived} "
                            f"times in {field} memory "
                            f"this task did not reach"))
        elif lived >= 2:
            clauses.append((0.68, True,
                            f"'{word}' is {field} memory "
                            f"(lived {lived}) this task "
                            f"did not reach"))
        elif a is not None and a >= 0.03:
            clauses.append((0.7, True,
                            f"activation only {a:.2f}, no "
                            f"route from this task to "
                            f"'{word}'"))
        else:
            clauses.append((0.7, True,
                            f"no activation path from "
                            f"this task to '{word}'"))
        if word in SEED_WORDS and lived == 1:
            clauses.append((0.6, True,
                            "seed word, lived once"))
        if (n.get("visits") or 0) >= 8:
            clauses.append((0.3 + min(n["visits"], 20) / 40,
                            True, f"already used "
                            f"{n['visits']} times, fatigue "
                            f"counted against it"))
        elif (n.get("visits") or 0) >= 3:
            clauses.append((0.28 + n["visits"] / 40, True,
                            f"used {n['visits']} times "
                            f"before"))
        if (n.get("connections") or 0) >= 10:
            clauses.append((0.3 + min(n["connections"], 24) / 60,
                            True, f"hub word, "
                            f"{n['connections']} links say "
                            f"little about this task"))
        elif (n.get("connections") or 0) >= 5:
            clauses.append((0.28 + n["connections"] / 60,
                            False,
                            f"{n['connections']} links "
                            f"in {field}"))
        if (n.get("novelty") or 0) >= 0.7:
            clauses.append(((n.get("novelty") or 0) * 0.75,
                            False,
                            "high novelty against the "
                            "current slate"))
        elif (n.get("novelty") or 0) >= 0.5:
            clauses.append(((n.get("novelty") or 0) * 0.7,
                            False, f"novelty "
                            f"{n['novelty']:.2f} against "
                            f"the slate"))
        if (n.get("support") or 0) >= 4 and lived < 2:
            clauses.append((0.3 + min(n["support"], 8) / 40,
                            False,
                            f"support {n['support']} "
                            f"without much lived use"))
        elif (n.get("support") or 0) >= 2 and lived < 2:
            clauses.append((0.28 + n["support"] / 40, False,
                            f"support {n['support']}, "
                            f"lived {lived}"))
        _src = n.get("source") or ""
        if _src in ("conceptnet", "wordnet"):
            clauses.append((0.52, True,
                            f"{_src} node, book knowledge "
                            f"rather than lived memory"))
        elif _src and _src not in ("seed",):
            clauses.append((0.33, False,
                            f"entered memory via {_src}"))
    elif kind == "faint":
        clauses.append((0.75, False,
                        f"faintly lit at {a:.2f} inside "
                        f"the task's own {field} field"
                        if a is not None else
                        f"faint {field} activation"))
    else:  # spread
        clauses.append((0.7, False,
                        f"{field} spread reached it "
                        f"without a named path"))
    if a is not None and kind not in ("faint", "distant"):
        if a >= 0.8:
            clauses.append((a, False,
                            f"strongly lit ({a:.2f})"))
        elif a >= 0.45:
            clauses.append((a, False, f"lit at {a:.2f}"))
        elif a >= 0.2:
            clauses.append((0.5, True,
                            f"only {a:.2f} activation"))
        elif a > 0:
            clauses.append((0.55, True,
                            f"barely lit ({a:.2f})"))
    if field in (task_fields or ()):
        if kind in ("distant", "bridge", "companion"):
            clauses.append((0.48, False,
                            f"same {field} field as the "
                            f"task"))
    elif kind == "distant" and field in SEED_FIELDS:
        clauses.append((0.44, True,
                        f"glue field {field}, not the "
                        f"task's"))
    elif kind == "distant":
        clauses.append((0.46, True,
                        f"foreign {field} field"))
    elif field in SEED_FIELDS:
        if kind in ("path", "semantic") and (a or 0) < 0.45:
            clauses.append((0.44, True,
                            f"glue field {field}, not "
                            f"the task's"))
    elif kind in ("path", "semantic", "spread"):
        clauses.append((0.46, True,
                        f"foreign {field} field"))
    if echo:
        clauses.append((0.95, True,
                        "synonym echo of the task, "
                        "admitted only to complete a "
                        "short slate"))
    clauses.sort(key=lambda c: -c[0])
    picked = [c for c in clauses if c[0] >= 0.42][:4]
    if len(picked) < 2:
        picked = clauses[:2]
    # evidence clause leads when it names an anchor/path;
    # the rest follow in salience order
    picked.sort(key=lambda c: (
        0 if c[2].startswith(("'", "shares", "kept",
                              "one episode", "lived beside",
                              "distant")) or "--" in c[2]
        or "hops" in c[2] else 1, -c[0]))
    text = picked[0][2]
    for _sal, contrast, clause in picked[1:]:
        text += ("; though " if contrast else "; ") + clause
    return text


def _is_distant(a):
    """Distant fill, by structured kind when present, else
    by the legacy label text (externally built slates)."""
    if a.get("why_kind"):
        return a["why_kind"] == "distant"
    return "distant on purpose" in a.get("why", "")


def build_associations(lit, fill_nodes, field_of, rel_by_word,
                       paths, sem_from, target=12, grounded_of=None,
                       task_fields=None, field_bias=None, act=None,
                       exclude=(), weak=(), book_only=(), multi_seed=(),
                       echo=(), companion_from=None, suppress=()):
    """8-12 diverse associations, each with relation + evidence."""
    out, per_field = [], {}
    # Book knowledge informs, lived memory leads. Corpus cliques
    # light many in-field words at once (market/road/cashier/
    # cooperative/advertising on a live tea-shop task), and the
    # lit pass filled the whole slate before grounded lived fill
    # (welcome/regulars/trust) ever got a slot. Cap book-only lit
    # associates below half the slate; capped words stay eligible
    # in the last-resort tail, so a cold mind with no lived fill
    # still gets a full slate -- book just cannot crowd out life.
    book_only = set(book_only) - SEED_WORDS
    book_cap = max(2, target // 2 - 1)
    # Slate-wide field ceiling: each pass had its own cap (lit 3,
    # faint 5, fill 6, tail 6), so passes stacked to 5/8 business
    # on a live tea-shop slate -- bisociation needs other fields
    # in the slate, not one field restated five ways. No field
    # takes more than half the slate while alternatives exist;
    # the tail relaxes it only when nothing else can fill.
    field_cap = max(4, (target + 1) // 2)
    book_taken = [0]
    def add(word, field, strength, why, kind="", anchor=""):
        # framing/constraint words are never idea material:
        # "budget" itself surfaced as a farm-task associate.
        if word in exclude or word.rstrip("s") in exclude:
            return
        # Wrong-sense book neighbours are suppressed outright,
        # not demoted to the tail: a tail slot is still the
        # slate, and the slate is what the agent builds on.
        if word in suppress or word.rstrip("s") in suppress:
            return
        if word in FRAMING_WORDS or word.rstrip("s") in FRAMING_WORDS:
            return
        # Proper-only book names (utah beside farming) traverse
        # and seed, but never slate: idea material is a concept,
        # not a place the corpus linked in.
        if word in META or not is_concept(word) \
                or is_junk(word, field) or is_name_only(word):
            return
        # One concept, one slot, whichever pass reaches it first:
        # lit farmer + fill farmers (and crop+crops) both slated
        # live because variant dedupe only ran inside the lit list.
        # A variant of a task/excluded word is echo, not association
        # (farming task -> farm), while farmer beside farming is a
        # genuinely different concept and stays allowed.
        if any(same_variant(word, a["word"]) for a in out) \
                or any(same_variant(word, e) for e in exclude):
            return
        # The cited relation must be structure, not the first
        # arbitrary book row: market --related--> shop headed a
        # live slate while cashier --location--> shop (a usable
        # staging structure) sat unused in the same list.
        usable = _usable_rels(word, rel_by_word.get(word) or [],
                              list(exclude) + [x["word"] for x in out])
        rel = usable[0] if usable else None
        # Confidence on every associate, calibrated from the
        # arrow cited (specificity, tier, belief history) and
        # how it reached the slate: a typed path/bridge from a
        # task anchor is evidence, distant fill is a prior, and
        # bare co-activation never claims a mechanism. The
        # connection named is exactly the pair the cited
        # relation/why contains -- never a pair the evidence
        # does not mention.
        _kind_factor = {"path": 1.0, "bridge": 0.95,
                        "companion": 0.9, "semantic": 0.85,
                        "faint": 0.7, "spread": 0.65,
                        "distant": 0.5}.get(kind, 0.65)
        if rel:
            _g = chain_groundedness(
                [rel], [rel["a"], rel["b"]],
                subject=[rel["a"]], target=[rel["b"]])
            _conf = round(_g["confidence"] * _kind_factor
                          * (0.75 + 0.25 * min(1.0, strength)), 2)
            _tier = rel_source(rel)
            _conn = [rel["a"], rel["b"]]
            _versions = _g["belief_versions"]
        else:
            _conf = round(min(0.45, (0.16 + 0.3 * min(
                1.0, strength)) * _kind_factor), 2)
            _tier = "co-activation"
            _conn = ([anchor, word] if anchor
                     and _token_in(why, anchor)
                     and _token_in(why, word) else [word])
            _versions = []
        out.append({
            "word": word, "field": field,
            "strength": round(min(1.0, strength), 3),
            "relation": ((f"book: {rel['a']} --{rel['rel']}--> "
                          f"{rel['b']}" if _tier
                          == "book-relation" else
                          f"asker: {rel['a']} --{rel['rel']}--> "
                          f"{rel['b']}" if _tier
                          == "request-relation" else
                          f"{rel['a']} --{rel['rel']}--> {rel['b']}")
                         if rel else "co-activation"),
            "why": _clip(why, 240),
            "confidence": _conf,
            **({"belief_versions": _versions} if _versions
               else {}),
            **({"why_kind": kind} if kind else {}),
            **({"anchor": anchor} if anchor else {})})
        per_field[field] = per_field.get(field, 0) + 1
        if word in book_only:
            book_taken[0] += 1
        return True
    if field_bias:
        lit = sorted(lit, key=lambda x: -x[0] * (1 + field_bias.get(
            field_of.get(x[1], "general"), 0)))
    max_act = max([a for a, w in lit] + [1.0])
    for a, w in lit:
        if w in echo:
            continue  # synonym echo restates the task however
            # strongly it lit (consumer at 0.85 beside customers);
            # only the near-empty tail rescue below may use it
        if w in weak:
            continue  # single-seed, off-field leaf, however
            # strongly it lit. The old dominance exception
            # (a/max >= 0.55) let tea -> bubble head a live
            # tea-shop slate: a weak word by construction has
            # neither multi-seed convergence nor companion
            # repetition, so dominating activation is sense
            # capture by one seed, not earned remoteness.
            # Earned remoteness is not weak (companion recall
            # and convergence remove it from the set upstream).
            # Weak words keep only the last-resort tail below,
            # after grounded lived fill, so a cold slate is
            # never short but a stray never leads or blocks.
        if a / max_act < 0.12 or a < 0.2:
            continue  # 2-hop residue ("card" via competition at
            # 0.09) is activation noise, not an associate; grounded
            # fill below is better idea material than a faint path.
            # The absolute floor matters when nothing lit strongly:
            # relative to itself a 0.17 semantic neighbour
            # ("musician" for a farm task, one thin co-occurrence)
            # passed the relative test and led the slate ahead of
            # grounded fill at 0.18.
        if grounded_of is not None and not grounded_of.get(w, False):
            continue  # weak one-off trace: lit, but not idea material
        if w in book_only and book_taken[0] >= book_cap:
            continue  # book cap reached: lived fill gets the slots;
            # this word may still take a last-resort tail slot
        f = field_of.get(w, "general")
        if per_field.get(f, 0) >= (field_cap if f == "general"
                                   else 3) or f == "world":
            continue
        if w in sem_from:
            _k, _anch = "semantic", sem_from[w]
            why = _assoc_why(_k, w, f, act=a, anchor=_anch,
                             task_fields=task_fields)
        elif paths.get(w):
            _k, _anch = "path", paths[w][0]
            why = _assoc_why(_k, w, f, act=a, anchor=_anch,
                             path=paths[w][-4:],
                             task_fields=task_fields)
        else:
            _k, _anch = "spread", ""
            why = _assoc_why(_k, w, f, act=a,
                             task_fields=task_fields)
        add(w, f, a / max_act, why, kind=_k, anchor=_anch)
        if len(out) >= target:
            return out
    # Faint but in-field: a grounded domain word this task actually
    # lit (irrigation/soil beside farming, price beside a shop) at
    # 0.08-0.2 is better idea material than generic seed fill
    # (sleep/hunger/love tail on a farm slate), even though it fell
    # under the main lit floor calibrated for stray noise. Off-field
    # faint words keep the old bar -- that is where strays live.
    for a, w in lit:
        if len(out) >= target:
            break
        if a < 0.08 or a >= 0.2 or w in weak or w in echo:
            continue
        f = field_of.get(w, "general")
        # cap field_cap, not main-pass 3: three nature associates
        # (crop/agriculture/harvest) must not force seed fill
        # while land/field sit faintly lit in the same field --
        # but faint words may not stack past half the slate.
        if f not in (task_fields or ()) \
                or per_field.get(f, 0) >= field_cap:
            continue
        if w in book_only and book_taken[0] >= book_cap:
            continue  # faint book words obey the same cap
        if w in book_only and w not in multi_seed:
            continue  # faint single-seed book leaf (cooperative
            # at 0.16 via customer, live tea-shop slate) is not
            # domain memory: it stacked a fourth business slot
            # ahead of all lived fill. Faint LIVED domain words
            # (irrigation/soil) and multi-seed book words (sense
            # coherent across the task) keep faint priority;
            # this leaf keeps only the last-resort tail.
        if grounded_of is not None and not grounded_of.get(w, False):
            continue
        if companion_from and w in companion_from:
            _k, _anch = "companion", companion_from[w][0]
            why = _assoc_why(_k, w, f, act=a, anchor=_anch,
                             episodes=companion_from[w][1],
                             task_fields=task_fields)
        elif w in sem_from:
            _k, _anch = "semantic", sem_from[w]
            why = _assoc_why(_k, w, f, act=a, anchor=_anch,
                             task_fields=task_fields)
        elif paths.get(w):
            _k, _anch = "path", paths[w][0]
            why = _assoc_why(_k, w, f, act=a, anchor=_anch,
                             path=paths[w][-4:],
                             task_fields=task_fields)
        else:
            _k, _anch = "faint", ""
            why = _assoc_why(_k, w, f, act=a,
                             task_fields=task_fields)
        add(w, f, a / max_act, why, kind=_k, anchor=_anch)
    # Fill must not be the same grounded seed words for every task
    # (sleep/safety/love/...). Rank by field-match with what actually
    # lit up, novelty, moderate connectivity, low visits, plus a
    # deterministic jitter seeded by the lit words so different
    # tasks draw different distant associates.
    import hashlib
    # The task's own fields count as lit: a tea-shop task IS business
    # even when its domain words are task words (excluded from lit),
    # so grounded business memory may fill; an exam task's fields do
    # not include business, so shop stays contamination there.
    # Only strongly lit words anoint their field. Every lit word
    # counted before, however faint: a stray "exam" at activation
    # 0.03 on a live tea-shop task made education a "lit field",
    # boosting question/learn/exam (+0.45, and sparing them the
    # off-field -0.25) onto the slate ahead of lived welcome/
    # garden/melody. A faint word may earn its own slot by
    # relevance/companion/bridge below; it does not bless its
    # whole field. 0.2 is the main lit pass floor.
    lit_fields = {field_of.get(w, "general")
                  for a, w in lit if a >= 0.2} \
        | set(task_fields or ())
    # Bridge map: a grounded word tied by a structure relation
    # to a task/lit word is distant WITH a path -- exactly the
    # bisociation material fill exists for. Without it, distant
    # lived memory needed faint activation (>=0.03) it rarely
    # gets (spreading is 2 hops, semantic top-8), so live
    # slates padded 5-6/8 with generic seed fill at a flat
    # 0.18 labelled "no path yet" even when a typed relation
    # to the task was sitting in rel_by_word. Bridge partners
    # are lit words + task words (exclude minus framing).
    _partners = {w for _, w in lit} \
        | (set(exclude) - FRAMING_WORDS)
    bridge, bridge_rel = {}, {}
    _seen_rel = set()
    for _rels in (rel_by_word or {}).values():
        for _r in _rels or []:
            _key = (_r.get("a"), _r.get("rel"), _r.get("b"))
            if _key in _seen_rel or not is_structure_rel(_r):
                continue
            _seen_rel.add(_key)
            for _cand, _partner in ((_key[0], _key[2]),
                                    (_key[2], _key[0])):
                # Direction matters, same rule as _usable_rels:
                # candidate as subject of a book requires/
                # used-for/location arrow into the task word is
                # an unactivated subject (fiddle --requires-->
                # practice bridged onto a live exam slate and
                # headed its idea), not distant memory. The
                # partner's outgoing arrow to the candidate
                # (road --cause--> harvest), symmetric rels and
                # lived arrows are real bridges.
                if _cand == _key[0] \
                        and rel_source(_r) == "book-relation" \
                        and _key[1] in (
                            "used-for", "has", "has-part",
                            "location", "near", "property",
                            "requires", "capable", "goal",
                            "desires", "causes-desire",
                            "blocked-by", "symbol", "created-by",
                            "entails", "receives", "subevent"):
                    continue
                if _partner in _partners \
                        and _cand not in _partners:
                    bridge.setdefault(_cand, set()).add(_partner)
                    bridge_rel.setdefault(_cand, _r)
    seed = ",".join(sorted(w for _, w in lit)) or "cold"
    def fill_key(n):
        name = n["name"]
        n = {**n, "field": field_of.get(name, n.get("field"))}
        jitter = int(hashlib.md5((seed + "|" + name).encode())
                     .hexdigest()[:6], 16) / 0xFFFFFF
        # A cold/unrelated task must not be filled with whatever
        # domain words were learned most recently (shop/welcome for
        # an exam task is contamination, not remote association):
        # seed concepts fill cold tasks; domain words (any non-seed
        # field, general included) fill only when this task actually
        # lit their field. Activation-lit associates above are
        # unaffected -- remoteness must be earned by a path, not fill.
        # Relevance first: a fill word this task actually activated
        # (even weakly) outranks a frequent sensed word it never
        # touched. Jitter only breaks ties -- at 0.55 it outranked
        # meaning and put forbidden/card/account atop a tea-shop
        # task purely for being grounded business words.
        # Sqrt relevance: faint-but-real activation (a domain word
        # that lived beside the task words, act ~0.05-0.2) is
        # evidence; linear scaling made it negligible beside the
        # seed bonus, so grounded domain memory (welcome/return)
        # never surfaced and generic seeds filled every slate --
        # masked while the task's own words echoed as associates.
        relevance = min((act or {}).get(name, 0), 1.0) ** 0.5
        # Threat words earn their place by activation or a feelings
        # task, never by support: "scared" (support grows with every
        # exam task + safety-deficit field bias) filled tea-shop
        # and farm tasks that lit no fear at all.
        threat_fill = (name in THREAT_WORDS and relevance <= 0
                       and "feelings" not in lit_fields)
        # Innate acts (see/hear/listen/talk/play/learn/imagine/
        # remember) earn fill by activation only: unactivated,
        # "see" slated beside a tea shop on seed bonus + low
        # visits alone. An activated act (talk lit by customers)
        # keeps its place; noun seeds keep the bonus below.
        act_fill = (name in SEED_ACTS
                    and (act or {}).get(name, 0) < 0.05)
        # Fatigue: every associate used is visited, so a word that
        # fills every slate must sink until others rotate in. The
        # old -0.15 cap (saturated at 20 visits) never offset the
        # seed+support+connections bonus (~+0.8), so live slates
        # ended in the identical people/trust/food/see/calm tail
        # for tea-shop, farm and exam tasks alike. Log-scaled
        # fatigue reaches -0.45 and keeps growing past the cap;
        # hub connectivity is worth less (fan effect: a word linked
        # to everything says little about this task).
        import math as _math
        # Steeper than the old 0.45/log1p(80): with seed acts
        # gated out of relevant fill, the noun-seed pool is
        # ~16 words and a 0.07-per-visit penalty never rotated
        # it -- three cold tea-shop slates came back identical.
        # 0.70/log1p(30) sinks a word used three times by
        # ~0.28, past the jitter range, so the tail rotates.
        # Saturating fatigue: uncapped, the log term reached
        # -0.88 at 74 visits and permanently buried the mind's
        # most-lived words (trust lived 6, people lived 11)
        # under never-lived seed padding (question/sleep,
        # support 2 lived 0) on a live tea-shop slate. Rotation
        # needs a sink, not a burial: cap at -0.55.
        fatigue = min(0.55, 0.70 * _math.log1p(n.get("visits", 0))
                      / _math.log1p(30))
        score = (0.60 * relevance
                 # Episode-companion recall is earned relevance
                 # (lived beside the task anchors repeatedly),
                 # but fill ranking ignored it: the companion's
                 # capped 0.19 activation scored below generic
                 # seed bonus + lit-field bonus, so sleep/rest/
                 # people padded a live tea-shop slate ahead of
                 # the mind's own domain memory.
                 + 0.55 * bool(companion_from
                               and name in companion_from)
                 # A structure bridge to the task/lit set is
                 # earned remoteness, worth more than seed
                 # bonus + jitter: bridged distant memory must
                 # outrank generic seed padding.
                 + 0.90 * min(len(bridge.get(name, ())), 2) / 2
                 - 0.45 * threat_fill
                 - 0.30 * act_fill
                 + 0.45 * (n.get("field") in lit_fields)
                 + 0.35 * (name in SEED_WORDS)
                 - 0.25 * (n.get("field") not in SEED_FIELDS
                           and n.get("field") not in lit_fields
                           and not bridge.get(name))
                 + 0.15 * min(n.get("support", 0), 4) / 4
                 # Lived support, not ingest support: seed/book
                 # nodes carry support 2 without ever being
                 # lived, so the old support bonus paid generic
                 # padding almost what real memory earned. A
                 # word the mind actually lived beside its work
                 # (trust/people/regular) outranks seed fill.
                 + 0.35 * min(n.get("lived_support") or 0, 6) / 6
                 # Grounded domain memory in a field this TASK is
                 # about outranks generic seed fill. Task fields,
                 # not lit fields: lit_fields is circular (musician
                 # faintly lit makes education a "lit field", then
                 # boosts itself atop a farm task). Zero-activation
                 # sensed words (card/account) are still kept out
                 # of the relevant pass below, boost or not.
                 + 0.35 * (n.get("support", 0) >= 2
                           and n.get("field") in (task_fields or ())
                           and name not in SEED_WORDS)
                 + 0.10 * min(n.get("connections", 0), 8) / 8
                 + 0.10 * min(n.get("novelty", 0.5), 1.0)
                 - fatigue
                 + (field_bias or {}).get(n.get("field"), 0)
                 + 0.30 * jitter)
        return -score
    fill = sorted(fill_nodes, key=fill_key)
    # Pass order: grounded AND (seed field or actually activated by
    # this task) first -- a zero-activation domain word is sensed
    # frequency, not association, however grounded. Only if that
    # cannot fill the slate may other grounded words in, and only a
    # truly cold memory relaxes to weak traces (never to junk).
    # Unactivated noun seeds are capped/deferred between those
    # passes: seed relevance exemption let rest/dream/curiosity/
    # sleep/food take every tail slot ahead of grounded lived
    # memory from other fields -- exactly the distant material
    # bisociation needs. Two seeds may fill early (a cold mind
    # still slates); then distant memory the task faintly
    # activated (act>=0.03 -- remoteness earned by a path, not
    # sensed frequency: zero-activation card/claim/account must
    # stay behind seeds) competes; only then may the remaining
    # seeds fill. A seed whose own field
    # is what the task is about (love on a feelings task), or one
    # the task actually activated, is not generic fill. Neither
    # is a seed word the mind has actually lived (trust lived 6,
    # people lived 11): the cap/deferral exists for never-lived
    # padding (dream/question/safety/rest, lived 0), but it also
    # capped trust, so on a live tea-shop slate trust waited
    # behind the distant pass and then lost the relevant-all
    # ranking to padding on fatigue + lit-field bonus. So the
    # early cap admits at most two unactivated seeds, lived
    # ones first (padding deferred to the later passes, where
    # a cold mind still fills from it), and faint distant
    # memory still competes before any further seeds.
    def _seed_kind(n, f):
        if n["name"] not in SEED_WORDS \
                or (act or {}).get(n["name"], 0) >= 0.05 \
                or f in (task_fields or ()):
            return None
        return ("lived" if (n.get("lived_support") or 0) >= 2
                else "padding")
    seed_fill_taken = [0]
    distant_fields = set()
    for grounded_only, relevant_only, seed_mode in (
            (True, True, "cap"), (True, False, "distant"),
            (True, True, "all"), (True, False, "all"),
            (False, False, "all")):
     for cap in (3, field_cap):
        for n in fill:
            f = field_of.get(n["name"], n.get("field", "general"))
            if f in ("world", "name") or per_field.get(f, 0) >= cap:
                continue
            # Weak (faint, single-seed, off-field) words must not
            # re-enter through grounded fill after the lit pass
            # demoted them: "attacks" did exactly that. They keep
            # only the last-resort lit tail below.
            if n["name"] in weak:
                continue
            # Fill is memory, not book knowledge: a corpus-only
            # node (ingest support=2, never lived or visited) is
            # not "grounded memory; distant on purpose" -- that
            # label put abridge/abolish/abbot on live slates.
            # Book words earn associate status by activation
            # above, never by filling.
            # One lived mention does not exempt it either -- a
            # single sensed headline is not memory. Visits do
            # not exempt a book word: associates are
            # visited after surfacing, so one stray slate appearance
            # (groom on an exam task, via prepare) made it fill-
            # eligible forever. Only actually living the word
            # (lived_support) turns book knowledge into memory fill.
            if n.get("source") in ("conceptnet", "wordnet") \
                    and n["name"] not in SEED_WORDS \
                    and (n.get("lived_support") or 0) < 2:
                continue
            # Relevant means actually activated, or innate seed
            # vocabulary. Faint activation counts only when the
            # word is grounded (support>=2: it lived beside these
            # words repeatedly); a faint one-off trace (musician
            # at <0.2 for a farm task, support 1) or a merely
            # seed-FIELD label (state=life) is not relevance.
            # Seed acts get no relevance exemption unactivated:
            # they may still take a last-resort slot in the
            # irrelevant pass when nothing grounded can fill.
            if relevant_only and n["name"] in SEED_ACTS \
                    and (act or {}).get(n["name"], 0) < 0.05:
                continue
            if relevant_only and n["name"] not in SEED_WORDS \
                    and (act or {}).get(n["name"], 0) < 0.2 \
                    and not bridge.get(n["name"]) \
                    and not (companion_from
                             and n["name"] in companion_from) \
                    and not ((act or {}).get(n["name"], 0) >= 0.05
                             and n.get("support", 0) >= 2
                             and f in (task_fields or ())):
                continue  # a structure bridge to a task/lit
                # word is relevance without activation: the
                # grounded+lived fill gates below already
                # keep book leaves and one-off traces out
            if grounded_only and not is_grounded(
                    n["name"], f, n.get("support", 0),
                    n.get("visits", 0), n.get("connections", 0),
                    lived_support=n.get("lived_support"),
                    source=n.get("source")):
                continue
            _kind = _seed_kind(n, f)
            if _kind and (seed_mode == "distant"
                          or (seed_mode == "cap" and (
                              _kind == "padding"
                              or seed_fill_taken[0] >= 2))):
                continue
            if seed_mode == "distant" \
                    and n["name"] not in SEED_WORDS \
                    and (act or {}).get(n["name"], 0) < 0.03 \
                    and not bridge.get(n["name"]):
                continue  # zero-activation frequency, not a path;
                # a structure bridge IS a path, act or not
            if seed_mode == "distant" \
                    and f not in (task_fields or ()) \
                    and f in distant_fields:
                continue  # distant fill is bisociation breadth:
                # one representative per foreign field. A second
                # faint word from the same foreign field is that
                # domain restating itself (education stacking
                # exam/question/learn on a tea-shop slate); it
                # may still enter later passes if the slate is
                # genuinely short.
            # Honest fill strength/why: flat 0.18 "no path yet"
            # made generic seed padding indistinguishable from
            # bridged/faintly-lit memory, and skeleton ranking
            # sorted on that fiction. Bridged > faintly lit >
            # generic seed, all below real lit associates.
            _act_n = (act or {}).get(n["name"], 0)
            if companion_from and n["name"] in companion_from:
                _k = "companion"
                _anch = companion_from[n["name"]][0]
                _why = _assoc_why(
                    _k, n["name"], f, act=_act_n, anchor=_anch,
                    episodes=companion_from[n["name"]][1],
                    task_fields=task_fields)
                _strength = 0.16 + 0.06 * min(_act_n, 1.0) ** 0.5
            elif bridge.get(n["name"]):
                _br = bridge_rel[n["name"]]
                _k = "bridge"
                _anch = sorted(bridge[n["name"]])[0]
                _why = _assoc_why(
                    _k, n["name"], f, act=_act_n, anchor=_anch,
                    arrow=_br,
                    partners=len(bridge[n["name"]]),
                    task_fields=task_fields)
                _strength = (0.14
                             + 0.04 * min(len(bridge[n["name"]]), 2)
                             + 0.06 * min(_act_n, 1.0) ** 0.5)
            elif _act_n >= 0.03:
                _k, _anch = "faint", ""
                _why = _assoc_why(_k, n["name"], f, act=_act_n,
                                  task_fields=task_fields)
                _strength = 0.10 + 0.10 * min(_act_n, 1.0) ** 0.5
            else:
                _k, _anch = "distant", ""
                _why = _assoc_why(_k, n["name"], f, act=_act_n,
                                  node=n,
                                  task_fields=task_fields)
                _strength = 0.12
            _added = add(n["name"], f, _strength, _why,
                         kind=_k, anchor=_anch)
            if _added and seed_mode == "cap" and _kind:
                seed_fill_taken[0] += 1
            if _added and seed_mode == "distant":
                distant_fields.add(f)
            if len(out) >= target:
                return out
    # Last resort: weak/faint lit candidates fill the tail only
    # after grounded lived fill is exhausted, so a slate is never
    # short (farm returned 4) but weak book leaves never outrank
    # memory. Their activation path stays as honest evidence.
    # Two tail stages: field_cap first, then relaxed -- a cold
    # mono-field memory still fills its slate, but only after
    # every diverse alternative above has had its chance.
    # Synonym echo (consumer beside customers) is not weak
    # association, it is the task restated: it reached a live
    # slate through this tail as the eighth word. Echo may only
    # rescue a near-empty slate (<6), never complete a full one.
    for allow_echo in (False, True):
     if allow_echo and len(out) >= min(6, target):
        break
     for cap in (field_cap, target):
      for a, w in lit:
        if len(out) >= target:
            break
        if not allow_echo and w in echo:
            continue
        if a < 0.08 or w in [x["word"] for x in out]:
            continue
        if grounded_of is not None and not grounded_of.get(w, False):
            continue
        f = field_of.get(w, "general")
        if f == "world" or per_field.get(f, 0) >= cap:
            continue
        if paths.get(w):
            _k, _anch = "path", paths[w][0]
            why = _assoc_why(_k, w, f, act=a, anchor=_anch,
                             path=paths[w][-4:],
                             task_fields=task_fields,
                             echo=bool(allow_echo and w in echo))
        else:
            _k, _anch = "spread", ""
            why = _assoc_why(_k, w, f, act=a,
                             task_fields=task_fields,
                             echo=bool(allow_echo and w in echo))
        add(w, f, a / max_act, why, kind=_k, anchor=_anch)
    return out

def feelings_deep(mind, root, words, appraisal=None, steering=None):
    """Tone/wants/fears composed from the measured state:
    deficit ranking with magnitudes and gaps, appraisal
    dimensions actually present, steering risk/method bias,
    and this task's object, beneficiary, domain words,
    stated wall and need reading. Clause selection, order
    and count follow signal strength, so a safety-hungry
    mind on a threat task, a care-hungry mind with a named
    beneficiary, and a settled mind with slack do not
    share one canned tone with nouns swapped."""
    st = mind.homeo.state()
    needs, deficits = st["needs"], st["deficits"]
    ranked = sorted(deficits, key=lambda k: -deficits[k])
    top, second = ranked[0], ranked[1]
    d1, d2 = deficits[top], deficits[second]
    gap = d1 - d2
    pressing = [k for k in ranked if deficits[k] >= 0.03]
    appraisal = appraisal or mind.homeo.appraise(words)
    steering = steering or mind.homeo.steering()
    risk = steering.get("risk_appetite", 0.5)
    root = root or {}
    obj = root.get("object") or "the task"
    action = root.get("action") or "change"
    need = root.get("real_need_underneath") or "uncertain"
    also = root.get("also_touches") or []
    wall = ""
    if root.get("constraints") and \
            not root.get("constraints_inferred"):
        wall = str(root["constraints"][0])
    wall_kind = constraint_kind(wall) if wall else ""
    dom = _domain_words(words, root, limit=4)
    who = _beneficiary(words)
    dims = sorted(((k, v) for k, v in appraisal.items()
                   if k not in ("valence", "arousal") and v > 0),
                  key=lambda kv: -kv[1])
    valence = appraisal.get("valence", 0)
    arousal = appraisal.get("arousal", 0)

    # ---- tone: strongest signals first -------------------
    tone_clauses = []  # (salience, contrast, text)
    for dim, val in dims[:2]:
        if dim == "threat":
            tone_clauses.append((0.6 + val, False,
                f"threat reads {val:.2f} in the ask, so "
                f"name what could hurt {who} around "
                f"'{obj}' before any plan"
                if val >= 0.3 else
                f"a thread of threat ({val:.2f}) runs "
                f"through '{obj}'; keep the first step "
                f"reversible for {who}"))
        elif dim == "loss":
            tone_clauses.append((0.55 + val, False,
                f"loss reads {val:.2f}; acknowledge what "
                f"{who} already lost beside '{obj}' "
                f"before replacing it"
                if val >= 0.3 else
                f"some loss ({val:.2f}) colours '{obj}'; "
                f"do not rush {who} past it"))
        elif dim == "blockage":
            tone_clauses.append((0.5 + val, False,
                f"blockage reads {val:.2f}; point at the "
                f"exact wall in '{wall or obj}' rather "
                f"than urging {who} harder"))
        elif dim == "connection":
            tone_clauses.append((0.45 + val, False,
                f"connection reads {val:.2f}; speak to "
                f"{who} by name and keep '{obj}' "
                f"something done together"))
        elif dim == "success":
            tone_clauses.append((0.45 + val, False,
                f"success reads {val:.2f}; build on what "
                f"already worked for {who} around "
                f"'{obj}' instead of starting over"))
        elif dim == "play":
            tone_clauses.append((0.45 + val, False,
                f"play reads {val:.2f}; make '{obj}' a "
                f"game {who} can try, fail and retry"))
    _tone_by_need = {
        "safety": (f"safety is short by {d1:.2f}, so "
                   f"small checked steps on '{obj}', "
                   f"nothing irreversible for {who}"
                   if top == "safety" else
                   f"safety shortfall {deficits['safety']:.2f} "
                   f"asks for a checked first step"),
        "care": (f"care is short by {deficits['care']:.2f}; "
                 f"{who} matter more than the '{obj}' "
                 f"mechanism, belonging before selling"),
        "play": (f"play is short by {deficits['play']:.2f}; "
                 f"invite a strange combination of "
                 f"{_domain_phrase(words, root)} and let "
                 f"{who} react"),
        "seek": (f"seeking is short by "
                 f"{deficits['seek']:.2f}; show {who} "
                 f"something about '{obj}' they have not "
                 f"seen, not the obvious route"),
        "calm": (f"calm is short by {deficits['calm']:.2f}; "
                 f"slow the {action} of '{obj}' down, one "
                 f"thing at a time for {who}"),
        "rage": (f"rage is short by {deficits['rage']:.2f}; "
                 f"be direct about what blocks '{obj}' "
                 f"and push there, no softening"),
        "grief": (f"grief is short by "
                  f"{deficits['grief']:.2f}; honour what "
                  f"was lost around '{obj}' before "
                  f"offering {who} a replacement"),
    }
    for k in pressing[:3]:
        tone_clauses.append((deficits[k] * 2.2, False,
                             _tone_by_need[k]))
    if risk >= 0.65:
        tone_clauses.append((0.5, False,
            f"risk appetite {risk:.2f} can carry a bold "
            f"first move on '{obj}'"))
    elif risk <= 0.25:
        tone_clauses.append((0.55, True,
            f"risk appetite only {risk:.2f}; prove the "
            f"'{obj}' move small before asking {who} "
            f"to commit"))
    if wall:
        tone_clauses.append((0.52, True,
            f"inside '{wall}' ({wall_kind}), so the "
            f"tone stays honest about that wall"))
    if valence <= -0.3 and arousal >= 0.4:
        tone_clauses.append((0.62, False,
            f"valence {valence:.2f} at arousal "
            f"{arousal:.2f}; lower the temperature "
            f"before problem-solving '{obj}'"))
    elif valence >= 0.3:
        tone_clauses.append((0.42, False,
            f"valence {valence:.2f} is warm; keep the "
            f"momentum {who} brought to '{obj}'"))
    if need != "uncertain":
        tone_clauses.append((0.46, False,
            f"{need} is the need under '{obj}'"
            + (f", {' and '.join(also[:2])} also "
               f"touched" if also else "")
            + f"; speak to that, {who} first"))
    elif len(dom) >= 3:
        tone_clauses.append((0.44, True,
            f"need uncertain beside "
            f"{_domain_phrase(words, root)}; ask "
            f"before assuming what {who} want"))
    if pressing:
        tone_clauses.append((0.35 + d1, False,
            f"{' and '.join(pressing[:2])} pressing "
            f"({top} short {d1:.2f}"
            + (f", {second} {d2:.2f}" if d2 >= 0.03
               else "") + f") beside '{obj}'"))
    else:
        tone_clauses.append((0.35, False,
            f"no need presses hard (largest {top} "
            f"{d1:.2f}); direct and unhurried on "
            f"'{obj}' for {who}"))
    tone_clauses.sort(key=lambda c: -c[0])
    picked = [c for c in tone_clauses if c[0] >= 0.45][:4]
    if len(picked) < 2:
        picked = tone_clauses[:2]
    tone = picked[0][2]
    for _sal, contrast, clause in picked[1:]:
        tone += ("; though " if contrast else "; ") + clause

    # ---- wants: top deficit, tied runner-up, slack -------
    _want_core = {
        "seek": (f"find what '{dom[0]}' does that "
                 f"'{dom[1]}' does not, beside '{obj}'"
                 if len(dom) >= 2 else
                 f"discover something new about '{obj}' "
                 f"rather than repeat the known route"),
        "safety": (f"know '{obj}' cannot hurt {who} "
                   f"before it is scaled"
                   + (f" inside '{wall}'" if wall else "")),
        "play": (f"try {dom[0]} against '{obj}' in a way "
                 f"{who} can undo"
                 if dom else
                 f"play with '{obj}' before committing "
                 f"{who} to it"),
        "care": (f"{who} named, remembered and returning "
                 f"around '{obj}', not processed by it"),
        "calm": (f"unhurried room to {action} '{obj}' "
                 f"without the next demand crowding in"),
        "rage": (f"the blockage in '{wall or obj}' named "
                 f"plainly and pushed through"),
        "grief": (f"what '{obj}' replaced acknowledged "
                  f"before {who} are asked to move on"),
    }
    if d1 < 0.03:
        want = (f"little presses (largest shortfall "
                f"{top} {d1:.2f}); spend the slack on "
                f"{_want_core[top]}")
    elif gap < 0.03 and d2 >= 0.03:
        want = (f"{top} ({d1:.2f}) and {second} "
                f"({d2:.2f}) press together: "
                f"{_want_core[top]}, without starving "
                f"{second}")
    elif d1 >= 0.2:
        want = (f"{top} first, short by {d1:.2f} and "
                f"{gap:.2f} clear of {second}: "
                f"{_want_core[top]}")
    else:
        want = (f"to {_want_core[top]} "
                f"({top} short {d1:.2f}, {second} next "
                f"at {d2:.2f})")
    if dims and dims[0][0] in ("success", "connection",
                               "play"):
        want += (f"; the ask itself carries "
                 f"{dims[0][0]} {dims[0][1]:.2f} to "
                 f"build on")
    if wall:
        want += (f"; inside '{wall}' ({wall_kind}) "
                 f"that comes before scaling '{obj}'")
    elif need != "uncertain":
        want += (f"; {need} is the need '{obj}' "
                 f"serves for {who}"
                 + (f", with {' and '.join(also[:2])} "
                    f"also touched" if also else ""))
    elif len(dom) >= 2:
        want += (f"; beside {_domain_phrase(words, root)} "
                 f"with no wall stated")

    # ---- fears: need certainty, wall, mismatch, loss -----
    fear_clauses = []
    if need == "uncertain" and also:
        fear_clauses.append((0.85,
            f"choosing between {' and '.join(also[:2])} "
            f"wrongly and solving '{obj}' for a need "
            f"{who} do not have"))
    elif need == "uncertain":
        fear_clauses.append((0.8,
            f"no need word beside '{obj}' at all, so "
            f"the {action} may serve a need nobody "
            f"named"))
    else:
        fear_clauses.append((0.7,
            f"moving '{obj}' while the {need} need "
            f"underneath stays unmet for {who}"
            + (f", with {' and '.join(also[:2])} also "
               f"touched" if also else "")))
    if wall:
        fear_clauses.append((0.75,
            f"'{wall}' ({wall_kind}) binding before "
            f"'{obj}' moves, making the plan right "
            f"and unusable"))
    _mind_need = {"safety": "safety", "care": "care",
                  "seek": "competence", "calm": "security",
                  "play": "autonomy", "rage": "autonomy",
                  "grief": "care"}.get(top)
    if need != "uncertain" and _mind_need != need \
            and d1 >= 0.08:
        fear_clauses.append((0.6 + d1,
            f"my own {top} shortfall ({d1:.2f}) "
            f"colouring a {need} problem into a "
            f"{top} answer"))
    if appraisal.get("loss", 0) >= 0.3:
        fear_clauses.append((0.65,
            f"replacing what {who} lost around "
            f"'{obj}' before it is honoured"))
    if deficits.get("safety", 0) >= 0.15:
        fear_clauses.append((0.6,
            f"pushing {who} faster than safety "
            f"(short {deficits['safety']:.2f}) allows"))
    if len(dom) >= 3:
        fear_clauses.append((0.56,
            f"solving '{obj}' beside "
            f"{_domain_phrase(words, root)} while "
            f"{who} wanted something the domain "
            f"words do not name"))
    elif dom and need == "uncertain":
        fear_clauses.append((0.57,
            f"'{obj}' beside {dom[0]} being the "
            f"surface {who} mention, not the need"))
    if len(pressing) >= 4:
        fear_clauses.append((0.55,
            f"{len(pressing)} needs pressing at once "
            f"({', '.join(pressing[:3])}...) and "
            f"'{obj}' answering only one"))
    fear_clauses.sort(key=lambda c: -c[0])
    fear = "that " + fear_clauses[0][1]
    if len(fear_clauses) > 1 and fear_clauses[1][0] >= 0.55:
        fear += "; and that " + fear_clauses[1][1]
    return {
        "needs": needs, "top_deficit": top,
        "appraisal": appraisal, "steering": steering,
        "dominant": mind.feelings.express(),
        "mind_wants": want,
        "mind_fears": fear,
        "tone_for_agent": tone,
    }

def _domain_words(words, root=None, limit=4):
    """Task material a skeleton may name: concept words from the
    task itself, in task order. Verbs/adjectives/framing describe
    the ask, not the domain; naming them grounded nothing (a
    mechanism 'for learn and student' never mentioned python or
    the phone). Falls back to raw words so a free-thought seed
    still grounds its own skeleton."""
    out = []
    for w in words or ():
        if w in VERBS or w in ADJ or w in FRAMING_WORDS \
                or w in SEED_ACTS:
            continue  # learn/talk name the act, not the domain
        if not is_concept(w):
            continue
        if w not in out and not any(same_variant(w, x) for x in out):
            out.append(w)
        if len(out) >= limit:
            break
    if len(out) < 2:
        for w in words or ():
            if w not in out:
                out.append(w)
            if len(out) >= limit:
                break
    return out

def _domain_phrase(words, root=None):
    dom = _domain_words(words, root)
    if not dom:
        return "this task"
    if len(dom) == 1:
        return f"'{dom[0]}'"
    return ", ".join(f"'{w}'" for w in dom[:-1]) + \
        f" and '{dom[-1]}'"

def warnings(store, task, words, skeletons, root=None):
    """Warnings composed from the failure material itself:
    sanity flags quote the flagged text, failure markers
    quote the marker, and the no-marker case reports which
    inversion causes exist, their sources and the removal
    the worst one names -- never a generic test-small tail
    pasted onto every task."""
    from commonsense import sanity
    out = []
    for text in [task] + [s["core_concept"] + " " + s["mechanism"]
                          for s in skeletons]:
        for flag in sanity(text):
            out.append(f"{flag} -- in: {_clip(text, 60)}")
    try:
        for m in store.negative_markers(words, limit=3):
            out.append(_clip(m["thought"], 90)
                       + f" (failure marker, matched "
                         f"{', '.join(m.get('matched_words') or [])})"
                       if m.get("matched_words") else
                       _clip(m["thought"], 90))
    except Exception:
        pass
    if not out:
        inv = next((s for s in skeletons
                    if s.get("method") == "inversion"), None)
        causes = (inv or {}).get("failure_causes") or []
        earned = [c for c in causes
                  if c.get("source") != "structural-prior"]
        if causes and not earned:
            labels = "; ".join(c["label"] for c in causes[:3])
            _wall = ((root or {}).get("constraints") or [""])[0]
            _stated = root and not root.get("constraints_inferred")
            if _stated:
                out.append(
                    f"inside '{_wall}' "
                    f"({constraint_kind(_wall)}), "
                    f"{len(causes)} prior causes beside "
                    f"{_domain_phrase(words)}: {labels}; "
                    f"0 earned, need="
                    f"{(root or {}).get('real_need_underneath')}")
            else:
                out.append(
                    f"{causes[0]['label']} heads "
                    f"{len(causes)} prior causes beside "
                    f"{_domain_phrase(words)} ({labels}); "
                    f"{_clip(causes[0].get('cause', ''), 60)}; "
                    f"0 earned, wall unstated")
        elif earned:
            c = earned[0]
            out.append(
                f"{c['label']} ({c.get('source')}"
                + (f", {c['evidence']}" if c.get("evidence")
                   else "")
                + f"): {_clip(c.get('removal', ''), 80)}"
                + (f"; {len(causes) - len(earned)} further "
                   f"causes are priors"
                   if len(causes) > len(earned) else ""))
        else:
            methods = ", ".join(s.get("method", "?")
                                for s in skeletons) or "none"
            out.append(
                f"{_domain_phrase(words)}: skeletons "
                f"({methods}) carry no inversion cause and "
                f"no failure marker lit")
    return out[:4]

# ---- multi-perspective simulation + counter-evidence/bias guards ----
# One viewpoint (the asker's) is how a plan reads convincing while
# the payer cannot afford it, the beneficiary refuses it, or a
# remembered failure already killed it. Simulate the seats this
# task's own material names -- beneficiary, operator/payer, a
# sceptic built from inversion/failure material, and a known
# person only when their lived episodes actually lit -- each
# grounded in evidence words from the task/memories/arrows, never
# in a fixed frame with nouns swapped: the wording follows the
# evidence type that exists (quoted clause, desire arrow, stated
# wall, or an honest "nothing lit"). Counter-evidence and bias
# flags sit beside the perspectives so the calling agent must
# weigh what argues against its idea, not only what supports it.
_NEG_WORDS = set(
    "lost lose loses failed failure fail fear feared scared afraid "
    "waste wasted empty waiting wait debt broke pain hurt harm "
    "damage delay dropout boredom lonely loneliness stress "
    "confusion refused refuse rejected ignored stale spoiled "
    "leak leaks broken stuck blocked difficult expensive costly "
    "rose rising fewer less never stopped quit".split())
_PAYER_WORDS = set(
    "pay pays paid price prices cost costs rent budget fee fees "
    "salary wage wages money earn income spend spending cheap "
    "expensive afford time effort daily".split())
_OPERATOR_WORDS = (
    "shopkeeper owner teacher parent parents manager seller vendor "
    "doctor nurse driver librarian baker cashier worker workers "
    "staff team farmer farmers").split()
_PERSPECTIVE_STOP = set(
    "the a an and or but when with without for from into that this "
    "then than more most very much many few how what why who can "
    "could should would will are was were has have had not "
    "want wants opposite blocked-by desires causes-desire".split())

def _p_toks(text):
    return [t for t in re.findall(r"[a-z]+(?:-[a-z]+)*",
                                  str(text or "").lower())
            if len(t) > 2 and t not in _PERSPECTIVE_STOP]

def _p_evidence(text, pool, prefer=(), limit=4):
    """Evidence words for one claim: tokens of its own evidence
    text that are in the grounded pool, preferred (domain /
    negative / payer) words first, appearance order kept."""
    toks = []
    for t in _p_toks(text):
        if t in pool and t not in toks:
            toks.append(t)
    ranked = sorted(toks, key=lambda t: (
        0 if t in prefer else 1, toks.index(t)))
    return ranked[:limit]

def _p_merge(*word_lists, limit=4):
    out = []
    for lst in word_lists:
        for w in lst:
            if w not in out:
                out.append(w)
    return out[:limit]

def perspective_state(store, task, words, root, associations,
                      memories, evidence, skeletons, failures,
                      rels, addressed_text="", exclude_person="",
                      warnings=()):
    """Perspectives + counter-evidence + bias flags for one task.

    Returns {"perspectives", "counter_evidence", "bias_flags",
    "sceptic_warning"}; sceptic_warning is internal -- the caller
    surfaces it in warnings and does not publish the key. Every
    evidence_words entry comes from the pool this task actually
    lit (task words, associates, memory/case/arrow/failure
    tokens), so a perspective can be audited back to material."""
    words = list(words or [])
    domain = _domain_words(words, root, limit=6)
    assoc = [a["word"] for a in associations or []]
    who = _beneficiary(words)
    need = (root or {}).get("real_need_underneath") or "uncertain"
    constraint = constraint_label(root or {})
    stated = not (root or {}).get("constraints_inferred")
    cases = (evidence or {}).get("cases") or []
    book = (evidence or {}).get("book_facts") or []
    inv = next((s for s in skeletons or []
                if s.get("method") == "inversion"), None)
    causes = (inv or {}).get("failure_causes") or []
    # grounded pool: everything this task lit, nothing invented
    pool = set(words) | set(assoc) | set(domain) | {"task"}
    pool |= {w + "s" for w in list(pool)}
    for text in ([m.get("gist", "") for m in memories or []]
                 + [c.get("text", "") for c in cases]
                 + [b.get("fact", "") for b in book]
                 + [f.get("thought", "") for f in failures or []]
                 + [c.get("label", "") + " " + c.get("evidence", "")
                    for c in causes]
                 + [constraint, who]):
        pool |= set(_p_toks(text))
    for r in rels or []:  # arrow endpoints touching lit material
        if r.get("a") in pool or r.get("b") in pool:
            pool |= {r.get("a"), r.get("b")} - {None}
    # clauses the seats argue from, split by valence
    clauses = []
    for m in memories or []:
        if m.get("source") not in REQUEST_SOURCES and \
                not is_internal_episode(
                    m.get("gist", ""), m.get("source", ""),
                    words):
            clauses.append(m.get("gist", ""))
    for c in cases:
        if c.get("source") in REQUEST_SOURCES:
            continue  # echo gate: a request is not a want
