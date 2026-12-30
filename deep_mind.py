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
                     is_name_only, is_lexicon_word, SEED_FIELDS,
                     SEED_WORDS, SEED_ACTS, REQUEST_SOURCES,
                     REL_SPECIFICITY, VAGUE_RELS, FIELD_LEXICON)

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
                # long walls stated whole: the old three-word
                # cap cut "without building any new rooms for
                # attendants" mid-wall; clause-boundary stops
                # (pronoun/modal/ask-resumption) plus the verb
                # cut below keep the ask itself out
                r"without\s+(?!(?:and|without)\b)\w+"
                r"(?:\s+(?!(?:and|without|but|when|while|so|"
                r"because|cannot|can't|can|will|would|should|"
                r"must|they|we|you|it|he|she)\b)\w+){0,6}"
                r"(?:\s+and\s+(?:without\s+)?\w+"
                r"(?:\s+(?!(?:and|but|when|while|so|because|"
                r"cannot|can't|can|will|would|should|must|"
                r"they|we|you|it|he|she)\b)\w+){0,3})?",
                # inability / prohibition walls: "cannot
                # deliver", "can't offer discounts", "must
                # not use CCTV" stated no wall at all before,
                # so plans cheerfully delivered/discounted
                r"(?:cannot|can't|cant|can\s+not|unable\s+to|"
                r"must\s+not|not\s+allowed\s+to|never)"
                r"\s+\w+(?:\s+(?!(?:and|but|when|while|so|"
                r"because|cannot|can't|without|can|will|"
                r"would|should|must|they|we|you|it|he|she)"
                r"\b)\w+){0,7}",
                # audience aversion walls: "hates crowds and
                # loud noise", "sensitive to noise" define
                # the plan as surely as a budget
                r"(?:hates?|sensitive\s+to|allergic\s+to|"
                r"cannot\s+stand|can't\s+stand|"
                r"afraid\s+of\s+(?:crowds?|noise|dark|"
                r"loud\s+\w+))"
                r"\s+\w+(?:\s+(?:and\s+)?\w+){0,3}",
                # allowed-tools wall: "using only paper cards
                # and the locked box" stated no wall at all, so
                # a headline moving books into a school passed
                # while ignoring the only tools it was given
                r"\b(?:using|with) only\s+(?:the\s+|a\s+|an\s+)?"
                r"\w+(?:\s+(?!(?:and|but|when|while|so|because|"
                r"cannot|can't|can|will|would|should|must|"
                r"they|we|you|it|he|she)\b)\w+){0,4}"
                r"(?:\s+and\s+(?:the\s+|a\s+|an\s+)?\w+"
                r"(?:\s+(?!(?:and|but|when|while|so|because|"
                r"cannot|can't|can|will|would|should|must|"
                r"they|we|you|it|he|she)\b)\w+){0,3})?",
                r"\b(?:only|just)\s+(?:" + _num + r"|one|single)"
                r"\s+\w+(?:\s+\w+)?",
                r"\b(?:single|alone|solo|one)\s+"
                r"(?:staff|worker|mechanic|teacher|driver|"
                r"person|operator|hand)(?:\s+member)?\b",
                r"no\s+\w+(?:\s+(?!(?:and|but|when|while|so|"
                r"because|cannot|can't|can|will|would|should|"
                r"must|they|we|you|it|he|she)\b)\w+){0,3}",
                r"\bsmall\b", r"\bempty\b", r"\bdaily\b", r"\bfree\b"):
        for m in re.finditer(pat, low):
            c = m.group(0).strip()
            # a wall phrase ends where the ask resumes: trim
            # trailing connectives/verbs the noun-phrase
            # patterns swallowed ("without discounts grow",
            # "blind and", "no electricity to lend books" --
            # the to-infinitive is the goal clause, not part
            # of the wall; keeping it spliced the goal into
            # verb slots downstream: "spending past no
            # electricity to") -- the wall is what was
            # stated, not the clause after it
            _parts = c.split()
            # the ask resuming inside a widened wall: a main
            # verb after the banned object ("without discounts
            # grow sales") or a purpose clause ("without money
            # to buy books") ends the wall before it; the banned
            # act itself sits at index 1 and is kept
            if _parts and _parts[0] in ("without", "no",
                                        "cannot", "can't",
                                        "cant", "never",
                                        "must", "using",
                                        "with", "unable",
                                        "not"):
                # banned act position by head shape: without/no
                # + object (resumption may follow at 2),
                # cannot/never + act + object, must not / unable
                # to / not allowed to + act + object, using only
                # + object
                _start = (2 if _parts[0] in ("without", "no")
                          else 3 if _parts[0] in ("using",
                                                  "with")
                          else 4 if _parts[:2] in (
                              ["must", "not"],
                              ["unable", "to"])
                          else 5 if _parts[:3] == [
                              "not", "allowed", "to"]
                          else 3)
                # "without training customers to wait for
                # markdowns": the banned act is the gerund at
                # index 1 and the to-infinitive is its object
                # complement -- the forbidden behaviour itself,
                # not the goal clause. Cutting at "to" left
                # "without training customers" and let the
                # complement noun pose as the goal downstream.
                # A noun-object wall ("no electricity to lend
                # books", "without money to buy books") still
                # ends before its goal infinitive.
                _act_ing = (_parts[0] == "without"
                            and len(_parts) > 1
                            and _parts[1].endswith("ing"))
                _skip_verb = -1
                for _i in range(_start, len(_parts)):
                    if _i == _skip_verb:
                        continue  # the complement's own verb
                    if _parts[_i] == "to" and _act_ing \
                            and _i + 1 < len(_parts):
                        _skip_verb = _i + 1
                        continue
                    if _parts[_i] in VERBS or (
                            _parts[_i] == "to"
                            and _i + 1 < len(_parts)
                            and (_parts[_i + 1] in VERBS
                                 # "no electricity to lend
                                 # books": the to-infinitive
                                 # after the banned object is
                                 # the goal clause whatever the
                                 # verb; "without having to
                                 # hire" keeps its to (the act
                                 # itself is still unfolding)
                                 or not _parts[_i - 1].endswith(
                                     "ing"))):
                        _parts = _parts[:_i]
                        break
            while len(_parts) > 1 and (
                    _parts[-1] in ("and", "without", "in", "on",
                                   "for", "with", "the", "a",
                                   "when", "but", "so", "to",
                                   "into", "after", "before",
                                   "while", "who", "that",
                                   "which", "where", "of",
                                   "from", "by", "at", "as",
                                   "than", "then", "an")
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
        parts.append("limits: " + ", ".join(kinds))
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
                          "secure", "design", "invent",
                          "devise"}
    # Verb recognition is inflection, not prefix: "poster"
    # is not the verb post and "building" inside a wall
    # ("without building new rooms") is the forbidden
    # means, not the ask's action -- prefix matching made
    # build the action and invent/design the object on
    # exactly those asks, so every slot downstream
    # (measurable, check clause, domain phrase) aimed at
    # the framing instead of the goal.
    def _verb_base(w):
        for v in VERBS:
            if w == v or w in (v + "s", v + "es", v + "d",
                               v + "ed", v + "ing",
                               v[:-1] + "ing"
                               if v.endswith("e") else ""):
                return v
            if len(v) > 2 and v[-1] not in "aeiouwxy" \
                    and w in (v + v[-1] + "ed",
                              v + v[-1] + "ing"):
                return v
        return None
    nouns = [w for w in words if w not in _obj_verbs
             and w not in ADJ
             and not _verb_base(w)
             and not (w.endswith("ing")
                      and w[:-3] in _obj_verbs)]
    # Framing/modifier words are not the object either:
    # with design/invent excluded, "low-cost" and "way"
    # became the object slot. Concept nouns only, unless
    # that leaves nothing (a name-only ask).
    _concept_nouns = [w for w in nouns
                      if is_concept(w)
                      and w not in FRAMING_WORDS]
    if _concept_nouns:
        nouns = _concept_nouns
    cwords = set(" ".join(constraints).split())
    verb = next((_verb_base(w) for w in words
                 if w not in cwords and _verb_base(w)),
                "change")
    # Object = first noun AFTER the action verb ("farmer protect
    # crops" -> crops, not farmer); need-word nouns are fallback.
    _vi = next((i for i, w in enumerate(words)
                if _verb_base(w) == verb
                and w not in cwords), -1)
    _after = [w for w in words[_vi + 1:] if w in nouns
              and w not in PEOPLE and w not in cwords]
    # No recognised action verb (an invent/design ask):
    # the purpose clause names the object the move must
    # move -- "to know their turn in the queue" -> turn,
    # "to lend books after dark" -> book -- not the
    # setting noun that happens to come first.
    _purpose_noun = ""
    if verb == "change":
        _toks = re.findall(r"[a-z]+", str(task or "").lower())
        for _i, _t in enumerate(_toks[:-1]):
            if _t != "to" or _i == 0 or _toks[_i - 1] in (
                    "how", "way", "idea", "need", "want",
                    "able", "order"):
                continue
            _purpose_noun = next(
                (c[:-1] if c.endswith("s") and len(c) > 4
                 else c
                 for c in _toks[_i + 2:_i + 8]
                 if (c[:-1] if c.endswith("s")
                     and len(c) > 4 else c) in nouns
                 and c not in cwords), "")
            if _purpose_noun:
                break
    lever = (_purpose_noun or (_after[0] if _after else next(
        (w for w in nouns
         if (w in NEED_OF or w.rstrip("s") in NEED_OF)
         and w not in PEOPLE and w not in cwords
         and w not in {"scared", "afraid", "fear", "anxiety"}),
        nouns[0] if nouns else (words[0] if words else "task"))))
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
    # The exemption is same-subject only: a task asking for
    # "a simple system" for tuition fees is not about the
    # mind, so it does not license a "Fourth JagMind
    # attempt" episode as evidence. Any-meta-word matching
    # disabled the filter on exactly the tasks that use
    # system/model/agent as ordinary world words.
    _subjects = {t for t in re.findall(
        r"[a-z]+", str(text or "").lower())
        if t in _META_SUBJECTS}
    if anchors & _subjects:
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
    # Subject and act must be distinct tokens: "prompt"
    # and "internal" sit in both sets, so one ordinary
    # word ("children handle examples without the
    # prompt") read as the mind reporting on itself and
    # a grounded fractions hypothesis was dropped as a
    # meta episode. "agent prompt" / "internal
    # instructions" still name subject plus act.
    _acts = {t for t in toks if t in _META_ACTS}
    if _subjects and (_acts - _subjects):
        return True
    return "internal" in toks and bool(
        _acts - {"internal"})

_DERIV_SUFFIXES = (
    # -ion only, never -tion/-sion: revision must stem to
    # revis (as revise does), not revi
    "ions", "ion", "ness", "ments", "ment",
    "ities", "ity", "ances", "ance", "ences", "ence",
    "ables", "able", "ibles", "ible", "fully", "ful",
    "less", "ously", "ous", "ively", "ive", "ally", "ers",
    "er", "ors", "or", "ing", "edly", "ed", "ly", "es",
    "s", "e")

_DERIV_CACHE={}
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
    hit=_DERIV_CACHE.get(w)
    if hit is not None:
        return hit
    out=w
    for suf in _DERIV_SUFFIXES:
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            out=w[:-len(suf)]; break
    if len(_DERIV_CACHE)<20000:
        _DERIV_CACHE[w]=out
    return out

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
                 "way",
                 # Ask-frame verbs with no noun life of their
                 # own in a domain phrase: "invent a way..."
                 # slated invent beside the domain and the
                 # failure removal named idle capacity near
                 # 'invent'/'design' as if they were places.
                 # Design keeps its noun sense and is stripped
                 # positionally where it opens the ask.
                 "invent", "devise"}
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
        # Associative output contract (blueprint section 6):
        # every result carries memory IDs, relation type,
        # confidence, potential usefulness and a structured
        # why-connected bridge path -- not a frame sentence.
        # Relation rows have composite PK (a,rel,b), so the
        # ID names that row exactly; co-activation has no
        # stored row and says so with an empty list.
        _mem_ids=([f"relation:{rel['a']}|{rel['rel']}|"
                   f"{rel['b']}"] if rel else [])
        _tier_map={"relation":"stored",
                   "book-relation":"book",
                   "request-relation":"stated",
                   "co-activation":"speculative"}
        out.append({
            "memory_ids": _mem_ids,
            "relation_type": (rel["rel"] if rel
                              else "co_activation"),
            "provenance_tier": _tier_map.get(_tier,
                                             "speculative"),
            "potential_usefulness": round(
                _conf*(0.5+0.5*min(1.0,strength)),3),
            "why_connected": {
                "bridge_path": _conn,
                "via": kind or "spread",
                "relation": (rel["rel"] if rel else None),
                "anchor": anchor or None,
                "evidence_tier": _tier},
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
                   if k not in ("valence", "arousal")
                   and isinstance(v, (int, float)) and v > 0),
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
        "needs": needs, "deficits": deficits,
        "top_deficit": top,
        "appraisal": appraisal, "steering": steering,
        # this task's own appraisal/focus, not the previous
        # input's: bare express() served the last felt input's
        # words verbatim across unrelated tasks
        "dominant": mind.feelings.express({
            "focus": dom[0] if dom else obj,
            "appraisal": appraisal, "words": words}),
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
            continue
        text = c.get("text", "")
        if "(from:" in text:  # quote the episode, not the arrow
            text = text.split("(from:", 1)[1].rstrip(") ")
        if text and text not in clauses and \
                not is_internal_episode(
                    text, c.get("source", ""), words):
            clauses.append(text)
    _protective = {"prevents", "prevent", "reduces", "reduce",
                   "protects", "protect", "stops", "avoid",
                   "avoids"}
    _hard_neg = {"lost", "failed", "fail", "fear", "scared",
                 "empty", "waiting", "debt", "broke", "pain",
                 "hurt", "damage", "refused", "rejected",
                 "ignored", "stale", "broken", "stuck",
                 "blocked", "quit", "stopped"}
    # "practice prevents boredom" is protective evidence, not a
    # contradiction: a negated bad outcome argues FOR the plan
    negative = [c for c in clauses
                if _hard_neg & set(_p_toks(c))
                or (_NEG_WORDS & set(_p_toks(c))
                    and not _protective & set(_p_toks(c)))]
    positive = [c for c in clauses if c not in negative]
    # the want clause is the one naming return/progress/welcome,
    # not merely the first non-negative memory that lit
    _want_words = {"return", "returns", "progress", "welcome",
                   "trust", "grow", "grows", "visible", "like",
                   "love", "care", "safe", "calm", "success",
                   "repeat", "regulars"}
    positive.sort(key=lambda c: -len(
        _want_words & set(_p_toks(c))))
    # a payer clause about prices rising is a fear, not a want:
    # only positive payer material names what the seat wants
    payer_clauses = [c for c in positive
                     if _PAYER_WORDS & set(_p_toks(c))]
    desire = next((r for r in rels or []
                   if r.get("rel") in ("desires", "goal",
                                       "causes-desire")
                   and (r.get("a") in pool or r.get("b") in pool)
                   and is_concept(r.get("a", ""))
                   and is_concept(r.get("b", ""))), None)

    # ---- counter-evidence: what argues against the easy idea ----
    counter, seen_counter = [], set()
    def add_counter(kind, text, source):
        text = _clip(str(text or ""), 85)
        key = text.lower()
        if not text or key in seen_counter or len(counter) >= 3:
            return
        seen_counter.add(key)
        counter.append({
            "kind": kind, "text": text, "source": source,
            "evidence_words": _p_evidence(
                text, pool, prefer=set(domain) | _NEG_WORDS)})
    for f in failures or []:
        add_counter("failure-memory", f.get("thought", ""),
                    "failure-memory")
    focus = set(words) | set(assoc) | set(domain)
    focus |= {w + "s" for w in list(focus)}
    for r in rels or []:
        a, rel, b = r.get("a"), r.get("rel"), r.get("b")
        if not (is_concept(a or "") and is_concept(b or "")):
            continue
        if a not in focus and b not in focus:
            continue
        if rel in ("opposite", "blocked-by") or (
                rel == "cause" and b in BAD_OUTCOMES):
            add_counter(f"{rel}-relation",
                        f"{a} --{rel}--> {b}", rel_source(r))
    for clause in negative:
        if set(_p_toks(clause)) & focus:
            add_counter("contradicting-memory", clause, "memory")
    # Inversion evidence counts only when the arrow itself argues
    # against: a tail cause citing "welcome --cause--> customers"
    # is supporting structure, and labelling it counter-evidence
    # would teach the agent to distrust its best arrow. An earned
    # cause whose own text names a failure word argues against
    # the easy plan however its arrow is shaped, so that counts
    # too -- the cause text is held material, quoted, not a
    # generated worry. Structural priors never count: a guess
    # labelled counter-evidence would fake the guard.
    for c in causes:
        ev = c.get("evidence") or ""
        m = re.match(r"(.+?) --(.+?)--> (.+)", ev)
        if c.get("source") in ("relation", "request-relation",
                               "book-relation") and m and (
                m.group(2) in ("opposite", "blocked-by") or (
                    m.group(2) == "cause"
                    and m.group(3) in BAD_OUTCOMES)):
            add_counter("inversion-cause", ev, c["source"])
        elif c.get("source") not in (None, "structural-prior") \
                and _hard_neg & set(_p_toks(
                    (c.get("cause") or "") + " "
                    + (c.get("label") or ""))):
            add_counter("inversion-cause",
                        c.get("cause") or ev, c["source"])
    # Book/evidence arrows arguing against, held in evidence but
    # not in the rel slate the loop above walked.
    for b in book:
        if b.get("rel") in ("opposite", "blocked-by") or (
                b.get("rel") == "cause"
                and b.get("b") in BAD_OUTCOMES):
            add_counter(f"{b['rel']}-relation",
                        b.get("fact") or
                        f"{b.get('a')} --{b.get('rel')}--> "
                        f"{b.get('b')}",
                        b.get("source") or "book-relation")
    # A broken analogy mapping is counter-evidence against its
    # own transfer: the disanalogy is held structure (field,
    # wall, counterpart), quoted beside the source arrow.
    for ana in (evidence or {}).get("analogies") or []:
        broken = ana.get("broken") or []
        if broken and ana.get("case"):
            add_counter("analogy-disanalogy",
                        f"{ana['case']}: {broken[0]}",
                        ana.get("source") or "analogy")
    # Skeleton-held counter material: an analogy-transfer
    # skeleton's broken mapping and an earned inversion
    # cause are held structure arguing against the easy
    # plan, whether or not evidence analogies surfaced.
    for sk in skeletons or []:
        ana = sk.get("analogy") or {}
        if ana.get("broken") and ana.get("source"):
            _a, _rel, _b = (list(ana["source"]) + ["", "", ""])[:3]
            add_counter("analogy-disanalogy",
                        f"{_a} --{_rel}--> {_b}: "
                        f"{ana['broken'][0]}",
                        sk.get("structure_source")
                        or "analogy")
        if sk.get("method") == "inversion":
            for c in sk.get("failure_causes") or []:
                if c.get("source") not in (
                        None, "structural-prior") and \
                        _hard_neg & set(_p_toks(
                            (c.get("cause") or "") + " "
                            + (c.get("label") or ""))):
                    add_counter("inversion-cause",
                                c.get("cause")
                                or c.get("evidence") or "",
                                c["source"])

    # ---- beneficiary seat ----
    # Wording follows which evidence exists: a desire arrow
    # (by its relation type), a positive clause quoted, a
    # need vote with no clause, or an enumeration of exactly
    # what is missing. No seat sentence is reused across
    # those evidence shapes.
    _kind = constraint_kind(constraint) if stated else ""
    _also = (root or {}).get("also_touches") or []
    if desire:
        _dv = {"desires": f"{desire['a']} wants {desire['b']}",
               "goal": f"{desire['a']} aims at {desire['b']}",
               "causes-desire": f"{desire['a']} creates a want "
                                f"for {desire['b']}"}.get(
                   desire["rel"],
                   f"{desire['a']} --{desire['rel']}--> "
                   f"{desire['b']}")
        b_wants = _dv + (f", beside "
                         f"{_domain_phrase(words, root)}"
                         if desire["b"] not in domain else "")
        b_src = f"{desire['a']} {desire['b']}"
    elif positive:
        b_wants = _clip(positive[0], 95)
        b_src = positive[0]
    elif need != "uncertain":
        b_wants = (f"{need}"
                   + (f" (also {', '.join(_also)})" if _also
                      else "")
                   + f" is the voted need under "
                     f"{_domain_phrase(words, root)}; "
                     f"{len(clauses)} lit clauses name no "
                     f"want of {who} directly")
        b_src = " ".join(domain)
    else:
        _miss = [x for x, present in (
            ("desire arrow", desire),
            ("positive clause", positive),
            ("need vote", need != "uncertain")) if not present]
        b_wants = (f"{who} beside "
                   f"{_domain_phrase(words, root)}: missing "
                   + ", ".join(_miss)
                   + f" ({len(clauses)} clauses lit)")
        b_src = " ".join(domain)
    if negative:
        b_fears = _clip(negative[0], 95)
        _negw = [t for t in _p_toks(negative[0])
                 if t in _NEG_WORDS][:3]
        _domw = [w for w in domain
                 if w in _p_toks(negative[0])][:2]
        b_objection = (
            "/".join(_negw) + f" in that clause is what "
            f"{who} meet again"
            + (f" in {', '.join(_domw)}" if _domw else "")
            + (f"; {len(negative)} negative clauses lit"
               if len(negative) > 1 else ""))
        b_neg_src = negative[0]
    elif stated:
        _fear_by_kind = {
            "time": f"{constraint} arrives before "
                    f"{domain[0] if domain else 'the work'} "
                    f"reaches {who}",
            "uncertainty": f"{constraint} resolves against "
                           f"{domain[0] if domain else who} "
                           f"after {who} commit",
            "difficulty": f"{constraint} lands on {who} at "
                          f"{domain[0] if domain else 'the start'}",
            "resource": f"{constraint} is spent on "
                        f"{domain[0] if domain else 'setup'} "
                        f"before {who} see "
                        f"{domain[1] if len(domain) > 1 else 'value'}"}
        b_fears = _fear_by_kind.get(_kind, constraint)
        b_objection = (
            f"who absorbs '{constraint}' ({_kind}) if it "
            f"binds -- {who}, or the "
            f"{domain[0] if domain else 'plan'} side?")
        b_neg_src = constraint + " " + " ".join(domain)
    else:
        b_fears = (f"{len(clauses)} clauses, none negative, "
                   f"and no stated wall beside "
                   f"{_domain_phrase(words, root)}")
        b_objection = (f"{who} have not been tested on "
                       f"{_domain_phrase(words, root)}: "
                       f"need={need}, wall=unstated")
        b_neg_src = " ".join(domain)
    perspectives = [{
        "role": f"beneficiary: {who}",
        "wants": _clip(b_wants, 85), "fears": _clip(b_fears, 85),
        "evidence_words": _p_merge(
            _p_evidence(b_src, pool, prefer=set(assoc), limit=2),
            _p_evidence(b_neg_src, pool,
                        prefer=_NEG_WORDS, limit=2))
            or domain[:3] or ["task"],
        "objection": _clip(b_objection, 115)}]

    # ---- operator / payer seat ----
    operator = next((w for w in words + assoc
                     if w in _OPERATOR_WORDS
                     and w.rstrip("s") != who.rstrip("s")), None)
    if operator is None:
        mem_toks = [t for c in clauses for t in _p_toks(c)]
        operator = next((w for w in mem_toks
                         if w in _OPERATOR_WORDS
                         and w.rstrip("s") != who.rstrip("s")),
                        None)
    wall = next((c for c in causes
                 if stated and constraint.split()[0]
                 in c.get("label", "")
                 or "owning past" in c.get("label", "")
                 or "one bet" in c.get("label", "")), None)
    _payer_lit = [w for w in assoc if w in _PAYER_WORDS][:3]
    if payer_clauses:
        o_wants = _clip(payer_clauses[0], 95)
        o_src = payer_clauses[0]
    elif stated:
        o_wants = ((f"{operator} holds " if operator else "")
                   + f"'{constraint}' ({_kind}) while "
                   + ", ".join(domain[:3])
                   + f" reaches {who}")
        o_src = constraint + " " + " ".join(domain)
    else:
        o_wants = ((f"{operator} runs " if operator
                    else "operator unnamed for ")
                   + f"{_domain_phrase(words, root)}"
                   + (f"; payer words lit: "
                      f"{', '.join(_payer_lit)}"
                      if _payer_lit else
                      "; payer side unlit")
                   + f"; need={need}")
        o_src = " ".join(domain)
    if wall:
        o_fears = _clip(wall.get("cause", ""), 95)
        o_objection = (
            f"{wall['label']} ({wall.get('source')}"
            + (f", {wall['evidence']}" if wall.get("evidence")
               else "")
            + f"): {_clip(wall.get('removal', ''), 60)}")
        o_neg_src = wall.get("label", "") + " " + constraint
    elif stated:
        _over = {
            "time": f"{constraint} consumed by "
                    f"{domain[0] if domain else 'preparation'} "
                    f"before {who} are served",
            "uncertainty": f"a hedge for {constraint} bought "
                           f"twice, once per branch of "
                           f"{domain[0] if domain else 'the plan'}",
            "difficulty": f"{constraint} split until "
                          f"{domain[0] if domain else 'the core'} "
                          f"never starts",
            "resource": f"spending past {constraint} on "
                        f"{domain[0] if domain else 'stock'} "
                        f"that {who} do not repay"}
        o_fears = _over.get(_kind, constraint)
        o_objection = (f"what stops at '{constraint}' for "
                       f"{_domain_phrase(words, root)} -- "
                       f"named in advance, or discovered?")
        o_neg_src = constraint + " " + " ".join(domain)
    else:
        o_fears = (f"{operator or 'operator'} beside "
                   f"{_domain_phrase(words, root)}: wall "
                   f"unstated, {len(payer_clauses)} payer "
                   f"clauses, payer associates "
                   f"{', '.join(_payer_lit) or 'none'}")
        o_objection = (
            f"{', '.join(_payer_lit)} lit beside "
            f"{_domain_phrase(words, root)} with no wall "
            f"stated: which of those binds "
            f"{operator or 'the operator'} first?"
            if _payer_lit else
            f"payer side unlit beside "
            f"{_domain_phrase(words, root)}: what does "
            f"{operator or 'the operator'} spend first, "
            f"budget, time or effort?")
        o_neg_src = " ".join(domain)
    perspectives.append({
        "role": ("operator/payer: " + operator if operator
                 else "operator/payer"),
        "wants": _clip(o_wants, 85), "fears": _clip(o_fears, 85),
        "evidence_words": _p_merge(
            _p_evidence(o_src, pool,
                        prefer=_PAYER_WORDS | set(domain), limit=2),
            _p_evidence(o_neg_src, pool,
                        prefer=_PAYER_WORDS | set(assoc), limit=2))
            or domain[:3] or ["task"],
        "objection": _clip(o_objection, 115)})

    # ---- sceptic seat: inversion / failure material, labelled ----
    earned = [c for c in causes
              if c.get("source") != "structural-prior"]
    worst = (earned or causes or [None])[0]
    if failures:
        thought = _clip(failures[0].get("thought", ""), 85)
        _fw = [t for t in _p_toks(thought)
               if t in _NEG_WORDS or t in domain][:4]
        s_objection = (
            f'"{thought}"'
            + (f" -- {'/'.join(_fw)} already happened"
               if _fw else "")
            + (f" ({len(failures)} failure markers)"
               if len(failures) > 1 else ""))
        s_fears = thought
        s_src = failures[0].get("thought", "")
    elif worst and earned:
        s_objection = (f"{worst['label']}"
                       + (f" [{worst['evidence']}]"
                          if worst.get("evidence") else "")
                       + f" ({worst.get('source')}, "
                         f"{len(earned)}/{len(causes)} causes "
                         f"earned): "
                       + _clip(worst.get("cause", ""), 60))
        s_fears = _clip(worst.get("cause", ""), 95)
        s_src = worst.get("label", "") + " " + \
            worst.get("evidence", "")
    elif worst:
        s_objection = (
            f"{worst['label']}: {_clip(worst.get('cause', ''), 60)}"
            f" -- {len(causes)} causes, 0 earned, beside "
            f"{_domain_phrase(words, root)}")
        s_fears = _clip(worst.get("cause", ""), 95)
        s_src = worst.get("label", "")
    else:
        s_objection = (
            f"0 failure markers, 0 inversion causes, "
            f"{len(counter)} counter items beside "
            f"{_domain_phrase(words, root)}")
        s_fears = (f"failure mode unnamed for "
                   f"{_domain_phrase(words, root)} "
                   f"(need={need})")
        s_src = " ".join(domain)
    s_wants = (_clip(worst.get("removal", ""), 95) if worst
               and worst.get("removal") else
               f"a check on {_domain_phrase(words, root)} "
               f"that could produce a failure marker "
               f"({len(counter)} counter items so far)")
    s_evidence = _p_evidence(s_src, pool,
                             prefer=_NEG_WORDS | set(domain)) \
        or domain[:3] or ["task"]
    perspectives.append({
        "role": "sceptic", "wants": _clip(s_wants, 85),
        "fears": _clip(s_fears, 85),
        "evidence_words": s_evidence,
        "objection": _clip(s_objection, 130)})
    # Addressed only if the plan material (headline/candidates/
    # non-inversion skeletons, passed in) names a distinctive
    # objection word -- domain words appear in every plan and
    # would mark every objection answered by mere topic contact.
    distinctive = [w for w in s_evidence
                   if w not in focus and w not in who.split()]
    if not distinctive:
        distinctive = [t for t in _p_toks(s_src)
                       if t in pool and t not in focus][:3]
    addressed = any(re.search(r"\b" + re.escape(w) + r"s?\b",
                              str(addressed_text or "").lower())
                    for w in distinctive)
    # Already surfaced counts: the no-failure-memory warning
    # quotes the same weak-guess label, and repeating it as a
    # second warning is payload, not a stronger guard. A lived
    # failure quoted as past memory is not the objection itself
    # ("name what is different"), so that one still surfaces.
    surfaced = bool(worst) and not earned and not failures and any(
        worst.get("label", "") in str(w) for w in warnings or ())
    sceptic_warning = (None if addressed or surfaced else
                       "sceptic objection unaddressed: "
                       + _clip(s_objection, 125))

    # ---- known person seat, only when their episodes lit ----
    try:
        people = store.people_list(limit=8) \
            if store is not None else []
    except Exception:
        people = []
    task_toks = set(_p_toks(task))
    best_person = None
    for person in people:
        name = str(person.get("name") or "").strip()
        if not name or name.lower() in ("agent", "bench"):
            continue
        named = name.lower() in task_toks
        if exclude_person and name.lower() == \
                str(exclude_person).lower() and not named:
            continue  # the calling agent is not a simulated seat
        try:
            episodes = store.person_episodes(name, limit=5)
        except Exception:
            episodes = []
        for ep in episodes:
            ep_words = set(ep.get("words") or []) | \
                set(_p_toks(ep.get("text", "")))
            overlap = ep_words & focus
            if named or len(overlap) >= 2:
                score = len(overlap) + (3 if named else 0)
                if best_person is None or score > best_person[0]:
                    best_person = (score, name, ep.get("text", ""), ep_words)
    if best_person:
        _, name, ep_text, ep_words = best_person
        pool |= set(_p_toks(ep_text)) | {name.lower()}
        ep_neg = _NEG_WORDS & set(_p_toks(ep_text))
        _overlap = sorted(ep_words & focus)[:3]
        p_fears = (_clip(ep_text, 95) if ep_neg else
                   f"{name}'s episode names "
                   f"{', '.join(_overlap) or 'no task word'} "
                   f"with no negative word"
                   + (f"; stated wall '{constraint}' "
                      f"({constraint_kind(constraint)})"
                      if stated else "; wall unstated"))
        p_objection = (
            f"{name}: \"{_clip(ep_text, 55)}\""
            + (f" -- overlap {', '.join(_overlap)}"
               if _overlap else ""))
        perspectives.append({
            "role": f"known person: {name}",
            "wants": _clip(ep_text, 85),
            "fears": _clip(p_fears, 85),
            "evidence_words": _p_evidence(
                ep_text, pool,
                prefer=set(domain) | _NEG_WORDS | _PAYER_WORDS)
                or domain[:3] or ["task"],
            "objection": _clip(p_objection, 130)})

    # ---- bias guards: named only on a real signal ----
    flags = []
    def add_flag(flag, detail, src):
        flags.append({"flag": flag, "detail": _clip(detail, 110),
                      "evidence_words": _p_evidence(
                          src, pool, prefer=set(domain)) or
                      domain[:3] or ["task"]})
    support = len(cases) + len(positive)
    if support and not counter:
        add_flag("one_sided_evidence",
                 f"{len(cases)} cases + {len(positive)} "
                 f"positive clauses, 0 counter items beside "
                 f"{_domain_phrase(words, root)} "
                 f"(need={need})",
                 " ".join(domain))
    if failures and support >= 2 and len(counter) == 1:
        add_flag("single_failure_availability",
                 f"1 failure marker against {len(cases)} cases "
                 f"+ {len(positive)} positive clauses: "
                 f"\"{_clip(failures[0].get('thought', ''), 50)}\"",
                 failures[0].get("thought", ""))
    if not stated:
        add_flag("unstated_constraint",
                 f"no wall stated beside "
                 f"{_domain_phrase(words, root)}; "
                 f"{len(payer_clauses)} payer clauses, "
                 f"need={need}",
                 " ".join(domain))
    lived_mem = [m for m in memories or []
                 if m.get("source") not in REQUEST_SOURCES]
    if len(book) >= 2 and not cases and not lived_mem:
        add_flag("book_only_evidence",
                 f"{len(book)} book arrows, 0 cases, "
                 f"0 lived memories beside "
                 f"{_domain_phrase(words, root)}: "
                 + "; ".join(_clip(b.get("fact", ""), 35)
                             for b in book[:2]),
                 " ".join(b.get("fact", "") for b in book[:2]))
    return {"perspectives": perspectives,
            "counter_evidence": counter,
            "bias_flags": flags,
            "sceptic_warning": sceptic_warning}

# Field method labels only: they guide which structure to
# search for, they are never emitted as a sentence. The old
# per-field paragraph was template thought with swapped
# words; a prior now reports its missing evidence instead.
FIELD_FRAME = {
    "life": "routine", "feelings": "recognition",
    "education": "feedback", "nature": "cycle",
    "business": "exchange", "mind": "open-loop",
    "health": "dose", "art": "retelling",
    "tech": "record", "cyber": "gate",
    "people": "trust", "science": "measurement",
    "sport": "rematch", "general": "ritual",
}
PEOPLE = ("customer customers student students farmer farmers people "
          "children patient patients user users visitor visitors "
          "shopkeeper shopkeepers neighbour neighbours family families "
          "worker workers").split()

_PLURAL = {"family": "families", "people": "people",
           "children": "children", "person": "people"}

def _beneficiary(words):
    # Skeletons use this as a plural subject throughout ("5 {who}",
    # "{who} get ..."), so it must actually be plural: naive +s
    # produced live "familys", and would make peoples/childrens;
    # singular "the person" broke every plural template
    # ("5 the person", "the person get value").
    hit = next((w for w in words if w in PEOPLE), None)
    if hit:
        if hit in _PLURAL:
            return _PLURAL[hit]
        return hit if hit.endswith("s") else hit + "s"
    if any(w.startswith("farm") for w in words):
        return "farmers"
    return "people"

def _scores(strength, field, grounded, need_match):
    # grounded may be a fraction: placement-only structure earns
    # a fraction of the bonus a mechanism arrow earns.
    g = max(0.0, min(1.0, float(grounded)))
    novelty = round(min(1.0, 0.45 + (0.3 if field not in
                        ("general", "world") else 0) +
                        0.25 * (1 - strength)), 3)
    usefulness = round(min(1.0, 0.45 + 0.3 * need_match +
                           0.2 * g), 3)
    coherence = round(min(1.0, 0.3 + 0.5 * strength +
                          0.2 * g), 3)
    return {"novelty": novelty, "usefulness": usefulness,
            "coherence": coherence,
            "score": round(.35 * novelty + .4 * usefulness +
                           .25 * coherence, 3)}

def _is_book_rel(r):
    return str(r.get("evidence") or "").startswith(
        ("conceptnet:", "wordnet:"))

def rel_source(r):
    """Evidence tier of one arrow, named honestly: lived/sensed
    ("relation"), asker-stated inside a request
    ("request-relation" -- specific, but the mind never lived
    it), or book ingest ("book-relation")."""
    ev = str(r.get("evidence") or "")
    if ev.startswith("inferred:isa:"):
        # isa-inherited row: tier is the underlying row's tier,
        # the inference itself is labelled on the row
        ev = ev[len("inferred:isa:"):]
    if ev.startswith("request:"):
        return "request-relation"
    return "book-relation" if _is_book_rel(
        {**r, "evidence": ev}) else "relation"

_REL_TIER = {"relation": 0, "request-relation": 1,
             "book-relation": 2}
STRUCTURE_SOURCES = ("relation", "request-relation",
                     "book-relation")

def foreign_request_arrow(r, task, task_words):
    """Asker-stated arrow from an unrelated earlier request.

    A request arrow is evidence about the request that stated
    it, not lived structure the mind may transfer anywhere: a
    tea-stall task stating queue --cause--> tea headed the next
    hospital task's hypotheses (groundedness 0.98) through the
    one shared word "queue", and its candidate mapped tea onto
    the hospital. The arrow is foreign here when an endpoint is
    not this task's own word and the stating request shares no
    other task concept beside the arrow's own endpoints -- one
    shared generic word is contact, not relevance. Arrows this
    task states, arrows between two task words, and arrows from
    a same-domain earlier request (other shared concepts) stay;
    lived and book arrows are untouched, so genuine analogy
    transfer from memory/book still works. The row stays in the
    store for tasks of its own domain; it only stops posing as
    grounded evidence for this one."""
    if rel_source(r) != "request-relation":
        return False
    ends = [str(r.get("a") or "").lower(),
            str(r.get("b") or "").lower()]
    forms = set()
    for w in task_words or ():
        w = str(w or "").lower()
        if w:
            forms |= {w, w + "s", w.rstrip("s")}
    if all(e in forms for e in ends):
        return False
    ev = str(r.get("evidence") or "")
    body = ev[len("request:"):] if ev.startswith(
        "request:") else ev
    if body.strip().lower() == str(task or "").strip().lower():
        return False
    def _norm(w):
        return w[:-1] if w.endswith("s") and len(w) > 4 else w
    # framing/verb/adjective overlap ("without", "more",
    # "help") is request syntax shared by every ask, not
    # domain relevance
    concepts = {_norm(w) for w in forms if len(w) > 2
                and is_concept(w) and w not in VERBS
                and w not in ADJ and w not in FRAMING_WORDS}
    concepts -= {_norm(e) for e in ends}
    stated = {_norm(t) for t in
              re.findall(r"[a-z][a-z-]*", body.lower())}
    return not (concepts & stated)

# Vague book links assert only that two words keep company.
# RelatedTo/context/derived/manner carry no transferable
# structure, yet market --related--> shop was a live bisociation
# core ("Use the 'market --related--> shop' link", mechanism
# repeating it twice) scored as book-relation structure, and
# antique --manner--> shop headed the relations list. They stay
# in the graph for activation; they never count as structure.
# Category links join them: customer --isa--> consumer headed a
# live tea-shop answer as the top idea ("Use 'customer' as a
# kind of 'consumer' for customers", scored book-relation
# grounded). Classification names what a thing is; it transfers
# no mechanism, and beside the task word it is a synonym echo.
# isa stays in the graph for activation; never structure.
# How much mechanism a relation type actually specifies, best
# first: a cause/block/requirement transfers; a category label
# (isa) barely does. Within lived/book, specific beats generic
# regardless of ingest weight.

# Containment (location/near/part/has) is placement, not action.
# It transfers only when it moves the associate somewhere the
# task did not already put it: cashier --location--> shop headed
# a live tea-shop answer ("Stage 'cashier' where 'shop' already
# is") -- the link merely explains why cashier activated. The
# same link to a non-task place (cashier at the market) is a
# real staging move and stays structure.
CONTAINMENT_RELS = {"location", "near", "part", "has", "has-part"}

# Definitional links say what a thing is / where it sits / what
# it is for. They transfer only when the far endpoint is NEW to
# this task: land --used-for--> farming headed a live farm answer
# ("Put 'land' to work for 'farming'") and cashier --location-->
# market a tea-shop one, where farming/market were already on the
# slate -- the link explains why the associate lit, it moves
# nothing. Causal/blocking/desire arrows are different: trust
# --cause--> return names a mechanism even when return is
# already in the task, so they stay structure inside the slate.
DEFINITIONAL_RELS = CONTAINMENT_RELS | {"used-for", "property",
                                        "similar"}

def is_tautological_containment(r, task_words):
    if r.get("rel") not in CONTAINMENT_RELS:
        return False
    return any(same_variant(x, t) for x in (r.get("a"), r.get("b"))
               for t in task_words or ())

def is_definitional_echo(r, context_words):
    """Definitional link whose endpoint the task already holds
    (task words or associate slate): activation explanation,
    not transferable structure."""
    if r.get("rel") not in DEFINITIONAL_RELS:
        return False
    return any(same_variant(x, t) for x in (r.get("a"), r.get("b"))
               for t in context_words or ())

def _twin_similar(r):
    # market --similar--> marketplace / bakery --similar-->
    # bakeshop / exam --similar--> examination: WordNet synonym
    # twins. Borrowing "what works for marketplace" to move
    # market transfers from itself -- echo, like isa, not
    # structure. Genuine analogy (music ~ language) shares no
    # stem and stays.
    if r.get("rel") != "similar":
        return False
    a, b = (r.get("a") or ""), (r.get("b") or "")
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n >= 4 and n >= min(len(a), len(b)) - 2

# Capabilities/desires whose object is harm to someone are risk
# knowledge, not a mechanism to stage: the capable operator
# reads "let 'animals' do what it can do: 'bite'", which headed
# a live farm answer (bisociation 0.793) ahead of every real
# mechanism. The arrow stays in memory (inversion can cite it
# as a failure cause); it never counts as transferable
# structure, whatever its source -- a lived "dog can bite" is
# a warning to manage, not a pattern to repeat. Useful
# capabilities (guard/carry/plow) and hunting (pest control)
# are untouched.
HARMFUL_ACTS = {"bite", "sting", "kill", "attack", "scratch",
                "poison", "harm", "hurt", "injure", "destroy",
                "steal", "cheat", "fight", "wound", "maul"}

def is_structure_rel(r):
    if r.get("rel") in ("capable", "goal", "desires",
                        "causes-desire") \
            and (r.get("b") or "").rstrip("s") in HARMFUL_ACTS:
        return False
    # A name endpoint is placement trivia, not transferable
    # structure ("farm --location--> utah" teaches a skeleton
    # nothing it can stage elsewhere). Book similar is
    # near-synonymy, not analogy: bubble --similar--> burp
    # and occupation --similar--> business headed live
    # answers, yet the link states no shared structure to
    # borrow -- like isa, it explains why a word lit. A lived
    # or asker-stated similarity (music ~ language) was
    # asserted as an analogy and stays structure.
    return (r.get("rel") not in VAGUE_RELS
            and not (r.get("rel") == "similar"
                     and rel_source(r) == "book-relation")
            and not _twin_similar(r)
            and is_concept(r.get("a") or "")
            and is_concept(r.get("b") or "")
            and not is_name_only(r.get("a") or "")
            and not is_name_only(r.get("b") or ""))


# Headline specificity of arrow endpoints. Stage5 audit: 7/26
# done headlines were one generic used-for arrow (water->drink)
# with task nouns swapped into the tail, and 4 were a property
# arrow whose far end was a bare proper name (moelfre, flygirls,
# ipiranga) or a generic role (member). A proper name denotes
# its bearer and connotes no transferable structure (Mill;
# Kripke's rigid designators): "make X the visible proof of Y"
# built on a name states no mechanism a reader can act on.
# Specificity is also distinct from concreteness: a mass noun
# like water is concrete but category-generic (Bolognesi et al.
# 2020, decoupling concreteness from categorical specificity),
# so a generic endpoint carries little information about THIS
# task unless the task itself anchors it. Rules, all general:
# a name-only endpoint (proper-only, or in no lexicon the mind
# holds and not named by the asker) is never headline material;
# a definitional arrow (used-for/property/symbol) with a generic
# or name-only endpoint the domain does not anchor is not
# headline material either; any other unanchored generic or
# foreign definitional arrow is demoted below specific,
# domain-anchored structure instead of leading by tier alone.
GENERIC_ENDPOINTS = {
    "water", "drink", "food", "level", "amount", "number",
    "thing", "things", "stuff", "way", "time", "day", "days",
    "life", "world", "place", "part", "kind", "home", "work",
    "energy", "power", "change", "growth", "result", "effect",
    "cause", "reason", "idea", "system", "process", "activity",
    "action", "event", "state", "condition", "quality",
    "property", "value", "type", "form", "group", "area",
    "side", "point", "case", "fact", "matter", "question",
    "problem", "solution", "member", "person", "people",
    "someone", "something", "others", "human", "humans",
    "health", "money", "price", "cost", "morning", "evening",
    "week", "weeks", "year", "years", "month", "months",
}
_DEFINITIONAL_HEADLINE_RELS = {"used-for", "property", "symbol"}

def _anchored_forms(words):
    out = set()
    for w in words or ():
        w = str(w or "").lower()
        if w:
            out |= {w, w + "s", w.rstrip("s")}
    return out

def endpoint_class(word, anchored=()):
    """specific | generic | name-only for one arrow endpoint.
    Anchored = the asker/domain itself names the word, so it is
    a referent of this task, not borrowed material."""
    w = str(word or "").lower()
    if not w:
        return "name-only"
    if w in _anchored_forms(anchored):
        return "generic" if w in GENERIC_ENDPOINTS else "specific"
    if is_name_only(w) or not is_lexicon_word(w):
        return "name-only"
    if w in GENERIC_ENDPOINTS:
        return "generic"
    return "specific"

def arrow_specificity(r, domain=(), task_words=()):
    """(headline_ok, demotion) for one arrow as headline
    material beside this domain. demotion 0 leads, 1 generic
    unanchored endpoint, 2 foreign definitional arrow."""
    a, rel, b = (str(r.get("a") or "").lower(), r.get("rel"),
                 str(r.get("b") or "").lower())
    anchored = list(domain or ()) + list(task_words or ())
    forms = _anchored_forms(anchored)
    a_anch, b_anch = a in forms, b in forms
    ca = endpoint_class(a, anchored)
    cb = endpoint_class(b, anchored)
    if (ca == "name-only" and not a_anch) or \
            (cb == "name-only" and not b_anch):
        return False, 3
    if rel in _DEFINITIONAL_HEADLINE_RELS and not (a_anch or b_anch) \
            and (ca != "specific" or cb != "specific"):
        # water->drink, dialect->member: neither end is this
        # task's, and at least one end is generic/name-only, so
        # the arrow names no concrete mechanism+object here
        return False, 3
    if rel in DEFINITIONAL_RELS and not (a_anch or b_anch):
        return True, 2
    if rel in DEFINITIONAL_RELS and (
            (ca == "generic" and not a_anch)
            or (cb == "generic" and not b_anch)):
        # demotion is for definitional material only: a
        # generic endpoint on a cause/requirement arrow is
        # still a mechanism (water causes crops to grow),
        # and demoting those reordered lived structure
        # below book rows on grounded tasks
        return True, 1
    return True, 0

def _usable_rels(w, rels, task_words=(), domain=None):
    """Structure relations touching w, lived before book, then
    by specificity. Book relations (ConceptNet/WordNet ingest)
    carry types the lived extractor never emits
    (isa/used-for/location/...); treating only the five lived
    types as structure left cores generic while
    structure_source claimed 'relation', and book arrows were
    quoted as 'lived' -- both dishonest. Vague types are not
    structure at all (see VAGUE_RELS)."""
    out, seen = [], set()
    def _weakened(r):
        # a belief revised down from a stronger version ranks
        # below an unweakened peer of the same tier/specificity;
        # its history stays on the row (belief_versions), it
        # just no longer leads as if nothing argued with it
        cur = float(r.get("weight") or 0)
        olds = [v["strength"] for v in belief_versions(r)
                if isinstance(v.get("strength"), (int, float))]
        return max((1.0 - cur / old for old in olds
                    if old > cur), default=0.0)
    _spec_domain = task_words if domain is None else domain
    for r in sorted(rels or [], key=lambda r: (
            _REL_TIER[rel_source(r)],
            arrow_specificity(r, _spec_domain)[1],
            REL_SPECIFICITY.get(r.get("rel"), 6),
            bool(r.get("inferred")), _weakened(r),
            -float(r.get("weight") or 0))):
        a, rel, b = r.get("a"), r.get("rel"), r.get("b")
        if w not in (a, b) or (a, rel, b) in seen:
            continue
        if not is_structure_rel(r):
            continue
        if not arrow_specificity(r, _spec_domain)[0]:
            continue  # name-only / generic foreign definitional
            # endpoint: activation company, not headline material
        other = b if a == w else a
        if rel == "cause" and b in BAD_OUTCOMES \
                and rel_source(r) == "book-relation":
            continue  # absurd/harmful book cause (love->deaths)
            # is corpus noise, not idea structure; lived harmful
            # arrows still feed inversion failure causes
        if rel in DEFINITIONAL_RELS and any(
                same_variant(other, t) for t in task_words or ()):
            continue  # definition/placement inside the task or
        # slate is why w lit, not a mechanism to transfer
        if w == b and rel_source(r) == "book-relation" and rel in (
                "used-for", "has", "has-part", "location", "near",
                "property", "requires", "capable", "goal",
                "desires", "causes-desire", "blocked-by",
                "symbol", "created-by", "entails", "receives",
                "subevent") and not any(
                same_variant(a, t) for t in task_words or ()):
            # Object-side book arrow: the associate is merely
            # the purpose/place/possession/property/prerequisite/
            # goal/block/step of a subject the task never
            # activated -- toilet --used-for--> waste headed a
            # farm answer ("put 'toilet' to work for 'waste'"),
            # watch --used-for--> time became idle capacity to
            # borrow on an exam task, banks --has--> customers
            # an empty-shop core, fiddle --requires--> practice
            # was cited on an exam task ("secure 'practice'
            # before 'fiddle'"). The skeleton ends up about
            # that unactivated subject, in the sense the book
            # meant, not the sense the task lit. The associate's
            # own outgoing arrow (road --used-for--> travelers,
            # practice --requires--> patience) transfers; a part
            # naming a component of the associate (harvest
            # --part--> farming) keeps the associate as frame
            # and stays; cause/opposite/similar name production
            # or a symmetric contrast, not a subject's property;
            # lived/request arrows were experienced or stated,
            # so their subject is real here. A subject the task
            # itself holds (exam --requires--> practice) is
            # activated, so its requirement is real structure.
            continue
        seen.add((a, rel, b)); out.append(r)
    return out

def _rel_operator(w, r, source="", domain=(), who=""):
    """(core_phrase, short_label) for one relation, composed
    from relation type, direction (is w the subject or the
    object), source tier (lived/request/book) and where the
    endpoints sit relative to the task domain -- the same
    relation type borrowed from lived memory onto a domain
    word does not read like a book link between two foreign
    ends."""
    a, rel, b = r["a"], r["rel"], r["b"]
    other = b if a == w else a
    dom = set(domain or ())
    w_dom, other_dom = w in dom, other in dom
    lived = source in ("relation", "memory", "lived")
    book = source == "book-relation"
    if rel == "cause":
        if a == w:
            core = (f"Stage '{w}' so '{b}' follows"
                    if not other_dom else
                    f"Pull '{w}' and watch '{b}', the "
                    f"domain end, follow")
        else:
            core = (f"Build the '{a}' trigger so '{w}' "
                    f"follows" if not w_dom else
                    f"'{w}' follows '{a}': build that "
                    f"trigger first")
        return core, f"the '{a}' trigger for '{b}'"
    if rel == "similar":
        if other_dom and not w_dom:
            core = (f"'{other}' already works here; "
                    f"carry its pattern across to '{w}'")
        elif w_dom and not other_dom:
            core = (f"Move '{w}' the way '{other}' is "
                    f"moved, pattern borrowed whole")
        elif lived:
            core = (f"Borrow what lived memory does "
                    f"for '{other}' to move '{w}'")
        elif book:
            core = (f"Test the book likeness of '{w}' "
                    f"and '{other}' as a working pattern")
        else:
            core = (f"Borrow what works for '{other}' "
                    f"to move '{w}'")
        return core, f"the '{other}' pattern moved to '{w}'"
    if rel == "opposite":
        # Contrast shape from where the poles sit: a domain
        # pole is worked against its foreign opposite, two
        # foreign poles are only a book/lived contrast to
        # test, and a named beneficiary turns the contrast
        # into a before/after they can see.
        if w_dom and not other_dom:
            core = (f"Work '{w}' toward its '{other}' "
                    f"edge and mark where it flips")
        elif other_dom and not w_dom:
            core = (f"'{other}' is already in play; bring "
                    f"its opposite '{w}' in beside it")
        elif lived:
            core = (f"Lived memory sets '{w}' against "
                    f"'{other}': stage that contrast")
        elif book:
            core = (f"Test the book contrast '{w}' / "
                    f"'{other}' on the ground")
        elif who and who != "people":
            core = (f"Show {who} '{w}' beside '{other}' "
                    f"and let the gap argue")
        else:
            core = (f"Use '{w}' against '{other}'"
                    if a == w else
                    f"Hold '{other}' up against '{w}' "
                    f"and use the contrast")
        return core, f"'{w}' held against '{other}'"
    if rel in ("part", "has", "has-part"):
        whole, part = (b, a) if rel == "part" else (a, b)
        core = (f"Embed '{part}' inside the '{whole}' "
                f"routine" if whole in dom else
                f"Build the '{whole}' routine around "
                f"its '{part}' part")
        return core, f"'{part}' embedded in '{whole}'"
    if rel == "property":
        core = (f"Make '{other}' the visible proof of "
                f"'{w}'" if not book else
                f"Show '{w}' through its '{other}' "
                f"property, book-held")
        return core, f"'{other}' as proof of '{w}'"
    if rel in ("isa", "kind"):
        core = (f"Use '{a}' as a kind of '{b}'"
                if a == w else
                f"Treat '{w}' through its kind '{a}'")
        return core, f"'{a}' as a kind of '{b}'"
    if rel == "used-for":
        core = (f"Put '{a}' to work for '{b}'"
                if a == w else
                f"'{b}' is what '{a}' serves: stage "
                f"that use")
        return core, f"'{a}' put to work for '{b}'"
    if rel == "capable":
        core = (f"Let '{a}' do what it can do: '{b}'"
                if a == w else
                f"'{b}' is within '{a}'s reach: use it")
        return core, f"what '{a}' can do ('{b}')"
    if rel in ("location", "near"):
        core = (f"Stage '{a}' where '{b}' already is"
                if b in dom or a == w else
                f"Move the work to '{b}', where '{a}' "
                f"sits")
        return core, f"'{a}' staged at '{b}'"
    if rel == "requires":
        core = (f"Secure '{b}' before '{a}'"
                if a == w else
                f"'{a}' waits on '{b}': secure '{b}' "
                f"first")
        return core, f"'{b}' secured before '{a}'"
    if rel in ("goal", "desires", "causes-desire"):
        core = (f"Aim '{a}' at '{b}'" if a == w else
                f"'{b}' is the aim: point '{a}' at it")
        return core, f"'{a}' aimed at '{b}'"
    if rel == "blocked-by":
        core = (f"'{b}' is blocking '{a}': clear that "
                f"path" if a == w else
                f"Clear '{b}' so '{a}' can move")
        return core, f"'{b}' cleared from '{a}'"
    if rel == "subevent":
        core = (f"Embed '{b}' as a step inside '{a}'"
                if a == w else
                f"'{b}' inside '{a}': make it a named "
                f"step")
        return core, f"'{b}' as a step in '{a}'"
    if rel == "symbol":
        return (f"Make '{a}' the visible symbol of '{b}'",
                f"'{a}' as symbol of '{b}'")
    if rel == "created-by":
        core = (f"Let '{b}' create '{a}'" if a == w else
                f"'{a}' comes from '{b}': work at "
                f"'{b}'")
        return core, f"'{a}' created by '{b}'"
    if rel == "entails":
        return (f"Start '{a}' so '{b}' must follow",
                f"'{a}' entailing '{b}'")
    if rel == "receives":
        return (f"Direct '{b}' onto '{a}'",
                f"'{b}' received by '{a}'")
    return (f"Use the '{a} --{rel}--> {b}' link",
            f"the '{a} --{rel}--> {b}' link")


def _lived_structure(w, field, rels, mem, task_words=(),
                     why="", strength=None, domain=(),
                     why_kind="", anchor=""):
    """(structure_text, source) transferred from THIS word's own
    relations/memory, not its field label. Lived arrows first;
    book arrows are labelled book, never 'lived'. No structure
    -> labelled weak field prior."""
    ranked = _usable_rels(w, rels, task_words, domain=domain)
    # Second arrow must add a different mechanism, not restate
    # the first (bread/fruit both --location--> market).
    usable = ranked[:1] + [r for r in ranked[1:]
                           if r["rel"] != ranked[0]["rel"]][:1] \
        if ranked else []
    if usable:
        parts = []
        for r in usable:
            kind = {"relation": "lived arrow",
                    "request-relation": "asker-stated arrow",
                    "book-relation": "book link"}[rel_source(r)]
            core, _ = _rel_operator(w, r, source=rel_source(r), domain=domain)
            if r["rel"] == "opposite" and kind == "lived arrow":
                # operator already names both poles; the
                # provenance tag trails it instead of a
                # second restatement of the same contrast
                parts.append(
                    f"{core} (lived contrast "
                    f"'{r['a']}'/'{r['b']}')")
            elif r["rel"] in ("cause", "causes") and \
                    kind == "lived arrow":
                parts.append(
                    f"{core} (lived cause "
                    f"'{r['a']} -> {r['b']}')")
            elif kind == "book link":
                parts.append(
                    f"book link '{r['a']} --{r['rel']}--> "
                    f"{r['b']}': {core[0].lower()}{core[1:]}")
            elif len(usable) > 1:
                parts.append(
                    f"{kind} '{r['a']} --{r['rel']}--> "
                    f"{r['b']}': {core[0].lower()}{core[1:]}")
            else:
                parts.append(
                    f"{core[0].lower()}{core[1:]} "
                    f"({kind} '{r['a']} --{r['rel']}--> "
                    f"{r['b']}')")
        source = min((rel_source(r) for r in usable),
                     key=lambda x: _REL_TIER[x])
        return "; ".join(parts), source
    if mem:
        return (f"lived: \"{_clip(mem['gist'],80)}\""), "memory"
    _dom = ", ".join(domain[:3]) or "the task"
    _label = FIELD_FRAME.get(field, "ritual")
    _str = f"{strength:.2f}" if strength is not None else "?"
    # Structure follows how the associate lit: an activation
    # path, a meaning neighbour, episode company, a bridge,
    # field spread and distant fill are different evidence,
    # and the prior sentence is built from that difference
    # plus strength band and how much domain it must join.
    _kind = why_kind or (
        "path" if why.startswith("activation path") else
        "semantic" if why.startswith("meaning close to") else
        "companion" if why.startswith("lived beside") else
        "distant" if "distant on purpose" in why
        or why.startswith("grounded") else "spread")
    _anch = anchor or w
    _ev = {
        "path": f"reached from '{_anch}' with no arrow "
                f"of its own held",
        "semantic": f"meaning-near '{_anch}', itself "
                    f"holding no structure",
        "companion": f"episode company of '{_anch}', "
                     f"which is not an arrow from '{w}'",
        "bridge": f"bridged from '{_anch}' but no usable "
                  f"structure transfers",
        "distant": "distant fill with no task path",
        "faint": f"only faint {field} activation",
        "spread": f"{field} spread without a named path",
    }.get(_kind, f"{field} associate")
    _clauses = [(0.8, f"'{w}' {_ev}")]
    if strength is not None and strength >= 0.5:
        _clauses.append((strength,
                         f"lit strongly at {_str} despite "
                         f"the missing structure"))
    elif strength is not None and strength < 0.2:
        _clauses.append((0.55,
                         f"strength only {_str}, near "
                         f"the slate floor"))
    elif strength is not None:
        _clauses.append((0.4, f"strength {_str}"))
    if len(domain) >= 3:
        _clauses.append((0.6,
                         f"nothing joins it to {_dom}"))
    elif domain:
        _clauses.append((0.5,
                         f"{_dom} unjoined by it"))
    _clauses.append((0.45,
                     f"{_label} is a search label here, "
                     f"not evidence"))
    _clauses.sort(key=lambda c: -c[0])
    text = (f"weak {field} prior: "
            + "; ".join(c[1] for c in _clauses[:3]))
    return text, "field-prior"

# A prior request is not a lived pattern: quoting an earlier
# agent-task/agent-ask episode as "lived episode pattern" is the mind
# echoing what it was asked, not transferring experience. Reports and
# sensed/observed episodes are lived; requests stay visible as
# activated memories (labelled by source) but lend no structure.

def _lived_mem(memories, w):
    """First lived (non-request) memory mentioning w as a word.
    Substring matching lied too: "care" inside "scared", "art"
    inside "part" counted as structure for those associates."""
    pat = re.compile(r"\b" + re.escape(w) + r"s?\b")
    return next((m for m in memories
                 if m.get("source") not in REQUEST_SOURCES
                 and pat.search(m["gist"].lower())), None)

def _has_structure(w, rel_by_word, memories, task_words=()):
    if _usable_rels(w, rel_by_word.get(w) or [], task_words):
        return True
    return _lived_mem(memories, w) is not None

# Structure is not binary. "Stage 'water' where 'rain' already
# is" (location only) headed a live farm answer with the same
# grounded bonus and slate priority as a causal arrow, because
# _has_structure was True/False and strength broke the tie.
# Rank by what the best arrow actually transfers: mechanism
# (cause/block) > requirement/use > composition/analogy and
# lived pattern > property > placement. Placement still counts
# as weak structure; it no longer outranks mechanism.
_STRUCTURE_RANK = {"cause": 3.0, "opposite": 3.0,
                   "blocked-by": 3.0, "requires": 2.0,
                   "used-for": 2.0, "capable": 2.0, "goal": 2.0,
                   "desires": 2.0, "causes-desire": 2.0,
                   "entails": 2.0, "symbol": 2.0,
                   "created-by": 2.0, "receives": 2.0,
                   "part": 1.5, "has": 1.5, "has-part": 1.5,
                   "subevent": 1.5, "similar": 1.5,
                   "property": 1.0, "location": 0.5, "near": 0.5}

def _structure_rank(w, rel_by_word, memories, task_words=(), domain=None):
    usable = _usable_rels(w, rel_by_word.get(w) or [], task_words, domain=domain)
    rank = max((_STRUCTURE_RANK.get(r["rel"], 1.0)
                for r in usable), default=0.0)
    if len({r["rel"] for r in usable}) > 1:
        rank += 0.25  # a second, different mechanism adds a little
    if _lived_mem(memories, w) is not None:
        rank = max(rank, 1.5)
    return rank

# ---- groundedness: relevance, confidence, belief history ----
# One assessor for every surface that cites a chain (ask,
# headline skeleton, association): a chain earns confidence
# only from its own typed steps -- continuity from the
# subject, relation specificity, direction, source tier
# (lived above asker-stated above book, book always labelled),
# evidence that actually contains both connection tokens, and
# whether the end reaches what was asked about. A mechanism
# end that reaches neither the target nor its known company
# is a true fact answering a different question: capped and
# abstained, however specific its arrow looks alone. Nothing
# here is worded from a frame; every number is computed from
# the rows handed in, and no history is invented -- belief
# versions surface only fields the row itself carries.
_CHAIN_RANK = {**_STRUCTURE_RANK, "intervention": 3.0,
               "causes": 3.0, "prevents": 3.0, "solves": 3.0,
               "isa": 0.3, "kind": 0.3, "related": 0.2,
               "similar": 0.8, "context": 0.1, "derived": 0.1,
               "manner": 0.3, "near": 0.5}

def _variant_hit(word, pool):
    return any(word and p and same_variant(word, p)
               for p in pool or ())

def _token_in(text, word):
    if not word:
        return False
    low = str(text or "").lower()
    w = str(word).lower()
    return bool(re.search(r"\b" + re.escape(w) + r"s?\b", low)
                or re.search(r"\b" + re.escape(w.rstrip("s"))
                             + r"s?\b", low))

def belief_versions(row):
    """Version history a belief row itself carries, normalised
    additive: old strength, the evidence that held/weakened
    it, and the tick/time when known. A weakened link keeps
    its losing version reachable instead of being silently
    erased; a row with no recorded history returns [] --
    history is surfaced, never fabricated."""
    if not isinstance(row, dict):
        return []
    out = []
    def _one(v):
        if not isinstance(v, dict):
            return
        entry = {}
        for src, dst in (("strength", "strength"),
                         ("weight", "strength"),
                         ("old_strength", "strength"),
                         ("previous_weight", "strength"),
                         ("evidence", "evidence"),
                         ("tick", "tick"), ("ts", "tick"),
                         ("when", "tick"), ("source", "source"),
                         ("reason", "reason")):
            if v.get(src) is not None and dst not in entry:
                entry[dst] = v[src]
        if entry:
            if row.get("a") and row.get("b"):
                entry.setdefault("a", row["a"])
                entry.setdefault("rel", row.get("rel"))
                entry.setdefault("b", row["b"])
            out.append(entry)
    for key in ("belief_versions", "versions", "history",
                "version_history"):
        for v in row.get(key) or ():
            _one(v)
    if isinstance(row.get("weakened"), dict):
        _one(row["weakened"])
    _prev = next((row[k] for k in ("previous_weight",
                                   "weakened_from",
                                   "old_strength")
                  if row.get(k) is not None), None)
    if _prev is not None and not any(
            e.get("strength") == _prev for e in out):
        _one({"strength": _prev,
              "evidence": row.get("previous_evidence")
              or row.get("weakened_evidence"),
              "tick": row.get("weakened_tick")
              or row.get("previous_tick")})
    return out

def chain_groundedness(rows, nodes=None, subject=(), target=(),
                       target_neighbours=(), evidence_text=None,
                       require_target=False):
    """Assess one cited chain from its own evidence.

    rows: typed relation dicts (a/rel/b/weight/evidence).
    nodes: the walked path, subject first; derived from the
    rows when omitted. subject/target: what was asked about;
    target_neighbours: words the target is known to keep
    company with, so a mechanism end beside the target counts
    as reaching it and an end beside nothing asked about does
    not. require_target (ask): an end reaching neither target
    nor its company abstains. Returns confidence on every
    path (including empty/weak), relevance, continuity,
    source mix, faithful evidence containing both connection
    tokens, belief_versions, and an abstain verdict."""
    rows = [r for r in rows or () if isinstance(r, dict)
            and r.get("a") and r.get("b")]
    if not nodes and rows:
        nodes = [rows[0]["a"]]
        for r in rows:
            nodes.append(r["b"] if same_variant(r["a"], nodes[-1])
                         else r["a"])
    nodes = [str(n) for n in nodes or () if n]
    connection = ([nodes[0], nodes[-1]] if len(nodes) >= 2
                  else list(nodes))
    versions = []
    for r in rows:
        versions.extend(belief_versions(r))
    if not rows or len(nodes) < 2:
        return {"confidence": 0.1 if nodes else 0.0,
                "abstain": True, "status": "low_confidence",
                "relevance": 0.0, "continuity": 0.0,
                "specificity": 0.0, "source_mix": {},
                "source": None, "connection": connection,
                "evidence": evidence_text or "",
                "evidence_faithful": bool(
                    evidence_text and connection and all(
                        _token_in(evidence_text, c)
                        for c in connection)),
                "belief_versions": versions,
                "reaches_target": False}
    # continuity: each row must join its two walked nodes
    steps = []
    for i, r in enumerate(rows):
        if i + 1 >= len(nodes):
            steps.append(0.0)
            continue
        ends = {r["a"], r["b"]}
        joined = (_variant_hit(nodes[i], ends)
                  and _variant_hit(nodes[i + 1], ends)
                  and not same_variant(nodes[i], nodes[i + 1]))
        steps.append(1.0 if joined else 0.0)
    continuity = sum(steps) / len(steps)
    # specificity per step, with one structural exception: a
    # multi-step chain whose last step is the intermediate
    # BEING a kind of the target (seed -> embryo, embryo isa
    # plant, asked about plants) arrives by becoming, not by
    # a label stuck on afterwards -- that step specifies the
    # arrival the way a composition step does. A lone isa
    # arrow, an isa into some other class, and a vague
    # related/similar arrival keep their low rank.
    _ranks = [min(3.0, _CHAIN_RANK.get(r.get("rel"), 1.0))
              for r in rows]
    if len(rows) >= 2 and len(nodes) >= 2 \
            and rows[-1].get("rel") in ("isa", "kind") \
            and same_variant(rows[-1]["a"], nodes[-2]) \
            and _variant_hit(rows[-1]["b"], target):
        _ranks[-1] = max(_ranks[-1], 1.5)
    specificity = sum(_ranks) / (3.0 * len(rows))
    # a specific arrow walked backwards is weaker evidence
    # for the direction claimed than one running with the walk
    backward = sum(
        1 for i, r in enumerate(rows)
        if i + 1 < len(nodes)
        and _CHAIN_RANK.get(r.get("rel"), 1.0) >= 2.0
        and not same_variant(r["a"], nodes[i]))
    direction = 1.0 - 0.5 * backward / len(rows)
    tiers = [rel_source(r) for r in rows]
    source_mix = {t: tiers.count(t) for t in sorted(set(tiers))}
    source = min(tiers, key=lambda t: _REL_TIER[t])
    source_factor = {"relation": 1.0, "request-relation": 0.93,
                     "book-relation": 0.86}[source]
    if len(set(tiers)) > 1 and "relation" in tiers:
        source_factor = min(1.0, source_factor + 0.05)
    weight = sum(min(1.0, max(0.0, float(r.get("weight")
                                         or 0.5)))
                 for r in rows) / len(rows)
    subject_hit = (_variant_hit(nodes[0], subject)
                   or any(_variant_hit(r[k], subject)
                          for r in rows for k in ("a", "b")))
    target_hit = _variant_hit(nodes[-1], target)
    neighbour_hit = any(_variant_hit(n, target_neighbours)
                        for n in nodes[1:])
    reaches = bool(target_hit or neighbour_hit)
    relevance = ((0.45 if subject_hit else 0.0)
                 + (0.4 if target_hit else
                    0.28 if neighbour_hit else
                    0.1 if _CHAIN_RANK.get(
                        rows[-1].get("rel"), 1.0) >= 2.0
                    else 0.0)
                 + (0.15 if continuity == 1.0 else 0.0))
    relevance = min(1.0, relevance)
    evidence = evidence_text
    if evidence is None:
        evidence = "; ".join(
            f"[{rel_source(r)}] {r['a']} --{r.get('rel')}--> "
            f"{r['b']}" for r in rows)
    faithful = all(_token_in(evidence, c) for c in connection)
    conf = (0.16 + 0.32 * specificity + 0.24 * relevance
            + 0.16 * continuity + 0.08 * weight
            + 0.04 * direction) * source_factor
    conf -= 0.05 * (len(rows) - 1)  # each extra hop can break
    conf -= 0.07 * sum(1 for r in rows if r.get("inferred"))
    # a belief weakened from a stronger version is held more
    # tentatively than its current weight alone says
    for r in rows:
        for v in belief_versions(r):
            old = v.get("strength")
            cur = r.get("weight")
            if isinstance(old, (int, float)) and \
                    isinstance(cur, (int, float)) and old > cur:
                conf -= min(0.25, 0.3 * (old - cur)
                            / max(old, 0.01))
    if not faithful:
        # cited evidence that does not contain both ends of
        # the connection it claims cannot carry a done answer
        conf = min(conf * 0.6, 0.4)
    # caps: what this evidence shape can never claim
    if continuity < 1.0:
        conf = min(conf, 0.25)
    if specificity < 0.2:
        conf = min(conf, 0.35)  # vague company-keeping only
    if subject and not subject_hit:
        conf = min(conf, 0.3)
    if require_target and target and not reaches:
        conf = min(conf, 0.4)
    cap = {"relation": 0.92, "request-relation": 0.82,
           "book-relation": 0.74}[source]
    if len(set(tiers)) > 1 and "relation" in tiers:
        cap = max(cap, 0.85)  # lived corroborates the book step
    conf = round(max(0.0, min(cap, conf)), 3)
    abstain = conf < 0.45 or (require_target and bool(target)
                              and not reaches)
    return {"confidence": conf, "abstain": abstain,
            "status": "low_confidence" if abstain else "done",
            "relevance": round(relevance, 3),
            "continuity": round(continuity, 3),
            "specificity": round(specificity, 3),
            "source_mix": source_mix, "source": source,
            "connection": connection, "evidence": evidence,
            "evidence_faithful": faithful,
            "belief_versions": versions,
            "reaches_target": reaches}

def ask_confidence(rows=(), nodes=None, subject=(), target=(),
                   target_neighbours=(), evidence_text=None,
                   lived_episodes=0, recognised=True,
                   episode_overlap=0, mechanism=False,
                   mechanism_company=0):
    """Confidence present on every ask path, calibrated from
    the chain actually walked and the evidence mix actually
    retrieved. No chain / unrecognised question: honest low,
    never absent (unrecognised is exactly 0.0). Lived
    episodes joining the subject raise it above book alone;
    they never raise a chain whose end reaches nothing
    asked about past the abstain cap. Two evidence shapes
    the bare chain score cannot see are assessed here, from
    their own counts: lived episodes that themselves join
    >=2 question concepts (episode_overlap) are a grounded
    answer even without a typed arrow, and a specific
    mechanism chain out of the subject (mechanism=True) is
    a partial answer capped below a chain that reaches the
    target -- the unjoined concept stays named by caller.
    mechanism_company counts specific neighbours the
    mechanism nodes share with the other concepts asked
    about (caller-measured, hub company excluded): a chain
    whose specific step runs with the walk and whose end
    sits beside the target's own company reaches the
    target's neighbourhood even when no step lands on the
    target itself, so averaging its connector step into
    specificity must not abstain it. A vague related/
    similar-only chain has no specific step and stays low
    however much company it keeps.
    """
    if not recognised:
        return {"confidence": 0.0, "abstain": True,
                "status": "low_confidence", "relevance": 0.0,
                "source_mix": {}, "connection": list(nodes or ()),
                "evidence": evidence_text or "",
                "evidence_faithful": False,
                "belief_versions": [], "reaches_target": False}
    g = chain_groundedness(
        rows, nodes, subject=subject, target=target,
        target_neighbours=target_neighbours,
        evidence_text=evidence_text,
        require_target=not mechanism)
    if mechanism and rows and not g["reaches_target"]:
        # partial mechanism: specific, continuous, subject-
        # anchored steps earn done at a cap below reaching
        # the target; vague company-keeping still abstains.
        # Specificity is earned either on average (a lone
        # composition/capability step) or by one specific
        # step running with the walk whose mechanism sits
        # beside the target's specific company -- the vague
        # connector that located the mechanism (leaf related
        # plant, earth related planet) is not the mechanism.
        _walk = [str(n) for n in nodes or () if n]
        _specific_step = any(
            _CHAIN_RANK.get(r.get("rel"), 1.0) >= 1.5
            and i + 1 < len(_walk)
            and same_variant(r.get("a") or "", _walk[i])
            for i, r in enumerate(rows)
            if isinstance(r, dict))
        g = {**g, "mechanism_company": int(
            mechanism_company or 0)}
        if g["continuity"] == 1.0 and g["relevance"] >= 0.45 \
                and (g["specificity"] >= 0.5
                     or (_specific_step
                         and mechanism_company >= 1)):
            g = {**g, "confidence": round(min(
                0.68, max(g["confidence"], 0.46)), 3)}
            g["abstain"] = g["confidence"] < 0.45
            g["status"] = ("low_confidence" if g["abstain"]
                           else "done")
        else:
            g = {**g, "confidence": round(min(
                g["confidence"], 0.4), 3),
                "abstain": True, "status": "low_confidence"}
    if lived_episodes and episode_overlap >= 2:
        # the episode itself joins the asked concepts: that
        # join is the evidence, typed arrow or not. More
        # shared concepts and corroborating episodes raise
        # it; a held typed row beside it raises it further,
        # capped by the lived tier.
        ep_conf = (0.40 + 0.09 * min(4, episode_overlap)
                   + 0.04 * min(3, lived_episodes)
                   + (0.06 if rows else 0.0))
        conf = round(min(0.88, max(g["confidence"]
                                   if g["reaches_target"]
                                   else 0.0, ep_conf)), 3)
        g = {**g, "confidence": conf,
             "abstain": conf < 0.45,
             "status": "low_confidence" if conf < 0.45
             else "done",
             "relevance": round(max(g["relevance"],
                                    min(1.0, 0.3 * episode_overlap)), 3)}
    elif lived_episodes and g["reaches_target"]:
        g = {**g, "confidence": round(min(
            0.92, g["confidence"]
            + 0.06 * min(3, lived_episodes)), 3)}
        g["abstain"] = g["confidence"] < 0.45
        g["status"] = ("low_confidence" if g["abstain"]
                       else "done")
    elif lived_episodes and not rows:
        # lived company without a typed chain or a concept
        # join: real, but it joins nothing by itself
        g = {**g, "confidence": round(min(
            0.4, 0.18 + 0.06 * min(3, lived_episodes)), 3),
            "abstain": True, "status": "low_confidence"}
    return g

# Outcomes a lived arrow can point at that count as failure here.
# Generic on purpose (harm vocabulary, not domain answers).
BAD_OUTCOMES = THREAT_WORDS | {
    "waste", "loss", "debt", "boredom", "loneliness", "failure",
    "fail", "damage", "harm", "stress", "confusion", "delay",
    "waiting", "dropout", "death", "deaths", "kill", "kills",
    "disease", "illness", "poison", "attack", "attacks"}

def _need_signal(need, who, root):
    """Observable return behaviour for a need, so an untested
    route's removal names what to watch for this need."""
    obj = root.get("object", "")
    return {
        "competence": f"{who} doing {obj} unaided next time",
        "belonging": f"{who} returning to {obj} with others",
        "autonomy": f"{who} choosing {obj} unprompted",
        "security": f"{who} trusting {obj} on a bad day",
        "income": f"{who} paying for {obj} again",
        "health": f"{who} keeping {obj} up when tired",
    }.get(need, f"{who} coming back to {obj} unprompted")

def _failure_causes(words, root, associations, rel_by_word,
                    failures, who, constraint, need, memories=()):
    """Inversion causes earned from evidence, worst first.

    Inversion was the same five hand-written causes and the same
    core concept on every task, scored grounded=True by fiat --
    template thought, exactly what bisociation was fixed for.
    Now: lived failure markers first, then lived arrows into bad
    outcomes (cause) and protective arrows whose loss reopens the
    bad outcome (opposite = prevents/reduces), then structural
    causes named by this task's constraint kind / need / object,
    labelled as priors. No evidence -> honest structural-prior."""
    out, seen = [], set()
    def add(label, cause, removal, source, evidence=""):
        if label in seen or len(out) >= 5:
            return
        seen.add(label)
        out.append({"label": label, "cause": cause,
                    "removal": removal, "source": source,
                    "evidence": evidence})
    for m in failures or []:
        thought = _clip(m.get("thought", ""), 70)
        # A failure marker about the mind/agent attempting
        # is not a cause in the task's world, however it
        # reached this list: it headlined inversion cores
        # and candidates ("the failed pattern blocks
        # students: Fourth JagMind attempt") on tasks whose
        # only meta word was an ordinary "system".
        if thought and is_internal_episode(
                thought, "", words):
            continue
        if thought:
            _toks = [t for t in re.findall(r"[a-z]+", thought.lower())
                     if t in words or t in
                     [a["word"] for a in associations]][:3]
            add("the failed pattern",
                f'"{thought}"'
                + (f" ({', '.join(_toks)} in both the marker "
                   f"and this task)" if _toks else ""),
                f"change the { _toks[0] if _toks else root['object']} "
                f"element of that pattern for {who}, then "
                f"re-read {_domain_phrase(words, root)}",
                "failure-memory", thought)
    # lived arrows touching task words / associates
    focus = list(words) + [a["word"] for a in associations]
    rels, rseen = [], set()
    for w in focus:
        for r in rel_by_word.get(w) or []:
            key = (r.get("a"), r.get("rel"), r.get("b"))
            if key not in rseen and is_concept(r.get("a", "")) \
                    and is_concept(r.get("b", "")) \
                    and not is_name_only(r.get("a", "")) \
                    and not is_name_only(r.get("b", "")):
                rseen.add(key); rels.append(r)
    rels.sort(key=lambda r: _REL_TIER[rel_source(r)])
    for r in rels:  # harmful arrow: a leads to a bad outcome
        if r["rel"] == "cause" and r["b"] in BAD_OUTCOMES:
            add(f"{r['a']} -> {r['b']}",
                f"{r['a']} producing {r['b']} beside "
                f"{_domain_phrase(words, root)} "
                f"({rel_source(r)} arrow)",
                f"interrupt {r['a']} before {r['b']} reaches "
                f"{who}; {need} is the need at stake",
                rel_source(r),
                f"{r['a']} --cause--> {r['b']}")
    for r in rels:  # protective arrow: losing a reopens b
        if r["rel"] == "opposite" and r["b"] in BAD_OUTCOMES:
            add(f"losing {r['a']}",
                f"{r['b']} returning to "
                f"{_domain_phrase(words, root)} once "
                f"{r['a']} lapses ({rel_source(r)} arrow)",
                f"keep {r['a']} in place for {who} while "
                f"{root['object']} is moved; watch {r['b']}",
                rel_source(r),
                f"{r['a']} --opposite--> {r['b']}")
    # The wall cause was the same sentence for every task with
    # the same constraint kind ("owning past 'low budget'"),
    # even when memory held the exact material that wall would
    # waste. Ground it in the same named material the relax
    # move borrows/ranks/splits -- but only claim a non-prior
    # source on a lived/book/request arrow or lived memory.
    # Bare associates may name the parts (time/difficulty/
    # inferred, where associates legitimately are the parts)
    # while the cause itself stays a labelled prior; they are
    # never dressed up as idle capacity or uncertainty poles.
    kind = constraint_kind((root.get("constraints") or [""])[0]
                           if not root.get("constraints_inferred")
                           else "none stated")
    # A negative wall ("no electricity", "without building
    # new rooms") forbids a means; it is not a spendable
    # amount. The resource wording spliced it into verb
    # slots -- "owning past no electricity to", "spending
    # past no electricity to" -- nonsense that then rode
    # into candidates. It is a channel wall: what the plan
    # may not use decides the channel, as with access.
    if kind == "resource" and re.match(
            r"(?:no|without|never|cannot|can't|not)\b",
            str(constraint or "").lower()):
        kind = "access"
    lit = sorted((a for a in associations
                  if not _is_distant(a)),
                 key=lambda x: -x["strength"])
    context = list(words) + [a["word"] for a in associations]
    def evidence_of(w):
        mem = _lived_mem(memories, w)
        if mem:
            return "memory", f"memory: {_clip(mem['gist'],70)}"
        usable = _usable_rels(w, rel_by_word.get(w) or [], context,
                              domain=_domain_words(words, root))
        if usable:
            r = usable[0]
            return rel_source(r), f"{r['a']} --{r['rel']}--> {r['b']}"
        return None, ""
    ground = _relax_grounding(kind, associations, rel_by_word,
                              memories, context,
                              domain=_domain_words(words, root))
    gn = ground["names"]
    strong = ground["source"] in ("relation", "memory",
                                  "request-relation",
                                  "book-relation")
    named = ("'" + "', '".join(gn) + "'") if gn else ""
    parts = gn if (strong or kind in ("time", "difficulty",
                                      "inferred")) else []
    _dom = _domain_phrase(words, root)
    _ev = ground["evidence"]
    wall = {
        "time": (f"spending {constraint} evenly"
                 + (f" across {named}" if parts else ""),
                 f"{constraint} spread over "
                 + (named if parts else _dom)
                 + f" leaves {who} with no finished "
                   f"{root['object']} ({ground['source']})",
                 f"order {named if parts else _dom} by payoff "
                 f"inside {constraint}; {need} decides what "
                 f"waits"),
        "uncertainty": (
            f"one bet: '{gn[0]}' over '{gn[1]}'"
            if strong and len(gn) >= 2
            else f"one bet on {constraint}",
            f"{gn[0]} planned, {gn[1]} unplanned, beside "
            f"{_dom} ({_ev})"
            if strong and len(gn) >= 2
            else f"{constraint} treated as settled for "
                 f"{_dom}; {who} carry the downside",
            f"{gn[0]} branch and {gn[1]} branch both priced "
            f"for {who} before committing"
            if strong and len(gn) >= 2
            else f"price both outcomes of {constraint} for "
                 f"{_dom}; hedge the costlier one"),
        "difficulty": (f"the whole {constraint} at once"
                       + (f", {named} unsplit" if parts else ""),
                       f"{constraint} attempted whole on {_dom}"
                       + (f", {named} unsplit" if parts else "")
                       + f"; {who} meet the hardest part first",
                       f"split {named if parts else _dom} so "
                       f"{who} finish one piece of "
                       f"{root['object']} before the next"),
        "resource": (f"owning past {constraint}"
                     + (f", ignoring idle '{gn[0]}'"
                        if strong and gn else ""),
                     f"buying past {constraint} for {_dom}"
                     + (f" while '{gn[0]}' sits idle ({_ev})"
                        if strong and gn else
                        f"; no idle capacity named in memory"),
                     f"borrow '{gn[0]}' for {who} inside "
                     f"{constraint}, exchange written down"
                     if strong and gn
                     else f"name idle capacity near {_dom} "
                          f"before spending past {constraint}"),
        "inferred": (
            f"untested '{gn[0]}' route for {_dom}"
            if parts else f"untested route for {_dom}",
            f"'{gn[0]}' scaled on {_dom} with no wall stated "
            f"and no return from {who} observed "
            f"({ground['source']})"
            if parts else
            f"{_dom} scaled with no wall stated and no "
            f"return from {who} observed",
            f"one '{gn[0]}' pass over {_dom}; read "
            f"{_need_signal(need, who, root)}"
            if parts else
            f"one pass over {_dom} at the smallest scale; "
            f"read {_need_signal(need, who, root)}"),
        "access": (f"a channel '{constraint}' cannot use"
                   + (f", ignoring {named}" if parts else ""),
                   f"{_dom} offered through a channel "
                   f"'{constraint}' forbids; {who} cannot "
                   f"take part at all ({ground['source']})",
                   f"move {_dom} to a channel '{constraint}' "
                   f"permits"
                   + (f" through {named}" if parts else "")
                   + f"; {who} taking part is the first read"),
        "audience": (f"a format '{constraint}' will not enter"
                     + (f", ignoring {named}" if parts else ""),
                     f"{_dom} staged for a confident audience "
                     f"while '{constraint}' stays outside; "
                     f"{who} never start ({ground['source']})",
                     f"lower the entry step for '{constraint}'"
                     + (f" through {named}" if parts else "")
                     + f"; {who} starting at all decides"),
    }.get(kind) or (
        f"untested route for {_dom}",
        f"{_dom} scaled beside '{constraint}' with no "
        f"return from {who} observed",
        f"one pass over {_dom}; read "
        f"{_need_signal(need, who, root)}")
    add(wall[0], wall[1], wall[2],
        ground["source"] if strong else "structural-prior",
        ground["evidence"] if strong else "")
    # The three tails were identical on every task ("ignoring
    # <need> / pushing <object> harder / one-time novelty") even
    # when memory held the material they gesture at. Ground each
    # in named evidence -- a need-carrier, a mechanism arrow, a
    # repeat-loop arrow -- but only on lived memory or a usable
    # arrow, never a merely lit seed word, and never distant
    # fill. No evidence -> the honest prior stays.
    cited = {c["evidence"] for c in out if c["evidence"]}
    # The need-carrier need not be an associate: when the task
    # itself names the carrier ("customers" for belonging) and
    # memory holds evidence for it, ignoring that word is the
    # failure -- associates were searched, task words were not,
    # so the tail stayed a prior on exactly the tasks that
    # stated their need plainest. Constraint/object/glue words
    # are not carriers ("ignore 'budget'" is nonsense).
    cwords = set(constraint.lower().split())
    carrier_words = [a["word"] for a in lit] + [
        w for w in words
        if w not in cwords and w != root.get("object")
        and w not in ADJ and w not in VERBS
        and w not in [a["word"] for a in lit]]
    def _carries_need(w):
        if NEED_OF.get(w, NEED_OF.get(w.rstrip("s"))) == need:
            return True
        # relation evidence tying w to a need word also carries
        # it (welcome --cause--> customers carries belonging),
        # without hardcoding domain nouns into the need lexicon
        for r in rel_by_word.get(w) or []:
            for end in (r.get("a"), r.get("b")):
                if end and end != w and NEED_OF.get(
                        end, NEED_OF.get(end.rstrip("s"))) == need:
                    return True
        return False
    carrier = next((w for w in carrier_words
                    if _carries_need(w)
                    and evidence_of(w)[0]
                    and evidence_of(w)[1] not in cited), None)
    if carrier:
        src, ev = evidence_of(carrier)
        cited.add(ev)
        add(f"ignoring {need} ('{carrier}')",
            f"{root['object']} moved while '{carrier}' "
            f"({ev}) is left out; {need} is what {who} "
            f"lose",
            f"'{carrier}' first for {who}, "
            f"{root['object']} arranged around it", src, ev)
    else:
        add(f"ignoring {need}",
            f"{root['object']} in {_domain_phrase(words, root)} "
            f"with no carrier of {need} named in memory; "
            f"{who} get the surface only",
            f"name what carries {need} for {who} in "
            f"{_domain_phrase(words, root)} before moving "
            f"{root['object']}",
            "structural-prior")
    arrows, aseen = [], set()
    for a in lit:
        for r in _usable_rels(a["word"],
                              rel_by_word.get(a["word"]) or [],
                              context):
            ev = f"{r['a']} --{r['rel']}--> {r['b']}"
            if ev not in cited and ev not in aseen:
                aseen.add(ev); arrows.append(r)
    arrows.sort(key=lambda r: (_REL_TIER[rel_source(r)],
                               -_STRUCTURE_RANK.get(r["rel"], 1.0)))
    # "Pushing harder, not changing the structure" needs a
    # mechanism arrow. Rank 1.5 is composition/analogy: a book
    # bend --part--> road or market --similar--> marketplace is
    # placement/taxonomy, and dressing it as the structure to
    # change is template filler with a citation. Book arrows
    # must reach mechanism rank (>=2: cause/block/require/use/
    # capability/goal); a lived/request composition arrow was
    # actually experienced, so changing that composition is a
    # real structural move and still qualifies. Cause arrows
    # are held back for the repeat-loop tail below when any
    # other mechanism exists -- the two tails should not
    # compete for the same arrow and starve the loop.
    def _is_mechanism(r):
        rank = _STRUCTURE_RANK.get(r["rel"], 1.0)
        return rank >= 2.0 or (rank >= 1.5
                               and rel_source(r) != "book-relation"
                               and r["rel"] != "similar")
    mech_pool = sorted((r for r in arrows if _is_mechanism(r)),
                       key=lambda r: (r["rel"] == "cause",
                                      -_STRUCTURE_RANK.get(
                                          r["rel"], 1.0),
                                      _REL_TIER[rel_source(r)]))
    mech = mech_pool[0] if mech_pool else None
    if mech:
        ev = f"{mech['a']} --{mech['rel']}--> {mech['b']}"
        cited.add(ev)
        add(f"pushing {root['object']} harder, not "
            f"'{mech['a']}' -> '{mech['b']}'",
            f"more pressure on {root['object']} while "
            f"{ev} ({rel_source(mech)}) stays as it is",
            f"alter {mech['a']} or its {mech['rel']} link to "
            f"{mech['b']}; measure {root['object']} for {who}",
            rel_source(mech), ev)
    else:
        add(f"pushing {root['object']} harder",
            f"more pressure on {root['object']} in "
            f"{_domain_phrase(words, root)}; no mechanism "
            f"arrow lit to change instead",
            f"find the arrow around "
            f"{_domain_phrase(words, root)} that moves "
            f"{root['object']} for {who}",
            "structural-prior")
    loop = next((r for r in arrows if r["rel"] == "cause"
                 and r["b"] not in BAD_OUTCOMES
                 and f"{r['a']} --cause--> {r['b']}" not in cited),
                None)
    lived_w = next((a["word"] for a in lit
                    if _lived_mem(memories, a["word"])), None)
    if loop:
        ev = f"{loop['a']} --cause--> {loop['b']}"
        add(f"one-time novelty, no '{loop['b']}' loop",
            f"first launch on {_domain_phrase(words, root)} "
            f"with {ev} unused; {who} have no second-cycle "
            f"reason",
            f"{loop['b']} via {loop['a']} built into the "
            f"first version for {who}",
            rel_source(loop), ev)
    elif lived_w:
        mem = _lived_mem(memories, lived_w)
        add(f"one-time novelty, no '{lived_w}' loop",
            f"first launch on {_domain_phrase(words, root)} "
            f"ignoring the lived '{lived_w}' pattern: "
            f"{_clip(mem['gist'], 60)}",
            f"'{lived_w}' repeated for {who} in the first "
            f"version, not added later",
            "memory", f"memory: {_clip(mem['gist'],70)}")
    else:
        add("one-time novelty",
            f"first launch on {_domain_phrase(words, root)}; "
            f"no cause arrow or lived pattern names why "
            f"{who} return",
            f"name the return reason for {who} in "
            f"{_domain_phrase(words, root)} before launching",
            "structural-prior")
    return out

def _bisociation_core(w, f, rels, source, root, who, task_words=(),
                      gist="", domain=(), why="",
                      why_kind="", anchor=""):
    """Core named by the transferred structure plus the task
    material it lands on: relation type, direction, domain
    words and beneficiary together, so two tasks borrowing
    the same relation type do not share one core frame.
    Priors name their missing evidence."""
    dom = ", ".join(domain[:3])
    if source in STRUCTURE_SOURCES:
        usable = _usable_rels(w, rels, task_words, domain=domain)
        if usable:
            core = _rel_operator(w, usable[0], source=source, domain=domain, who=who)[0]
            # tail shape from how the material was reached:
            # remote structure lands across the domain, a
            # path associate on it, read evidence on trial
            if len(domain) >= 3:
                # tail shape from the relation moved: a
                # trigger lands, a contrast is judged, a
                # prerequisite is sequenced -- different
                # mechanisms, different sentence geometry
                _rel0 = usable[0].get("rel", "")
                if _rel0 in ("cause", "causes", "entails"):
                    if source == "book-relation":
                        return (f"{core} -- read trigger, "
                                f"trial on {dom} for {who}")
                    if source == "request-relation":
                        return (f"{core}, stated trigger "
                                f"beside {dom} for {who}")
                    if who and who != "people":
                        return (f"{core}, landing on {dom}, "
                                f"{who} reading the answer")
                    return f"{core} -- {dom} for {who}"
                if _rel0 == "opposite":
                    return f"{core} beside {dom}, {who} judging"
                if _rel0 in ("requires", "blocked-by"):
                    return f"{core}, sequenced over {dom} for {who}"
                if _rel0 in ("used-for", "capable"):
                    return f"{core} -- {dom} put to work for {who}"
                if _rel0 == "similar":
                    return f"{core}, pattern over {dom} for {who}"
                if source == "book-relation":
                    return f"{core} -- trial on {dom} for {who}"
                return f"{core} -- {dom} for {who}"
            if domain:
                return f"{core}, on {dom} for {who}"
            return f"{core} for {who}"
    if source == "memory":
        # headline is the lived moment itself, not a frame
        return _clip(gist, 90) if gist else \
            f"'{w}' beside {dom} for {who} (lived pattern)"
    if why_kind == "path" and anchor:
        _lit = f"reached from '{anchor}'"
    elif why_kind == "semantic" and anchor:
        _lit = f"meaning-near '{anchor}'"
    elif why_kind == "companion" and anchor:
        _lit = f"episode company of '{anchor}'"
    elif why_kind == "bridge" and anchor:
        _lit = f"bridged from '{anchor}'"
    elif why_kind == "distant":
        _lit = "distant fill, no task path"
    elif why_kind in ("faint", "spread"):
        _lit = f"faint {f} activation"
    else:
        _lit = why.replace("activation path ", "via ") \
            .replace("meaning close to ", "near ") \
            .replace("lit by spreading activation in ",
                     "spread through ")
    return (f"'{w}' ({f}) beside {dom or root.get('object', '')} "
            f"for {who}; weak prior"
            + (f", {_lit}" if _lit else
               ", nothing held"))

def _structure_label(w, rels, source, task_words=()):
    """Short name for the structure a word brings, from its own
    arrow -- so a recombination core says what is actually being
    joined, not 'two loops, one offer' for every pair."""
    if source in STRUCTURE_SOURCES:
        usable = _usable_rels(w, rels, task_words)
        if usable:
            label = _rel_operator(w, usable[0], source=source)[1]
            return label + ({"book-relation": " (book)",
                             "request-relation": " (asker-stated)"
                             }.get(source, ""))
    if source == "memory":
        return f"lived '{w}' pattern"
    return f"'{w}' (weak prior)"

def _relax_grounding(kind, associations, rel_by_word, memories,
                     context, domain=None):
    """Named material for the constraint-relax move, from memory.

    The relax skeleton was one hand-written paragraph per wall
    kind: every low-budget task borrowed the same abstract "space,
    time, attention, trust", every deadline cut the same unnamed
    scope. Now the move names what this mind actually holds: the
    capacity an associate's arrow points at, the two poles of a
    lived opposition, the parts of a part-whole arrow, the
    strongest associates as the parts worth the scarce minutes.
    Source is labelled like everywhere else; no material at all
    stays an honest structural prior."""
    # Only task-lit associates are material. Distant fill is in
    # the slate for bisociation; naming seed fill ("borrow idle
    # 'love'") as capacity would be template nonsense, so a cold
    # mind honestly stays a structural prior here.
    ranked = sorted((a for a in associations
                     if not _is_distant(a)),
                    key=lambda x: -x["strength"])
    names = [a["word"] for a in ranked]
    rels, seen = [], set()
    for a in ranked:
        for r in _usable_rels(a["word"],
                              rel_by_word.get(a["word"]) or [],
                              context, domain=domain):
            key = (r["a"], r["rel"], r["b"])
            if key not in seen:
                seen.add(key); rels.append(r)
    rels.sort(key=lambda r: _REL_TIER[rel_source(r)])
    def hit(want, names_out, evidence):
        return {"names": names_out, "source": rel_source(want),
                "evidence": evidence}
    if kind == "uncertainty":
        for r in rels:
            if r["rel"] == "opposite":
                return hit(r, [r["a"], r["b"]],
                           f"{r['a']} --opposite--> {r['b']}")
    if kind == "difficulty":
        parts = [r for r in rels if r["rel"] == "part"]
        if parts:
            whole = parts[0]["b"]
            pieces = [r["a"] for r in parts if r["b"] == whole][:3]
            return hit(parts[0], pieces,
                       "; ".join(f"{p} --part--> {whole}"
                                 for p in pieces))
    if kind == "resource":
        # Idle capacity is what a thing is used for / where it
        # sits / what it is part of. A prerequisite is the
        # opposite of idle -- road --requires--> surface does
        # not make surface borrowable capacity, and claiming it
        # also starved the inversion mechanism tail of its arrow.
        for r in rels:
            if r["rel"] not in ("used-for", "location", "part"):
                continue
            # Direction decides what could be idle: the place a
            # thing sits / the whole it belongs to can hold spare
            # capacity; the thing sitting there / a part of the
            # associate cannot (bend --part--> road does not make
            # bend idle capacity). A lived tool used for the
            # associate can be idle, so used-for works both ways
            # there; a book tool (watch --used-for--> time) is
            # already filtered out by _usable_rels.
            if r["rel"] in ("location", "part") \
                    and r["a"] not in names:
                continue
            cap = r["b"] if r["a"] in names else r["a"]
            via = r["a"] if cap == r["b"] else r["b"]
            return hit(r, [cap, via],
                       f"{r['a']} --{r['rel']}--> {r['b']}")
    if names:
        # Associates themselves are the material: parts to rank
        # (time), pieces to start with (difficulty), branches to
        # split across (uncertainty), capacity to borrow
        # (resource), the concept to test first (inferred).
        mem = next((_lived_mem(memories, n) for n in names
                    if _lived_mem(memories, n)), None)
        return {"names": names[:3],
                "source": "memory" if mem else "association",
                "evidence": (f"memory: {_clip(mem['gist'],70)}" if mem
                             else "strongest associates: " +
                             ", ".join(names[:3]))}
    return {"names": [], "source": "structural-prior",
            "evidence": ""}

# ---- creativity scoring: novelty x groundedness x respect ----
# A bisociation candidate earns its slot by all three at once
# (Koestler: two habitually incompatible matrices; Mednick:
# mutually remote elements combined to meet requirements;
# structure-mapping: the relation structure, not surface
# attributes, is what transfers). Novelty is field distance
# from the task's own fields; groundedness is the typed
# structure actually held (mechanism arrow > composition >
# placement > field prior) weighted by evidence tier;
# constraint respect is whether the transferred arrow can
# live inside the stated walls -- an arrow whose endpoint is
# a forbidden means respects nothing, and a field prior
# cannot show respect it has no structure to check. The
# product, not any single axis, ranks candidates: a remote
# word with no arrow and a same-field arrow with no distance
# both score near zero, which is the honest shape of
# "interesting but unusable" and "usable but obvious".
_GLUE_FIELDS = {"life", "feelings", "mind", "people", "general",
                "world"}
_WALL_ANSWERING = {
    "resource": {"used-for", "requires", "part", "has-part",
                 "capable"},
    "time": {"requires", "subevent", "part", "cause"},
    "uncertainty": {"blocked-by", "cause", "opposite"},
    "difficulty": {"part", "has-part", "subevent", "requires"},
    "access": {"used-for", "capable", "symbol", "location"},
    "audience": {"cause", "opposite", "goal", "desires",
                 "causes-desire"},
    "inferred": {"cause", "used-for", "requires", "capable",
                 "opposite", "blocked-by"},
}
_TIER_W = {"relation": 1.0, "request-relation": 0.8,
           "book-relation": 0.65, "memory": 0.75,
           "field-prior": 0.1}

def _creativity(a, rels, memories, context, root,
                task_fields=(), negated=(), domain=None):
    w, f = a["word"], a.get("field") or "general"
    usable = _usable_rels(w, rels or [], context, domain=domain)
    mem = _lived_mem(memories, w)
    source = (rel_source(usable[0]) if usable else
              "memory" if mem else "field-prior")
    if task_fields:
        bucket = (0.15 if f in task_fields else
                  0.45 if f in _GLUE_FIELDS else 1.0)
    else:
        bucket = {"distant": 0.9, "bridge": 0.7,
                  "companion": 0.55, "remote": 0.95}.get(
                      a.get("why_kind"), 0.4)
    # Measured semantic distance (loop99 round 11): the field
    # bucket alone called every distant-field word equally
    # novel and every same-field word equally obvious. Human
    # originality tracks measured distance/uncommonness of the
    # associate for its cue (Mednick 1962; Benedek et al. 2013:
    # uncommon responses, not hierarchy shape, separated high
    # creatives; Beaty et al. SemDis: semantic distance
    # predicts human creativity ratings). So novelty blends
    # the bucket with distance measured in this mind's own
    # graph: how much of the candidate's held neighbourhood
    # already touches the task context (direct links = common
    # associate) and how hub-like the candidate is (a word
    # linked to everything is nobody's remote leap). A
    # same-field word whose arrow lands wholly outside the
    # context can now outrank a distant-field hub wired
    # straight into the task.
    _ctx = {str(c).lower() for c in context or ()}
    _ends = set()
    for _r in rels or []:
        _ends.add(str(_r.get("a", "")).lower())
        _ends.add(str(_r.get("b", "")).lower())
    _ends.discard(w.lower()); _ends.discard("")
    _direct = (len(_ends & _ctx) / len(_ends)) if _ends else 0.5
    _degree = len(rels or [])
    _hub = _degree / (_degree + 8.0)
    measured = max(0.1, min(1.0, 0.15 + 0.85
                            * (1.0 - _direct)
                            * (1.0 - 0.5 * _hub)))
    novelty = 0.55 * bucket + 0.45 * measured
    rank = _structure_rank(w, {w: rels or []}, memories, context, domain=domain)
    grounded = max(0.03, min(1.0, rank / 3.0)
                   * _TIER_W.get(source, 0.5)
                   + (0.15 if mem and usable else 0.0))
    neg = {str(n).lower() for n in negated or ()}
    ends = {usable[0]["a"], usable[0]["b"]} if usable else {w}
    if ends & neg or w in neg:
        respect = 0.0
    elif source == "field-prior":
        respect = 0.4
    elif root.get("constraints_inferred"):
        respect = 0.85
    else:
        kind = constraint_kind(
            (root.get("constraints") or [""])[0])
        rel = usable[0]["rel"] if usable else ""
        respect = 1.0 if rel in _WALL_ANSWERING.get(
            kind, set()) else 0.75
    # Novelty and feasibility stay separate heads (Mueller,
    # Melwani & Goncalo 2012: under uncertainty, novelty and
    # feasibility are judged as inversely related and creative
    # ideas get rejected unseen). The product still ranks for
    # compatibility, but callers can hold a high-novelty,
    # low-feasibility candidate as a preinventive structure
    # (Geneplore) instead of letting one multiplied gate veto
    # it silently.
    return {"novelty": round(novelty, 3),
            "measured_distance": round(measured, 3),
            "direct_link_share": round(_direct, 3),
            "associative_degree": _degree,
            "feasibility": round(min(1.0, grounded) * respect, 3),
            "groundedness": round(min(1.0, grounded), 3),
            "constraint_respect": round(respect, 3),
            "product": round(novelty * grounded * respect, 4),
            "source_field": f,
            "relation": usable[0]["rel"] if usable else "",
            "arrow": ([usable[0]["a"], usable[0]["rel"],
                       usable[0]["b"]] if usable else []),
            "source": source}

def _walls_phrase(root, need="uncertain"):
    """Every stated wall, named as stated with its kind.
    Naming only the first wall let candidates respect the
    audience trait while silently dropping the forbidden
    means beside it."""
    if root.get("constraints_inferred"):
        return f"need={need}, wall unstated"
    walls = [c for c in (root.get("constraints") or [])
             if c and not str(c).startswith("none stated")]
    if not walls:
        return f"need={need}, wall unstated"
    return "inside " + ", ".join(
        f"'{c}' ({constraint_kind(c)})" for c in walls)

def incubated_skeleton(deferred, words, root, tick,
                       task_fields=(), negated=()):
    """Resurface a deferred bisociation candidate after
    intervening work, recomposed in the new context.

    Incubation (Wallas; Sio & Ormerod's meta-analysis finds
    the benefit largest for divergent tasks) is not replay:
    only the arrow, its field and its source were stored --
    no wording -- so what returns is composed from that
    structure against THIS task's domain, wall and
    beneficiary. It resurfaces only when time actually
    passed (>=2 intervening tasks/ticks), the context
    actually changed (domain overlap below half), the field
    is still distant from the new task, and no endpoint is
    now forbidden. Otherwise it stays deferred; forcing it
    back into the same context is just repetition."""
    if not deferred:
        return None
    domain = _domain_words(words, root)
    who = _beneficiary(words)
    neg = {str(n).lower() for n in negated or ()}
    best = None
    for d in deferred:
        if tick - int(d.get("born_tick") or 0) < 3:
            continue  # no intervening work yet
        arrow = d.get("arrow") or []
        if len(arrow) != 3:
            continue
        a, rel, b = arrow
        if {a, b, d.get("word")} & neg:
            continue
        if task_fields and d.get("field") in task_fields:
            continue  # no longer remote in this context
        old = set(d.get("domain") or ())
        new = set(domain)
        if old and new and len(old & new) * 2 >= len(old | new):
            continue  # same context, not incubation
        cand = {"word": d["word"], "field": d.get("field"),
                "strength": 0.5, "why_kind": "remote"}
        creat = _creativity(
            cand, [{"a": a, "rel": rel, "b": b,
                    "evidence": ("conceptnet:x" if d.get(
                        "source") == "book-relation" else
                        "request:x" if d.get("source") ==
                        "request-relation" else "lived")}],
            [], list(words), root, task_fields=task_fields,
            negated=negated)
        if creat["product"] < 0.08 and not (
                creat["novelty"] >= 0.75
                and creat["constraint_respect"] > 0):
            continue  # weak and not even novel: stays deferred
        if best is None or creat["product"] > best[0]:
            best = (creat["product"], d, creat)
    if best is None:
        return None
    _, d, creat = best
    a, rel, b = d["arrow"]
    w = d["word"]
    source = d.get("source") or "relation"
    op, label = _rel_operator(
        w, {"a": a, "rel": rel, "b": b}, source=source,
        domain=domain, who=who)
    wall = _walls_phrase(root, root["real_need_underneath"])
    domp = _domain_phrase(words, root)
    waited = tick - int(d.get("born_tick") or 0)
    return {
        "method": "bisociation",
        "incubated": {"waited": waited,
                      "born_domain": list(d.get("domain")
                                          or ())},
        "creativity": {**creat, "mapping": {
            "from": d["arrow"],
            "to": [root.get("object", ""), who]
                  + list(domain[:2])}},
        "core_concept": _clip(
            f"{op} -- {domp} for {who}", 110),
        "mechanism": _clip(
            f"{a} --{rel}--> {b} ({source}, deferred "
            f"{waited} ticks beside "
            f"{', '.join(d.get('domain') or ()) or 'an earlier task'}"
            f"); {label} tested on {domp} for {who}; {wall}",
            250),
        "structure_source": source,
        "structure_rank": _STRUCTURE_RANK.get(rel, 1.0),
        "who_it_serves": who,
        "why_it_works": (
            f"{a} --{rel}--> {b} held from an earlier "
            f"context; {b} is the end that moves "
            f"{root['object']} for {who} "
            f"({root['real_need_underneath']})"),
        "first_step": (
            f"{op} where {root['real_need_underneath']} "
            f"is at stake in {domp}; {b} answering after "
            f"{waited} deferred ticks is the read, {wall}"
            if root.get("real_need_underneath")
            not in (None, "uncertain") else
            f"Beside {domp}, {who} test whether '{a}' "
            f"still moves {b} after {waited} ticks, {wall}"
            if who != "people" and rel == "opposite" else
            f"{who} try the held '{a}' move on {domp} "
            f"first; {b} moving beside "
            f"{root.get('object', '')} decides, {wall}"
            if who != "people" else
            f"Try the held trigger on {domp} now: "
            f"{op[0].lower()}{op[1:]}, {b} answering "
            f"beside {root.get('object', '')}, {wall}"
            if rel in ("cause", "causes", "entails")
            and root.get("action") in (
                "learn", "teach", "prepare", "revise",
                "improve", "create", "plan", "design",
                "write", "find", "build") else
            f"After {waited} ticks away, {op[0].lower()}"
            f"{op[1:]} beside {domp}; {b} answering "
            f"is the verdict, {wall}"
            if rel in ("cause", "causes", "entails") else
            f"{op} across {domp}; {b} is where {who} "
            f"feel it first, {wall}"
            if rel == "opposite" else
            f"{op} on {domp} with {who}; "
            f"watch {b}, {wall}"),
        "risk": (f"deferred {source} arrow {a} --{rel}--> "
                 f"{b} was untested in its first context "
                 f"and is untested beside {domp}"),
        **_scores(0.5, d.get("field") or "general",
                  min(1.0, _STRUCTURE_RANK.get(rel, 1.0) / 2),
                  0.5),
        "provenance_words": list(words) + [w],
        "provenance_links": [[t, w] for t in words[:3]],
        "arrow_a": a, "arrow_rel": rel, "arrow_b": b,
        "confidence": round(min(0.8, 0.35
                                + creat["product"]), 2),
        "feeling_fit": 0.0,
        "groundedness": {
            "relevance": creat["groundedness"],
            "source_mix": {source: 1},
            "reaches_target": creat["product"] >= 0.15,
            "evidence": f"{a} --{rel}--> {b}",
            "connection": [a, b],
            "abstain": creat["product"] < 0.15},
    }

def _stated_quantity(task, root):
    """Quantity phrase the ask itself states ('twenty
    children', '500 rupees'), or ''. A number inside a
    stated wall is the wall's bound, not the trial's scale,
    and a time unit is a deadline, so neither returns here;
    the wall clause carries those."""
    toks = re.findall(r"[a-z]+|\d+(?:,\d+)?",
                      str(task or "").lower())
    walls = " ".join(str(c).lower() for c in
                     (root.get("constraints") or []))
    if root.get("constraints_inferred"):
        walls = ""
    for i, tok in enumerate(toks):
        if not (tok[0].isdigit() or tok in _NUM_WORDS):
            continue
        j = i
        while j < len(toks) and (toks[j][0].isdigit()
                                 or toks[j] in _NUM_WORDS):
            j += 1
        noun = toks[j] if j < len(toks) else ""
        if noun in ("minute", "minutes", "hour", "hours",
                    "day", "days", "week", "weeks",
                    "month", "months", "year", "years",
                    "budget", "cost", "price", "money") \
                or noun in VERBS:
            continue
        phrase = " ".join(toks[i:j] + ([noun] if noun else []))
        if phrase in walls or tok in walls.split():
            continue
        return phrase
    return ""

def _cause_first_step(op, watch, who, need, root, domain,
                      uncovered, domp, wall, stated, source,
                      task, a_end, b_end, assoc):
    """First step for a cause arrow with uncovered domain
    anchors, composed from the ask/evidence geometry.

    The old composer had one sentence frame per action
    bucket, so every residual ask -- generic beneficiary,
    uncertain need, object among the uncovered anchors --
    headlined on a single skeleton however its evidence
    differed. Here clause set, order and anchor allocation
    follow the geometry that actually differs:

    - anchor count/position: uncovered anchors are split
      between the placement clause and the check clause
      (object first = entry point with its context beside
      it; object second = nested inside its context; a
      third uncovered anchor is the ground still held in
      view; no uncovered object = the whole domain places
      the trial and the uncovered pair carries the check);
    - beneficiary: a named beneficiary acts and judges, a
      generic one counts, and when the beneficiary IS the
      arrow's outcome end the check is their return or
      unaided repeat, not an external count of themselves;
    - wall kind: an access/audience wall leads as the
      condition, a resource/time wall bounds the trial at
      the end, an uncertainty wall makes the check repeat,
      a difficulty wall shrinks the first trial;
    - quantity: a stated quantity is the scale the check
      is counted across, inside the check clause;
    - tier/direction: an asker-stated arrow leads with
      its check (the ask already named the criterion),
      and an outcome-side associate must build its
      trigger before the outcome can be read; an endpoint
      already anchored in the ask is named as the junction
      the transfer runs through.

    Every clause names material from this ask or this
    arrow; nothing is rotated for variety's sake."""
    action = root.get("action")
    obj = root.get("object") or ""
    unc = list(uncovered[:2])
    rest = list(uncovered[2:])
    unc_txt = ", ".join(unc)
    obj_pos = unc.index(obj) if obj in unc else -1
    who_watch = bool(who) and (who == watch
                               or same_variant(who, watch))
    qty = _stated_quantity(task, root)
    wall_kind = (constraint_kind(constraint_label(root))
                 if stated else "")
    # anchors the check clause still has to carry: those
    # the placement clause does not already seat
    if need != "uncertain" and obj_pos == 0 and rest:
        # placement already seats object and its context;
        # the remaining uncovered anchor is the check ground
        check_anchors = rest[:1]
    elif obj_pos == 0 and len(unc) > 1:
        check_anchors = unc[1:] + rest[:1]
    elif obj_pos == 1:
        check_anchors = rest[:1] or unc[:1]
    else:
        check_anchors = unc + rest[:1]
    check_txt = ", ".join(check_anchors) or unc_txt
    # quantity whose noun is already seated in the check
    # (twenty children beside birthday, children) reads as
    # a counted-across suffix, not an infix that breaks
    # the check clause around the repeated noun
    _qty_noun = qty.split()[-1] if qty else ""
    _qty_seated = bool(qty) and (
        same_variant(_qty_noun, who)
        or any(same_variant(_qty_noun, a)
               for a in check_anchors + unc))
    scale = f" across {qty}" if qty and not _qty_seated else ""
    scale_suffix = (f", counted across {qty}"
                    if _qty_seated else "")
    if need != "uncertain":
        if obj_pos == 0 and len(unc) > 1:
            place = (f"{op} for {need} around {obj}, "
                     f"with {unc[1]} beside it")
        elif obj_pos == 1:
            place = (f"{op} for {need} inside {unc[0]}, "
                     f"around {obj}")
        else:
            place = f"{op} for {need} inside {domp}"
        check = (f"{who} answering beside {check_txt} "
                 f"is the read" if who_watch else
                 f"{watch} answering{scale} beside "
                 f"{check_txt} is the read for {who}")
    elif action in ("protect", "keep", "save", "maintain",
                    "stop", "prevent"):
        if obj_pos == 1:
            place = f"{op} guarding {obj} inside {unc[0]}"
        elif obj_pos == 0:
            place = f"{op} guarding {obj}"
        else:
            place = f"{op} guarding {unc_txt}"
        check = (f"{who} staying clear beside {check_txt} "
                 f"is the hold" if who_watch else
                 f"{unc_txt} staying clear{scale} while "
                 f"{watch} moves is the hold for {who}")
    elif action in ("learn", "teach", "prepare", "revise",
                    "improve"):
        low_op = op[:1].lower() + op[1:]
        if obj_pos == 1:
            place = (f"Practice inside {unc[0]} on {obj} "
                     f"first: {low_op}")
        elif obj_pos == 0:
            place = f"Practice it on {obj} first: {low_op}"
        else:
            place = f"Practice it inside {domp} first: {low_op}"
        check = (f"{who} answering unaided beside "
                 f"{check_txt}" if who_watch else
                 f"{watch} answering{scale} beside "
                 f"{check_txt} for {who}")
    elif action in ("create", "plan", "design", "build",
                    "write", "find"):
        low_op = op[:1].lower() + op[1:]
        if obj_pos == 1:
            place = f"Draft {obj} inside {unc[0]}: {low_op}"
        elif obj_pos == 0:
            place = f"Draft it around {obj}: {low_op}"
        else:
            place = f"Draft it inside {domp}: {low_op}"
        check = (f"{check_txt} marking where {who} land"
                 if who_watch else
                 f"{check_txt} marking where {watch} "
                 f"lands{scale} for {who}")
    elif who != "people" and obj_pos >= 0:
        low_op = op[:1].lower() + op[1:]
        place = (f"{who} pull it first: {low_op} "
                 + (f"inside {unc[0]}, around {obj}"
                    if obj_pos == 1 else f"around {obj}"))
        check = (f"{who} coming back beside {check_txt} "
                 f"is the sign" if who_watch else
                 f"{watch} answering{scale} beside "
                 f"{check_txt}")
    elif obj_pos >= 0:
        place = (f"{op} inside {unc[0]}, around {obj}"
                 if obj_pos == 1 else f"{op} around {obj}")
        if who_watch:
            check = (f"{who} coming back beside "
                     f"{check_txt} is the count")
        elif obj_pos == 0:
            check = (f"{watch} moving beside {check_txt} "
                     f"is what {who} count{scale}")
        else:
            check = (f"{watch} moving is what {who} "
                     f"count{scale}, {check_txt} "
                     f"held in view")
    else:
        place = f"{op} inside {domp}"
        check = (f"{who} moving while {check_txt} holds "
                 f"steady is the signal" if who_watch else
                 f"{watch} moving{scale} while {check_txt} "
                 f"holds steady is the signal for {who}")
    check += scale_suffix
    # ask modifiers change what the check must prove: a
    # comparative target is counted against its before
    # level, a recurring ask is read again at the next
    # cycle, a through-duration ask must hold the stretch
    _toks = set(re.findall(r"[a-z]+", str(task or "").lower()))
    if _toks & {"more", "less", "fewer", "faster", "slower",
                "better", "longer", "shorter", "earlier",
                "later", "higher", "lower"}:
        check += ", counted against the before level"
    if _toks & {"daily", "weekly", "monthly", "every",
                "each", "regularly"}:
        check += ", read again at the next cycle"
    if re.search(r"\bthrough\s+(the\s+)?\w+",
                 str(task or "").lower()):
        check += ", held for the whole stretch"
    # an endpoint already in the ask is the junction the
    # transfer runs through; name it when neither clause
    # has seated it yet
    anchored = next((e for e in (a_end, b_end)
                     if e in domain), "")
    if anchored and anchored not in place \
            and anchored not in check:
        check += (f", through {anchored} where the arrow "
                  f"already touches the ask")
    # outcome-side associate: the trigger does not exist
    # until it is built, so the read waits on that
    if assoc == b_end and assoc != a_end:
        check = f"only once that trigger exists, {check}"
    if wall_kind == "uncertainty":
        check += ", read twice before it is believed"
    # asker-stated arrow: the criterion leads, the move
    # follows; lived arrow: the move leads, its answer
    # is read after
    if source == "request-relation":
        text = (f"{check[:1].upper()}{check[1:]}; "
                f"{place[:1].lower()}{place[1:]}")
    else:
        text = f"{place}; {check}"
    if stated and wall:
        if wall_kind in ("access", "audience"):
            text = (f"{wall[:1].upper()}{wall[1:]}: "
                    f"{text[:1].lower()}{text[1:]}")
        elif wall_kind == "difficulty":
            text = (f"Smallest first, {wall}: "
                    f"{text[:1].lower()}{text[1:]}")
        else:
            text = f"{text}; {wall}"
    return text

def idea_skeletons(task, words, root, associations, memories,
                   rel_by_word, method_bias=None, failures=None,
                   echo=(), task_fields=(), negated=(),
                   remote=(), deferred_out=None, fatigue=None):
    # Category twins of a task anchor (drugstore beside shop)
    # may rescue a near-empty slate, but they never drive a
    # skeleton: transferring structure onto a synonym of the
    # task ("borrow what works for pharmacy to move
    # drugstore") is the task restated, not bisociation.
    echo = set(echo or ())
    # Every skeleton method draws material from this list, so
    # echo is filtered once here (constraint-relax borrowed
    # the twin as "idle capacity" when only bisociation and
    # recombination were guarded).
    # Generic stand-ins (town for village, people for farmers)
    # never drive a skeleton when the task names its own grounded
    # nouns: the task's words are the material, not their
    # hypernyms. Only filtered when domain nouns exist and the
    # generic word is not itself a task word.
    _generic = {"people", "person", "town", "place", "thing",
                "world", "home", "life", "someone", "others"}
    _domain = _domain_words(words, root)
    # Foreign asker-stated arrows never build skeletons here,
    # whichever caller fetched them: an earlier unrelated
    # request's arrow is not grounded structure for this task
    # (see foreign_request_arrow). Filtered once so every
    # method -- bisociation, analogy, recombination,
    # constraint-relax -- draws from the same honest pool.
    rel_by_word = {
        k: [r for r in (v or [])
            if not foreign_request_arrow(
                r, task, list(words) + list(_domain))]
        for k, v in (rel_by_word or {}).items()}
    material = [a for a in associations
                if a["word"] not in echo
                and not (_domain and a["word"] in _generic
                         and a["word"] not in words)] \
        or associations
    # Remote-association search results join as material for
    # bisociation/recombination only: they were searched in
    # distant fields for mechanism structure, they are not
    # evidence about this task and must not pose as slate
    # relevance. Dedup against the slate by word.
    _seen_w = {a["word"] for a in material}
    remote_material = [a for a in (remote or ())
                       if a["word"] not in _seen_w
                       and a["word"] not in echo]
    who = _beneficiary(words)
    # Structure must bring an endpoint outside task+slate for
    # definitional links (see DEFINITIONAL_RELS); causal arrows
    # inside the slate still count.
    context = list(words) + [a["word"] for a in associations]
    constraint = constraint_label(root)
    need = root["real_need_underneath"]
    out = []
    # 1) bisociation: transfer remote structure onto the task.
    # Candidates rank by novelty x groundedness x constraint
    # respect, not structure rank alone -- rank alone picked
    # same-field arrows (usable, obvious) over distant
    # mechanism structure, which is association, not
    # bisociation. Candidates that lose the two slots but
    # hold a real arrow are deferred for incubation, not
    # discarded: a changed context may make them the answer.
    _cand_pool = material + remote_material
    _creat = {a["word"]: _creativity(
        a, rel_by_word.get(a["word"]) or [], memories, context,
        root, task_fields=task_fields, negated=negated,
        domain=_domain)
        for a in _cand_pool}
    # Fatigue: the same distant arrow heading every task is
    # a template wearing evidence. A candidate used in recent
    # tasks pays for its repetition, so the next-best distant
    # structure -- often the deferred one -- gets its turn.
    for _w, _c in _creat.items():
        _f = (fatigue or {}).get(_w, 0)
        if _f:
            _c["fatigue"] = _f
            _c["product"] = round(
                _c["product"] / (1 + 0.8 * _f), 4)
    _ranked_cand = sorted(
        _cand_pool,
        key=lambda x: (-_creat[x["word"]]["product"],
                       -_structure_rank(x["word"], rel_by_word,
                                        memories, context,
                                        domain=_domain),
                       -x.get("strength", 0)))
    used_fields = set()
    for a in _ranked_cand:
        if len(out) >= 2:
            # deferred, not dropped (incubation pool)
            if deferred_out is not None:
                for _d in _ranked_cand:
                    _dc = _creat[_d["word"]]
                    if _dc["arrow"] and (
                            _dc["product"] >= 0.08 or (
                                _dc["novelty"] >= 0.75
                                and _dc["constraint_respect"] > 0)) \
                            and _d["word"] not in {
                                s["provenance_words"][-1]
                                for s in out
                                if s.get("provenance_words")}:
                        deferred_out.append({
                            "word": _d["word"],
                            "field": _d.get("field", "general"),
                            "arrow": _dc["arrow"],
                            "source": _dc["source"],
                            "product": _dc["product"],
                            "novelty": _dc["novelty"],
                            "feasibility": _dc["feasibility"],
                            "preinventive": True,
                            "domain": list(_domain)})
            break
        if a["word"] in echo:
            continue  # synonym of the anchor drives nothing
        if a["field"] in used_fields or a["word"] in ADJ:
            continue
        if a["word"].rstrip("s") == str(root["object"]).rstrip("s"):
            continue  # self-transfer is not bisociation
        if any(a["word"].startswith(v) for v in VERBS):
            continue
        used_fields.add(a["field"])
        w, f = a["word"], a["field"]
        rels = rel_by_word.get(w) or []
        mem = _lived_mem(memories, w)
        structure, source = _lived_structure(
            w, f, rels, mem, context, why=a.get('why', ''),
            strength=a.get('strength'), domain=_domain,
            why_kind=a.get('why_kind', ''),
            anchor=a.get('anchor', ''))
        _u = _usable_rels(w, rels, context, domain=_domain)
        evidence = (f"{_u[0]['a']} --{_u[0]['rel']}--> {_u[0]['b']}"
                    if source in STRUCTURE_SOURCES and _u else
                    (f"memory: {_clip(mem['gist'],70)}"
                     if source == "memory" else a["why"]))
        # Text composed from the evidence shape: source tier,
        # arrow endpoints/direction or quoted gist, domain
        # words the structure does not already name, the
        # stated wall kind (or its absence) and the need.
        _stated = not root.get("constraints_inferred")
        _domp = _domain_phrase(words, root)
        _uncovered = [d for d in _domain
                      if d not in structure.lower()]
        _wall = _walls_phrase(root, need)
        if source == "field-prior":
            mechanism = _clip(
                f"{structure}; {_domp} for {who} "
                f"untested through it; {_wall}"
                if _stated else
                f"{_domp} for {who}: {structure}; "
                f"{_wall}", 230)
            why = (f"'{w}' ({f}, strength {a['strength']}) "
                   f"holds nothing joining it to "
                   f"{_domp}; {need} for {who} is untested "
                   f"through it")
            first = (f"try '{w}' once on {_domp} with {who}; "
                     f"{root['action']} {root['object']} "
                     f"read for {need} after; {_wall}")
            risk = (f"prior only: '{w}' may belong to a "
                    f"different sense of {_domp}")
        elif source == "memory":
            mechanism = _clip(
                f"{_domp}: {structure}; {who}, {_wall}", 230)
            why = (f"lived pattern names "
                   f"{', '.join(_uncovered[:2]) or w}; "
                   f"{root['action']} on {root['object']} "
                   f"for {who} ({need})")
            first = (f"repeat that '{w}' pattern on {_domp} "
                     f"with {who}; count {root['object']} "
                     f"before/after, {_wall}")
            risk = (f"one lived pattern ({mem.get('source') if mem else 'memory'}) "
                    f"may not transfer to {_domp}")
        else:
            _r0 = _u[0] if _u else {}
            if source == "book-relation":
                mechanism = _clip(
                    f"{structure} -- book structure "
                    f"tested on {_domp} for {who}; "
                    f"{_wall}", 230)
            elif _uncovered and _stated:
                mechanism = _clip(
                    f"{structure}; "
                    f"{', '.join(_uncovered[:2])} still "
                    f"uncovered for {who}; {_wall}", 230)
            elif _uncovered:
                mechanism = _clip(
                    f"{_domp} for {who}: {structure}; "
                    f"{', '.join(_uncovered[:2])} still "
                    f"uncovered; {_wall}", 230)
            elif need != "uncertain":
                mechanism = _clip(
                    f"{structure}; {need} for {who} "
                    f"beside {_domp}; {_wall}", 230)
            else:
                mechanism = _clip(
                    f"{structure}; {_wall} beside "
                    f"{_domp} for {who}", 230)
            why = (f"{evidence} ({source}); "
                   f"{_r0.get('b', w)} is the end that moves "
                   f"{root['object']} for {who} ({need})")
            if _r0:
                _op = _rel_operator(
                    w, _r0, source=source, domain=_domain,
                    who=who)[0]
                _watch = _r0.get('b', root['object'])
                _rel0 = _r0.get('rel', '')
                # First step composed from the arrow's own
                # shape: a contrast is staged side by side,
                # a cause trigger is pulled and its outcome
                # read, a requirement is secured first --
                # plus which domain words the structure
                # leaves uncovered, whether the wall was
                # stated, and who is named.
                _unc = ', '.join(_uncovered[:2])
                if source == "book-relation":
                    first = (f"{_op} once on {_domp} with "
                             f"{who}, book structure on "
                             f"trial; {_watch} answering "
                             f"decides, {_wall}")
                elif _rel0 == "opposite" and _uncovered:
                    # shape from what the contrast must
                    # serve: a named need, the task object
                    # itself uncovered, or a named who
                    if need != "uncertain":
                        first = (f"{_op} where {need} is "
                                 f"at stake in {_domp}; "
                                 f"{_unc} shows {who} "
                                 f"which pole serves it")
                    elif root.get('object') in _uncovered \
                            and root.get('action') in (
                            'learn', 'teach', 'prepare',
                            'revise', 'improve'):
                        first = (f"Let {who} handle both "
                                 f"poles on {root['object']} "
                                 f"first; {_unc} shows which "
                                 f"side teaches faster")
                    elif root.get('object') in _uncovered \
                            and root.get('action') in (
                            'protect', 'keep', 'save',
                            'maintain', 'stop', 'prevent',
                            'reduce', 'cut', 'fix'):
                        first = (f"{_op} guarding "
                                 f"{root['object']}; the "
                                 f"pole that keeps {_unc} "
                                 f"clear wins for {who}")
                    elif root.get('object') in _uncovered \
                            and root.get('action') in (
                            'grow', 'increase', 'attract',
                            'earn', 'build', 'get', 'bring',
                            'help', 'sell'):
                        first = (f"Put both poles in front "
                                 f"of {who} on "
                                 f"{root['object']}; {_unc} "
                                 f"moving toward one pole "
                                 f"is the draw")
                    elif root.get('object') in _uncovered \
                            and root.get('action') in (
                            'create', 'plan', 'design',
                            'write', 'find'):
                        first = (f"Draft {root['object']} "
                                 f"both ways: "
                                 f"{_op[0].lower()}{_op[1:]}, "
                                 f"{_unc} marking the "
                                 f"stronger draft for {who}")
                    elif root.get('object') in _uncovered:
                        first = (f"{_op} around "
                                 f"{root['object']}; "
                                 f"{_unc} is the ground "
                                 f"{who} judge the poles on")
                    elif who != "people":
                        first = (f"{who} meet both poles "
                                 f"in {_domp} first -- "
                                 f"{_op[0].lower()}"
                                 f"{_op[1:]}; {_unc} "
                                 f"carries the verdict")
                    else:
                        first = (f"{_op} across {_domp}; "
                                 f"{_unc} is where {who} "
                                 f"feel the contrast first")
                elif _rel0 == "cause" and _uncovered:
                    first = _cause_first_step(
                        _op, _watch, who, need, root,
                        _domain, _uncovered, _domp, _wall,
                        _stated, source, task,
                        _r0.get('a', ''), _r0.get('b', ''), w)
                elif _rel0 in ("requires", "blocked-by") \
                        and _uncovered:
                    first = (f"{_op} before {_domp} is "
                             f"touched; {_unc} waits on "
                             f"that for {who}")
                elif _uncovered and _stated:
                    first = (f"{_op} on {_domp} with "
                             f"{who}; {_unc} watched "
                             f"while {_watch} moves, "
                             f"{_wall}")
                elif _uncovered:
                    first = (f"{_op} on {_domp}; "
                             f"{_unc} is the part {who} "
                             f"judge it by")
                elif need != "uncertain":
                    first = (f"{_op} for {who} beside "
                             f"{_domp}; {need} read from "
                             f"{_watch}, {_wall}")
                elif _stated:
                    first = (f"{_op} inside '{constraint}' "
                             f"on {_domp}; watch {_watch} "
                             f"with {who}")
                elif _rel0 == "cause":
                    first = (f"{_op} in {_domp}; "
                             f"{_watch} answering is "
                             f"what {who} count")
                else:
                    first = (f"{_op} on {_domp} with "
                             f"{who}; watch {_watch}")
            else:
                first = f"stage '{w}' on {_domp} with {who}"
            risk = (f"{source} arrow {evidence} is "
                    + ("uncorroborated book structure"
                       if source == "book-relation" else
                       "one arrow, not a tested routine")
                    + f" beside {_domp}")
        # The mechanism names its own arrow: a candidate whose
        # text never states the relation it transfers is a
        # label, not a mechanism, however it scored. The arrow
        # leads so clipping cannot sever it from the claim.
        if source in STRUCTURE_SOURCES and _u \
                and "--" not in mechanism:
            mechanism = _clip(
                f"{evidence} ({source}); {mechanism}", 240)
        out.append({
            "method": "bisociation",
            "creativity": {**_creat[w],
                           "mapping": {
                               "from": _creat[w]["arrow"],
                               "to": [root.get("object", ""),
                                      who] + list(_domain[:2])}},
            "core_concept": _bisociation_core(
                w, f, rels, source, root, who, context,
                gist=(mem["gist"] if mem else ""),
                domain=_domain, why=a.get("why", ""),
                why_kind=a.get("why_kind", ""),
                anchor=a.get("anchor", "")),
            "mechanism": mechanism,
            "structure_source": source,
            "structure_rank": _structure_rank(
                w, rel_by_word, memories, context,
                domain=_domain),
            "who_it_serves": who,
            "why_it_works": why,
            "first_step": first,
            "risk": risk,
            **_scores(a["strength"], f,
                      min(1.0, _structure_rank(
                          w, rel_by_word, memories, context,
                          domain=_domain) / 2),
                      1.0 if NEED_OF.get(w) == need else 0.4),
            "provenance_words": words + [w],
            "provenance_links": [[t, w] for t in words[:3]],
            # structured arrow so headline guards can tell
            # a foreign-outcome structure from a relevant
            # one without parsing prose
            "arrow_a": (_u[0]["a"] if _u else ""),
            "arrow_rel": (_u[0]["rel"] if _u else ""),
            "arrow_b": (_u[0]["b"] if _u else ""),
        })
    # 2) inversion: failure causes earned from evidence (lived
    # failure markers / arrows first, labelled structural priors
    # after), removed worst-first. Core names the worst cause, so
    # different tasks invert different things.
    causes = _failure_causes(words, root, material,
                             rel_by_word, failures, who,
                             constraint, need, memories)
    lived = [c for c in causes
             if c["source"] in ("failure-memory", "relation")]
    inv_source = ("failure-memory" if any(
        c["source"] == "failure-memory" for c in causes)
        else "relation" if lived
        else "request-relation" if any(
            c["source"] == "request-relation" for c in causes)
        else "book-relation" if any(
            c["source"] == "book-relation" for c in causes)
        else "structural-prior")
    worst = causes[0]
    # Honest shrink: when no cause is earned, the headline and
    # mechanism say so in task words and name only the worst
    # two guesses (the full labelled list stays in
    # failure_causes). Repeating a generic prior slogan as the
    # headline made a guess read as a finding; the source field
    # keeps the formal label either way.
    all_prior = all(c["source"] == "structural-prior"
                    for c in causes)
    _earned_n = sum(1 for c in causes
                    if c["source"] != "structural-prior")
    _srcs = ", ".join(sorted({c["source"] for c in causes}))
    if all_prior:
        inv_core = (f"{worst['label']} -- first check for "
                    f"{who} on {_domain_phrase(words, root)} "
                    f"({len(causes)} prior causes)")
        inv_mech = _clip(
            f"{len(causes)} causes, 0 earned ({_srcs}) beside "
            f"{_domain_phrase(words, root)}"
            + (f" inside '{constraint}'"
               if not root.get("constraints_inferred") else "")
            + f": {worst['cause']}"
            + (f"; {causes[1]['cause']}"
               if len(causes) > 1 else "")
            + f". Removal: {worst['removal']}.", 300)
    else:
        inv_core = _clip(
            f"{worst['label']} blocks {who}"
            + (f": {worst['evidence']}" if worst.get("evidence")
               else f" -- {worst['cause']}")
            + f" ({_earned_n}/{len(causes)} earned)", 110)
        inv_mech = _clip(
            f"{_earned_n}/{len(causes)} causes earned "
            f"({_srcs}): " +
            "; ".join(c["cause"] for c in causes) +
            ". Removal order: " +
            "; ".join(c["removal"] for c in causes) + ".", 420)
    inv_why = (
        f"memory grounds {_earned_n} of {len(causes)} causes "
        f"({_srcs}); worst is '{worst['label']}'"
        + (f" [{worst['evidence']}]" if worst.get("evidence")
           else "")
        + f" for {who} on {_domain_phrase(words, root)} "
          f"({need})")
    inv_first = (f"{worst['removal']}; re-read "
                 f"{root['object']} for {who} on "
                 f"{_domain_phrase(words, root)} before the "
                 f"next cause ({causes[1]['label']})"
                 if len(causes) > 1 else
                 f"{worst['removal']}; re-read "
                 f"{root['object']} for {who}")
    inv_risk = (f"{len(causes) - _earned_n} of {len(causes)} "
                f"causes are priors; changing "
                f"'{worst['label']}' with the rest hides "
                f"which one mattered for {who}")
    out.append({
        "method": "inversion",
        "core_concept": inv_core,
        "mechanism": inv_mech,
        "structure_source": inv_source,
        "failure_causes": causes,
        "who_it_serves": who,
        "why_it_works": inv_why,
        "first_step": inv_first,
        "risk": inv_risk,
        **_scores(0.55 if inv_source == "failure-memory"
                  else 0.45 if lived
                  else 0.4 if inv_source == "request-relation"
                  else 0.38 if inv_source == "book-relation"
                  else 0.3,
                  "general",
                  # grounded is the share of causes memory
                  # actually names, not a boolean by fiat
                  sum(1 for c in causes
                      if c["source"] != "structural-prior")
                  / max(1, len(causes)),
                  # an all-guess inversion is downgraded, not
                  # scored as if it knew the need it names
                  0.3 if all_prior else 0.6),
        "provenance_words": words, "provenance_links": [],
    })
    # 3) constraint-relax: the move depends on the kind of wall.
    # Borrowing idle capacity answers money; a deadline wants scope
    # cut and sequencing, uncertainty wants branches that pay in
    # both outcomes, difficulty wants the hard part split smaller.
    kind = constraint_kind((root.get("constraints") or [""])[0]
                           if not root.get("constraints_inferred")
                           else "none stated")
    # Negative wall = forbidden means, not a spendable
    # amount (see _failure_causes): borrowing idle capacity
    # "inside no electricity" / "spending past without
    # building new rooms" is a splice, not a relax move.
    # The channel wording below is the honest move.
    if kind == "resource" and re.match(
            r"(?:no|without|never|cannot|can't|not)\b",
            str(constraint or "").lower()):
        kind = "access"
    ground = _relax_grounding(kind, material, rel_by_word,
                              memories, context, domain=_domain)
    gn = ground["names"]
    named = ("'" + "', '".join(gn) + "'") if gn else ""
    _domp = _domain_phrase(words, root)
    _gev = ground["evidence"]
    _gsrc = ground["source"]
    # Core keeps the method label for the wall kind; every
    # other clause is composed from the grounding material
    # (named associates/arrows, evidence text, source tier),
    # the domain, beneficiary and need -- a cold prior and a
    # lived-arrow grounding do not read alike.
    if kind == "time":
        relax = (
            f"Fit '{constraint}' by cutting scope"
            + (f": {named} first" if gn else f" on {_domp}"),
            f"{named if gn else _domp} ranked by payoff "
            f"before {constraint} ({_gsrc}"
            + (f", {_gev}" if _gev else "")
            + f"); the rest of {_domp} waits, {who} get a "
              f"finished {root['object']} first",
            f"{need} for {who} is read at each block end "
            f"inside {constraint}, while re-ranking "
            f"{named if gn else _domp} is still possible",
            f"order {named if gn else _domp} now; start the "
            f"top piece for {who} in one timed block",
            f"ranking {named if gn else _domp} wrong cuts "
            f"the piece {who} needed ({_gsrc} grounding)")
    elif kind == "uncertainty":
        relax = (
            f"Design for '{constraint}': branches that pay "
            f"either way"
            + (f" ({named})" if gn else f" on {_domp}"),
            f"split at {constraint}"
            + (f" where memory names {_gev}" if _gev else "")
            + f": {named if gn else _domp} each get a branch "
              f"for {who}, trigger named before committing",
            f"the hedge on {constraint} costs against "
            f"{need} in one outcome and protects it in the "
            f"other ({_gsrc})",
            f"write the {named if gn else _domp} branches "
            f"for {who}; buy the hedge on the costlier side "
            f"of {constraint}",
            f"hedging both sides of {constraint} can cost "
            f"more than {who} lose in either ({_gsrc})")
    elif kind == "difficulty":
        relax = (
            f"Split '{constraint}'"
            + (f": {named}" if gn else f" on {_domp}"),
            f"{named if gn else _domp} broken into pieces "
            f"({ _gsrc}"
            + (f", {_gev}" if _gev else "")
            + f"); {who} finish one piece of "
              f"{root['object']} before the harder core",
            f"finished pieces show {who} where "
            f"{constraint} actually binds; {need} is read "
            f"from completion, not effort",
            f"write {named if gn else _domp} as pieces; "
            f"{who} start the smallest, timed",
            f"splitting {named if gn else _domp} forever "
            f"avoids the core of {constraint} ({_gsrc})")
    elif kind in ("access", "audience"):
        # The wall is who must be able to use it, not what it
        # costs: borrowing idle capacity answers nothing here.
        # The move is composed from the named trait/wall, the
        # grounding material actually held, and the domain --
        # channel first, content second, judged by whether
        # the named people can take part at all.
        relax = (
            f"Design '{constraint}' first"
            + (f": {named} carries {_domp}" if gn
               else f" on {_domp}"),
            f"{constraint} decides the channel for {_domp} "
            f"before content ({_gsrc}"
            + (f", {_gev}" if _gev else "")
            + f"); {named if gn else _domp} is the material "
              f"{who} meet first, {need} read from whether "
              f"they can take part",
            f"{need} for {who} is only reachable through a "
            f"channel '{constraint}' permits ({_gsrc})",
            f"put {named if gn else _domp} in front of {who} "
            f"once, inside '{constraint}'; their taking part "
            f"decides the next step",
            f"a channel '{constraint}' forbids reads as no "
            f"offer at all to {who} ({_gsrc} grounding)")
    elif kind == "inferred":
        relax = (
            (f"'{gn[0]}' beside {_domp}: {_clip(_gev, 60)}"
             if gn else f"{_domp} at the smallest scale first"),
            ((f"{_gev}; one '{gn[0]}' pass over {_domp} for "
              f"{who} ({need}), wall unstated, "
              f"{_gsrc} grounding" if gn else
              f"no wall and no named material beside "
              f"{_domp}; one smallest-scale pass for {who} "
              f"({need}) is the first evidence")
             + (f"; {who} returning through '{gn[0]}' "
                f"decides whether more is spent"
                if gn else
                f"; {who} accepting {_domp} once decides "
                f"whether more is spent")),
            f"the '{gn[0]}' pass on {_domp} produces the "
            f"first return signal from {who}"
            if gn else
            f"a smallest-scale pass on {_domp} produces the "
            f"first return signal from {who}",
            f"put {_domp} in front of {who} once"
            + (f" through '{gn[0]}'" if gn else "")
            + f"; {who} repeating on {root['object']} "
              f"({need}) decides scaling",
            f"a pass too small for {who} to react to reads "
            f"as no signal on {_domp} ({_gsrc})")
    else:  # resource
        relax = (
            f"Relax '{constraint}' by borrowing idle capacity"
            + (f": '{gn[0]}'" if gn else f" near {_domp}"),
            (f"'{gn[0]}' ({_gev}, {_gsrc}) borrowed for "
             f"{_domp} inside {constraint}; its owner is "
             f"paid in {need} or a share, {who} get value "
             f"before ownership" if gn else
             f"no idle capacity named beside {_domp} "
             f"({_gsrc}); naming what others hold idle near "
             f"{_domp} precedes spending past {constraint} "
             f"for {who}"),
            f"borrowed '{gn[0]}' serves {need} for {who} "
            f"without owning it inside {constraint}"
            if gn else
            f"idle capacity near {_domp}, once named, "
            f"serves {need} for {who} inside {constraint}",
            f"offer an exchange for '{gn[0]}' today, "
            f"written and replaceable, for {who}"
            if gn else
            f"list idle capacity near {_domp} and offer "
            f"one exchange for {who} today",
            f"dependency on '{gn[0]}' ({_gsrc}) if the "
            f"exchange is not replaceable"
            if gn else
            f"unnamed capacity near {_domp} stays a prior "
            f"({_gsrc})")
    out.append({
        "method": "constraint-relax",
        "core_concept": relax[0],
        "mechanism": _clip(relax[1], 210),
        "structure_source": ground["source"],
        "grounding_evidence": ground["evidence"],
        "who_it_serves": who,
        "why_it_works": relax[2],
        "first_step": relax[3],
        "risk": relax[4],
        # Grounded only as far as the named material is: a lived
        # arrow counts most, book/request arrows less, bare
        # associates least, nothing at all stays a prior.
        **_scores(0.45 if ground["source"] == "relation"
                  else 0.42 if ground["source"] == "memory"
                  else 0.4 if ground["source"] in
                  ("request-relation", "book-relation")
                  else 0.38 if ground["source"] == "association"
                  else 0.34,
                  "business",
                  1.0 if ground["source"] in ("relation", "memory")
                  else 0.6 if ground["source"] in
                  ("request-relation", "book-relation")
                  else 0.3 if ground["source"] == "association"
                  else 0.0, 0.7),
        "provenance_words": words + gn, "provenance_links": [],
    })
    # 4) recombination of two distant associates: conceptual
    # blending needs two input spaces with distinguishable
    # structure and a cross-space mapping, so the pair ranks
    # by the same creativity product and must differ in field
    # from each other, not merely be the two strongest words
    if len(associations) + len(remote_material) >= 2:
        ranked = sorted(
            _cand_pool or associations,
            key=lambda x: (-_creat[x["word"]]["product"],
                           -x.get("strength", 0)))
        a = ranked[0]
        b = next((x for x in ranked[1:]
                  if x["word"] != a["word"]
                  and x["field"] != a["field"]), ranked[-1])
        def _struct(x):
            mem = _lived_mem(memories, x["word"])
            return _lived_structure(
                x["word"], x["field"],
                rel_by_word.get(x["word"]) or [], mem, context,
                why=x.get("why", ""),
                strength=x.get("strength"), domain=_domain,
                why_kind=x.get("why_kind", ""),
                anchor=x.get("anchor", ""))
        sa, src_a = _struct(a); sb, src_b = _struct(b)
        la = _structure_label(a["word"],
                              rel_by_word.get(a["word"]) or [], src_a,
                              context)
        lb = _structure_label(b["word"],
                              rel_by_word.get(b["word"]) or [], src_b,
                              context)
        _domp = _domain_phrase(words, root)
        _wall = _walls_phrase(root, need)
        if src_a == src_b == "field-prior":
            _first, _second = ((sa, sb) if a["strength"]
                               >= b["strength"] else (sb, sa))
            rec_mech = _clip(
                f"{_domp} for {who}: {_first}; {_second}; "
                f"{_wall}", 230)
            rec_why = (f"'{a['word']}' ({a['field']}) and "
                       f"'{b['word']}' ({b['field']}) have no "
                       f"arrow or episode between them or to "
                       f"{_domp}; the join is untested for "
                       f"{who}")
        else:
            rec_mech = _clip(
                f"{_domp} for {who}: {sa}; {sb}; {_wall}",
                240)
            rec_why = _clip(
                f"{la} ({a['field']}, {src_a}) with {lb} "
                f"({b['field']}, {src_b}): two structures "
                f"on {_domp}, {need} for {who}", 190)
        rec_first = (f"stage {lb} on {_domp} with {who} "
                     f"first, then {la}; watch "
                     f"{root['object']}, {_wall}")
        rec_risk = (f"{src_a}+{src_b} join of "
                    f"'{a['word']}'/{a['field']} and "
                    f"'{b['word']}'/{b['field']} may read as "
                    f"two offers on {_domp}")
        _ca, _cb = _creat[a["word"]], _creat[b["word"]]
        _arrows = [" --{}--> ".format(x["arrow"][1]).join(
            (x["arrow"][0], x["arrow"][2]))
            for x in (_ca, _cb) if x["arrow"]]
        if _arrows and "--" not in rec_mech:
            rec_mech = _clip(
                "; ".join(_arrows) + f"; {rec_mech}", 250)
        out.append({
            "method": "recombination",
            "creativity": {
                "novelty": round(max(_ca["novelty"],
                                     _cb["novelty"]), 3),
                "groundedness": round(min(
                    _ca["groundedness"],
                    _cb["groundedness"]), 3),
                "constraint_respect": round(min(
                    _ca["constraint_respect"],
                    _cb["constraint_respect"]), 3),
                "product": round(
                    max(_ca["novelty"], _cb["novelty"])
                    * min(_ca["groundedness"],
                          _cb["groundedness"])
                    * min(_ca["constraint_respect"],
                          _cb["constraint_respect"]), 4),
                "source_field": a["field"] + "+" + b["field"],
                "relation": _ca["relation"],
                "arrow": _ca["arrow"],
                "mapping": {"from": [_ca["arrow"],
                                     _cb["arrow"]],
                            "to": [root.get("object", ""),
                                   who] + list(_domain[:2])}},
            "core_concept": _clip(
                f"Join {la} beside {lb} on "
                f"{_domain_phrase(words, root)}", 110),
            "mechanism": rec_mech,
            "structure_source": (src_a if src_a == src_b else
                                 f"{src_a}+{src_b}"),
            "structure_rank": round((
                _structure_rank(a["word"], rel_by_word, memories,
                                context, domain=_domain) +
                _structure_rank(b["word"], rel_by_word, memories,
                                context, domain=_domain)) / 2, 3),
            "who_it_serves": who,
            "why_it_works": rec_why,
            "first_step": rec_first,
            "risk": rec_risk,
            **_scores((a["strength"] + b["strength"]) / 2, a["field"],
                      min(1.0, (_structure_rank(
                          a["word"], rel_by_word, memories, context,
                          domain=_domain) +
                          _structure_rank(
                              b["word"], rel_by_word, memories,
                              context, domain=_domain)) / 4), 0.6),
            "provenance_words": words + [a["word"], b["word"]],
            "provenance_links": [[t, a["word"]] for t in words[:2]] +
                                [[a["word"], b["word"]]],
        })
    # 5) analogy-transfer: structure mapping, not surface
    # resemblance (Gentner: relations map, attributes drop;
    # systematicity prefers relations inside a connected
    # system). The source is a held mechanism arrow the
    # bisociation slots did not already spend, ranked by
    # novelty x groundedness plus how connected its endpoints
    # are in held structure. Correspondences name what plays
    # each source role in THIS task; broken mappings name
    # where the transfer fails (field mismatch, a wall the
    # source never held, an unnamed counterpart) -- a mapping
    # with no stated break is a metaphor, not a hypothesis.
    # No grounded unused arrow -> no analogy skeleton; the
    # method is earned by structure or absent.
    _used_arrows = {(s.get("arrow_a"), s.get("arrow_rel"),
                     s.get("arrow_b")) for s in out
                    if s.get("arrow_a")}
    _ana_rels = {"cause", "requires", "blocked-by", "opposite",
                 "capable", "used-for", "entails", "subevent",
                 "part", "has-part", "causes-desire", "goal"}
    _neg_set = {str(n).lower() for n in negated or ()}
    _endpoint_degree = {}
    for _ws in rel_by_word.values():
        for _r in _ws or []:
            for _e in (_r.get("a"), _r.get("b")):
                if _e:
                    _endpoint_degree[_e] = \
                        _endpoint_degree.get(_e, 0) + 1
    _ana_best = None
    for a in _ranked_cand:
        w = a["word"]
        if w in echo or w in ADJ or w in _neg_set:
            continue
        # A distant/faint fill associate is slate padding this
        # task never reached, not a relevant grounded associate:
        # its arrow must not anchor an analogy transfer (the
        # mechanism word would be neither task-side nor earned
        # beside it). Anchored associates (path/bridge/
        # companion/semantic) and deliberately remote-searched
        # structure stay eligible -- that retrieval is the
        # relevance claim, stated in their why.
        if a.get("why_kind") in ("distant", "faint", "spread") \
                and not a.get("anchor"):
            continue
        for r in _usable_rels(w, rel_by_word.get(w) or [],
                              context, domain=_domain):
            key = (r["a"], r["rel"], r["b"])
            if r["rel"] not in _ana_rels or key in _used_arrows:
                continue
            if r["a"] in _neg_set or r["b"] in _neg_set:
                continue
            if same_variant(r["a"], r["b"]):
                continue
            if not (is_concept(r["a"]) and is_concept(r["b"])):
                continue
            src = rel_source(r)
            creat = _creat.get(w) or {}
            systematic = min(3, _endpoint_degree.get(r["a"], 0)
                             + _endpoint_degree.get(r["b"], 0))
            score = (creat.get("product", 0)
                     + 0.05 * systematic
                     + {"relation": 0.12,
                        "request-relation": 0.07,
                        "book-relation": 0.0}.get(src, 0))
            if _ana_best is None or score > _ana_best[0]:
                _ana_best = (score, a, r, src, systematic)
    if _ana_best is not None:
        _ascore, _aa, _ar, _asrc, _asys = _ana_best
        _aw = _aa["word"]
        _sa, _srel, _sb = _ar["a"], _ar["rel"], _ar["b"]
        _obj = str(root.get("object") or
                   (_domain[0] if _domain else "the work"))
        _dom0 = _domain[0] if _domain else _obj
        _role_a, _role_b = {
            "cause": (f"{_obj} lever",
                      f"outcome {who} read"),
            "entails": (f"{_obj} first step",
                        f"step that must follow for {who}"),
            "requires": (_obj,
                         f"prerequisite secured for {_obj}"),
            "blocked-by": (_obj,
                           f"blocker cleared from {_obj}"),
            "opposite": (f"one pole around {_dom0}",
                         f"opposite pole {who} compare"),
            "used-for": (f"tool beside {_dom0}",
                         f"{need} for {who}"),
            "capable": (f"actor beside {_dom0}",
                        f"act {who} can witness"),
            "part": (f"part inside {_obj} routine",
                     f"{_obj} whole"),
            "has-part": (f"{_obj} whole",
                         f"part inside {_obj} routine"),
            "subevent": (_obj,
                         f"named step inside {_obj}"),
            "causes-desire": (f"trigger beside {_dom0}",
                              f"want woken in {who}"),
            "goal": (f"actor beside {_dom0}",
                     f"aim {who} judge"),
        }.get(_srel, (f"lever beside {_dom0}",
                      f"outcome for {who}"))
        # an endpoint already task-side maps to itself; the
        # correspondence is identity there and the relation
        # step is the part still to test
        _corr = [[_sa, _sa if _sa in _domain else _role_a],
                 [_sb, _sb if _sb in _domain else _role_b]]
        _broken = []
        _tf = set(task_fields or ())
        for _e, _role in ((_sa, _corr[0][1]),
                          (_sb, _corr[1][1])):
            _ef = FIELD_LEXICON.get(_e)
            if _e not in _domain and _ef and _tf \
                    and _ef not in _tf:
                _broken.append(
                    f"'{_e}' is {_ef}, task is "
                    f"{'/'.join(sorted(_tf)[:2])}: its "
                    f"attributes stay behind, only the "
                    f"{_srel} relation maps to {_role}")
            elif _e not in _domain and not _ef:
                _broken.append(
                    f"'{_e}' has no field held here; what "
                    f"plays {_role} is unnamed in memory")
        if not root.get("constraints_inferred"):
            _wall_words = set(re.findall(
                r"[a-z]+", constraint.lower()))
            if not _wall_words & {_sa, _sb}:
                _broken.append(
                    f"source arrow holds no '{constraint}' "
                    f"({constraint_kind(constraint)}); the "
                    f"mapping is silent on that wall")
        if _corr[0][1] == _corr[1][1]:
            _broken.append(
                f"both ends map onto {_corr[0][1]}; "
                f"one-to-one correspondence collapses")
        if _srel in ("cause", "requires", "blocked-by",
                     "entails") and _sa not in _domain \
                and _sb not in _domain:
            _broken.append(
                f"neither end is task-side; reversing "
                f"{_sa}/{_sb} would invert the {_srel} "
                f"direction the transfer depends on")
        _broken = _broken[:2] or [
            f"only the {_srel} relation is held in common; "
            f"every other property of {_sa}/{_sb} is "
            f"untested beside {_dom0}"]
        _domp = _domain_phrase(words, root)
        _wall = _walls_phrase(root, need)
        _op, _label = _rel_operator(
            _aw, _ar, source=_asrc, domain=_domain, who=who)
        _amech = _clip(
            f"{_sa} --{_srel}--> {_sb} ({_asrc}); "
            f"'{_sa}' plays {_corr[0][1]}, '{_sb}' plays "
            f"{_corr[1][1]} beside {_domp}; broken: "
            f"{_broken[0]}; {_wall}", 250)
        # Groundedness is capped by evidence tier, as in
        # chain_groundedness: systematicity alone lifted an
        # asker-stated arrow from another task to 0.98, above
        # what lived structure may claim. An arrow with no
        # task-side endpoint that was not remote-searched is
        # capped lower still -- connected in memory is not
        # the same as relevant here.
        _acap = {"relation": 0.92, "request-relation": 0.82,
                 "book-relation": 0.74}.get(_asrc, 0.6)
        if _sa not in _domain and _sb not in _domain \
                and _sa not in words and _sb not in words \
                and _aa.get("why_kind") != "remote":
            _acap = min(_acap, 0.6)
        _aground = round(min(_acap, 0.35 + 0.15 * _asys
                             + {"relation": 0.3,
                                "request-relation": 0.18,
                                "book-relation": 0.08}.get(
                                    _asrc, 0)), 3)
        _anovel = round(0.9 if _aa.get("field") not in _tf
                        and _aa.get("field") not in _GLUE_FIELDS
                        else 0.45 if _aa.get("field") in _tf
                        else 0.65, 3)
        _arespect = round(1.0 if _srel in _WALL_ANSWERING.get(
            constraint_kind(constraint)
            if not root.get("constraints_inferred")
            else "inferred", set()) else 0.7, 3)
        out.append({
            "method": "analogy-transfer",
            "creativity": {
                "novelty": _anovel,
                "groundedness": _aground,
                "constraint_respect": _arespect,
                "product": round(
                    _anovel * _aground * _arespect, 4),
                "source_field": _aa.get("field", "general"),
                "relation": _srel,
                "arrow": [_sa, _srel, _sb],
                "mapping": {"from": [_sa, _srel, _sb],
                            "to": [_corr[0][1],
                                   _corr[1][1]]}},
            "analogy": {
                "source": [_sa, _srel, _sb],
                "correspondences": _corr,
                "broken": _broken,
                "systematicity": _asys},
            "core_concept": _clip(
                f"Map {_label} onto {_domp}: "
                f"{_corr[0][1]} / {_corr[1][1]}", 110),
            "mechanism": _amech,
            "structure_source": _asrc,
            "structure_rank": _structure_rank(
                _aw, rel_by_word, memories, context,
                domain=_domain),
            "who_it_serves": who,
            "why_it_works": _clip(
                f"{_asys} held arrows touch {_sa}/{_sb}; "
                f"the {_srel} relation, not their "
                f"attributes, is what transfers to "
                f"{_domp} for {who} ({need})", 150),
            "first_step": _clip(
                f"{_op} once beside {_domp} with {who}; "
                f"check first where it breaks: "
                f"{_broken[0]}", 190),
            "risk": _clip(
                f"disanalogy: {_broken[0]}", 130),
            **_scores(_aa.get("strength", 0.4),
                      _aa.get("field", "general"),
                      _aground,
                      1.0 if NEED_OF.get(_aw) == need
                      else 0.5),
            "provenance_words": words + [_aw],
            "provenance_links": [[t, _aw]
                                 for t in words[:2]],
            "arrow_a": _sa, "arrow_rel": _srel,
            "arrow_b": _sb,
        })
    # Novelty x groundedness for the methods that did not
    # carry a creativity reading yet, from their own earned
    # material -- hypotheses rank on this product, so every
    # method must state both axes honestly.
    for sk in out:
        if sk.get("creativity"):
            continue
        if sk["method"] == "inversion":
            _causes = sk.get("failure_causes") or []
            _earned = sum(1 for c in _causes
                          if c.get("source")
                          != "structural-prior")
            _g = round(_earned / max(1, len(_causes)), 3)
            _n = round(0.35 + 0.4 * _g, 3)
            _resp = 0.9 if _earned else 0.5
        elif sk["method"] == "constraint-relax":
            _g = {"relation": 0.85, "memory": 0.8,
                  "request-relation": 0.65,
                  "book-relation": 0.6,
                  "association": 0.4}.get(
                      sk.get("structure_source"), 0.15)
            _n = round(0.4 + 0.3 * _g, 3)
            _resp = 1.0 if not root.get(
                "constraints_inferred") else 0.6
        else:
            continue
        sk["creativity"] = {
            "novelty": _n, "groundedness": _g,
            "constraint_respect": _resp,
            "product": round(_n * _g * _resp, 4),
            "source_field": "general", "relation": "",
            "arrow": []}
    # Confidence on every skeleton, from its own evidence:
    # a lived arrow reaching the domain earns most, book
    # structure less and labelled, a field/structural prior
    # abstains however strongly the associate lit. Weak
    # skeletons are demoted in score so a prior cannot
    # headline over grounded material on strength alone.
    # Evidence/connection are faithful by construction: the
    # connection named is the pair the cited evidence holds.
    _assoc_by_word = {a["word"]: a for a in associations}
    for sk in out:
        src = sk.get("structure_source", "")
        versions = []
        if sk["method"] in ("bisociation", "analogy-transfer") \
                and sk.get("arrow_a"):
            _row = next((r for r in rel_by_word.get(
                sk["provenance_words"][-1]) or []
                if r.get("a") == sk["arrow_a"]
                and r.get("b") == sk["arrow_b"]), 
                {"a": sk["arrow_a"], "rel": sk["arrow_rel"],
                 "b": sk["arrow_b"],
                 "evidence": ("conceptnet:x" if src
                              == "book-relation" else
                              "request:x" if src
                              == "request-relation" else "lived")})
            _g = chain_groundedness(
                [_row], [sk["arrow_a"], sk["arrow_b"]],
                subject=[sk["arrow_a"]] + list(words),
                target=list(_domain) + list(words))
            conf = _g["confidence"]
            _assoc = _assoc_by_word.get(
                sk["provenance_words"][-1]) or {}
            if _assoc.get("why_kind") == "distant" \
                    and not _assoc.get("anchor"):
                conf = round(conf * 0.75, 3)
            sk["_evidence"] = (f"{sk['arrow_a']} "
                              f"--{sk['arrow_rel']}--> "
                              f"{sk['arrow_b']}")
            sk["connection"] = [sk["arrow_a"], sk["arrow_b"]]
            versions = _g["belief_versions"]
            sk["groundedness"] = {
                "relevance": _g["relevance"],
                "source_mix": _g["source_mix"],
                "reaches_target": _g["reaches_target"]}
        elif sk["method"] == "bisociation":
            _w = sk["provenance_words"][-1]
            _assoc = _assoc_by_word.get(_w) or {}
            if src == "memory":
                conf = round(min(0.78, 0.52 + 0.2 * float(
                    _assoc.get("strength") or 0)), 3)
                sk["_evidence"] = _clip(sk["mechanism"], 160)
            else:  # field-prior: a search label, not evidence
                conf = round(min(0.35, 0.2 + 0.15 * float(
                    _assoc.get("strength") or 0)), 3)
                _dom0 = _domain[0] if _domain else _w
                sk["_evidence"] = (f"no typed arrow held "
                                  f"joining {_w} to {_dom0}")
            sk["connection"] = [c for c in (
                (_domain[0] if _domain else None), _w)
                if c and _token_in(sk["_evidence"], c)] or [_w]
            sk["groundedness"] = {"relevance": round(
                conf, 3), "source_mix": {src: 1},
                "reaches_target": False}
        elif sk["method"] == "inversion":
            _causes = sk.get("failure_causes") or []
            _earned = [c for c in _causes
                       if c.get("source") != "structural-prior"]
            conf = round(min(0.85, 0.24 + 0.55 * len(_earned)
                             / max(1, len(_causes))
                             + (0.08 if src == "failure-memory"
                                else 0.0)), 3) if _causes else 0.2
            _worst = _causes[0] if _causes else {}
            sk["_evidence"] = (_worst.get("evidence")
                              or _clip(_worst.get("cause")
                                       or sk["mechanism"], 160))
            _m = re.match(r"(.+?) --(.+?)--> (.+)",
                          sk["_evidence"])
            sk["connection"] = ([_m.group(1), _m.group(3)]
                                if _m else [c for c in _domain
                                            if _token_in(
                                                sk["_evidence"],
                                                c)][:2]
                                or [c for c in (
                                    list(_domain) + list(words)
                                    + constraint.split())
                                    if _token_in(sk["_evidence"],
                                                 c)][:2]
                                or list(words[:1]))
            sk["groundedness"] = {
                "relevance": round(len(_earned)
                                   / max(1, len(_causes)), 3),
                "source_mix": {s: sum(
                    1 for c in _causes
                    if c.get("source") == s)
                    for s in sorted({c.get("source")
                                     for c in _causes})},
                "reaches_target": bool(_earned)}
        elif sk["method"] == "constraint-relax":
            conf = {"relation": 0.68, "memory": 0.64,
                    "request-relation": 0.55,
                    "book-relation": 0.52,
                    "association": 0.42}.get(src, 0.3)
            sk["_evidence"] = (sk.get("grounding_evidence")
                              or _clip(sk["mechanism"], 160))
            sk["connection"] = [c for c in (
                list(sk.get("provenance_words") or [])
                + list(_domain))
                if _token_in(sk["_evidence"], c)][:2] \
                or list(words[:1])
            sk["groundedness"] = {"relevance": conf,
                                  "source_mix": {src: 1},
                                  "reaches_target": conf >= 0.45}
        else:  # recombination: only as grounded as its halves
            _rank = float(sk.get("structure_rank") or 0)
            conf = round(min(0.8, 0.24 + 0.16 * _rank
                             + (0.1 if "relation" in src
                                and "field-prior" not in src
                                else 0.0)), 3)
            if src == "field-prior+field-prior":
                conf = min(conf, 0.32)
            _pair = list(sk.get("provenance_words") or [])[-2:]
            sk["_evidence"] = _clip(
                " with ".join(_pair) + ": " + sk["mechanism"]
                if len(_pair) == 2 else sk["mechanism"], 180)
            sk["connection"] = [c for c in _pair
                                if _token_in(sk["_evidence"],
                                             c)] or _pair[:1]
            sk["groundedness"] = {"relevance": round(
                min(1.0, _rank / 3), 3),
                "source_mix": {src: 1},
                "reaches_target": conf >= 0.45}
        sk["groundedness"]["evidence"] = sk.pop("_evidence", "")
        sk["groundedness"]["connection"] = sk.pop(
            "connection", [])
        sk["groundedness"]["abstain"] = conf < 0.45
        sk["confidence"] = round(conf, 2)
        if versions:
            sk["belief_versions"] = versions
    # feelings steer ranking: a safety-hungry mind favours removing
    # failure causes, a play/seek-hungry mind favours strange
    # transfers. Bias is reported per skeleton, never hidden.
    for sk in out:
        # analogy-transfer steers like bisociation (remote
        # structure): a safety-hungry mind demotes it, a
        # play/seek mind promotes it, never neutral by
        # missing key
        _bias_key = ("bisociation"
                     if sk["method"] == "analogy-transfer"
                     else sk["method"])
        fit = round((method_bias or {}).get(_bias_key, 0), 3)
        sk["feeling_fit"] = fit
        # confidence demotes the skeleton's own score;
        # feeling fit is added after, undiluted, so a
        # safety-hungry mind still favours inversion
        sk["score"] = round(max(0.0, min(1.0,
            sk["score"] * (0.55 + 0.45 * sk["confidence"])
            + fit)), 3)
        # cross-task fatigue: a source arrow that headed
        # recent tasks yields, however strong it is, or one
        # lived trigger answers every unrelated ask
        if fatigue:
            _src_w = (sk.get("arrow_a")
                      or (sk.get("provenance_words")
                          or [None])[-1])
            _fc = fatigue.get(_src_w, 0) if _src_w else 0
            if _fc:
                sk["score"] = round(
                    sk["score"] / (1 + 0.8 * _fc), 3)
    out.sort(key=lambda s: -s["score"])
    # Method diversity is the point of skeletons: an honest
    # structural-prior inversion now scores below two bisociations
    # and vanished from the slate entirely. Keep the best of each
    # method, fill remaining slots by score, rank selected by score.
    picked, methods = [], set()
    for sk in out:
        if sk["method"] not in methods:
            picked.append(sk); methods.add(sk["method"])
    for sk in out:
        if len(picked) >= 5:
            break
        # duplicate-method fill only when grounded: a weak
        # field-prior second bisociation is padding wearing
        # a fifth slot, not a rival hypothesis
        if sk not in picked and sk.get(
                "structure_source") not in (
                "field-prior", "structural-prior"):
            picked.append(sk)
    picked.sort(key=lambda s: -s["score"])
    # Domain coverage by construction above; if a mechanism
    # still names fewer than two domain words (a quoted gist
    # crowded them out), the uncovered words join as the
    # material the method acts on, worded by that method --
    # no fixed Object/Inside tail pasted onto every skeleton.
    domain = _domain_words(words, root, limit=8)
    def _has(text, w):
        return bool(w and re.search(
            r"\b" + re.escape(w.lower()) + r"s?\b", text.lower()))
    for sk in picked:
        mech = sk.get("mechanism", "")
        uncovered = [w for w in domain if not _has(mech, w)]
        if len(domain) - len(uncovered) < 2 and uncovered:
            join = ", ".join(uncovered[:3])
            mech = mech.rstrip(".") + {
                "inversion": f"; causes touch {join}",
                "constraint-relax": f"; {join} under the "
                                    f"same wall",
                "recombination": f"; joined material: {join}",
                "analogy-transfer":
                    f"; target side still unnamed: {join}",
            }.get(sk.get("method"), f"; material: {join}") + "."
        sk["mechanism"] = _clip(mech, 300)
        fs = sk.get("first_step", "")
        if domain and not any(_has(fs, w) for w in domain):
            fs = fs.rstrip(".") + (
                f" on {_domain_phrase(words, root)}.")
        sk["first_step"] = fs
    # Five distinct methods when structure earns them: a
    # mind that can hold more rival hypotheses than the
    # ~4-chunk focus of attention should publish them
    # ranked, not truncate to the human limit it is meant
    # to exceed. Duplicate-method fill still caps at five.
    # Skeleton-as-idea retirement: a transferred arrow/gist
    # is an association cue, not a composed mechanism. Label
    # it honestly with its provenance tier; only
    # general_composition / operator arithmetic may claim
    # is_mechanism. Text fields stay for API compatibility.
    _sk_tier={"book-relation":"book","relation":"stored",
              "memory":"stored","failure-memory":"stored",
              "request-relation":"stated"}
    for sk in picked:
        _src=sk.get("structure_source","")
        sk["kind"]="association_cue"
        sk["is_mechanism"]=False
        sk["provenance_tier"]=_sk_tier.get(
            _src,"speculative")
        _aa,_ar,_ab=(sk.get("arrow_a"),sk.get("arrow_rel"),
                     sk.get("arrow_b"))
        sk["memory_ids"]=(
            [f"relation:{_aa}|{_ar}|{_ab}"]
            if _aa and _ar and _ab else [])
        sk["why_connected"]={
            "bridge_path":[x for x in (_aa,_ab) if x] or
                list(sk.get("provenance_words") or [])[-2:],
            "via":sk.get("method",""),
            "relation":_ar,"evidence_tier":_src}
        sk["potential_usefulness"]=round(
            float(sk.get("confidence") or 0)*
            float(sk.get("score") or 0),3)
    return picked[:5]


# ---- operator mechanism generation (core, 2026-12-27) ----
# Means-ends analysis (Newell & Simon): difference first, then
# an operator that reduces THAT difference, composed from the
# task's own quantities/resources/walls. Operators are general
# cognitive moves (batch by capacity, split by category, price
# a rate, externalise memory, sequence by deadline, run a
# counterfactual premise); every number and noun in the output
# is parsed or derived from this task, and the check names the
# observable that would prove the move wrong. No operator, no
# headline: associates alone never compose a mechanism.
# Operator choice ranks by how completely its preconditions
# are stated in this task (cognitive mechanism, no ML --
# owner withdrew ML permission 2026-12-27; no LLM inside, no
# template frames -- wording follows the operator's own
# arithmetic and the task's stated roles).
import math as _math
_NUMWORDS={"one":1,"two":2,"three":3,"four":4,"five":5,"six":6,
           "seven":7,"eight":8,"nine":9,"ten":10,"eleven":11,
           "twelve":12,"twenty":20,"thirty":30,"forty":40,
           "fifty":50,"sixty":60,"hundred":100}
_UNITS={"kg","kilogram","kilograms","g","gram","grams","litre",
        "litres","liter","liters","km","metre","metres","meter",
        "meters","hour","hours","minute","minutes","day","days",
        "rupee","rupees","rs","cup","cups","patient","patients",
        "customer","customers","book","books","seat","seats",
        "trip","trips","box","boxes","sack","sacks","item",
        "items","person","people","student","students","visit",
        "visits","order","orders","piece","pieces","unit",
        "units","packet","packets","bottle","bottles","chair",
        "chairs","table","tables","room","rooms","bed","beds"}
_CAP_WORDS={"holds","hold","carries","carry","fits","fit",
            "capacity","seats","takes","take","loads","load"}
_FORBIDDEN_MEANS=("phone app","app","generator","electricity",
                  "internet","computer","smartphone")

def _quantities(task):
    """(value, unit, noun_after, span_text) parsed from task."""
    t=" "+re.sub(r"[^a-z0-9. ]"," ",str(task or "").lower())+" "
    out=[]
    for m in re.finditer(
            r"\b(\d+(?:\.\d+)?)\s*([a-z]+)?\s*([a-z]+)?",t):
        v=float(m.group(1)); u=m.group(2) or ""
        nxt=m.group(3) or ""
        if u in _UNITS:
            out.append({"value":v,"unit":u.rstrip("s"),
                        "noun":(nxt if nxt not in _UNITS and nxt
                                not in ("and","or","with","in",
                                        "on","a","the","per",
                                        "each","away") else ""),
                        "at":m.start()})
        elif v>=2:
            # "170 glass jars": counted noun is the plural
            # head noun, not the material adjective before it.
            _head=nxt if (len(nxt)>3 and nxt.endswith("s")
                          and nxt not in ("this","glass")) else u
            out.append({"value":v,"unit":"",
                        "noun":_head,"adj":u,"at":m.start()})
    for w,v in _NUMWORDS.items():
        for m in re.finditer(r"\b"+w+r"\s+([a-z]+)",t):
            if m.group(1) in _UNITS or m.group(1) in (
                    "doctor","staff","worker","teacher",
                    "driver","helper","nurse","cook","seller"):
                out.append({"value":float(v),
                            "unit":m.group(1).rstrip("s"),
                            "noun":"","at":m.start()})
    out.sort(key=lambda q:q["at"])
    return out

def _fmt(v):
    if float(v)==int(v): return str(int(v))
    return (f"{v:.1f}" if abs(v*10-round(v*10))<1e-9
            else f"{v:.2f}".rstrip("0"))

# --- asked quantity: the unknown the task actually asks for.
# Research basis (research/loop99-31): solvers who build a
# situation model -- relations among quantities plus the
# missing quantity -- before choosing operations succeed;
# direct translation / keyword heuristic (grab numbers, apply
# the operation a keyword suggests) collapses on multi-step
# problems (Kintsch & Greeno 1985; Hegarty, Mayer & Monk
# 1995). Means-ends: the difference to reduce is the asked
# unit (Newell & Simon). So the unknown is parsed first and
# operator selection/coverage is judged against it, never
# against stated-number presence.
_ASKED_ABSTRACT={"time","harm","good","life","work","effort",
    "money","love","trust","attention","space","room","help",
    "change","difference","more","less","long","often","far",
    "ways","way","times","options","questions","words",
    "mechanism","domain","it","the","of","was","an","a"}
def _sing_word(w):
    w=str(w or "")
    _irr={"children":"child","people":"person","men":"man",
          "women":"woman","feet":"foot","teeth":"tooth",
          "wives":"wife","loaves":"loaf"}
    if w in _irr: return _irr[w]
    if w.endswith("ves") and len(w)>4: return w[:-3]+"f"
    if w.endswith(("ss","us","is")) or w=="gas": return w
    if w.endswith(("sses","xes","zes","ches","shes")):
        return w[:-2]
    w=w.rstrip("s")
    return w[:-2]+"y" if w.endswith("ie") else w

_COPULAS={"are","is","were","was","do","does","have","has",
          "had","will","would","can","could","there"}
_LENGTH_NOUNS={"part","piece","rope","cord","board","plank",
    "ribbon","string","wire","rod","stick","chain","cloth",
    "strip","beam","pipe","cable","thread","band","belt",
    "scarf","sheet","bar","pole","tube","hose","line","edge",
    "side","width","height","depth","radius","diameter",
    "circumference","perimeter","shadow","tail","neck",
    "sleeve","skirt","dress","wall","fence","bridge","road",
    "river","tunnel","hair","beard","nail","finger","arm",
    "leg","table","shelf","curtain","carpet","blanket"}
def _how_long(low, start=0):
    """'how long' is a length when its subject is a physical
    part/object ('how long is the shorter part/rope'), a
    duration when the subject is a process/time window
    ('how long does filling take', 'how long to fill').
    Returns (kind, noun)."""
    seg=low[start:start+90]
    m=re.match(r"how long\s+(?:is|are|was|were)\s+"
               r"(?:the\s+|a\s+|an\s+|this\s+|that\s+|each\s+)?"
               r"(?:(shorter|longer|shortest|longest|other|"
               r"remaining|first|second|third)\s+)?"
               r"([a-z][a-z-]{2,})\b", seg)
    if m and (m.group(1) or m.group(2) in _LENGTH_NOUNS):
        return "length", _sing_word(m.group(2))
    m=re.match(r"how long\s+(?:is|are|was|were)\s+"
               r"(?:the\s+|a\s+|an\s+)?([a-z][a-z-]{2,})\b",
               seg)
    if m and m.group(1) in _LENGTH_NOUNS:
        return "length", _sing_word(m.group(1))
    return "duration", "time"

def asked_quantity(task):
    """The unknown variable the task asks for, or None.
    {kind, noun, direction}: kind in count_needed|amount|
    duration|length|choice|feasibility; direction in exact|
    maximise|at_least. Narrow on purpose: abstract asks
    (how much harm, how many ways) are not quantities."""
    low=str(task or "").lower().replace(",","")
    m=re.search(r"\bhow many\s+(?:more\s+)?"
                r"(?:of\s+(?:the\s+|these\s+|those\s+)?)?"
                r"((?:are|is|were|was|do|does|have|has)\s+)?"
                r"(?:good\s+|finished\s+|new\s+|extra\s+)?"
                r"([a-z][a-z-]{2,})\b",low)
    if m and m.group(2) not in _ASKED_ABSTRACT \
            and m.group(2) not in _COPULAS:
        return {"kind":"count_needed",
                "noun":_sing_word(m.group(2)),
                "direction":"exact"}
    if m and m.group(1):
        # "how many are marked": the copula is syntax, not
        # the counted noun; the predicate carries the noun,
        # or it stays empty rather than naming the verb.
        return {"kind":"count_needed","noun":"",
                "direction":"exact"}
    m=re.search(r"\bwhich\s+(course|option|way|choice|plan)"
                r"\b[^?]{0,40}?\bshould\b",low)
    if m:
        return {"kind":"choice","noun":m.group(1),
                "direction":"exact"}
    # loop99-40: choice ask with any alternative noun
    # ("which route should he choose", "should she pick",
    # "choose between") -- the asked difference is a choice,
    # so quantity operators must not headline over it.
    m=re.search(r"\bwhich\s+([a-z][a-z-]{2,})\b[^?]{0,40}?"
                r"\bshould\b",low)
    if m and m.group(1) not in _ASKED_ABSTRACT and \
            m.group(1) not in ("finishes","takes","is","are",
                "was","were","does","has","costs","uses",
                "needs","gives","makes","runs","works"):
        return {"kind":"choice",
                "noun":_sing_word(m.group(1)),
                "direction":"exact"}
    if re.search(r"\bshould\b[^?]{0,40}?\b(?:choose|pick|"
                 r"select)\b",low) or re.search(
                 r"\bchoose between\b",low):
        return {"kind":"choice","noun":"",
                "direction":"exact"}
    _hl=re.search(r"\bhow long\b",low)
    if _hl:
        _k,_n=_how_long(low,_hl.start())
        return {"kind":_k,"noun":_n,"direction":"exact"}
    m=re.search(r"\b(?:what is the |what's the )?"
                r"(?:most|maximum|max)\s+(?:good\s+)?"
                r"([a-z][a-z-]{2,})\b",low)
    if m and m.group(1) not in _ASKED_ABSTRACT:
        return {"kind":"choice",
                "noun":_sing_word(m.group(1)),
                "direction":"maximise"}
    m=re.search(r"\bwhich\b[^?]{0,80}?\b(?:most|maximum|"
                r"best|cheapest|fastest)\b\s*(?:good\s+)?"
                r"([a-z][a-z-]{2,})?",low)
    if m:
        _n=m.group(1) or ""
        return {"kind":"choice",
                "noun":_sing_word(_n) if _n and _n not in
                       _ASKED_ABSTRACT else "",
                "direction":"maximise"}
    m=re.search(r"\bcan\b[^?]{0,60}?\b(?:cover|meet|handle|"
                r"staff)\b[^?]{0,30}?(\d+(?:\.\d+)?)\s+"
                r"(?:[a-z]+\s+)?([a-z][a-z-]{2,})",low)
    if m and m.group(2) not in _ASKED_ABSTRACT:
        return {"kind":"feasibility",
                "noun":_sing_word(m.group(2)),
                "direction":"at_least","form":"cover",
                "target":float(m.group(1))}
    if re.search(r"\bcan\b[^?]{0,60}?\b(?:cover|meet|handle|"
                 r"staff)\b",low):
        return {"kind":"feasibility","noun":"",
                "direction":"at_least","form":"cover"}
    m=re.search(r"\bcan\b[^?]{0,60}?\b(?:deliver|finish|"
                r"make|produce|bake|carry|fit|complete)\b"
                r"[^?]{0,40}?(\d+(?:\.\d+)?)\s+"
                r"(?:good\s+|finished\s+)?([a-z][a-z-]{2,})",
                low)
    if m and m.group(2) not in _ASKED_ABSTRACT:
        return {"kind":"feasibility",
                "noun":_sing_word(m.group(2)),
                "direction":"at_least",
                "target":float(m.group(1))}
    m=re.search(r"\bcan\s+(?:every|each|all)\b[^?]{0,60}?"
                r"\b(?:get|have|fit|be given|finish)\b",low)
    if m:
        return {"kind":"feasibility","noun":"",
                "direction":"at_least"}
    m=re.search(r"\bis there\s+(?:room|time|space)\s+for\s+"
                r"(\d+(?:\.\d+)?)\s+([a-z][a-z-]{2,})",low)
    if m and m.group(2) not in _ASKED_ABSTRACT:
        return {"kind":"feasibility",
                "noun":_sing_word(m.group(2)),
                "direction":"at_least",
                "target":float(m.group(1))}
    # Generic feasibility syntax (loop99-38): the forms
    # stated-quantity tasks actually ask in. Without an
    # asked unknown, coverage cannot gate a headline.
    if (re.search(r"\bwill\b[^?]{0,60}?\blast\b",low)
            and not re.search(r"\b(?:being|come|comes|go|"
                              r"goes|finish|finishes|accept|"
                              r"accepted)\b[^?]{0,20}?\blast\b",
                              low)) or \
            re.search(r"\bhow long will\b[^?]{0,40}?\blast\b",
                      low):
        return {"kind":"feasibility","noun":"",
                "direction":"at_least","form":"last"}
    if re.search(r"\bdoes\b[^?]{0,60}?\bfit\b",low) or \
            re.search(r"\bwill\b[^?]{0,60}?\bfit\b",low):
        return {"kind":"feasibility","noun":"",
                "direction":"at_least","form":"fit"}
    if re.search(r"\bis\b[^?]{0,60}?\benough\b",low) or \
            re.search(r"\bwill\b[^?]{0,60}?\bbe enough\b",low):
        return {"kind":"feasibility","noun":"",
                "direction":"at_least","form":"enough"}
    m=re.search(r"\bcan\s+(?:every|each|all|everyone|"
                r"everybody)\b[^?]{0,60}?\b(?:get|have|fit|"
                r"be given|finish|descend|ride|travel|go|"
                r"cross|board|eat|drink|sit|stand)\b",low)
    if m:
        return {"kind":"feasibility","noun":"",
                "direction":"at_least","form":"every"}
    if re.search(r"\bwhat (?:must|would have to|has to) "
                 r"change\b",low):
        return {"kind":"feasibility","noun":"",
                "direction":"at_least","form":"change"}
    # loop99-42 determined-quantity asks: cover/meet a stated
    # demand, number-before-enough, feasible-interval forms.
    # Without an asked unknown the ledger never enters, so a
    # fully determined task abstained after seconds of
    # association (brief 2.2/2.5).
    if re.search(r"\b(?:are|will)\b[^?]{0,60}?\benough\b",low):
        return {"kind":"feasibility","noun":"",
                "direction":"at_least","form":"enough"}
    if re.search(r"\bwhat (?:range|rent|price|value|amount|"
                 r"figure)\b[^?]{0,50}?\b(?:works|is feasible|"
                 r"satisfies|is acceptable|would work)\b",low) \
            or re.search(r"\bwho (?:has to|must|needs to) "
                         r"move\b",low) \
            or re.search(r"\bhow (?:far|much) must\b[^?]{0,50}?"
                         r"\b(?:move|come down|go up|drop|"
                         r"rise|fall)\b",low):
        return {"kind":"feasibility","noun":"",
                "direction":"at_least","form":"interval"}
    # loop99-44 feasibility ask forms: "can one X do it in
    # time / within budget", "will X manage" -- the asked
    # difference is a verdict, so pace fragments must not
    # headline over it (asked-sort gate, brief M2).
    if re.search(r"\b(?:can|will|could)\b[^?]{0,64}?\b"
                 r"(?:do it|manage|make it|get it done)\b",low) \
            or re.search(r"\b(?:can|will)\b[^?]{0,64}?\b"
                         r"(?:finish|complete)\b[^?]{0,32}?\b"
                         r"(?:in time|within|before|by)\b",low) \
            or re.search(r"\bcan\b[^?]{0,48}?\bwithin "
                         r"(?:the )?budget\b",low):
        return {"kind":"feasibility","noun":"",
                "direction":"at_least","form":"manage"}
    m=re.search(r"\bhow much\s+(?:good\s+)?"
                r"([a-z][a-z-]{2,})\b",low)
    if m and m.group(1) not in _ASKED_ABSTRACT:
        return {"kind":"amount",
                "noun":_sing_word(m.group(1)),
                "direction":"exact"}
    return None

# --- resource/wall/difference ledger (loop99-45, M3 slice 1).
# Research basis: Duncker functional fixedness / Frank &
# Ramscar 2003 -- stated resources stay unused when only
# their designed function is represented; property-level
# representation (material, shape, stated adjectives) is
# what lets an object discharge a difference. Mackworth
# 1977 constraint propagation: walls prune assignments
# before search; an open wall is named, never relaxed.
# This slice parses the three ledgers and prices honesty:
# properties come ONLY from stated adjectives beside the
# resource (provenance "stated"); no held/book property is
# asserted here, so a resource with no stated property
# cannot yet discharge a wall -- the abstention names that
# exact open wall/property instead of a graph link.
_RESOURCE_INTRO=re.compile(
    r"\b(?:has|have|had|only|using|with|available|"
    r"resources?|tools?)\b([^.;?]{0,120})")
_WALL_KIND_WORDS={
    "protection":("fragile","break","crack","spoil","dry",
                  "wet","damage","knock","melt","rot"),
    "prohibition":("no ","without","never","not allowed",
                   "cannot use","banned"),
    "exclusivity":("one at a time","never together",
                    "only one","take turns","separately"),
    "deadline":("before","by ","within","deadline",
                 "in time","hours","minutes"),
    "capacity":("holds","capacity","fits","at most",
                 "maximum","seats"),
}
def resource_wall_ledger(task, root=None):
    """{resources:[{name,properties,provenance}], walls:
    [{text,kind}], differences:[kind]} parsed from the
    task's own words. Empty lists when nothing stated."""
    low=str(task or "").lower()
    resources=[]
    for m in _RESOURCE_INTRO.finditer(low):
        seg=m.group(1)
        if re.search(r"\b(no|without|never)\b",seg[:12]):
            continue
        for chunk in re.split(r",|\band\b",seg):
            words=[w for w in re.findall(r"[a-z][a-z-]{2,}",
                                         chunk)
                   if w not in ("the","a","an","some","any",
                                "only","available","there",
                                "she","he","they","it")]
            if not words or len(words)>4:
                continue
            name=words[-1]
            if name in ("electricity","ice","money",
                        "generator","vehicle","fuel") and \
                    re.search(r"\b(no|without)\b[^.;?]{0,24}\b"
                              +name+r"\b",low):
                continue
            if any(r["name"]==name for r in resources):
                continue
            resources.append({
                "name":name,
                "properties":words[:-1],
                "provenance":"stated" if words[:-1]
                             else "none"})
            if len(resources)>=8:
                break
    walls=[]
    raw=(root or {}).get("constraints") or []
    for c in raw:
        c=str(c)
        if c=="none stated":
            continue
        kind="stated-wall"
        for k,ws in _WALL_KIND_WORDS.items():
            if any(w in c.lower() for w in ws):
                kind=k; break
        walls.append({"text":c,"kind":kind})
    if not walls:
        for m in re.finditer(
                r"\b(?:no|without|never)\s+([a-z][a-z ]{2,28}?)"
                r"(?=[.;,?]|$|\band\b)",low):
            walls.append({"text":"no "+m.group(1).strip(),
                          "kind":"prohibition"})
    diffs=sorted({w["kind"] for w in walls})
    return {"resources":resources,"walls":walls,
            "differences":diffs}

# --- means-ends qualitative composition (loop99-47, Q1-Q3).
# Research basis (research/loop99-47): Newell/Shaw/Simon GPS
# means-ends (difference -> operator -> precondition subgoal);
# Fikes & Nilsson STRIPS pre/add/delete + threat check;
# Mackworth AC-3/MRV propagation before search; Duncker/
# McCaffrey generic-parts (properties, not designed function);
# Gibson affordances (property x difference, provenance-ranked);
# Forbus qualitative sign effects for the checkable
# intermediate. A resource discharges a difference only via a
# property with provenance (stated adjective / held arrow /
# book arrow); its name alone (designed function) binds
# nothing. Wording composes clause-per-bound-step from the
# plan actually found; no plan -> partial naming the exact
# open difference and missing property class.
_PROP_CLASSES={
 "absorbent":("absorbent","porous","spongy","soaking"),
 "soft":("soft","thick","padded","cushioned","woollen",
         "woolen","folded","gentle"),
 "containing":("deep","hollow","empty","lidded","closed",
               "large","roomy"),
 "spanning":("wide","long","broad","flat","large"),
 "rigid":("rigid","stiff","strong","wooden","metal",
          "iron","steel","bamboo","hard"),
 "opaque":("opaque","thick","dark","heavy","dense"),
 "sealing":("sealed","watertight","waterproof",
            "airtight","lidded","tight"),
 "open-flow":("open","airy","ventilated","sunny","breezy",
              "shaded","cool"),
 "carrier":("wheeled","strong","sturdy","light"),
}
_CLASS_OF={}
for _cls,_ws in _PROP_CLASSES.items():
    for _w in _ws:
        _CLASS_OF.setdefault(_w,[]).append(_cls)
# operator schemas: generic transformations over ledger
# state, never sentence frames. needs = any-of classes
# (all-of when needs_all), closes = difference kinds,
# sign = observable direction for the check intermediate,
# del = fluent removed (threat-checked against other steps)
_QUAL_OPERATORS=[
 {"name":"absorb","closes":("moisture",),
  "needs":("absorbent",),"verb":"press against the damp",
  "sign":"drier","del":()},
 {"name":"ventilate","closes":("moisture","temperature"),
  "needs":("open-flow",),"verb":"open to moving air",
  "sign":"less damp and cooler","del":()},
 {"name":"seal","closes":("moisture","protection"),
  "needs":("sealing",),"verb":"seal shut",
  "sign":"kept from the wet","del":("airflow",)},
 {"name":"pad","closes":("protection",),
  "needs":("soft",),"verb":"pad around",
  "sign":"cushioned against knocks","del":()},
 {"name":"contain","closes":("containment","protection",
                             "exposure"),
  "needs":("containing",),"verb":"hold inside",
  "sign":"held together and shielded","del":()},
 {"name":"cover","closes":("exposure","temperature",
                           "moisture"),
  "needs":("spanning","opaque"),"verb":"cover over",
  "sign":"shielded from above","del":("airflow",)},
 {"name":"shade","closes":("temperature","exposure"),
  "needs":("opaque","spanning"),"verb":"shade",
  "sign":"cooler in shadow","del":()},
 {"name":"elevate","closes":("protection","moisture"),
  "needs":("rigid","spanning"),"verb":"raise on",
  "sign":"lifted clear of the ground","del":()},
 {"name":"separate","closes":("separation",),
  "needs":("spanning","containing"),
  "verb":"keep apart with","sign":"held apart","del":()},
 {"name":"span","closes":("location","access"),
  "needs_all":("rigid","spanning"),"verb":"bridge across",
  "sign":"crossable","del":()},
 {"name":"carry","closes":("location",),
  "needs":("carrier","containing"),"verb":"carry in",
  "sign":"moved to the far side","del":()},
]
# procedural operator library (round11): mechanism
# classes JagMind holds as procedural knowledge --
# each closes a difference kind, states what it
# needs in the setting, and how it breaks. The
# caller instantiates an operator with domain
# specifics or rebuts it; naming the class alone
# is not the mechanism.
_PROCEDURAL_OPERATORS=[
 {"name":"visible-record","closes":("accountability","coordination","upkeep"),
  "needs":"a surface both sides can see and mark",
  "breaks":"marks can be altered unseen"},
 {"name":"token-exchange","closes":("accountability",),
  "needs":"a held token swapped at each handover",
  "breaks":"tokens are lost or copied"},
 {"name":"witness-handover","closes":("accountability",),
  "needs":"a third person present at handover",
  "breaks":"no witness is present when needed"},
 {"name":"rotation-cycle","closes":("coordination","upkeep"),
  "needs":"an ordered list everyone can check",
  "breaks":"the order is disputed or skipped"},
 {"name":"time-slot-ledger","closes":("coordination",),
  "needs":"fixed slots and a visible claim mark",
  "breaks":"claims are made but not honoured"},
 {"name":"batch-and-stagger","closes":("coordination","capacity"),
  "needs":"demand split into timed batches",
  "breaks":"batches arrive together anyway"},
 {"name":"priority-lane","closes":("coordination",),
  "needs":"a stated rule separating urgent from bulk",
  "breaks":"everything claims to be urgent"},
 {"name":"roster-match","closes":("matching",),
  "needs":"a list of both sides and a stated criterion",
  "breaks":"the criterion does not predict a good match"},
 {"name":"trial-pairing","closes":("matching",),
  "needs":"a short first meeting with an exit",
  "breaks":"pairs cannot leave a bad match"},
 {"name":"signal-relay","closes":("warning",),
  "needs":"a chain where each link can perceive the next",
  "breaks":"one link is absent and the chain stops"},
 {"name":"buffer-stock","closes":("preservation","temperature","capacity","protection"),
  "needs":"a reserve held against interruption",
  "breaks":"the interruption outlasts the reserve"},
 {"name":"passive-buffer","closes":("temperature","preservation","protection","exposure"),
  "needs":"thermal mass or insulation around the load",
  "breaks":"ambient extremes exceed the buffer"},
 {"name":"sort-by-property","closes":("reuse",),
  "needs":"a property test anyone can apply at intake",
  "breaks":"sorted stock has no taker"},
 {"name":"exchange-pool","closes":("reuse","matching"),
  "needs":"a shared pool with visible contents",
  "breaks":"the pool fills with what nobody wants"},
 {"name":"relay-carry","closes":("access","location"),
  "needs":"carriers each covering one leg",
  "breaks":"a leg has no carrier that day"},
 {"name":"leave-as-found-check","closes":("upkeep",),
  "needs":"a visible standard and a check at exit",
  "breaks":"the check is skipped under time pressure"},
]
# wall -> mechanism class it eliminates (threat
# check): the mechanism must not reintroduce the
# eliminated class under another name
_WALL_ELIMINATES=[
 (r"deposit|collateral|security money","collateral"),
 (r"phone|app|internet|online|computer|software","app-mediated"),
 (r"money|paid|payment|fee|buy|buying|purchase","paid-service"),
 (r"electric|generator|power|battery","powered"),
 (r"attendant|staff|guard|watchman","attended-desk"),
 (r"chemical|spray|pesticide","chemical-treatment"),
 (r"queue|waiting in line","first-come-queue"),
 (r"refrigerat|fridge|freezer","refrigeration"),
 (r"vehicle|truck|van|transport","vehicle-delivery"),
]
_DIFF_CUES=[
 ("moisture",r"\b(?:dry|damp|wet|moisture|rain|soak\w*|"
             r"waterlog\w*)\b","drier"),
 ("temperature",r"\b(?:cool|cold|hot|heat|melt\w*|shade|"
                r"warm|chill\w*|freeze|frozen)\b","cooler"),
 ("protection",r"\b(?:fragile|break\w*|crack\w*|damage\w*|"
               r"knock\w*|spoil\w*|protect\w*|safe\w*|rot\w*)\b",
  "undamaged"),
 ("exposure",r"\b(?:expos\w*|cover\w*|sunlight|dust|"
             r"outside|open air)\b","covered"),
 ("separation",r"\b(?:separat\w*|apart|together|mix\w*|"
               r"one at a time|never together)\b","apart"),
 ("containment",r"\b(?:contain\w*|spill\w*|"
                r"store (?:the|them|it)|"
                r"keep .{0,20}inside|"
                r"hold (?:the|them|it) inside)\b",
  "contained"),
 ("location",r"\b(?:move|carry|transport|bring|take .{0,24}"
             r"to|across|deliver|shift)\b","moved"),
 ("access",r"\b(?:reach|access|get to|cross|enter|climb\w*|stairs)\b",
  "reachable"),
 ("accountability",r"\b(?:lend|borrow|credit|return|"
  r"track|lost|owner|owners|deposit|owe|owes)\b",
  "accounted for"),
 ("coordination",r"\b(?:share|shared|sharing|queues?|"
  r"fair|fairly|rota|booking|book|schedule|bunch\w*|"
  r"urgent|turns?)\b","coordinated"),
 ("matching",r"\b(?:match|matching|pair|pairing|"
  r"connect|buddy)\b","matched"),
 ("warning",r"\b(?:warn|warning|alert|alarm|signal)\b",
  "warned in time"),
 ("upkeep",r"\b(?:clean|tidy|maintain|upkeep|dirty)\b",
  "kept up"),
 ("reuse",r"\b(?:reuse|reused|scrap|waste|leftover|"
  r"recycle)\b","reused"),
 ("preservation",r"\b(?:fresh|spoil\w*|rot\w*|"
  r"preserve|stale)\b","preserved"),
 ("capacity",r"\b(?:capacity|overload|overcrowd\w*|"
  r"too many|not enough)\b","within capacity"),
]
_WALL_DIFFS={"protection":("protection","moisture",
                           "temperature","exposure",
                           "containment"),
             "exclusivity":("separation",),
             "capacity":("containment","location"),
             "deadline":(),"prohibition":(),
             "stated-wall":("protection","moisture",
                            "temperature","exposure",
                            "separation","containment",
                            "location","access")}

def qualitative_differences(task, ledger=None):
    """Difference rows {kind,target,goal,wall_refs} derived
    only from the task's goal cues and typed walls. [] when
    no goal difference is stated (non-mechanism asks run
    their existing paths unchanged)."""
    low=str(task or "").lower()
    led=ledger or resource_wall_ledger(task)
    target=""
    m=re.search(r"\b(?:keep|protect|move|carry|store|hold|"
                r"dry|cool|cover|separate)\s+(?:the\s+|a\s+)?"
                r"([a-z][a-z-]{2,}(?:\s+[a-z][a-z-]{2,})?)",
                low)
    if m:
        target=m.group(1).strip()
        target=re.sub(r"\s+(?:dry|cool|safe|apart|inside|"
                      r"covered|separate)$","",target)
    rows=[]
    for kind,pat,goal in _DIFF_CUES:
        if not re.search(pat,low):
            continue
        refs=[w["text"] for w in led["walls"]
              if kind in _WALL_DIFFS.get(w["kind"],())]
        rows.append({"kind":kind,"target":target,
                     "goal":goal,"wall_refs":refs})
    return rows

def bind_properties(ledger, store=None):
    """Enrich each resource with property classes carrying
    provenance: stated adjectives first, then held/book
    typed arrows (property/part/material rels only; the
    designed-function rel used-for never binds). A bare
    resource stays bare -- no invented property.
    Arrows are read in their direction (round 49): a
    whole's property never binds its part -- the
    direction-blind read let ``absorbent -has-part->
    fringe`` headline the fringe as absorbent. ``part``/
    ``part-of`` point part->whole, so the whole receives
    the part; every other rel binds a->b only, matching
    store._feature_rows."""
    out=[]
    names=[r["name"] for r in ledger["resources"]]
    arrows={}
    if store is not None and names:
        try:
            for row in store.typed_relations(
                    names, limit=80) or []:
                a,b,rel=(str(row.get("a") or ""),
                         str(row.get("b") or ""),
                         str(row.get("rel") or ""))
                if rel in ("used-for","isa","kind","similar",
                           "related","opposite"):
                    continue
                ev=str(row.get("evidence") or "")
                prov=("book" if ev.startswith(
                    ("conceptnet:","wordnet:"))
                    else "held")
                if rel in ("part","part-of"):
                    end,other=b,a
                else:
                    end,other=a,b
                if end in names:
                    arrows.setdefault(end,[]).append(
                        (other,prov,rel))
        except Exception:
            arrows={}
    for r in ledger["resources"]:
        props=[]
        for adj in r.get("properties") or []:
            for cls in _CLASS_OF.get(adj,[]):
                props.append({"name":adj,"class":cls,
                              "provenance":"stated"})
        for other,prov,rel in arrows.get(r["name"],[]):
            for cls in _CLASS_OF.get(other,[]):
                if not any(p["class"]==cls for p in props):
                    props.append({"name":other,"class":cls,
                                  "provenance":prov})
        out.append({**r,"bound":props})
    return out

def compose_mechanism(task, root=None, store=None):
    """Means-ends search over stated resources x property
    bindings. Returns None when the shape is not a
    resources+walls mechanism ask; else done (every
    difference closed, every wall discharged in state,
    checkable intermediate) or low_confidence partial
    naming closed vs open differences + exact missing
    property class. Walls are never relaxed: a binding
    using a prohibited means is pruned in propagation."""
    led=resource_wall_ledger(task, root)
    if not led["resources"] or not led["walls"]:
        return None
    diffs=qualitative_differences(task, led)
    if not diffs:
        return None
    bound=bind_properties(led, store)
    banned=set()
    for w in led["walls"]:
        if w["kind"]=="prohibition":
            banned.update(re.findall(r"[a-z][a-z-]{2,}",
                                     w["text"].lower()))
    banned-={"no","without","never","not","allowed"}
    prov_rank={"stated":0,"held":1,"book":2}
    # propagation: domains per difference, pruned bindings
    domains={}
    for d in diffs:
        binds=[]
        for op in _QUAL_OPERATORS:
            if d["kind"] not in op["closes"]:
                continue
            if op["name"] in banned or op["verb"].split()[0] \
                    in banned:
                continue
            for r in bound:
                if r["name"] in banned:
                    continue
                have={p["class"]:p for p in r["bound"]}
                need_all=op.get("needs_all") or ()
                need_any=op.get("needs") or ()
                if need_all and not all(
                        c in have for c in need_all):
                    continue
                used=[have[c] for c in need_all if c in have]
                if need_any:
                    hit=[have[c] for c in need_any
                         if c in have]
                    if not hit:
                        continue
                    used.append(min(hit,key=lambda p:
                        prov_rank[p["provenance"]]))
                binds.append({"operator":op["name"],
                    "verb":op["verb"],"sign":op["sign"],
                    "del":op["del"],"resource":r["name"],
                    "adjectives":r.get("properties") or [],
                    "closes":d["kind"],
                    "provenance":max(
                        (p["provenance"] for p in used),
                        key=lambda p:prov_rank[p]),
                    "property":used[0]["name"] if used
                               else ""})
        binds.sort(key=lambda b:(prov_rank[b["provenance"]],
                                 b["operator"]))
        # one binding per operator+resource (affordance
        # competition kept auditable via domain size)
        seen=set(); uniq=[]
        for b in binds:
            k=(b["operator"],b["resource"])
            if k not in seen:
                seen.add(k); uniq.append(b)
        domains[d["kind"]]=uniq
    kinds=[d["kind"] for d in diffs]
    # differences whose domain propagation emptied cannot
    # close; search the closable remainder so the partial
    # composition still closes what it can (MRV must not
    # let one empty domain veto every other difference)
    search_kinds=[k for k in kinds if domains[k]]
    best={"steps":[],"closed":[]}
    nodes=[0]
    def search(closed, steps):
        nodes[0]+=1
        if nodes[0]>200 or len(steps)>=3:
            if len(closed)>len(best["closed"]):
                best.update(steps=list(steps),
                            closed=list(closed))
            return None
        open_k=[k for k in search_kinds if k not in closed]
        if not open_k:
            if len(closed)>len(best["closed"]):
                best.update(steps=list(steps),
                            closed=list(closed))
            return steps if len(search_kinds)==len(kinds) \
                else None
        # MRV: most constrained open difference first
        open_k.sort(key=lambda k:len(domains[k]))
        k=open_k[0]
        if not domains[k]:
            if len(closed)>len(best["closed"]):
                best.update(steps=list(steps),
                            closed=list(closed))
            return None
        for b in domains[k]:
            # threat: a step deleting airflow cannot join
            # a plan whose ventilate step needs it (and
            # vice versa) -- reorder cannot fix both
            ops_used={s["operator"] for s in steps}
            if "airflow" in b["del"] and \
                    "ventilate" in ops_used:
                continue
            if b["operator"]=="ventilate" and any(
                    "airflow" in s["del"] for s in steps):
                continue
            # precondition subgoal: carrying across while a
            # protection difference is open needs a contain/
            # pad step first (means-ends, load-bearing)
            if b["operator"]=="carry" and \
                    "protection" in kinds and \
                    "protection" not in closed and \
                    not (ops_used & {"contain","pad"}):
                continue
            got=search(closed+[k], steps+[b])
            if got is not None:
                return got
        if len(closed)>len(best["closed"]):
            best.update(steps=list(steps),
                        closed=list(closed))
        return None
    plan=search([],[])
    steps=plan if plan is not None else best["steps"]
    closed=sorted({s["closes"] for s in steps})
    open_k=[k for k in kinds if k not in closed]
    # wall discharge in state, not by text mention
    discharged=0
    for w in led["walls"]:
        if w["kind"]=="prohibition":
            ok=bool(steps) and not any(
                s["operator"] in banned or
                s["resource"] in banned for s in steps)
        elif w["kind"]=="deadline":
            ok=False  # qualitative steps carry no timing
        else:
            ok=any(k in closed
                   for k in _WALL_DIFFS.get(w["kind"],()))
        discharged+=1 if ok else 0
    target=diffs[0]["target"] or "what must be kept"
    _act={"absorb":"press the {r} against {t}",
          "ventilate":"give {t} the {r} so air moves "
                      "over it",
          "seal":"seal {t} with the {r}",
          "pad":"pad {t} with the {r}",
          "contain":"hold {t} inside the {r}",
          "cover":"cover {t} with the {r}",
          "shade":"shade {t} with the {r}",
          "elevate":"raise {t} on the {r}",
          "separate":"keep {t} apart with the {r}",
          "span":"bridge the gap with the {r} for {t}",
          "carry":"carry {t} in the {r}"}
    clauses=[]
    for i,s in enumerate(steps):
        adj=(" ".join(s["adjectives"])+" "
             if s["adjectives"] else "")
        lead=("First " if i==0 and len(steps)>1 else
              "then " if i else "")
        act=_act[s["operator"]].format(
            r=adj+s["resource"], t=target)
        clause=(lead+act+f", leaving it {s['sign']}")
        if s["property"] and s["property"] not in \
                s["adjectives"]:
            clause+=(f" (the {s['property']} property "
                     f"does the work)")
        clauses.append(clause[0].upper()+clause[1:])
        if s["provenance"]=="book":
            clauses[-1]+=(", on the book-held property "
                          "of the "+s["resource"]
                          +", which is the assumption "
                          "to verify")
    comp={"steps":[{"operator":s["operator"],
                    "resource":s["resource"],
                    "closes":s["closes"],
                    "provenance":s["provenance"]}
                   for s in steps],
          "closed":closed,"open":open_k,
          "walls_discharged":f"{discharged}/"
                             f"{len(led['walls'])}",
          "domains":{k:len(v) for k,v in domains.items()}}
    if plan is not None and not open_k and \
            discharged==len(led["walls"]):
        check=(f"Check after the first step: {target} "
               f"should already be {steps[0]['sign']}; if "
               f"it is not, the {steps[0]['operator']} "
               f"step is not doing the work.")
        walls_txt="; ".join(w["text"] for w in led["walls"])
        text=(". ".join(clauses)+". "+check+
              f" Every stated wall is held: {walls_txt}.")
        book=any(s["provenance"]=="book" for s in steps)
        return {"status":"done","text":text,
                "confidence":0.55 if book else 0.66,
                "reason":"","curiosity":"",
                "missing":"","composition":comp}
    # partial: exact open difference + missing property
    missing_bits=[]
    for k in open_k:
        need=sorted({c for op in _QUAL_OPERATORS
                     if k in op["closes"]
                     for c in (op.get("needs") or ())
                     +(op.get("needs_all") or ())})
        missing_bits.append(
            f"the {k} difference (needs a stated or held "
            f"{'/'.join(need)} property)")
    res=", ".join(r["name"] for r in bound[:5])
    closed_txt=(", ".join(closed) if closed
                else "none of the differences")
    reason=("with the stated resources ("+res+") I can "
            "close "+closed_txt+", but not "
            +("; ".join(missing_bits) if missing_bits
              else "every stated wall")
            +"; composing the rest would invent a "
            "property no stated or held arrow gives")
    if clauses:
        reason=(". ".join(clauses)+". But "+reason)
    return {"status":"low_confidence","text":"",
            "confidence":0.32 if steps else 0.28,
            "reason":reason,
            "missing":("; ".join(missing_bits)
                       or "a way to discharge every wall"),
            "curiosity":("What property of the stated "
                "resources matters here -- material, "
                "shape, or what it can hold back?"),
            "composition":comp}

# --- aggregate decomposition: sub-demand ledger.
# Research basis (research/loop99-33): HTN planning decomposes
# a compound task into partially ordered subtasks with
# preconditions (Nau et al. 2003, SHOP2, JAIR 20:379-404);
# unpacking a multifaceted task into enumerated subcomponents
# de-biases estimates, more so as complexity grows (Kruger &
# Evans 2004, JESP 40:586-598); a work breakdown's children
# must sum to the parent's scope (100% rule) -- here every
# stated sub-demand and numeral lands in exactly one ledger
# row, shared resources are summed across rows, and done
# requires full coverage. The user supplied the decomposition
# in the list; discarding it and abstaining wholesale after
# seconds of association was the defect. Wording is rendered
# from the ledger actually computed (sums, bounds, missing
# inputs), never a fixed frame.
_PEOPLE_ROLES={"nurse","helper","volunteer","worker","teacher",
    "doctor","driver","cook","seller","student","person",
    "people","staff","mentor","guard","operator","assistant",
    "trainee","member","organiser","organizer","attendant"}
_MONEY_WORDS=("rupees","rupee","rs","dollars","dollar",
              "pounds","pound","euros","euro")

def asked_quantities(task):
    """Every asked unknown, in text order (the singular
    asked_quantity registers only the first; a multi-part
    question must hold all of them or coverage lies)."""
    low=str(task or "").lower().replace(",","")
    out=[]
    for m in re.finditer(
            r"\bhow (many|much|long)\s+"
            r"(?:more\s+)?(?:of\s+(?:the\s+)?)?"
            r"((?:are|is|were|was|do|does|have|has)\s+)?"
            r"(?:good\s+|finished\s+|new\s+|"
            r"extra\s+)?([a-z][a-z-]{2,})?\b", low):
        kind={"many":"count_needed","much":"amount",
              "long":"duration"}[m.group(1)]
        noun=_sing_word(m.group(3)) if m.group(3) else ""
        if noun in _COPULAS:
            noun=""
        if m.group(1)=="long":
            kind,noun=_how_long(low,m.start())
        if noun and noun not in _ASKED_ABSTRACT:
            rec={"kind":kind,"noun":noun,
                 "direction":"exact","at":m.start()}
            if rec not in out:
                out.append(rec)
    return out

def _money_in(text):
    m=re.search(r"(\d+(?:\.\d+)?)\s*("
                +"|".join(_MONEY_WORDS)+r")\b", text)
    if not m:
        return None
    return {"value":float(m.group(1)),
            "unit":_sing_word(m.group(2))}

def _decomp_chain(task):
    """Multi-asked container chain: A items packed k to a
    container, r containers reserved, the rest split equally
    among v groups. Operators compose across held parts;
    every asked quantity must be derived or named missing.
    Generic nouns come from the text; nothing is seeded."""
    low=str(task or "").lower().replace(",","")
    asked=asked_quantities(task)
    if len(asked)<2:
        return None
    m=re.search(r"(\d+(?:\.\d+)?)\s+([a-z]+)\b[^.]{0,60}?"
                r"\b(?:packed|put|divided|split|loaded)\s+"
                r"into\s+([a-z]+)\s+of\s+(\d+(?:\.\d+)?)\s+"
                r"\2\s+each\b", low)
    if not m:
        return None
    total_items=float(m.group(1)); item=_sing_word(m.group(2))
    container=_sing_word(m.group(3)); per=float(m.group(4))
    if per<=0 or total_items<=0:
        return None
    steps=[]; derived={}
    if total_items % per:
        full=int(total_items//per); left=total_items-full*per
        steps.append({"id":1,"span_text":m.group(0),
            "verb":"pack","object":container,
            "quantities":[{"value":total_items,"noun":item},
                          {"value":per,"noun":item}],
            "status":"conflict","depends_on":[],
            "solution":(f"{_fmt(total_items)} {item}s at "
                f"{_fmt(per)} to a {container} fill "
                f"{full} {container}s and leave "
                f"{_fmt(left)} {item}s unpacked"),
            "missing":(f"what happens to the remaining "
                f"{_fmt(left)} {item}s")})
        cov={"solved":0,"conditional":0,"missing":0,
             "conflict":1,"total":1}
        return {"status":"low_confidence","confidence":0.35,
            "text":"","reason":steps[0]["solution"]
                +"; I would rather name that remainder "
                "than split a part-filled "+container,
            "curiosity":("Should the remaining "
                f"{_fmt(left)} {item}s travel in a "
                f"part-filled {container}, or stay behind?"),
            "decomposition":{"sub_demands":steps,
                "shared_resources":[],"dependencies":[],
                "coverage":cov,"unassigned_quantities":[],
                "asked_quantities":asked}}
    n_cont=total_items/per
    derived[container]=n_cont
    steps.append({"id":1,"span_text":m.group(0),
        "verb":"pack","object":container,
        "quantities":[{"value":total_items,"noun":item},
                      {"value":per,"noun":item}],
        "status":"solved","depends_on":[],
        "solution":(f"{_fmt(total_items)} {item}s at "
            f"{_fmt(per)} to a {container} make "
            f"{_fmt(n_cont)} {container}s in total"),
        "missing":""})
    reserved=0.0
    mr=re.search(r"(\d+(?:\.\d+)?)\s+(?:full\s+)?"
                 +re.escape(m.group(3))+r"\b[^.]{0,40}?"
                 r"\b(?:reserved|kept|set aside|held)\b", low)
    if mr:
        reserved=float(mr.group(1))
        steps.append({"id":len(steps)+1,
            "span_text":mr.group(0),"verb":"reserve",
            "object":container,
            "quantities":[{"value":reserved,
                           "noun":container}],
            "status":"solved",
            "depends_on":[1],
            "solution":(f"reserving {_fmt(reserved)} "
                f"leaves {_fmt(n_cont-reserved)} "
                f"{container}s to split"),
            "missing":""})
    remaining=n_cont-reserved
    ms=re.search(r"\b(?:split|shared|divided)\s+equally\s+"
                 r"among\s+(\d+(?:\.\d+)?)\s+([a-z]+)"
                 r"(?:\s+([a-z]+s)\b)?", low)
    group=""
    if ms:
        groups=float(ms.group(1))
        group=_sing_word(ms.group(3) or ms.group(2))
        if groups<=0:
            return None
        per_group=remaining/groups
        if remaining % groups:
            steps.append({"id":len(steps)+1,
                "span_text":ms.group(0),"verb":"split",
                "object":group,
                "quantities":[{"value":groups,
                               "noun":group}],
                "status":"conflict",
                "depends_on":[len(steps)],
                "solution":(f"{_fmt(remaining)} "
                    f"{container}s do not split equally "
                    f"among {_fmt(groups)} {group}s"),
                "missing":(f"which {group} takes the "
                    "extra "+container)})
            cov={"solved":len(steps)-1,"conditional":0,
                 "missing":0,"conflict":1,
                 "total":len(steps)}
            return {"status":"low_confidence",
                "confidence":0.35,"text":"",
                "reason":"; ".join(s["solution"]
                                    for s in steps),
                "curiosity":(f"Which {group} should take "
                    f"the extra {container}, or should one "
                    "stay back?"),
                "decomposition":{"sub_demands":steps,
                    "shared_resources":[],"dependencies":[],
                    "coverage":cov,
                    "unassigned_quantities":[],
                    "asked_quantities":asked}}
        derived[container+"_per_"+group]=per_group
        derived[item+"_per_"+group]=per_group*per
        steps.append({"id":len(steps)+1,
            "span_text":ms.group(0),"verb":"split",
            "object":group,
            "quantities":[{"value":groups,"noun":group}],
            "status":"solved","depends_on":[len(steps)],
            "solution":(f"each {group} carries "
                f"{_fmt(per_group)} {container}s, which is "
                f"{_fmt(per_group*per)} {item}s"),
            "missing":""})
    # coverage: every asked noun must be derived
    answered=[]
    for a in asked:
        noun=a["noun"]
        if noun==container and container in derived:
            answered.append(a)
        elif group and noun in (container, item):
            answered.append(a)
    unanswered=[a for a in asked if a not in answered]
    cov={"solved":len(steps),"conditional":0,
         "missing":len(unanswered),"conflict":0,
         "total":len(steps)}
    text="; ".join(s["solution"] for s in steps)+"."
    if unanswered:
        names=", ".join(a["noun"] for a in unanswered)
        return {"status":"low_confidence","confidence":0.35,
            "text":"",
            "reason":text.rstrip(".")
                +f"; the asked {names} is not derived "
                "from the stated packing, reserve and split",
            "curiosity":(f"What stated relation fixes the "
                f"{names} you asked for?"),
            "decomposition":{"sub_demands":steps,
                "shared_resources":[],"dependencies":[],
                "coverage":cov,"unassigned_quantities":[],
                "asked_quantities":asked,
                "derived":derived}}
    return {"status":"done","confidence":0.68,"text":text,
        "reason":None,"curiosity":"",
        "decomposition":{"sub_demands":steps,
            "shared_resources":[],"dependencies":[],
            "coverage":cov,"unassigned_quantities":[],
            "asked_quantities":asked,"derived":derived}}

def decompose_task(task):
    """Aggregate demand -> sub-demand ledger, or None when
    the task states no list decomposition (existing paths
    unchanged). Done only at full coverage; otherwise a
    partial plan with the uncovered remainder named."""
    chain=_decomp_chain(task)
    if chain:
        return chain
    t=str(task or "").strip()
    if ":" not in t:
        return None
    head, rest=t.split(":",1)
    if len(head.split())>12:
        return None
    # list lives in the first sentence after the colon
    rest=rest.strip()
    first=re.split(r"\.\s+", rest)[0].rstrip(".")
    raw=[p.strip(" .") for p in re.split(r";|,", first)]
    parts=[]
    for p in raw:
        p=re.sub(r"^and\s+","",p).strip()
        if len(p.split())>=2:
            parts.append(p)
    if len(parts)<3:
        return None
    qty_parts=sum(1 for p in parts
                  if re.search(r"\d", p))
    if qty_parts<2:
        return None
    head_q=_quantities(head)
    head_qty=None
    if head_q:
        hq=head_q[0]
        noun=_sing_word(hq.get("noun") or hq.get("unit")
                        or "")
        if noun:
            head_qty={"value":hq["value"],"noun":noun}
    budget=None
    mb=re.search(r"\bbudget\s+(?:of\s+)?(\d+(?:\.\d+)?)\s*("
                 +"|".join(_MONEY_WORDS)+r")\b",
                 t.lower())
    if mb:
        budget={"value":float(mb.group(1)),
                "unit":_sing_word(mb.group(2))}
    rows=[]; people={}; known_costs=[]; bounds=[]
    unassigned=[]
    for i,part in enumerate(parts):
        low=part.lower()
        qs=_quantities(part)
        verb=(re.findall(r"[a-z]+",low) or [""])[0]
        row={"id":i+1,"span_text":part,"verb":verb,
             "object":"","quantities":[
                 {"value":q["value"],
                  "noun":_sing_word(q.get("noun")
                                     or q.get("unit")
                                     or "")}
                 for q in qs],
             "status":"missing_info","depends_on":[],
             "solution":"","missing":""}
        nums=[float(x) for x in
              re.findall(r"\d+(?:\.\d+)?", part)]
        held=[q["value"] for q in qs]
        for n in nums:
            if n in held:
                held.remove(n)
            elif n!=1:
                unassigned.append({"value":n,"part":i+1})
        # people by role, summed across parts
        for q in row["quantities"]:
            if q["noun"] in _PEOPLE_ROLES:
                people[q["noun"]]=people.get(q["noun"],0) \
                    +q["value"]
        cond=re.search(r"\bif\s+(.+)$", low)
        if cond or "backup" in low or "in case" in low:
            row["status"]="conditional"
            row["condition"]=(cond.group(1).strip()
                              if cond else "backup needed")
            row["solution"]=(f"{part} -- held as the "
                f"conditional part, triggered only if "
                f"{row['condition']}")
            rows.append(row); continue
        # rate part: N workers at R noun per hour each
        mr=re.search(r"(\d+(?:\.\d+)?)\s+([a-z]+)\b[^,]{0,40}?"
                     r"(\d+(?:\.\d+)?)\s+([a-z]+)\s+"
                     r"(?:per|an|a|every)\s+"
                     r"(hour|day|minute)\b(\s+each)?", low)
        if mr and head_qty and _sing_word(mr.group(4)) \
                ==head_qty["noun"]:
            workers=float(mr.group(1)); rate=float(mr.group(3))
            each=bool(mr.group(6))
            total_rate=workers*rate if each else rate
            if total_rate>0:
                dur=head_qty["value"]/total_rate
                row["status"]="solved"
                row["object"]=head_qty["noun"]
                row["derived"]={"duration_"+mr.group(5):dur}
                row["solution"]=(f"{_fmt(workers)} "
                    f"{mr.group(2)} at {_fmt(rate)} "
                    f"{mr.group(4)} "
                    f"{'an' if mr.group(5)=='hour' else 'a'} "
                    f"{mr.group(5)}"
                    +(" each" if each else "")
                    +f" finish the {_fmt(head_qty['value'])} "
                    f"{head_qty['noun']}s in {_fmt(dur)} "
                    f"{mr.group(5)}s")
                rows.append(row); continue
        # per-unit cost part
        mc=re.search(r"([a-z]+)\s+costs?\s+"
                     r"(\d+(?:\.\d+)?)\s*("
                     +"|".join(_MONEY_WORDS)+r")\s+"
                     r"(?:a|per|each)\s+([a-z]+)", low)
        if mc and head_qty and _sing_word(mc.group(4)) \
                ==head_qty["noun"]:
            unit_cost=float(mc.group(2))
            total=unit_cost*head_qty["value"]
            known_costs.append({"item":mc.group(1),
                "value":total,"unit":_sing_word(mc.group(3))})
            row["status"]="solved"; row["object"]=mc.group(1)
            row["derived"]={"cost":total}
            row["solution"]=(f"{mc.group(1)} at "
                f"{_fmt(unit_cost)} {mc.group(3)} a "
                f"{mc.group(4)} come to {_fmt(total)} "
                f"{mc.group(3)} for the "
                f"{_fmt(head_qty['value'])} "
                f"{head_qty['noun']}s")
            rows.append(row); continue
        # budget part itself
        if re.search(r"\bbudget\b", low) and _money_in(low):
            row["status"]="solved"; row["object"]="budget"
            row["solution"]=""  # rendered with shared money
            rows.append(row); continue
        # buy N noun within B money: bound, price missing
        mbuy=re.search(r"\b(?:buy|purchase|order)\b[^,]{0,30}?"
                       r"(\d+(?:\.\d+)?)\s+(?:[a-z]+\s+)?"
                       r"([a-z]+s)\b[^,]{0,30}?"
                       r"\bwithin\s+(\d+(?:\.\d+)?)\s*("
                       +"|".join(_MONEY_WORDS)+r")\b", low)
        if mbuy:
            count=float(mbuy.group(1)); noun=mbuy.group(2)
            cap=float(mbuy.group(3))
            bound=cap/count if count else 0
            bounds.append({"item":_sing_word(noun),
                "bound":bound,"unit":_sing_word(mbuy.group(4)),
                "cap":cap,"count":count})
            row["object"]=_sing_word(noun)
            row["derived"]={"unit_bound":bound}
            row["missing"]=(f"the actual unit price of the "
                f"{noun} (the stated cap allows at most "
                f"{_fmt(bound)} {mbuy.group(4)} a "
                f"{_sing_word(noun)} if nothing else "
                "spends from it)")
            row["solution"]=(f"{_fmt(count)} {noun} inside "
                f"{_fmt(cap)} {mbuy.group(4)} bounds each "
                f"{_sing_word(noun)} at {_fmt(bound)} "
                f"{mbuy.group(4)} at most, and that bound "
                "is not a price")
            rows.append(row); continue
        # venue / booking part
        if verb in ("book","reserve","hire","rent") or \
                re.search(r"\b(hall|venue|room|ground|tent|"
                          r"space)\b", low) and verb in (
                    "arrange","secure","find","get"):
            mv=re.search(r"\b(hall|venue|room|ground|tent|"
                         r"space)\b", low)
            row["object"]=mv.group(1) if mv else ""
            row["missing"]=(f"which {row['object'] or 'place'}"
                ", its cost and whether it is free on the "
                "day")
            row["solution"]=(f"{part} -- nothing stated "
                "fixes the place, its cost or its "
                "availability yet")
            rows.append(row); continue
        # publicity part
        if verb in ("announce","publicise","publicize",
                    "advertise","invite","promote"):
            row["missing"]=("the confirmed place and time "
                "the announcement must name")
            row["solution"]=(f"{part} -- the announcement "
                "cannot name a place or time that is not "
                "confirmed yet")
            rows.append(row); continue
        # people-arranging part
        role_qs=[q for q in row["quantities"]
                 if q["noun"] in _PEOPLE_ROLES]
        if role_qs and verb in ("arrange","recruit","bring",
                                "assign","gather","need"):
            row["object"]=role_qs[0]["noun"]
            row["missing"]=("confirmation that the named "
                "people are actually available")
            row["solution"]=(f"{part} -- the headcount is "
                "stated, availability is not")
            rows.append(row); continue
        # generic stated part: try existing operators on the
        # clause alone (recursion depth 1)
        solved=False
        try:
            root=problem_root(part, [], [])
            for op in operator_candidates(part, root, [], []):
                if any(isinstance(v,(int,float)) for v in
                       (op.get("derived") or {}).values()) \
                        and op.get("check"):
                    row["status"]="solved"
                    row["solution"]=op["text"].rstrip(".")
                    row["derived"]=op.get("derived") or {}
                    solved=True
                    break
        except Exception:
            solved=False
        if not solved:
            row["missing"]=("the concrete input that settles "
                f"'{part}' (price, person, place or time, "
                "whichever binds it)")
            row["solution"]=(f"{part} -- stated as a part, "
                "but no stated quantity or input settles it")
        rows.append(row)
    # dependencies: precondition edges, labelled
    deps=[]
    venue_ids=[r["id"] for r in rows if r["object"] in (
        "hall","venue","room","ground","tent","space")]
    for r in rows:
        if r["verb"] in ("announce","publicise","publicize",
                         "advertise","invite","promote"):
            for vid in venue_ids:
                if vid!=r["id"]:
                    r["depends_on"].append(vid)
                    deps.append({"from":vid,"to":r["id"],
                                 "kind":"precondition"})
        if re.search(r"\b(after|once|then)\b",
                     r["span_text"].lower()) and r["id"]>1:
            deps.append({"from":r["id"]-1,"to":r["id"],
                         "kind":"stated"})
            if r["id"]-1 not in r["depends_on"]:
                r["depends_on"].append(r["id"]-1)
    # shared resources
    shared=[]
    if people:
        shared.append({"kind":"people",
            "total":sum(people.values()),"roles":people})
    money_conflict=None; money_note=""
    if budget and known_costs:
        spent=sum(c["value"] for c in known_costs)
        unit=budget["unit"]+"s"
        if spent>budget["value"]:
            money_conflict=spent-budget["value"]
            money_note=(f"the stated costs add to "
                f"{_fmt(spent)} {unit}, which is "
                f"{_fmt(money_conflict)} {unit} over the "
                f"{_fmt(budget['value'])} {unit} budget")
        else:
            money_note=(f"the stated costs add to "
                f"{_fmt(spent)} {unit} inside the "
                f"{_fmt(budget['value'])} {unit} budget, "
                f"leaving {_fmt(budget['value']-spent)} "
                f"{unit}")
        shared.append({"kind":"money","budget":budget,
            "known_costs":known_costs,"spent":spent,
            "remainder":budget["value"]-spent})
    elif budget:
        shared.append({"kind":"money","budget":budget,
            "known_costs":[],"spent":0,
            "remainder":budget["value"]})
    for b in bounds:
        shared.append({"kind":"unit_bound",**b})
    # budget row solution rendered from shared money
    for r in rows:
        if r["object"]=="budget" and not r["solution"]:
            r["solution"]=money_note or (
                f"the budget is {_fmt(budget['value'])} "
                f"{budget['unit']}s and no part states a "
                "cost against it yet" if budget else
                "the budget part states no amount")
            if money_conflict is not None:
                r["status"]="conflict"
                r["missing"]=("which part gives up "
                    f"{_fmt(money_conflict)} "
                    f"{budget['unit']}s, since the budget "
                    "itself does not move")
    cov={"solved":sum(1 for r in rows
                      if r["status"]=="solved"),
         "conditional":sum(1 for r in rows
                           if r["status"]=="conditional"),
         "missing":sum(1 for r in rows
                       if r["status"]=="missing_info"),
         "conflict":sum(1 for r in rows
                        if r["status"]=="conflict"),
         "total":len(rows)}
    # dependency order for rendering (stable)
    ordered=[]; seen=set()
    def visit(r, stack=()):
        if r["id"] in seen or r["id"] in stack:
            return
        for d in r["depends_on"]:
            dep=next((x for x in rows if x["id"]==d), None)
            if dep:
                visit(dep, stack+(r["id"],))
        seen.add(r["id"]); ordered.append(r)
    for r in rows:
        visit(r)
    clauses=[r["solution"] for r in ordered if r["solution"]]
    if people and len(people)>1:
        roles=", ".join(f"{_fmt(v)} {k}s"
                        for k,v in people.items())
        clauses.append(f"together that is "
            f"{_fmt(sum(people.values()))} people "
            f"({roles}), roles kept distinct")
    text="; ".join(clauses)+"."
    decomp={"sub_demands":rows,"shared_resources":shared,
            "dependencies":deps,"coverage":cov,
            "unassigned_quantities":unassigned,
            "asked_quantities":asked_quantities(task)}
    if cov["missing"]==0 and cov["conflict"]==0 \
            and not unassigned:
        return {"status":"done","confidence":0.68,
                "text":text,"reason":None,"curiosity":"",
                "decomposition":decomp}
    first_missing=next((r for r in ordered
                        if r["missing"]), None)
    reason=text.rstrip(".")
    if first_missing:
        reason+=(f"; what is not settled is "
                 f"{first_missing['missing']}")
    curiosity=""
    if first_missing:
        curiosity=(f"What settles {first_missing['missing']}"
                   "? That is the first uncovered part; "
                   "the rest of the ledger stands as "
                   "stated.")
    return {"status":"low_confidence","confidence":0.35,
            "text":"","reason":reason,
            "curiosity":curiosity,"decomposition":decomp}

# --- roster construction: staff x periods x shifts with
# interacting walls (research/loop99-36). Nurse rostering
# splits rules into hard constraints that must hold for a
# feasible roster and soft preferences violable at a counted
# cost (Burke et al. 2004); the same rule is hard or soft by
# its stated modal, not its type. Construction is CSP
# backtracking in chronological slot order with counting
# forward-checks (remaining eligible people vs remaining
# seats -- forward checking specialised to coverage), so a
# completed search either constructs a roster or proves none
# exists inside the stated walls; counting bounds (demand vs
# each person's exact DP maximum workable periods) certify
# many infeasible instances before search. A node-capped
# search that runs out proves nothing and yields no
# candidate -- never a relaxed wall, never search failure
# dressed as infeasibility. Wording composes from this
# task's parsed roles, the assignment actually found and the
# walls actually stated.
_ROSTER_PEOPLE={"guard","nurse","volunteer","attendant",
    "operator","staff","worker","helper","member","organiser",
    "organizer","teacher","driver","cook","assistant",
    "trainee","doctor","seller","student","person","people",
    "caretaker","warden","porter","clerk","librarian",
    "technician","engineer","officer","keeper","host","guide",
    "cleaner","baker","farmer","medic","carer","watchman",
    "conductor","inspector","supervisor","coordinator"}
_ROSTER_NUM=r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|eighteen|twenty|thirty)"
def _rnum(s):
    s=str(s).lower()
    return int(s) if s.isdigit() else _NUMWORDS.get(s,0) or {
        "thirteen":13,"fourteen":14,"fifteen":15,"sixteen":16,
        "eighteen":18}.get(s,0)

def _plural(n, word):
    """Counted noun with correct number: 1 day, 2 days;
    1 seat, 1 shift, 1 rest day (Farhan audit §4)."""
    if n == 1:
        return f"1 {word}"
    return f"{n} {word}s"


def _a_an(word):
    return ("an " if str(word)[:1].lower() in "aeiou"
            else "a ") + str(word)


def _roster_candidate(task):
    """{text,derived,check,features} or None. All core roles
    (people, horizon, shifts, per-shift minimum, >=1 wall)
    must bind by local syntax or no candidate."""
    t=str(task or ""); low=t.lower().replace(","," ")
    low=re.sub(r"\s+"," ",low)
    aq=asked_quantity(t)
    if aq and aq.get("kind") in ("choice","amount"):
        return None
    if aq and aq.get("kind")=="count_needed" and \
            _sing_word(aq.get("noun","")) in _ROSTER_PEOPLE:
        return None  # people-needed search is a later phase
    if not re.search(r"\b(roster|rota|schedule|shift|shifts|"
                     r"cover|coverage|staffing|staffed|duty|"
                     r"each (?:day|evening|night|morning)|"
                     r"every (?:day|evening|night|morning))\b",
                     low):
        return None
    # people: NUM + role noun (first such count wins; a later
    # count of the same noun is a wall, not a second pool)
    people=None
    for m in re.finditer(r"\b"+_ROSTER_NUM+r"\s+([a-z][a-z-]{2,})\b",
                         low):
        noun=_sing_word(m.group(2))
        if noun in _ROSTER_PEOPLE and _rnum(m.group(1))>=2:
            # "at least 2 nurses on each shift" is the
            # per-shift minimum, not the pool
            pre=low[max(0,m.start()-14):m.start()]
            post=low[m.end():m.end()+26]
            if re.search(r"(at least|exactly|minimum of)\s*$",
                         pre) and re.search(
                    r"^\s*(on|per|each|every|a)\b",post):
                continue
            people=(_rnum(m.group(1)),noun,m.group(2))
            break
    if not people:
        return None
    P,role,role_pl=people
    # horizon: NUM periods, or NUM-period roster
    horizon=None
    for m in re.finditer(r"\b"+_ROSTER_NUM+
            r"[- ](days?|evenings?|nights?|mornings?|"
            r"afternoons?)\b",low):
        pre=low[max(0,m.start()-20):m.start()]
        post=low[m.end():m.end()+30]
        if re.search(r"(for|over|next|in|within|across)\s+"
                     r"(the\s+)?$",pre) or re.search(
                r"^\s*(roster|rota|schedule|of|period)\b",post) \
                or _sing_word(m.group(2)) in (
                    "evening","night","morning","afternoon"):
            horizon=(_rnum(m.group(1)),_sing_word(m.group(2)))
            break
    if not horizon:
        # "7-day roster" handled above; weekday span
        if re.search(r"\bmonday\b[^.]{0,24}\bsunday\b",low):
            horizon=(7,"day")
        else:
            return None
    D,period=horizon
    # shifts per period + names
    S=None; shift_names=[]
    m=re.search(r"\b"+_ROSTER_NUM+r"\s+shifts?\s+"
                r"(?:a|per|each|every)\s+"
                r"(?:day|evening|night|morning)\b",low)
    if m:
        S=_rnum(m.group(1))
    named=[]
    for nm in ("morning","afternoon","evening","night","day"):
        _nm=re.search(r"\b"+nm+r"\s+shift\b",low)
        if _nm:
            named.append((_nm.start(),nm))
    named=[nm for _,nm in sorted(named)]
    if S is None and named:
        S=len(named); shift_names=named
    elif named and len(named)==S:
        shift_names=named
    if S is None:
        S=1
    if not shift_names:
        shift_names=[period] if S==1 else \
            ["shift %d"%(i+1) for i in range(S)]
    # per-shift minimum / exact
    M=None; exact=False
    _per=r"(?:shift|"+period+r")"
    pats=[
        (r"\bexactly\s+"+_ROSTER_NUM+r"(?:\s+[a-z][a-z-]{2,})?"
         r"\s+(?:on\s+)?(?:each|every|per|a)\s+"+_per+r"\b",True),
        (r"\bat least\s+"+_ROSTER_NUM+r"(?:\s+[a-z][a-z-]{2,})?"
         r"\s+(?:on\s+)?(?:each|every|per|a)\s+"+_per+r"\b",False),
        (r"\bminimum of\s+"+_ROSTER_NUM+r"(?:\s+[a-z][a-z-]{2,})?"
         r"\s+(?:on\s+)?(?:each|every|per|a)\s+"+_per+r"\b",False),
        (r"\b(?:each|every)\s+"+_per+r"\s+(?:needs|requires|"
         r"has|must have)\s+(?:at least\s+)?"+_ROSTER_NUM+r"\b",
         False),
        (r"\b"+_ROSTER_NUM+r"\s+(?:per|each|every)\s+"+_per+r"\b",
         False),
        (r"\bexactly\s+"+_ROSTER_NUM+r"\s+(?:each|every)\s+"
         +period+r"\b",True),
    ]
    for pat,ex in pats:
        m=re.search(pat,low)
        if m:
            M=_rnum(m.group(1)); exact=ex; break
    if not M:
        return None
    # walls
    max_consec=None; rest_min=0; each_min=0
    m=re.search(r"\b(?:no more than|at most|maximum of|max of)\s+"
                +_ROSTER_NUM+r"\s+consecutive\b",low)
    if m: max_consec=_rnum(m.group(1))
    if max_consec is None:
        m=re.search(r"\b(?:no|never|not|nobody|no one)\b"
                    r"[^.]{0,32}?\bmore than\s+"+_ROSTER_NUM+
                    r"\s+consecutive\b",low) or re.search(
                    r"\bmaximum\s+"+_ROSTER_NUM+
                    r"\s+consecutive\b",low)
        if m: max_consec=_rnum(m.group(1))
    m=re.search(r"\b"+_ROSTER_NUM+r"\s+(?:days?|"+period+
                r"s?)\s+on\s*(?:and|,)?\s*"+_ROSTER_NUM+
                r"\s+off\b",low)
    if m:
        max_consec=_rnum(m.group(1)); rest_min=max(
            rest_min,_rnum(m.group(2)))
    # "nobody works more than 2 consecutive days" states a
    # cap of 2, already parsed above; the bare
    # no-consecutive pattern must never overwrite it with 1
    # (wrong wall reported, feasible rosters rejectable)
    if max_consec is None and (
       re.search(r"\bno(?:body| one)?\s+(?:works?|serves?|is on)"
                 r"(?![^.]{0,24}\bmore than\b)"
                 r"[^.]{0,24}\bconsecutive\b",low) or \
       re.search(r"\bno consecutive\s+(?:days?|"+period+r"s?)\b",
                 low) or \
       re.search(r"\bnever\s+(?:two|2)\s+(?:days?|"+period+
                 r"s?)\s+in a row\b",low)):
        max_consec=1
    m=re.search(r"\bat least\s+"+_ROSTER_NUM+r"\s+rest\s+"
                r"(?:days?|"+period+r"s?)\b",low) or \
        re.search(r"\b"+_ROSTER_NUM+r"\s+(?:days?|"+period+
                  r"s?)\s+off\s+(?:in|each|per|during)\b",low)
    if m: rest_min=max(rest_min,_rnum(m.group(1)))
    m=re.search(r"\brest\s+(?:day\s+)?after every\s+"
                +_ROSTER_NUM+r"\b",low)
    if m and max_consec is None:
        max_consec=_rnum(m.group(1))
    if re.search(r"\b(?:each|everyone|everybody|all)\b[^.]{0,40}?"
                 r"\bat least once\b",low) or \
       re.search(r"\beach\s+(?:"+role+r"\s+)?(?:works|serves|"
                 r"must work|gets)\s+at least once\b",low):
        each_min=1
    m=re.search(r"\b(?:each|everyone|every)\b[^.]{0,32}?"
                r"\bat least\s+"+_ROSTER_NUM+r"\s+"
                r"(?:shifts?|days?|"+period+r"s?)\b",low)
    if m: each_min=max(each_min,_rnum(m.group(1)))
    double_ok=bool(re.search(r"\bdouble shifts?\s+"
                             r"(?:are\s+)?allowed\b",low))
    succession=None
    m=re.search(r"\bno\s+(morning|afternoon|evening|night)\s+"
                r"shift\s+followed by\s+(?:a\s+)?"
                r"(morning|afternoon|evening|night)\b",low)
    if m and m.group(1) in shift_names and \
            m.group(2) in shift_names:
        succession=(m.group(1),m.group(2))
    # skill pool + per-shift skill minimum
    skill=None; K=0; J=0
    m=re.search(r"\b(?:only\s+)?"+_ROSTER_NUM+r"\s+"
                r"(?:of\s+(?:the|them|these|those)"
                r"(?:\s+[a-z][a-z-]{2,})?\s+)?(?:are|is)\s+"
                r"([a-z][a-z-]{2,}(?:\s[a-z][a-z-]{2,})?)\b",low)
    if m and _sing_word(m.group(2).split()[-1]) not in (
            "available","unavailable","away","off","on",
            "needed","required") and \
            _rnum(m.group(1))<P:
        K=_rnum(m.group(1))
        skill=m.group(2).strip()
        skill=re.sub(r"\s+(?:and|who|with|on|for)$","",skill)
    if skill:
        sw=re.escape(skill.split()[-1])
        m=re.search(r"\bat least\s+"+_ROSTER_NUM+
                    r"(?:\s+of[^.]{0,36}?)?\s+"+sw+r"\b",low) or \
            re.search(r"\b"+_ROSTER_NUM+r"\s+"+sw+r"\s+"
                      r"(?:on\s+)?(?:each|every|per)\b",low)
        if m:
            J=_rnum(m.group(1))
        elif re.search(r"\b"+sw+r"\b[^.]{0,32}\b(?:every|each|"
                       r"nightly)\b",low) or re.search(
                r"\b(?:every|each)\b[^.]{0,32}\b"+sw+r"\b",low) \
                or re.search(r"\b"+sw+r"s?\s+nightly\b",low):
            J=1
        if not J:
            skill=None; K=0  # pool with no coverage rule: not a wall
    # names: capitalised list, else unavailable names label
    names=[]
    m=re.search(r"\b(?:named|called)\s+([A-Z][a-z]+(?:\s*,\s*"
                r"[A-Z][a-z]+)+(?:\s+and\s+[A-Z][a-z]+)?)",t)
    if not m:
        m=re.search(r":\s*([A-Z][a-z]+(?:\s*,\s*[A-Z][a-z]+)+"
                    r"(?:\s+and\s+[A-Z][a-z]+)?)",t)
    if m:
        cand=re.findall(r"[A-Z][a-z]+",m.group(1))
        if len(cand)==P:
            names=cand
    unavail={}   # person index -> set of days (1-based)
    anon_unavail={}  # day -> count
    _wd={"monday":1,"tuesday":2,"wednesday":3,"thursday":4,
         "friday":5,"saturday":6,"sunday":7}
    def _days_in(frag):
        days=set()
        rm=re.search(r"\bdays?\s+(\d+)\s*(?:-|to)\s*(\d+)",frag)
        if rm:
            days.update(range(int(rm.group(1)),
                              int(rm.group(2))+1))
            frag=frag[:rm.start()]+frag[rm.end():]
        for dm in re.finditer(r"\bdays?\s+((?:\d+\s*(?:and\s*)?)+)",
                              frag):
            days.update(int(x) for x in
                        re.findall(r"\d+",dm.group(1)))
        for wname,idx in _wd.items():
            if re.search(r"\b"+wname+r"\b",frag) and idx<=D:
                days.add(idx)
        return {d for d in days if 1<=d<=D}
    for m in re.finditer(
            r"\b([A-Z][a-z]+)\s+(?:is\s+)?(?:unavailable|"
            r"cannot work|can't work|is away|is off|away)\b"
            r"((?:(?!\band\s+[A-Z][a-z]+\s+(?:is\s+)?"
            r"(?:unavailable|away|off)\b)[^.;]){0,48})",t):
        nm=m.group(1)
        if nm.lower() in ("the","each","every","no","one"):
            continue
        days=_days_in(m.group(2).lower())
        if not days:
            continue
        if names and nm not in names:
            return None  # unbound person: misparse risk
        if nm not in names:
            names.append(nm)
        unavail.setdefault(names.index(nm),set()).update(days)
    for m in re.finditer(
            r"\b"+_ROSTER_NUM+r"\s+(?:"+role+r"s?\s+)?"
            r"(?:is\s+|are\s+)?unavailable\b([^.;]{0,48})",low):
        days=_days_in(m.group(2))
        cnt=_rnum(m.group(1))
        for d in days:
            if any(d in v for v in unavail.values()):
                return None  # named+anonymous same day: ambiguous
            anon_unavail[d]=anon_unavail.get(d,0)+cnt
    soft_weekend=bool(re.search(
        r"\b(?:prefer|ideally|if possible|would like)\b[^.]{0,40}"
        r"\bweekends?\s+off\b",low)) and D>=6
    soft_fair=bool(re.search(
        r"\b(?:share|spread)\b[^.]{0,32}\b(?:evenly|fairly)\b",
        low))
    walls_bound=sum(1 for x in (max_consec,rest_min,each_min,
                                skill,succession) if x) + \
        (1 if unavail or anon_unavail else 0)
    if not walls_bound:
        return None
    if P>30 or D>31 or S>4 or M>10 or D*S*M>248:
        return None
    labels=[]
    for i in range(P):
        if i<len(names):
            labels.append(names[i])
        else:
            labels.append("%s %d"%(role,i+1))
    named_note="" if len(names)==P else \
        " (people labelled 1-%d where no name was stated)"%P
    skilled=set(range(K)) if skill else set()
    # anonymous unavailable: last labels that day (stated as
    # labelling, not invented identity)
    for d,cnt in anon_unavail.items():
        for i in range(P-cnt,P):
            unavail.setdefault(i,set()).add(d)
    per_day_cap=S if double_ok else 1
    seats_per_shift=M
    demand=D*S*M
    # each_min may force extra seats above a stated minimum
    extra_seats=0
    if each_min and P*each_min>demand and not exact:
        extra_seats=P*each_min-demand
    total_seats=demand+extra_seats
    def max_workable(i,drop=None):
        # exact DP: max periods person i can work
        cap=D if drop=="rest" else D-rest_min
        mc=D if (max_consec is None or drop=="consecutive") \
            else max_consec
        # dp[run]=max worked so far
        dp={0:0}
        for d in range(1,D+1):
            nd={}
            for run,worked in dp.items():
                # rest
                nd[0]=max(nd.get(0,-1),worked)
                if d not in unavail.get(i,()) or \
                        drop=="unavailable":
                    if run<mc and worked<cap:
                        nd[run+1]=max(nd.get(run+1,-1),worked+1)
            dp=nd
        return max(dp.values())*per_day_cap
    supply=sum(max_workable(i) for i in range(P))
    skill_supply=sum(max_workable(i) for i in skilled) \
        if skill else 0
    skill_demand=D*S*J if skill else 0
    def cert(binding,dem,sup,detail,change):
        short=dem-sup
        text=("No: %d %s over %s with %d shift%s per %s and "
              "%s %d on each shift cannot cover it inside the "
              "stated walls -- %s. Demand is %d person-shifts "
              "against a supply of at most %d, %d short; the "
              "binding wall is %s. The exact change that "
              "closes it: %s. No roster is shown because any "
              "roster here would have to relax a stated wall."
              % (P,role_pl,_plural(D,period),S,
                 "s" if S!=1 else "",
                 period,"exactly" if exact else "at least",M,
                 detail,dem,sup,short,binding,change))
        return {"text":text,
            "derived":{"people":P,"days":D,"shifts":S,
                "min_per_shift":M,"demand_shifts":dem,
                "supply_max":sup,"feasible":0,"shortfall":short,
                "soft_violations":0,
                "asked_rule":"roster_construction",
                "binding_wall":binding},
            "check":"recount demand against supply: %d needed, "
                    "at most %d available under the %s wall"
                    %(dem,sup,binding),
            "features":{"has_quantity":1,"roster_roles":5,
                        "feasible":0}}
    # counting-bound certificates first
    for d in range(1,D+1):
        avail=sum(1 for i in range(P)
                  if d not in unavail.get(i,()))*per_day_cap
        if avail<S*M:
            who=", ".join(labels[i] for i in range(P)
                          if d in unavail.get(i,()))
            return cert("unavailability on %s %d"%(period,d),
                S*M,avail,
                "on %s %d only %d %s are available (%s "
                "unavailable) for %d seats"
                %(period,d,avail,role_pl,who or "stated "
                  "unavailability",S*M),
                "%d more available %s on %s %d, or the "
                "per-shift minimum down by %d"
                %(S*M-avail,role,period,d,
                  -(-(S*M-avail)//S)))
    if skill and skill_supply<skill_demand:
        return cert("%s coverage"%skill,skill_demand,
            skill_supply,
            "each of the %d shifts needs %d %s but the %d %s "
            "%s can work at most %d shifts between them%s"
            %(D*S,J,skill,K,skill,role_pl,skill_supply,
              (" under the %d-consecutive cap"%max_consec)
              if max_consec else ""),
            "%d more %s shifts of supply, from another %s %s "
            "or a looser consecutive/rest wall"
            %(skill_demand-skill_supply,skill,skill,role))
    if each_min and exact and P*each_min>demand:
        return cert("each %s at least %d"%(
                role,each_min),P*each_min,demand,
            "exactly %d on each shift gives only %s but "
            "each of the %d %s must work at least %d time%s"
            %(M,_plural(demand,"seat"),P,role_pl,each_min,
              "s" if each_min!=1 else ""),
            "%s more, by raising the exact per-shift "
            "number or adding %s"
            %(_plural(P*each_min-demand,"seat"),
              _a_an(period)))
    if supply<total_seats:
        binding=("the %d-consecutive cap"%max_consec
                 if max_consec else
                 "the %s rule"%_plural(rest_min,
                                       "rest "+period)
                 if rest_min else "stated unavailability")
        if max_consec and rest_min:
            binding=("the %d-consecutive cap with %s"
                     %(max_consec,
                       _plural(rest_min,"rest "+period)))
        one_more=max_workable(0) if P else 0
        return cert(binding,total_seats,supply,
            "the %d %s can work at most %s between "
            "them under %s"%(P,role_pl,
                             _plural(supply,"shift"),
                             binding),
            "one more %s adds at most %s, or the "
            "per-shift minimum down by 1 cuts demand by %d"
            %(role,_plural(one_more,"shift"),D*S))
    # construction: chronological slots, skill seats first
    slots=[]
    extra_left=extra_seats
    for d in range(1,D+1):
        for s in range(S):
            n=M
            if extra_left and not exact:
                add=min(extra_left,P-M)
                n+=add; extra_left-=add
            for k in range(n):
                slots.append((d,s,k<J))
    grid=[[[] for _ in range(S)] for _ in range(D)]
    worked=[set() for _ in range(P)]
    counts=[0]*P
    nodes=[0]
    def run_ending(i,d):
        r=0; x=d-1
        while x in worked[i]:
            r+=1; x-=1
        return r
    def eligible(i,d,s,is_skill,drop=None):
        if is_skill and i not in skilled:
            return False
        if d in unavail.get(i,()) and drop!="unavailable":
            return False
        if not double_ok and d in worked[i]:
            return False
        if max_consec and drop!="consecutive" and \
                d not in worked[i] and \
                run_ending(i,d)>=max_consec:
            return False
        if rest_min and drop!="rest" and \
                len(worked[i])+(0 if d in worked[i] else 1) \
                > D-rest_min:
            return False
        if succession and d>1 and drop!="succession":
            prev=shift_names.index(succession[0])
            if shift_names[s]==succession[1] and \
                    i in grid[d-2][prev]:
                return False
        return True
    def forward_ok(idx,drop=None):
        # remaining seats today vs people still eligible today
        if idx>=len(slots):
            return True
        d,s,_=slots[idx]
        rem_today=[x for x in slots[idx:] if x[0]==d]
        free_today=[i for i in range(P)
                    if eligible(i,d,s,False,drop)
                    and i not in [p for sh in grid[d-1]
                                  for p in sh]]
        if len(rem_today)>len(free_today)*per_day_cap:
            return False
        rem_skill=sum(1 for x in rem_today if x[2])
        if rem_skill>sum(1 for i in free_today
                         if i in skilled):
            return False
        if each_min and drop!="each_min":
            for i in range(P):
                deficit=each_min-counts[i]
                if deficit<=0:
                    continue
                future=sum(1 for dd in range(d,D+1)
                           if dd not in unavail.get(i,())
                           and (dd>d or dd not in worked[i]))
                if deficit>future:
                    return False
        return True
    def solve(drop=None,cap=12000):
        for sh_row in grid:
            for sh in sh_row:
                del sh[:]
        for wset in worked:
            wset.clear()
        for i in range(P):
            counts[i]=0
        nodes[0]=0
        import sys as _sys
        if _sys.getrecursionlimit()<len(slots)+200:
            _sys.setrecursionlimit(len(slots)+1000)
        def rec(idx):
            if idx==len(slots):
                return not each_min or drop=="each_min" or \
                    all(c>=each_min for c in counts)
            nodes[0]+=1
            if nodes[0]>cap:
                return None
            d,s,is_skill=slots[idx]
            cands=[i for i in range(P)
                   if i not in grid[d-1][s]
                   and eligible(i,d,s,is_skill,drop)]
            # preserve skilled for skill seats still to fill
            if skill and not is_skill:
                rem_skill=sum(1 for x in slots[idx:]
                              if x[0]==d and x[2])
                free_skill=sum(1 for i in skilled
                               if i not in [p for sh in
                                            grid[d-1]
                                            for p in sh]
                               and eligible(i,d,s,True,drop))
                if rem_skill>=free_skill and rem_skill:
                    cands=[i for i in cands if i not in skilled]
            cands.sort(key=lambda i:(counts[i],
                -(d-max(worked[i]) if worked[i] else d),
                1 if (skill and not is_skill
                      and i in skilled) else 0,i))
            for i in cands:
                grid[d-1][s].append(i)
                was=d in worked[i]
                worked[i].add(d); counts[i]+=1
                if forward_ok(idx+1,drop):
                    r=rec(idx+1)
                    if r:
                        return True
                    if r is None:
                        grid[d-1][s].pop(); counts[i]-=1
                        if not was:
                            worked[i].discard(d)
                        return None
                grid[d-1][s].pop(); counts[i]-=1
                if not was:
                    worked[i].discard(d)
            return False
        return rec(0)
    result=solve()
    if result is None:
        return None  # search exhausted: proves nothing
    if not result:
        # exhaustive proof; diagnose binding wall by dropping
        # one wall at a time (diagnostic only, never shown)
        binding=[]
        for drop,label in (("consecutive","consecutive cap"),
                           ("rest","rest rule"),
                           ("unavailable","unavailability"),
                           ("each_min","each-at-least rule"),
                           ("succession","succession rule")):
            present={"consecutive":max_consec,"rest":rest_min,
                     "unavailable":bool(unavail),
                     "each_min":each_min,
                     "succession":succession}[drop]
            if present and solve(drop=drop):
                binding.append(label)
        bw=" and ".join(binding) if binding else \
            "the stated walls together"
        text=("No: this roster is infeasible inside the "
              "stated walls. %d %s over %s, %d shift%s per "
              "%s, %s %d on each shift: demand %d "
              "person-shifts against supply at most %d, so "
              "counting alone does not settle it, but an "
              "exhaustive search of every assignment finds "
              "none that holds all the walls at once; "
              "dropping %s would admit one, which names it "
              "as binding (diagnostic only -- that relaxed "
              "roster is not the answer)."
              %(P,role_pl,_plural(D,period),S,
                "s" if S!=1 else "",
                period,"exactly" if exact else "at least",M,
                total_seats,supply,bw))
        return {"text":text,
            "derived":{"people":P,"days":D,"shifts":S,
                "min_per_shift":M,"demand_shifts":total_seats,
                "supply_max":supply,"feasible":0,"shortfall":0,
                "soft_violations":0,
                "asked_rule":"roster_construction",
                "binding_wall":bw},
            "check":"exhaustive assignment search under all "
                    "stated walls; %s is the binding wall"%bw,
            "features":{"has_quantity":1,"roster_roles":5,
                        "feasible":0}}
    # feasible: verify + compose from the assignment found
    def max_run(i):
        best=cur=0
        for d in range(1,D+1):
            cur=cur+1 if d in worked[i] else 0
            best=max(best,cur)
        return best
    max_run_obs=max((max_run(i) for i in range(P)),default=0)
    min_rest_obs=min((D-len(worked[i]) for i in range(P)),
                     default=D)
    load_lo,load_hi=min(counts),max(counts)
    soft_viol=0; soft_note=""
    if soft_weekend:
        wk=[(labels[i],d) for d in range(max(1,D-1),D+1)
            for s in range(S) for i in grid[d-1][s]]
        soft_viol=len(wk)
        soft_note=(" The weekend-off preference (counting "
                   "%s %d and %d as the weekend, as no start "
                   "%s was stated) is violated %d time%s: %s."
                   %(period,D-1,D,period,soft_viol,
                     "s" if soft_viol!=1 else "",
                     ", ".join("%s on %s %d"%(n,period,d)
                               for n,d in wk) or "nowhere"))
    if soft_fair:
        soft_viol=max(0,load_hi-load_lo-1)
        soft_note=(" Sharing evenly leaves loads from %d to "
                   "%s, a spread of %d."
                   %(load_lo,_plural(load_hi,"shift"),
                     load_hi-load_lo))
    if len(slots)<=42:
        lines=[]
        for d in range(1,D+1):
            parts=[]
            for s in range(S):
                who=", ".join(labels[i] for i in grid[d-1][s])
                parts.append(("%s: %s"%(shift_names[s],who))
                             if S>1 else who)
            lines.append("%s %d: %s"%(period,d,"; ".join(parts)))
        roster_txt="; ".join(lines)
    else:
        roster_txt="; ".join(
            "%s works %s"%(labels[i],", ".join(
                "%s %d %s"%(period,d,shift_names[s])
                for d in range(1,D+1) for s in range(S)
                if i in grid[d-1][s]) or "no shifts")
            for i in range(P))
    verify=[]
    if max_consec:
        verify.append("the longest run anyone works is "
                      "%s against the cap of %d"
                      %(_plural(max_run_obs,
                                "consecutive "+period),
                        max_consec))
    if rest_min:
        verify.append("everyone keeps at least %s "
                      "(fewest observed %d)"
                      %(_plural(rest_min,"rest "+period),
                        min_rest_obs))
    if unavail:
        verify.append("unavailable %s are absent on their "
                      "stated %ss (%s)"%(role_pl,period,
                      "; ".join("%s off %s %s"%(
                          labels[i],period,
                          ", ".join(str(d) for d in
                                    sorted(days)))
                          for i,days in sorted(
                              unavail.items()))))
    if skill:
        obs=min(sum(1 for i in grid[d-1][s] if i in skilled)
                for d in range(1,D+1) for s in range(S))
        _skill1=skill if J!=1 else " ".join(
            skill.split()[:-1]+[_sing_word(skill.split()[-1])])
        verify.append("every shift carries at least %d %s "
                      "(fewest observed %d, from the %d %s "
                      "%s labelled first)"
                      %(J,_skill1,obs,K,skill,role_pl))
    if each_min:
        verify.append("each %s works at least %d time%s "
                      "(fewest observed %d)"
                      %(role,each_min,
                        "s" if each_min!=1 else "",load_lo))
    if succession:
        verify.append("no %s shift is followed by a %s shift "
                      "for the same %s"
                      %(succession[0],succession[1],role))
    verify.append("loads run from %d to %s across "
                  "the %d %s"%(load_lo,
                                _plural(load_hi,"shift"),
                                P,role_pl))
    text=("Yes, enough %s to cover it: %d %s over %s, "
          "%d shift%s per %s, %s %d on each shift -- %d "
          "person-shifts of demand against at most %d of "
          "supply%s. Roster: %s. Checked against the stated "
          "walls: %s.%s"
          %(role_pl,P,role_pl,_plural(D,period),S,
            "s" if S!=1 else "",period,
            "exactly" if exact else "at least",M,total_seats,
            supply,named_note,roster_txt,"; ".join(verify),
            soft_note))
    return {"text":text,
        "derived":{"people":P,"days":D,"shifts":S,
            "min_per_shift":M,"demand_shifts":total_seats,
            "supply_max":supply,"feasible":1,"shortfall":0,
            "max_run_observed":max_run_obs,
            "min_rest_observed":min_rest_obs,
            "soft_violations":soft_viol,
            "asked_rule":"roster_construction",
            "roster":[[[labels[i] for i in grid[d][s]]
                        for s in range(S)]
                       for d in range(D)]},
        "check":"count heads on each shift against %d and "
                "the longest run against %s; every stated "
                "wall must hold on the roster shown"
                %(M,("the %d-consecutive cap"%max_consec)
                  if max_consec else "the stated walls"),
        "features":{"has_quantity":1,"roster_roles":6,
                    "feasible":1}}


# --- mechanism composition: depth-2 chaining (loop99-44) --
# Research basis (research/loop99-44): means-ends analysis
# names the difference first and selects an operator relevant
# to it; an unmet precondition becomes a subgoal solved by
# the same method (Newell & Simon, GPS; Human Problem Solving
# 1972). STRIPS operators are precondition + add/delete over
# a world model, composed so one operator's effect satisfies
# the next operator's precondition (Fikes & Nilsson 1971,
# Artificial Intelligence 2:189-208). Here derived outputs
# are typed nodes (sort + noun); a chain fires only where
# sorts cancel to the asked feasibility verdict, every
# stated numeral is consumed by a named role, and a
# checkable intermediate exists (counterfactual check).
# Wording is the chain trace itself -- this task's numbers,
# nouns and binding wall -- never a fixed frame: flip the
# verdict direction or swap the nouns and the text changes
# with the evidence. Untyped derived values never chain.
def _composition_pass(t, low, cands, add):
    aq = asked_quantity(t)
    if not aq or aq.get("kind") != "feasibility":
        return
    low_nc = low.replace(",", "")
    numerals = [float(m.group(0)) for m in
                re.finditer(r"\d+(?:\.\d+)?", low_nc)]
    if len(numerals) < 3:
        return
    # typed derived nodes from existing operators
    nodes = []
    batch = None
    for c in cands:
        d = c.get("derived") or {}
        if c["operator"] == "batch-by-capacity" \
                and isinstance(d.get("trips"), (int, float)):
            batch = c
            nodes.append({"role": "trips", "value": d["trips"],
                          "sort": "count[trip]"})
            nodes.append({"role": "final_load",
                          "value": d.get("final_load"),
                          "sort": "count[load]"})
            c.setdefault("typed_derived", nodes[-2:])
        elif c["operator"] == "capacity-rotation" \
                and d.get("slots_per_resource") is not None:
            c.setdefault("typed_derived", [{
                "role": "slots",
                "value": d["slots_per_resource"],
                "sort": "count[slot]"}])
        elif c["operator"] == "rate-schedule" \
                and isinstance(d.get("required_rate"),
                               (int, float)):
            c.setdefault("typed_derived", [{
                "role": "required_rate",
                "value": d["required_rate"],
                "sort": "count/time"}])

    def coverage(roles):
        # every stated numeral consumed exactly once by role
        return sorted(roles) == sorted(numerals)

    def fire(text, derived, check, links, binding):
        # asked-sort gate: pace fragments answer a schedule
        # question nobody asked once a verdict chain exists
        pace = ("deadline-sequencing", "checkpoint-feedback")
        supp = [c["operator"] for c in cands
                if c["operator"] in pace or (
                    c["operator"] == "rate-schedule"
                    and (c.get("features") or {}).get(
                        "total_work")
                    and not (c.get("features") or {}).get(
                        "schedule_blocks"))]
        cands[:] = [c for c in cands
                    if c["operator"] not in supp]
        add("mechanism-composition", text,
            {"has_quantity": 1, "composition_links": len(links),
             "feasible": derived.get("feasible", 0)},
            derived, check)
        cands[-1]["composition"] = {
            "links": links, "binding": binding,
            "check": check}
        if supp:
            cands[-1].setdefault("suppressed_operators", supp)

    def noun_after(value):
        m = re.search(r"\b" + re.escape(_fmt(value)) +
                      r"\s+(?:good\s+|finished\s+)?"
                      r"([a-z][a-z-]{2,})", low_nc)
        return m.group(1) if m else ""

    # A/B: batch trips composed against duration or cost
    if batch is not None:
        d = batch["derived"]
        trips, total, cap = d["trips"], d["total"], d["capacity"]
        load_noun = noun_after(total) or "load"
        cm = re.search(r"\b(?:one|single|the|a|an)\s+"
                       r"(?:[a-z]+\s+)?([a-z]+)\s+"
                       r"(?:holds|carries|fits)\b",
                       low_nc)
        carrier = cm.group(1) if cm else "carrier"
        dur = None
        for pat in (
                r"(?:each|per|every)\s+(?:round\s+)?"
                r"(?:trip|load|journey|run)\b[^.]{0,36}?"
                r"(\d+(?:\.\d+)?)\s*(minutes?|hours?|mins?|hrs?)",
                r"(?:trip|load|journey|run)\s+"
                r"(?:takes|lasts|needs)\s+"
                r"(\d+(?:\.\d+)?)\s*(minutes?|hours?|mins?|hrs?)",
                r"(\d+(?:\.\d+)?)\s*(minutes?|hours?|mins?|hrs?)"
                r"\s+(?:per|each|a)\s+(?:round\s+)?"
                r"(?:trip|load|journey|run)\b"):
            m = re.search(pat, low_nc)
            if m:
                dur = (float(m.group(1)), m.group(2), m.span(1))
                break
        if dur:
            dmin = dur[0] * (60 if dur[1].startswith(
                ("hour", "hr")) else 1)
            win = None
            for m in re.finditer(
                    r"(\d+(?:\.\d+)?)\s*-?\s*"
                    r"(hours?|minutes?|hrs?|mins?)\b", low_nc):
                if m.span(1) == dur[2]:
                    continue
                ctx = low_nc[max(0, m.start() - 40):m.start()]
                post = low_nc[m.end():m.end() + 24]
                if re.search(r"\b(open|available|window|within|"
                             r"in|for|have|has|only|left)\b"
                             r"[^.]*$", ctx) or re.search(
                        r"^\s*(?:window|shift|available|open|"
                        r"left)\b", post):
                    win = (float(m.group(1)), m.group(2))
                    break
            if win and coverage([total, cap, dur[0], win[0]]):
                wmin = win[0] * (60 if win[1].startswith(
                    ("hour", "hr")) else 1)
                need = trips * dmin
                feas = need <= wmin + 1e-9
                final = d.get("final_load")
                chain = (f"{_fmt(total)} {load_noun} at "
                         f"{_fmt(cap)} per load is {trips} "
                         f"trips for the {carrier} (final load "
                         f"{_fmt(final)}), and {trips} trips at "
                         f"{_fmt(dmin)} minutes each need "
                         f"{_fmt(need)} minutes against the "
                         f"{_fmt(wmin)}-minute window")
                if feas:
                    text = (f"Yes: {chain}, leaving "
                            f"{_fmt(wmin - need)} minutes spare; "
                            f"run the trips back to back and "
                            f"keep the spare as one pooled "
                            f"buffer at the end, not spread "
                            f"over every trip.")
                    binding = "window"
                else:
                    slots = int(wmin // dmin) if dmin else 0
                    cap_need = (_math.ceil(total / slots)
                                if slots else None)
                    close = (f"the window must grow by "
                             f"{_fmt(need - wmin)} minutes")
                    if cap_need and cap_need > cap:
                        close += (f", or the {carrier} must "
                                  f"hold {_fmt(cap_need)} "
                                  f"{load_noun} so {slots} "
                                  f"trips suffice")
                    elif slots == 0:
                        close += (f"; even one "
                                  f"{_fmt(dmin)}-minute trip "
                                  f"does not fit the window")
                    text = (f"No: {chain}, "
                            f"{_fmt(need - wmin)} minutes over; "
                            f"inside the stated walls it "
                            f"cannot finish -- {close}.")
                    binding = "window"
                fire(text,
                     {"trips": trips, "total": total,
                      "capacity": cap, "trip_min": dmin,
                      "window_min": wmin, "need_min": need,
                      "feasible": 1 if feas else 0,
                      "asked_rule": "composition_trips_window"},
                     f"after the first trip, elapsed time "
                     f"against {_fmt(dmin)} minutes decides "
                     f"it: if trip one overruns, the "
                     f"{_fmt(wmin)}-minute window verdict "
                     f"above is refuted",
                     ["batch-by-capacity", "trips-x-duration"],
                     binding)
                return
        cost = None
        for pat in (
                r"(?:each|per|every)\s+(?:round\s+)?"
                r"(?:trip|load|journey|run)\b[^.]{0,32}?"
                r"(\d+(?:\.\d+)?)\s*"
                r"(rupees?|rs|dollars?|pounds?|euros?)",
                r"(\d+(?:\.\d+)?)\s*"
                r"(rupees?|rs|dollars?|pounds?|euros?)\s+"
                r"(?:per|each|a)\s+(?:round\s+)?"
                r"(?:trip|load|journey|run)\b"):
            m = re.search(pat, low_nc)
            if m:
                cost = (float(m.group(1)), m.group(2))
                break
        bud = None
        for pat in (
                r"budget[^.]{0,28}?(\d+(?:\.\d+)?)\s*"
                r"(rupees?|rs|dollars?|pounds?|euros?)",
                r"(\d+(?:\.\d+)?)\s*"
                r"(rupees?|rs|dollars?|pounds?|euros?)\s+"
                r"(?:budget|available|in total|altogether)\b",
                r"(?:only|just)\s+(\d+(?:\.\d+)?)\s*"
                r"(rupees?|rs|dollars?|pounds?|euros?)"):
            m = re.search(pat, low_nc)
            if m and (cost is None
                      or float(m.group(1)) != cost[0]):
                bud = (float(m.group(1)), m.group(2))
                break
        if cost and bud and coverage(
                [total, cap, cost[0], bud[0]]):
            spend = trips * cost[0]
            feas = spend <= bud[0] + 1e-9
            money = bud[1]
            chain = (f"{_fmt(total)} {load_noun} at "
                     f"{_fmt(cap)} per load is {trips} trips "
                     f"for the {carrier}, and {trips} trips "
                     f"at {_fmt(cost[0])} {money} each cost "
                     f"{_fmt(spend)} {money} against the "
                     f"{_fmt(bud[0])} {money} budget")
            if feas:
                text = (f"Yes: {chain}, leaving "
                        f"{_fmt(bud[0] - spend)} {money} "
                        f"unspent; the binding wall is the "
                        f"load size, so keep every load full "
                        f"except the final "
                        f"{_fmt(d.get('final_load'))}.")
            else:
                afford = int(bud[0] // cost[0]) if cost[0] else 0
                cap_need = (_math.ceil(total / afford)
                            if afford else None)
                close = (f"the budget must grow by "
                         f"{_fmt(spend - bud[0])} {money}")
                if cap_need and cap_need > cap:
                    close += (f", or the {carrier} must hold "
                              f"{_fmt(cap_need)} {load_noun} "
                              f"so {afford} paid trips "
                              f"suffice")
                text = (f"No: {chain}, "
                        f"{_fmt(spend - bud[0])} {money} over; "
                        f"inside the stated walls it cannot "
                        f"be paid for -- {close}.")
            fire(text,
                 {"trips": trips, "total": total,
                  "capacity": cap, "trip_cost": cost[0],
                  "budget": bud[0], "spend": spend,
                  "feasible": 1 if feas else 0,
                  "asked_rule": "composition_trips_budget"},
                 f"after the first paid trip, spend against "
                 f"{_fmt(cost[0])} {money} decides it: a "
                 f"higher first-trip cost refutes the "
                 f"{_fmt(spend)} {money} total",
                 ["batch-by-capacity", "trips-x-cost"],
                 "budget")
            return

    # C: resources x per-period yield x periods vs demand
    m = re.search(
        r"(\d+(?:\.\d+)?)\s+([a-z][a-z-]{2,})\s+each\s+"
        r"(?:\w+\s+){0,2}?(\d+(?:\.\d+)?)\s+"
        r"([a-z][a-z-]{2,})\s+(?:per|a|every|each)\s+"
        r"(shift|day|hour|week|morning|night)\b", low_nc) \
        or re.search(
        r"each of (?:the\s+)?(\d+(?:\.\d+)?)\s+"
        r"([a-z][a-z-]{2,})\b[^.]{0,32}?"
        r"(\d+(?:\.\d+)?)\s+([a-z][a-z-]{2,})\s+"
        r"(?:per|a|every|each)\s+"
        r"(shift|day|hour|week|morning|night)\b", low_nc)
    if m:
        res_n, res_noun = float(m.group(1)), m.group(2)
        yld, y_noun, per = (float(m.group(3)), m.group(4),
                            m.group(5))
        pm = re.search(r"(\d+(?:\.\d+)?)\s+" + per +
                       r"s\b", low_nc)
        dm = re.search(
            r"(?:needs?|needed|order|demand|requires?|"
            r"must have|wants?)\b[^.]{0,36}?"
            r"(\d+(?:\.\d+)?)\s+(?:good\s+|finished\s+)?"
            r"([a-z][a-z-]{2,})", low_nc)
        if pm and dm and dm.group(2).rstrip("s") == \
                y_noun.rstrip("s"):
            periods, demand = float(pm.group(1)), \
                float(dm.group(1))
            if coverage([res_n, yld, periods, demand]):
                made = res_n * yld * periods
                feas = made >= demand - 1e-9
                chain = (f"{_fmt(res_n)} {res_noun} at "
                         f"{_fmt(yld)} {y_noun} each per "
                         f"{per} make "
                         f"{_fmt(res_n * yld)} {y_noun} per "
                         f"{per}, and over {_fmt(periods)} "
                         f"{per}s that is {_fmt(made)} "
                         f"{y_noun} against the "
                         f"{_fmt(demand)} needed")
                if feas:
                    text = (f"Yes: {chain}, "
                            f"{_fmt(made - demand)} to spare; "
                            f"the spare absorbs one weak "
                            f"{per} before the demand is at "
                            f"risk.")
                else:
                    extra_p = _math.ceil(
                        (demand - made) / (res_n * yld)) \
                        if res_n * yld else 0
                    extra_r = _math.ceil(
                        demand / (yld * periods)) - res_n \
                        if yld * periods else 0
                    text = (f"No: {chain}, "
                            f"{_fmt(demand - made)} short; "
                            f"inside the stated walls it "
                            f"cannot be met -- it needs "
                            f"{extra_p} more {per}"
                            f"{'s' if extra_p != 1 else ''} "
                            f"or {_fmt(extra_r)} more "
                            f"{res_noun} at the same yield.")
                fire(text,
                     {"resources": res_n, "yield_each": yld,
                      "periods": periods, "demand": demand,
                      "made": made,
                      "feasible": 1 if feas else 0,
                      "asked_rule": "composition_yield_demand"},
                     f"count {y_noun} after the first {per} "
                     f"against {_fmt(res_n * yld)}: below "
                     f"that, the {_fmt(made)} total is "
                     f"refuted",
                     ["yield-per-resource", "periods-x-yield"],
                     "demand")
                return

    # D: rate x horizon x good-fraction vs demand
    rm = re.search(
        r"(\d+(?:\.\d+)?)\s+([a-z][a-z-]{2,})\s+"
        r"(?:per|a|every)\s+(day|hour|shift)\b", low_nc)
    if rm:
        rate, r_noun, per = (float(rm.group(1)), rm.group(2),
                             rm.group(3))
        good = None
        pct = None
        gm = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent)\b"
                       r"[^.]{0,24}?\b(?:good|usable|pass|"
                       r"survive|kept)\b", low_nc)
        lm = re.search(
            r"(\d+(?:\.\d+)?)\s*(?:%|percent)\b[^.]{0,32}?"
            r"\b(?:crack\w*|fail\w*|spoil\w*|reject\w*|"
            r"break\w*|wast\w*|lost|loss|damag\w*)\b",
            low_nc) or re.search(
            r"\b(?:crack\w*|fail\w*|spoil\w*|reject\w*|"
            r"break\w*|wast\w*|lost|loss|damag\w*)\b"
            r"[^.]{0,24}?(\d+(?:\.\d+)?)\s*(?:%|percent)\b",
            low_nc)
        if gm and not lm:
            pct = float(gm.group(1)); good = pct / 100.0
        elif lm and not gm:
            pct = float(lm.group(1)); good = 1 - pct / 100.0
        dm = re.search(
            r"(?:needs?|needed|order|demand|requires?|"
            r"must have|wants?)\b[^.]{0,36}?"
            r"(\d+(?:\.\d+)?)\s+(?:good\s+|finished\s+)?"
            r"([a-z][a-z-]{2,})", low_nc)
        hm = re.search(r"(?:in|within|over)\s+"
                       r"(\d+(?:\.\d+)?)\s+" + per + r"s\b",
                       low_nc) or re.search(
            r"(\d+(?:\.\d+)?)\s+" + per +
            r"s\s+(?:left|available|before)\b", low_nc)
        if good is not None and dm and hm and \
                dm.group(2).rstrip("s") == r_noun.rstrip("s"):
            demand, horizon = float(dm.group(1)), \
                float(hm.group(1))
            if coverage([rate, pct, demand, horizon]) \
                    and 0 < good <= 1:
                good_rate = rate * good
                made = good_rate * horizon
                feas = made >= demand - 1e-9
                chain = (f"{_fmt(rate)} {r_noun} per {per} "
                         f"with {_fmt(pct)} percent "
                         f"{'good' if gm else 'lost'} leaves "
                         f"{_fmt(round(good_rate, 2))} good "
                         f"{r_noun} per {per}, and over "
                         f"{_fmt(horizon)} {per}s that is "
                         f"{_fmt(round(made, 2))} against "
                         f"the {_fmt(demand)} needed")
                if feas:
                    text = (f"Yes: {chain}, "
                            f"{_fmt(round(made - demand, 2))} "
                            f"to spare; judge progress by "
                            f"good {r_noun} only, never by "
                            f"the raw {_fmt(rate)} rate.")
                else:
                    extra = _math.ceil(
                        (demand - made) / good_rate) \
                        if good_rate else 0
                    rate_need = _math.ceil(
                        demand / (horizon * good)) \
                        if horizon * good else 0
                    text = (f"No: {chain}, "
                            f"{_fmt(round(demand - made, 2))} "
                            f"short; inside the stated walls "
                            f"it cannot finish -- it needs "
                            f"{extra} more {per}"
                            f"{'s' if extra != 1 else ''} at "
                            f"this yield, or "
                            f"{_fmt(rate_need)} {r_noun} per "
                            f"{per} at the same loss rate.")
                fire(text,
                     {"rate": rate, "percent": pct,
                      "good_rate": round(good_rate, 4),
                      "horizon": horizon, "demand": demand,
                      "made_good": round(made, 4),
                      "feasible": 1 if feas else 0,
                      "asked_rule": "composition_rate_loss"},
                     f"count good {r_noun} after the first "
                     f"{per} against "
                     f"{_fmt(round(good_rate, 2))}: below "
                     f"that, the "
                     f"{_fmt(round(made, 2))} total is "
                     f"refuted",
                     ["rate-x-good-fraction",
                      "horizon-x-good-rate"],
                     "demand")


# --- general mechanism composition (Stage 5 imagination).
# Slot vocabulary is induced at runtime from the task itself
# (stated stock, per-group rate, group count, refill interval,
# protected subset, constraints, entities); generic moves
# (buffer/priority, sequence, feedback threshold, inversion,
# constraint relaxation, pooling, relation transfer) compose
# over those slots with arithmetic actually computed. This is
# not operator #26: no domain noun, unit pairing or mechanism
# family is hardcoded -- a move fires only when its typed
# slots bind in the stated task, and every emitted quantity
# names its formula inputs. Provenance tiers are separate:
# stored/book (retrieved), derived (composed, arithmetic
# closed), speculative (composed, unchecked assumption).
# A derived mechanism emits instead of abstaining for lack of
# stored grounding; arithmetic that cannot close (protected
# demand exceeds stock over the refill interval) abstains
# with the infeasibility named. Structured fields are
# primary; text is a slot rendering for the agent to
# verbalise, never a frame presented as the idea.
_NUMWORD={"one":1,"two":2,"three":3,"four":4,"five":5,"six":6,
    "seven":7,"eight":8,"nine":9,"ten":10,"eleven":11,
    "twelve":12,"fifteen":15,"twenty":20,"thirty":30,
    "forty":40,"fifty":50,"hundred":100}
_UNIT_NORM={"litres":"litre","liters":"litre","liter":"litre",
    "l":"litre","ml":"ml","kilograms":"kg","kilogram":"kg",
    "grams":"gram","hours":"hour","hrs":"hour","hr":"hour",
    "minutes":"minute","mins":"minute","days":"day",
    "weeks":"week","rupees":"rupee","dollars":"dollar",
    "percent":"percent","%":"percent"}

def _sing_noun(w):
    w=str(w or "")
    if re.search(r"(ches|shes|sses|xes|zes)$",w): return w[:-2]
    return w[:-1] if w.endswith("s") and len(w)>3 else w

def _num(tok):
    tok=str(tok).strip().lower()
    if tok in _NUMWORD: return float(_NUMWORD[tok])
    try: return float(tok.replace(",",""))
    except ValueError: return None

def parse_task_slots(task):
    """Typed slots induced from task text only. Every slot
    carries its stated value; nothing is defaulted silently
    (assumptions are recorded by the composer, not here)."""
    low=" "+str(task or "").lower().replace(",","")+" "
    slots={"stock":None,"rate_per_group":None,"groups":None,
           "interval_hours":None,"protected":None,
           "demand":None,"quantities":[],"entities":[],
           "constraints":[],"relations":[]}
    # stock: "400-litre tank" / "tank holds 400 litres" /
    # "one 900 litre cistern"
    m=re.search(r"(\d+(?:\.\d+)?)\s*[- ]\s*"
                r"(litres?|liters?|kg|kilograms?|ml|grams?|"
                r"rupees?|dollars?)\s+(?:[a-z]+\s+)?"
                r"(tank|cistern|reservoir|store|bin|silo|"
                r"drum|pond|battery|budget|stock|pool)\b",
                low) or re.search(
                r"\b(tank|cistern|reservoir|store|bin|silo|"
                r"drum|pond|battery|budget|stock|pool)\b"
                r"\s+(?:holds?|contains?|of|is|with)\b"
                r"[^.;]{0,16}?(\d+(?:\.\d+)?)\s*"
                r"(litres?|liters?|kg|kilograms?|ml|grams?|"
                r"rupees?|dollars?)\b",low)
    if m:
        g=m.groups()
        if g[0].replace(".","").isdigit():
            val,unit,ent=float(g[0]),g[1],g[2]
        else:
            ent,val,unit=g[0],float(g[1]),g[2]
        slots["stock"]={"value":val,
            "unit":_UNIT_NORM.get(unit,unit),"entity":ent}
    if not slots["stock"]:
        # generic capacity/stock phrasings, no domain noun list:
        # "<noun> holds/contains/stores N unit", "capacity of
        # N unit", "full at N unit", "N unit in reserve/stored"
        _units=r"(litres?|liters?|kg|kilograms?|ml|grams?|rupees?|dollars?|coins?|units?)"
        m=re.search(r"\b([a-z][a-z-]{2,})\s+(?:holds?|contains?|stores?|carries)\b[^.;]{0,24}?(\d+(?:\.\d+)?)\s*"+_units+r"\b",low) or \
            re.search(r"\b(?:capacity|maximum|max|full)\b[^.;]{0,16}?(\d+(?:\.\d+)?)\s*"+_units+r"\b",low) or \
            re.search(r"(\d+(?:\.\d+)?)\s*"+_units+r"\s+(?:in reserve|stored|on hand|available|in stock)\b",low) or \
            re.search(r"(\d+(?:\.\d+)?)\s*[- ]\s*"+_units+r"\s+(?:[a-z]+\s+){0,2}([a-z][a-z-]{2,})\b",low)
        if m:
            g=m.groups()
            if len(g)==3 and g[0].replace(".","").isdigit():
                # N unit ... noun form
                if g[2] not in ("per","each","every","hour","day","minute","when","while"):
                    slots["stock"]={"value":float(g[0]),
                        "unit":_UNIT_NORM.get(g[1],g[1]),
                        "entity":_sing_noun(g[2])}
            elif len(g)==3:
                slots["stock"]={"value":float(g[1]),
                    "unit":_UNIT_NORM.get(g[2],g[2]),
                    "entity":_sing_noun(g[0])}
            elif len(g)==2:
                slots["stock"]={"value":float(g[0]),
                    "unit":_UNIT_NORM.get(g[1],g[1]),
                    "entity":"stock"}
    # per-group rate: "6 litres per hour per row",
    # "each bench uses 4 litres an hour", "12 packets/hour"
    m=re.search(r"(\d+(?:\.\d+)?)\s*"
                r"(litres?|liters?|kg|ml|grams?|rupees?|"
                r"dollars?|[a-z][a-z-]{2,}?)\s*"
                r"(?:per|/|an|a|each)\s*"
                r"(hour|day|shift|week|minute|second)\b"
                r"(?:\s*(?:per|each|for each)\s+"
                r"([a-z][a-z-]{2,}))?",low)
    if m and m.group(2) not in ("hour","day","minute"):
        slots["rate_per_group"]={"value":float(m.group(1)),
            "unit":_UNIT_NORM.get(m.group(2),m.group(2)),
            "per":_UNIT_NORM.get(m.group(3),m.group(3)),
            "group_noun":_sing_noun(m.group(4) or "")}
    if not slots["rate_per_group"]:
        # "each bench draws/uses/takes/needs N unit per period"
        m=re.search(r"\beach\s+(?:of\s+the\s+)?(?:[a-z]+\s+)?([a-z][a-z-]{2,})s?\b[^.;]{0,32}?(\d+(?:\.\d+)?)\s*(litres?|liters?|kg|ml|grams?|rupees?|dollars?|coins?|[a-z][a-z-]{2,}?)\s*(?:per|/|an|a|each|every)\s*(hour|day|shift|week|minute|second)\b",low)
        if m and m.group(3) not in ("hour","day","minute"):
            slots["rate_per_group"]={"value":float(m.group(2)),
                "unit":_UNIT_NORM.get(m.group(3),m.group(3)),
                "per":m.group(4),
                "group_noun":_sing_noun(m.group(1))}
    # group count: "across 9 rows" / "9 benches" near rate
    gn=(slots["rate_per_group"] or {}).get("group_noun")
    pats=[]
    if gn:
        pats.append(r"(\d+(?:\.\d+)?|"+ "|".join(_NUMWORD)+
                    r")\s+(?:[a-z]+\s+)?"+re.escape(gn)+r"s?\b")
    pats.append(r"\b(?:across|among|over|for)\s+"
                r"(\d+(?:\.\d+)?)\s+([a-z][a-z-]{2,})s?\b")
    # "six beds each draw...", "four growing rooms each..."
    pats.append(r"\b(\d+(?:\.\d+)?|"+"|".join(_NUMWORD)+
                r")\s+(?:[a-z]+\s+)?([a-z][a-z-]{2,})s?\s+each\b")
    # "N <noun> in total/all", "there are N <noun>"
    pats.append(r"\b(\d+(?:\.\d+)?|"+"|".join(_NUMWORD)+
                r")\s+([a-z][a-z-]{2,})s?\s+in total\b")
    pats.append(r"\b(?:there are|total of)\s+"
                r"(\d+(?:\.\d+)?|"+"|".join(_NUMWORD)+
                r")\s+(?:[a-z]+\s+)?([a-z][a-z-]{2,})s?\b")
    for pat in pats:
        for m in re.finditer(pat,low):
            v=_num(m.group(1))
            noun=(m.group(2) if m.lastindex and
                  m.lastindex>=2 else gn) or ""
            noun=_sing_noun(noun)
            if v and v>=2 and noun not in (
                    "hour","day","minute","week","litre",
                    "second","time","way","thing","each"):
                slots["groups"]={"value":v,"noun":noun}
                break
        if slots["groups"]: break
    if slots["rate_per_group"] and not gn and slots["groups"]:
        slots["rate_per_group"]["group_noun"]=\
            slots["groups"]["noun"]
    # refill / recurrence interval
    if re.search(r"\bevery second day\b|\balternate days?\b",
                 low):
        slots["interval_hours"]=48.0
    else:
        m=re.search(r"\bevery\s+(\d+(?:\.\d+)?|"+
                    "|".join(_NUMWORD)+
                    r")\s*(hours?|days?|weeks?)\b",low) or \
            re.search(r"\b(?:refill\w*|topped up|top-up|resuppl\w*|restock\w*|deliver\w*)\b[^.;]{0,32}?"
                      r"(?:every\s+)?(\d+(?:\.\d+)?|"+"|".join(_NUMWORD)+r")\s*(hours?|days?|weeks?)\b",low)
        if m:
            v=_num(m.group(1)); u=m.group(2)
            slots["interval_hours"]=v*(
                1 if u.startswith("hour") else
                24 if u.startswith("day") else 168)
        elif re.search(r"\bdaily\b|\beach day\b",low):
            slots["interval_hours"]=24.0
        elif re.search(r"\bweekly\b|\beach week\b",low):
            slots["interval_hours"]=168.0
    # protected subset: "two rows must never dry out"
    m=re.search(r"\b(\d+(?:\.\d+)?|"+"|".join(_NUMWORD)+
                r")\s+([a-z][a-z-]{2,})s?\s+must\s+"
                r"(?:never|always)\b",low) or \
        re.search(r"\b(\d+(?:\.\d+)?|"+"|".join(_NUMWORD)+
                r")\s+([a-z][a-z-]{2,})s?\b(?:(?!\band\b)[^.;]){0,64}?\bmust\s+(?:never|always|not)\b",low) or \
        re.search(r"\b(\d+(?:\.\d+)?|"+"|".join(_NUMWORD)+
                r")\s+[a-z]+\s+([a-z][a-z-]{2,})s?\b(?:(?!\band\b)[^.;]){0,64}?\bmust\s+(?:never|always|not)\b",low) or \
        re.search(r"\b(?:protect\w*|priority|reserved for|reserve for)\b[^.;]{0,32}?\b(\d+(?:\.\d+)?|"+"|".join(_NUMWORD)+
                r")\s+(?:[a-z]+\s+)?([a-z][a-z-]{2,})s?\b",low) or \
        re.search(r"\b(\d+(?:\.\d+)?|"+"|".join(_NUMWORD)+
                r")\s+([a-z][a-z-]{2,})s?\s+(?:are|is)\s+(?:protected|priority|reserved)\b",low)
    if m and _sing_noun(m.group(2)) not in (
            "hold","are","is","must","never","each"):
        slots["protected"]={"value":_num(m.group(1)),
            "noun":_sing_noun(m.group(2))}
    # stated total demand
    m=re.search(r"\b(?:needs?|demand|requires?|must have|"
                r"order of)\b[^.;]{0,32}?(\d+(?:\.\d+)?)\s+"
                r"(litres?|kg|ml|grams?|rupees?|dollars?|"
                r"[a-z][a-z-]{2,})\b",low)
    if m:
        slots["demand"]={"value":float(m.group(1)),
            "unit":_UNIT_NORM.get(m.group(2),m.group(2))}
    # every stated quantity + entity noun after it
    for q in _quantities(task):
        slots["quantities"].append(
            {"value":q["value"],"unit":q.get("unit",""),
             "noun":q.get("noun","")})
        for e in (_sing_noun(q.get("noun") or ""),):
            if e and e not in slots["entities"] and \
                    len(e)>2:
                slots["entities"].append(e)
    for key in ("stock","groups","protected"):
        s=slots.get(key)
        if s:
            e=s.get("entity") or s.get("noun")
            if e and e not in slots["entities"]:
                slots["entities"].append(e)
    # constraint clauses, verbatim from the task
    for clause in re.split(r"[.;,]",str(task or "")):
        c=clause.strip()
        if c and re.search(r"\b(must|never|without|only|"
                           r"at most|no more|cannot|can't|"
                           r"not allowed|forbidden)\b",
                           c.lower()):
            slots["constraints"].append(c[:160])
    return slots

def _cand(moves,steps,computed,tier,conf,slots,
          assumptions,unknowns,benefits,limitations,
          support=None,concepts=(),new_elements=()):
    sig=(tuple(moves),
         tuple(sorted(s.get("object","") for s in steps)))
    return {"moves":list(moves),"steps":steps,
        "entities":list(slots["entities"]),
        "relations":[{"a":s.get("actor",""),
                      "rel":s["move"],
                      "b":s.get("object","")}
                     for s in steps],
        "quantities_computed":computed,
        "provenance_tier":tier,"confidence":round(conf,3),
        "assumptions":assumptions,"unknowns":unknowns,
        "benefits":benefits,"limitations":limitations,
        "inspiration_trail":{
            "supporting_memories":support or [],
            "concepts_combined":list(concepts),
            "new_elements":list(new_elements),
            "assumptions":assumptions,"unknowns":unknowns,
            "benefits":benefits,"limitations":limitations},
        "_sig":sig}

def general_composition(task, root=None, associations=None,
                        enabled=True):
    """Compose mechanism candidates from task-stated slots.
    Returns None when slots cannot bind any move (existing
    pipeline unchanged); done with diverse candidates when a
    derived candidate's arithmetic closes; low_confidence
    when stated arithmetic is infeasible or a critical
    quantity is missing. enabled=False is the paired
    control: composition off, always None."""
    if not enabled:
        return None
    slots=parse_task_slots(task)
    stock,rate,groups=(slots["stock"],
        slots["rate_per_group"],slots["groups"])
    interval=slots["interval_hours"]
    prot=slots["protected"]
    cands=[]; infeasible=None; unknowns=[]
    # rate normalised to per-hour when the period is known
    rate_h=None
    if rate:
        per_h={"hour":1.0,"day":24.0,"week":168.0,
               "minute":1/60.0,"second":1/3600.0,
               "shift":8.0}.get(rate["per"])
        if per_h: rate_h=rate["value"]/per_h
    total_rate=(rate_h*groups["value"]
                if rate_h and groups else None)
    prot_rate=(rate_h*prot["value"]
               if rate_h and prot else None)
    unit=(stock or rate or {}).get("unit","")
    ent=(stock or {}).get("entity","stock")
    gn=(groups or {}).get("noun") or \
        (rate or {}).get("group_noun") or "group"
    same_unit=bool(stock and rate and
                   stock["unit"]==rate["unit"])
    if stock and rate and not same_unit:
        unknowns.append({"slot":"unit_conversion",
            "between":[stock["unit"],rate["unit"]]})
    if rate and not groups:
        unknowns.append({"slot":"group_count","noun":gn})
    if rate and groups and not stock:
        unknowns.append({"slot":"stock","unit":unit})
    # feasibility of the protected subset over the interval
    if same_unit and prot_rate and interval:
        need=prot_rate*interval
        if need>stock["value"]+1e-9:
            infeasible={"protected_need":round(need,3),
                "stock":stock["value"],"unit":unit,
                "interval_hours":interval,
                "shortfall":round(need-stock["value"],3)}
    if same_unit and total_rate and interval and \
            not prot and total_rate*interval>stock["value"]:
        # unprotected total cannot be served: rationing is
        # the mechanism, not infeasibility, unless demand
        # was stated as mandatory for every group
        if re.search(r"\ball\b[^.;]{0,32}\bmust\b",
                     str(task).lower()):
            infeasible={"total_need":round(
                total_rate*interval,3),
                "stock":stock["value"],"unit":unit,
                "interval_hours":interval,
                "shortfall":round(
                    total_rate*interval-stock["value"],3)}
    depth_penalty=0.0
    # A: buffer + priority allocation (derived)
    if same_unit and total_rate:
        endurance=stock["value"]/total_rate
        computed=[{"name":"total_rate",
            "value":round(total_rate,4),"unit":unit+"/hour",
            "inputs":[rate["value"],groups["value"]]},
            {"name":"stock_endurance_hours",
             "value":round(endurance,3),"unit":"hour",
             "inputs":[stock["value"],round(total_rate,4)]}]
        steps=[{"move":"buffer_store","actor":ent,
            "object":gn,"quantity":stock["value"],
            "unit":unit,
            "precondition":"stock stated",
            "effect":"decouples supply from use timing"}]
        if prot_rate:
            reserve=(prot_rate*interval if interval
                     else stock["value"]*prot["value"]/
                     groups["value"])
            computed.append({"name":"protected_reserve",
                "value":round(reserve,3),"unit":unit,
                "inputs":[round(prot_rate,4),
                          interval or "proportional"]})
            steps.append({"move":"priority_allocate",
                "actor":ent,"object":prot["noun"],
                "quantity":round(reserve,3),"unit":unit,
                "precondition":"protected subset stated",
                "effect":"protected groups served first"})
            rest=max(0.0,stock["value"]-reserve)
            computed.append({"name":"unprotected_budget",
                "value":round(rest,3),"unit":unit,
                "inputs":[stock["value"],
                          round(reserve,3)]})
            steps.append({"move":"ration_remainder",
                "actor":ent,"object":gn,
                "quantity":round(rest,3),"unit":unit,
                "precondition":"reserve held back",
                "effect":"remainder shared, shortfall "
                         "falls on unprotected groups"})
        conf=0.62+0.08*(1 if interval else 0)+\
            0.05*(1 if prot else 0)-depth_penalty
        cands.append(_cand(
            ["buffer_store","priority_allocate"]
            if prot else ["buffer_store"],steps,computed,
            "derived",min(0.78,conf),slots,
            [] if interval else
            [{"slot":"refill_interval",
              "assumed":"proportional reserve"}],
            list(unknowns),
            [{"effect_on":gn,"direction":"continuity",
              "magnitude_hours":round(endurance,2)}],
            [{"effect_on":gn,
              "direction":"unprotected shortfall first"}],
            concepts=[ent,gn],
            new_elements=["protected reserve"]
            if prot else ["buffered release"]))
    # B: sequence / stagger groups (derived when rate binds)
    if groups and groups["value"]>=2 and rate_h:
        half=int(groups["value"]//2)
        peak=rate_h*max(half,groups["value"]-half)
        cands.append(_cand(["sequence_parallel"],
            [{"move":"sequence_parallel","actor":gn,
              "object":ent,
              "quantity":round(peak,4),
              "unit":unit+"/hour peak",
              "precondition":"groups can be split",
              "effect":"peak draw cut, stock lasts "
                       "longer per phase"}],
            [{"name":"peak_rate_staggered",
              "value":round(peak,4),"unit":unit+"/hour",
              "inputs":[round(rate_h,4),
                        max(half,groups["value"]-half)]},
             {"name":"peak_rate_unstaggered",
              "value":round(total_rate,4),
              "unit":unit+"/hour",
              "inputs":[round(rate_h,4),
                        groups["value"]]}],
            "derived",0.6,slots,
            [{"slot":"group_independence",
              "assumed":"groups can run in phases"}],
            list(unknowns),
            [{"effect_on":"peak_rate",
              "direction":"down",
              "magnitude":round(total_rate-peak,4)}],
            [{"effect_on":gn,
              "direction":"later phase waits"}],
            concepts=[gn,ent],
            new_elements=["phase split"]))
    # C: feedback threshold trigger (derived)
    if same_unit and total_rate:
        lead=(interval/2 if interval else
              stock["value"]/total_rate/4)
        trigger=min(stock["value"],
                    (prot_rate or total_rate)*lead)
        cands.append(_cand(["feedback_threshold"],
            [{"move":"feedback_threshold","actor":ent,
              "object":gn,"quantity":round(trigger,3),
              "unit":unit,
              "precondition":"stock level observable",
              "effect":"crossing trigger switches to "
                       "protected-only release"}],
            [{"name":"trigger_level",
              "value":round(trigger,3),"unit":unit,
              "inputs":[round(prot_rate or total_rate,4),
                        round(lead,3)]}],
            "derived",0.58,slots,
            [{"slot":"level_observable",
              "assumed":"stock level can be read"}],
            list(unknowns),
            [{"effect_on":gn,
              "direction":"early warning"}],
            [{"effect_on":ent,
              "direction":"needs level reading"}],
            concepts=[ent,gn],
            new_elements=["trigger level"]))
    # D: inversion of flow direction (speculative)
    ents=slots["entities"]
    if len(ents)>=2 and slots["constraints"]:
        cands.append(_cand(["invert_assumption"],
            [{"move":"invert_assumption","actor":ents[1],
              "object":ents[0],
              "precondition":"direction can reverse",
              "effect":"receiver initiates instead of "
                       "supplier pushing"}],
            [],"speculative",0.42,slots,
            [{"slot":"reversible_direction",
              "assumed":"flow can be receiver-led"}],
            list(unknowns)+[{"slot":"reversal_cost"}],
            [{"effect_on":ents[0],
              "direction":"demand-led timing"}],
            [{"effect_on":ents[1],
              "direction":"coordination load moves"}],
            concepts=ents[:2],
            new_elements=["reversed initiation"]))
    # E: relax one stated constraint (speculative, labelled)
    if slots["constraints"] and ents:
        c=slots["constraints"][0]
        cands.append(_cand(["relax_constraint"],
            [{"move":"relax_constraint","actor":ents[0],
              "object":c,
              "precondition":"constraint is negotiable",
              "effect":"mechanism space widens; cost of "
                       "relaxing is the unknown"}],
            [],"speculative",0.38,slots,
            [{"slot":"constraint_negotiable",
              "assumed":c}],
            list(unknowns)+[{"slot":"relaxation_cost",
                             "constraint":c}],
            [{"effect_on":ents[0],
              "direction":"more feasible options"}],
            [{"effect_on":"constraint",
              "direction":"stated wall not held"}],
            concepts=[ents[0]],
            new_elements=["relaxed wall variant"]))
    # F: pool same-unit stated quantities (derived)
    by_unit={}
    for q in slots["quantities"]:
        if q["unit"] and q["noun"]:
            by_unit.setdefault(q["unit"],[]).append(q)
    for u,qs in by_unit.items():
        nouns={q["noun"] for q in qs}
        if len(qs)>=2 and len(nouns)>=2:
            pooled=sum(q["value"] for q in qs)
            cands.append(_cand(["combine_pool"],
                [{"move":"combine_pool",
                  "actor":"+ ".join(sorted(nouns)),
                  "object":gn if groups else ents[0]
                  if ents else u,
                  "quantity":round(pooled,3),"unit":u,
                  "precondition":"same-unit stocks are "
                                 "interchangeable",
                  "effect":"one pooled stock, no group "
                           "starves beside a full neighbour"}],
                [{"name":"pooled_total",
                  "value":round(pooled,3),"unit":u,
                  "inputs":[q["value"] for q in qs]}],
                "derived",0.56,slots,
                [{"slot":"interchangeable",
                  "assumed":"same-unit stocks substitute"}],
                list(unknowns),
                [{"effect_on":u,"direction":"pooled"}],
                [{"effect_on":"ownership",
                  "direction":"boundaries blur"}],
                concepts=sorted(nouns),
                new_elements=["pooled stock"]))
            break
    # G: transfer a retrieved relation (stored/book tier)
    for a in associations or []:
        rel=a.get("relation") or ""
        m=re.search(r"([a-z][a-z-]*) --([a-z-]+)--> "
                    r"([a-z][a-z-]*)",rel)
        if m and ents:
            tier=("book" if rel.startswith("book:")
                  else "stored")
            cands.append(_cand(["transfer_principle"],
                [{"move":"transfer_principle",
                  "actor":m.group(1),"object":ents[0],
                  "relation":m.group(2),
                  "target_relation":m.group(3),
                  "precondition":"relation shape holds "
                                 "in task domain",
                  "effect":"borrowed structure, untested "
                           "here"}],
                [],tier,round(min(0.55,float(
                    a.get("confidence") or 0.4)),3),slots,
                [{"slot":"transfer_validity",
                  "assumed":rel}],
                list(unknowns),
                [{"effect_on":ents[0],
                  "direction":"new structure to test"}],
                [{"effect_on":"validity",
                  "direction":"association is not proof"}],
                support=a.get("memory_ids") or [],
                concepts=[m.group(1),ents[0]],
                new_elements=["transferred relation"]))
            break
    # H: stock + protected/demand/groups, no stated rate.
    # Qualitative-quantitative mix: the mechanism steps are
    # grounded in stated entities/constraints (reserve first,
    # ration remainder, level trigger), the missing rate is
    # named as an unknown -- speculative-tier emit instead of
    # abstaining when the structure binds. No number is
    # invented: reserve is a stated-proportion share only.
    grounded_speculative=False
    if stock and not rate and (prot or slots["demand"]
                               or groups):
        steps=[{"move":"buffer_store","actor":ent,
            "object":gn,"quantity":stock["value"],
            "unit":unit,"precondition":"stock stated",
            "effect":"decouples supply from use timing"}]
        computed=[{"name":"stock","value":stock["value"],
            "unit":unit,"inputs":[stock["value"]]}]
        if prot and groups and groups["value"]>0:
            share=stock["value"]*prot["value"]/groups["value"]
            computed.append({"name":"protected_share",
                "value":round(share,3),"unit":unit,
                "inputs":[stock["value"],prot["value"],
                          groups["value"]]})
            steps.append({"move":"priority_allocate",
                "actor":ent,"object":prot["noun"],
                "quantity":round(share,3),"unit":unit,
                "precondition":"protected subset stated; "
                               "share is proportional, "
                               "rate unstated",
                "effect":"protected groups served first"})
            rest=max(0.0,stock["value"]-share)
            computed.append({"name":"unprotected_budget",
                "value":round(rest,3),"unit":unit,
                "inputs":[stock["value"],round(share,3)]})
            steps.append({"move":"ration_remainder",
                "actor":ent,"object":gn,
                "quantity":round(rest,3),"unit":unit,
                "precondition":"reserve held back",
                "effect":"remainder divided by expected "
                         "demand each period; shortfall "
                         "falls on unprotected groups"})
        steps.append({"move":"feedback_threshold",
            "actor":ent,"object":gn,
            "quantity":round(stock["value"]/4.0,3),
            "unit":unit,
            "precondition":"stock level observable",
            "effect":"crossing quarter level switches to "
                     "protected-only release and refill call"})
        unk=list(unknowns)+[{"slot":"rate_per_group",
            "noun":gn},{"slot":"demand_rate"}]
        unknowns=unk
        cands.append(_cand(
            ["buffer_store","priority_allocate",
             "feedback_threshold"] if prot else
            ["buffer_store","feedback_threshold"],
            steps,computed,"speculative",0.48,slots,
            [{"slot":"proportional_reserve",
              "assumed":"protected share proportional to "
                        "group count until a rate is "
                        "measured"}],unk,
            [{"effect_on":gn,"direction":"continuity"}],
            [{"effect_on":gn,
              "direction":"offer level must adapt as "
                          "demand is observed"}],
            concepts=[ent,gn],
            new_elements=["protected reserve",
                          "level trigger"]))
        grounded_speculative=True
    # unaccounted-quantity guard: every stated numeral must
    # be used by a slot or explicitly listed unused. An
    # unused same-unit quantity can bear on the arithmetic,
    # so it is named in unknowns and caps confidence.
    _used=[]
    for _sl in (stock,rate,groups,prot,slots["demand"]):
        if _sl: _used.append(float(_sl["value"]))
    if interval:
        _used += [interval,interval/24.0,interval/168.0]
    unaccounted=[]
    for q in slots["quantities"]:
        v=float(q["value"])
        if any(abs(v-u)<1e-9 for u in _used):
            _used.remove(next(u for u in _used
                              if abs(v-u)<1e-9))
        elif q.get("unit") in ("hour","day","week",
                               "minute","second"):
            continue
        else:
            unaccounted.append({"value":v,
                "unit":q.get("unit",""),
                "noun":q.get("noun",""),
                "reason":"not bound to a composition slot"})
    if unaccounted:
        unknowns=unknowns+[{"slot":"unaccounted_quantity",
            "quantities":unaccounted}]
    # diversity: one candidate per move signature
    seen=set(); diverse=[]
    for c in sorted(cands,key=lambda x:-x["confidence"]):
        if c["_sig"] in seen: continue
        seen.add(c["_sig"]); diverse.append(c)
    for c in diverse: c.pop("_sig",None)
    if infeasible:
        return {"status":"low_confidence","text":"",
            "confidence":0.35,"provenance_tier":"derived",
            "reason":"stated arithmetic is infeasible: "+
                "; ".join(f"{k}={v}" for k,v in
                          infeasible.items()),
            "missing":"stock or interval change closing "+
                f"the {infeasible['shortfall']} "
                f"{infeasible['unit']} shortfall",
            "curiosity":"","slots":slots,
            "infeasibility":infeasible,
            "mechanism_candidates":diverse,
            "unknowns":unknowns,
            "unaccounted_quantities":unaccounted}
    derived=[c for c in diverse
             if c["provenance_tier"]=="derived"]
    if prot and not stock:
        # a protected subset with no stated stock cannot be
        # shown satisfiable; sequencing arithmetic alone
        # must not headline as solving the protection wall
        derived=[]
    if not derived and grounded_speculative and diverse:
        top=diverse[0]
        bits=[]
        for st in top["steps"]:
            bit=f"{st['move']}: {st['actor']} -> {st['object']}"
            if st.get("quantity") is not None:
                bit+=f" [{_fmt(st['quantity'])} {st.get('unit','')}]"
            bits.append(bit)
        calc="; ".join(
            f"{q['name']}={_fmt(q['value'])} {q['unit']}"
            for q in top["quantities_computed"])
        text=("; ".join(bits)+". Computed: "+calc+
              ". Speculative-tier composition from stated "
              "stock/protected slots; the unstated rate is "
              "named in unknowns, not invented. Agent "
              "verbalises.")
        return {"status":"done","text":text,
            "confidence":top["confidence"],
            "provenance_tier":"speculative","reason":"",
            "missing":"","curiosity":"","slots":slots,
            "mechanism_candidates":diverse,
            "unknowns":unknowns,
            "unaccounted_quantities":unaccounted,
            "composition":{"moves":top["moves"],
                "quantities_computed":
                    top["quantities_computed"],
                "candidate_count":len(diverse),
                "derived_count":0}}
    if not derived:
        if diverse or unknowns:
            return {"status":"low_confidence","text":"",
                "confidence":0.4 if diverse else 0.32,
                "provenance_tier":"speculative"
                if diverse else "derived",
                "reason":"no composed mechanism closes "
                    "arithmetically from stated slots; "
                    "speculative candidates and unknowns "
                    "are named, not emitted as a mechanism",
                "missing":"; ".join(
                    u["slot"] for u in unknowns)
                    or "a checkable quantity relation",
                "curiosity":"","slots":slots,
                "mechanism_candidates":diverse,
                "unknowns":unknowns}
        return None
    top=derived[0]
    # text: slot rendering of the top derived candidate;
    # structured mechanism_candidates are primary
    bits=[]
    for s in top["steps"]:
        bit=f"{s['move']}: {s['actor']} -> {s['object']}"
        if s.get("quantity") is not None:
            bit+=f" [{_fmt(s['quantity'])} {s.get('unit','')}]"
        bits.append(bit)
    calc="; ".join(
        f"{q['name']}={_fmt(q['value'])} {q['unit']}"
        for q in top["quantities_computed"])
    text=("; ".join(bits)+". Computed: "+calc+
          ". Derived by composition from stated slots, "
          "not a stored mechanism; agent verbalises.")
    return {"status":"done","text":text,
        "confidence":top["confidence"],
        "provenance_tier":"derived","reason":"",
        "missing":"","curiosity":"","slots":slots,
        "mechanism_candidates":diverse,
        "unknowns":unknowns,
        "unaccounted_quantities":unaccounted,
        "composition":{"moves":top["moves"],
            "quantities_computed":
                top["quantities_computed"],
            "candidate_count":len(diverse),
            "derived_count":len(derived)}}

def operator_candidates(task, root, words, associations,
                        weights=None):
    """Mechanism candidates from task structure alone.
    Each: operator, text, features, derived numbers, check,
    wall_check. Empty when no operator's preconditions hold
    in the stated task -- then abstention stays honest."""
    t=str(task or ""); low=t.lower()
    qs=_quantities(t)
    walls=[str(c) for c in (root.get("constraints") or [])
           if c!="none stated"]
    forbidden=[f for f in _FORBIDDEN_MEANS
               if re.search(r"\b(no|without|not|never)\b[^.]{0,24}\b"
                            +re.escape(f)+r"\b",low)]
    cands=[]
    def _sing(w):
        w=str(w)
        _irr={"children":"child","people":"person",
              "men":"man","women":"woman","feet":"foot",
              "teeth":"tooth"}
        if w in _irr: return _irr[w]
        if w=="wives": return "wife"
        if w.endswith("ves") and len(w)>4:
            return w[:-3]+"f"
        if w.endswith(("ss","us","is")) or w=="gas":
            return w
        if w.endswith(("sses","xes","zes","ches","shes")):
            return w[:-2]
        w=w.rstrip("s")
        return w[:-2]+"y" if w.endswith("ie") else w
    # task anchors: content nouns in stated order; an operator
    # text that never names the actor/setting is generic, so
    # missing anchors are woven in as the opening circumstance
    _frame={"imagine","give","concrete","mechanism","way","new",
            "small","without","describe","scene","one","reduce",
            "avoid","loss","waiting","regular","usual","deep",
            "wide","tall","high","long","thick","width","depth",
            "height","length","problem","plan","question","cannot",
            "lasts","need","needs","must","every","each","seen",
            "matters","counts","choose","choice","option",
            "options","trade","first","then","most"}
    _anchors=[w for w in dict.fromkeys(
        re.findall(r"[a-z][a-z-]{2,}",low))
        if w not in _frame and w not in _UNITS
        and (is_concept(w) or w in _CAP_WORDS)][:8]
    _verbish=_CAP_WORDS|{"sees","see","has","have","gets",
        "get","makes","make","runs","run","sells","sell",
        "needs","need","wants","want","uses","use","keeps",
        "keep","gives","give","takes","comes","come","goes"}
    def add(op,text,feats,derived,check):
        # anchor weaving: name the task's own actor/setting
        # nouns inside the sentence, never as a scaffold
        # prefix ("For the farmer, cart, holds in this
        # task:" was garble). Only noun anchors, at most
        # two, joined as a circumstance the mechanism
        # operates within.
        _tl0=text.lower()
        _missing=[a for a in _anchors
                  if a not in _verbish
                  and a.rstrip("s") not in _tl0][:3]
        _present=[a for a in _anchors if a not in _verbish
                  and a.rstrip("s") in _tl0]
        if _missing:  # anchor gate needs setting nouns named
            _who=" and the ".join(_missing)
            text=text.rstrip(".")+(f", worked around the "
                                   f"{_who} already there.")
        for _wall in walls:
            if _wall.strip().lower() in (
                    "empty","full","left","remaining",
                    "spare","free"):
                continue
            # function words do not name a wall: "only one
            # helper can" counted as named because the text
            # said "only 40 bun is exposed", so the helper
            # wall never got named and the anchor gate
            # abstained on a solved batch task
            _ww=[w for w in re.findall(r"[a-z]+|\d+",_wall)
                 if (len(w)>2 or w.isdigit()) and w not in (
                     "only","one","can","cannot","without",
                     "with","from","that","more","another",
                     "must","will","than","then","each")]
            if _ww and not any(w in text.lower() for w in _ww):
                text=text.rstrip(".")+f", inside {_wall}."
                break
        _tl=text.lower()
        bad=[f for f in forbidden
             if f in _tl and not re.search(
                 r"\b(no|without|not)\b[^.]{0,20}\b"
                 +re.escape(f)+r"\b",_tl)]
        # unaccounted-quantity guard: every stated numeral
        # must appear in the emit/check or derived values,
        # else it is listed unused; a rate/stock-unit
        # numeral unused is critical (tier-0 rejects it --
        # a done that silently ignores a stated flow, start
        # level or target is a false-done).
        _stated=[]
        for _nm in re.finditer(
                r"(\d+(?:\.\d+)?)\s*([a-z]+)?",_low_nc):
            _v=float(_nm.group(1)); _w=_nm.group(2) or ""
            if 1900<=_v<=2100 and _v==int(_v): continue
            _stated.append((_v,_w))
        _used=[float(x) for x in re.findall(
            r"\d+(?:\.\d+)?",text+" "+str(check or ""))]
        _used += [float(v) for v in (derived or {}).values()
                  if isinstance(v,(int,float))]
        _unused=[]
        for _v,_w in _stated:
            _hit=next((u for u in _used
                       if abs(u-_v)<1e-9),None)
            if _hit is not None: _used.remove(_hit)
            else: _unused.append({"value":_v,"noun":_w})
        _rate_units={_sing(_w) for _v,_w in _stated
                     if _w and re.search(
                         re.escape(str(int(_v)) if _v==int(_v)
                                   else str(_v))+
                         r"\s+"+re.escape(_w)+
                         r"\s+(?:per|a|an|every|each)\s+"
                         r"(?:hour|day|minute|second|week)",
                         _low_nc)}
        _crit=[u for u in _unused
               if _sing(u["noun"]) in _rate_units
               and _sing(u["noun"]) not in (
                   "hour","day","minute","second","week",
                   "month","time")]
        cands.append({"operator":op,"text":text,
                      "unaccounted_quantities":_unused,
                      "unaccounted_critical":_crit,
                      "features":feats,"derived":derived,
                      "check":check,
                      "wall_check":{"walls":walls,
                                    "violates":bad,
                                    "pass":not bad}})
    # 0. typed quantities + rate-schedule construction.
    # Research basis (research/loop99-28): means-ends
    # difference is a rate gap (Newell & Simon); unpacking
    # into cumulative checkpoints counters planning fallacy
    # (Buehler et al. 1994; Kruger & Evans 2004); slack is
    # reported once as a pooled end buffer, never smeared
    # into a slower rate (Goldratt critical chain); a
    # budget quantity (gas) can never be the work load of
    # a required-rate division (unit discipline).
    def _plur(w):
        _irr2={"child":"children","person":"people",
               "loaf":"loaves","man":"men","woman":"women",
               "foot":"feet","tooth":"teeth","wife":"wives",
               "loaf":"loaves"}
        if w in _irr2: return _irr2[w]
        if w.endswith(("s","x","z","ch","sh")): return w+"es"
        if len(w)>1 and w[-1]=="y" and w[-2] not in "aeiou":
            return w[:-1]+"ies"
        if w.endswith("f"): return w[:-1]+"ves"
        return w+"s"
    _low_nc=low.replace(",","")
    _rate_mentions=[]
    for _m in re.finditer(
            r"(\d+(?:\.\d+)?)\s+([a-z]+)(?:\s+of\s+([a-z]+))?"
            r"\s+(?:per|an|a|every|each)\s+(hour|day|minute|second|week)\b",
            _low_nc):
        _after=_low_nc[_m.end():_m.end()+48]
        _before=_low_nc[max(0,_m.start()-48):_m.start()]
        _mode=re.search(r"^[^.;]{0,24}?\b(?:while|when|"
                        r"during)\s+([a-z]+ing)\b",_after) \
            or re.search(r"\b(?:while|when|during)\s+"
                         r"([a-z]+ing)\b[^.]*$",_before) \
            or re.search(r"\b([a-z]+ing)\s+(?:uses|"
                         r"consumes|burns|takes|needs)\b"
                         r"[^.]*$",_before)
        _rate_mentions.append({
            "value":float(_m.group(1)),
            "unit":_sing(_m.group(2)),
            "resource":_sing(_m.group(3)) if _m.group(3)
                       else "",
            "per":_m.group(4),
            "mode":_mode.group(1) if _mode else "",
            "at":_m.start()})
    _mode_rates=[r for r in _rate_mentions if r["mode"]]
    # 0A. signed combined rates + conserved work (loop99-50).
    # Research basis: rates add, times do not; an outflow is a
    # negative rate, so fill time divides the remaining amount
    # by the NET rate, never by one flow alone; for a fixed job
    # agent x time is conserved, so duration scales inversely
    # with crew size. A single-flow reorder heuristic must
    # never headline when opposing flows and a duration ask
    # are stated -- that was a confident false-done.
    _net_rate_fires=False
    _OUT_V=("leak","leaks","leaking","lose","loses","losing",
            "drain","drains","draining","empty","empties",
            "outflow","escape","escapes","seep","seeps",
            "drip","drips","draw","draws","remove","removes",
            "consume","consumes","use","uses","using","spend",
            "spends","burn","burns","evaporate","evaporates",
            "vent","vents","overflow","overflows","spill",
            "spills","waste","wastes","out","leaving","leaves")
    _IN_V=("add","adds","adding","fill","fills","filling",
           "pour","pours","pouring","inflow","gain","gains",
           "supply","supplies","enter","enters","bring",
           "brings","pump","pumps","deliver","delivers",
           "produce","produces","make","makes","collect",
           "collects","receive","receives","admit","admits",
           "feed","feeds","return","returns","in","arrive",
           "arrives","refill","refills","top","tops")
    def _flow_sign(r):
        # governing verb lives in the rate's own clause:
        # searching across a comma/conjunction signed an
        # inflow by the next clause's leak verb (false
        # abstain) and vice versa (false done). Pre-clause
        # nearest verb wins; post-rate verbs count only
        # before any clause boundary and only when no
        # pre-clause verb governs.
        _pre=_low_nc[max(0,r["at"]-80):r["at"]]
        # commas are stripped in _low_nc, so conjunctions
        # are clause boundaries too
        _pre=re.split(r"[.;]|\band\b|\bwhile\b|\bbut\b",
                      _pre)[-1]
        if re.search(r"\b(?:let|lets|allow|allows)\s+in\b"
                     r"[^,;]*$",_pre):
            return (1,"let in")
        if re.search(r"\b(?:draw|draws|take|takes)\s+"
                     r"(?:off|out|away)\b[^,;]*$",_pre):
            return (-1,"draw off")
        _best=None
        for _v in _OUT_V+_IN_V:
            if _v in ("in","out"): continue
            for _m2 in re.finditer(r"\b"+_v+r"\b",_pre):
                _d=len(_pre)-_m2.end()
                if _best is None or _d<_best[0]:
                    _best=(_d,-1 if _v in _OUT_V else 1,_v)
        if _best:
            return (_best[1],_best[2])
        _post=_low_nc[r["at"]:r["at"]+64]
        _post=re.split(r"[,.;]|\band\b|\bwhile\b",
                       _post)[0]
        for _v in _OUT_V+_IN_V:
            if _v in ("in","out"): continue
            for _m2 in re.finditer(r"\b"+_v+r"\b",_post):
                _d=_m2.start()+8
                if _best is None or _d<_best[0]:
                    _best=(_d,-1 if _v in _OUT_V else 1,_v)
        return (_best[1],_best[2]) if _best else (0,"")
    def _flow_multiplier(r):
        # "three pipes each let in 40 per minute" /
        # "40 per minute each" with a stated group count:
        # the stated rate is per source, total multiplies.
        _pre=_low_nc[max(0,r["at"]-64):r["at"]]
        _pre=re.split(r"[.;]|\band\b|\bwhile\b|\bbut\b",
                      _pre)[-1]
        _numw={"one":1,"two":2,"three":3,"four":4,"five":5,
               "six":6,"seven":7,"eight":8,"nine":9,"ten":10}
        m=re.search(r"\b(\d+(?:\.\d+)?|"+"|".join(_numw)+
                    r")\s+(?:[a-z]+\s+){0,2}?each\b[^,;]*$",
                    _pre)
        if m:
            v=m.group(1)
            return float(_numw.get(v,v)) if v in _numw \
                else float(v)
        _post=_low_nc[r["at"]:r["at"]+48]
        if re.search(r"\bper\s+(?:hour|day|minute|second)"
                     r"\s+each\b",_post):
            m=re.search(r"\b(\d+(?:\.\d+)?|"+
                        "|".join(_numw)+
                        r")\s+[a-z]+\b",_pre)
            if m:
                v=m.group(1)
                return float(_numw.get(v,v)) if v in _numw \
                    else float(v)
        return 1.0
    _ask_dur=bool(re.search(
        r"\bhow (?:many|long)\b[^?]{0,40}?"
        r"\b(?:hours?|days?|minutes?|until|to fill|to empty|"
        r"take|last)\b|\bhow long\b",_low_nc))
    _signed=[]
    for _r in _rate_mentions:
        _sgn,_verb=_flow_sign(_r)
        if _sgn:
            _mult=_flow_multiplier(_r)
            _signed.append(dict(_r,sign=_sgn,verb=_verb,
                value=_r["value"]*_mult,
                stated_value=_r["value"],multiplier=_mult))
    if _signed and _ask_dur:
        from collections import defaultdict as _dd
        _groups=_dd(list)
        for _r in _signed:
            _groups[(_r["unit"],_r["per"])].append(_r)
        for (_unit,_per),_rs in _groups.items():
            _ins=[r for r in _rs if r["sign"]>0]
            _outs=[r for r in _rs if r["sign"]<0]
            if not (_ins and _outs) and len(_ins)<2 \
                    and not (_outs and re.search(
                        r"\bempty\b",_low_nc)):
                if len(_rs)<2 and not re.search(
                        r"\b(?:full|empty|fill)\b",_low_nc):
                    continue
            # capacity / target amount in same unit, not a rate
            _caps=[]
            for _cm in re.finditer(
                    r"(\d+(?:\.\d+)?)\s+"+re.escape(_unit)
                    +r"s?\b(?!\s+(?:per|a|an|every)\s+"
                    r"(?:hour|day|minute))",_low_nc):
                _ctx=_low_nc[max(0,_cm.start()-48):
                             _cm.end()+32]
                _caps.append((float(_cm.group(1)),_ctx,
                              _cm.start()))
            if not _caps:
                continue
            _cap=max(_caps,key=lambda c:c[0])
            # explicit target beats max-capacity guess
            for _v,_ctx,_at in _caps:
                if re.search(r"\b(?:target|reach|reaches|"
                             r"get to|rise to|fill to|"
                             r"full at|level of)\b",_ctx):
                    _cap=(_v,_ctx,_at); break
            _start=None
            for _v,_ctx,_at in _caps:
                if _v==_cap[0]: continue
                if re.search(r"\b(?:already|starting|starts|"
                             r"begins|beginning|initial|"
                             r"opening|now holds|currently|"
                             r"at present|contains|holds now|"
                             r"level is|stands at)\b",_ctx):
                    _start=_v
            if _start is None:
                _start=0.0 if re.search(
                    r"\bstarting empty\b|\bstarts empty\b|"
                    r"\bempty at (?:the )?start\b",_low_nc) \
                    else (_cap[0] if re.search(
                        r"\bstarting full\b|\bstarts full\b",
                        _low_nc) else 0.0)
            _inflow=sum(r["value"] for r in _ins)
            _outflow=sum(r["value"] for r in _outs)
            _net=_inflow-_outflow
            _unit_pl=_plur(_unit)
            _flows="; ".join(
                (f"{_fmt(r.get('multiplier',1))} sources x "
                 f"{_fmt(r.get('stated_value',r['value']))} "
                 f"{_unit_pl} per {_per} each = "
                 if r.get("multiplier",1)!=1 else "")+
                f"{_fmt(r['value'])} {_unit_pl} per {_per} "
                f"{'in' if r['sign']>0 else 'out'} "
                f"({r['verb']})" for r in _rs)
            _want_empty=bool(re.search(
                r"\buntil (?:it is |it's )?empty\b|"
                r"\bto empty\b|\bdrain\b[^?]{0,30}\bhow\b",
                _low_nc))
            if _want_empty and _net<0:
                _amt=_start if _start>0 else _cap[0]
                _dur=_amt/abs(_net)
                _txt=(f"The flows net against the level: "
                      f"{_flows}, a net loss of "
                      f"{_fmt(abs(_net))} {_unit_pl} per "
                      f"{_per}. Emptying {_fmt(_amt)} "
                      f"{_unit_pl} at that net rate takes "
                      f"{_fmt(_dur)} {_per}s.")
                _der={"net_rate":_net,"inflow":_inflow,
                      "outflow":_outflow,"capacity":_cap[0],
                      "start_level":_start,
                      "duration_"+_per+"s":_dur}
            elif not _want_empty and _net>0:
                _rem=_cap[0]-_start
                _dur=_rem/_net
                _txt=(f"Only the net flow moves the level: "
                      f"{_flows}, leaving a net gain of "
                      f"{_fmt(_net)} {_unit_pl} per {_per}. "
                      f"Filling from {_fmt(_start)} to "
                      f"{_fmt(_cap[0])} {_unit_pl}, the "
                      f"remaining {_fmt(_rem)} "
                      f"{_unit_pl} at that net rate takes "
                      f"{_fmt(_dur)} {_per}s.")
                _der={"net_rate":_net,"inflow":_inflow,
                      "outflow":_outflow,"capacity":_cap[0],
                      "start_level":_start,
                      "remaining":_rem,
                      "duration_"+_per+"s":_dur}
            elif not _want_empty and _net<=0 and _ins:
                _txt=(f"It never fills at these rates: "
                      f"{_flows}, so the net change is "
                      f"{_fmt(_net)} {_unit_pl} per {_per} "
                      f"and the level cannot climb toward "
                      f"{_fmt(_cap[0])} {_unit_pl} until an "
                      f"inflow beats the outflow.")
                _der={"net_rate":_net,"inflow":_inflow,
                      "outflow":_outflow,"capacity":_cap[0],
                      "feasible":0}
            else:
                continue
            add("net-combined-rate",_txt,
                {"has_quantity":1,"has_rate":1,
                 "net_rate":1,"asked_covered":1},
                _der,
                f"measure the level after one {_per}; it "
                f"should move by {_fmt(_net)} {_unit_pl}, "
                f"the signed sum, not by any single flow")
            _net_rate_fires=True
            break
    # conserved work: N agents x D time for the same job
    _AGENTS=("worker","mason","painter","person","people",
             "man","woman","machine","pump","crew member",
             "labourer","laborer","builder","carpenter",
             "plumber","electrician","helper","student",
             "volunteer","printer","oven","tap","pipe")
    _agent_counts=[]
    for _am in re.finditer(
            r"(\d+(?:\.\d+)?)\s+("+"|".join(
                a+"s?" for a in _AGENTS)+r")\b",_low_nc):
        _agent_counts.append((float(_am.group(1)),
                              _sing(_am.group(2)),
                              _am.start()))
    _dur_mentions=[(float(_dm.group(1)),_sing(_dm.group(2)),
                    _dm.start()) for _dm in re.finditer(
        r"(\d+(?:\.\d+)?)\s+(days?|hours?|weeks?)\b",_low_nc)
        if not re.search(r"\bper\s*$",
                         _low_nc[max(0,_dm.start()-8):
                                 _dm.start()])]
    if len(_agent_counts)>=1 and _dur_mentions and (
            _ask_dur or re.search(r"\bhow many\b",_low_nc)):
        _n1,_agent,_a1=_agent_counts[0]
        _d1,_tunit,_t1=_dur_mentions[0]
        _work=_n1*_d1
        _others=[c for c in _agent_counts[1:]
                 if c[1]==_agent]
        if _others and _ask_dur:
            _n2=_others[0][0]
            if _n2>0 and _n2!=_n1:
                _d2=_work/_n2
                add("conserved-work",
                    f"The job itself is {_fmt(_work)} "
                    f"{_agent}-{_tunit}s of work "
                    f"({_fmt(_n1)} {_plur(_agent)} for "
                    f"{_fmt(_d1)} {_tunit}s), and that total "
                    f"does not shrink when the crew changes. "
                    f"Split among {_fmt(_n2)} "
                    f"{_plur(_agent)} it takes {_fmt(_d2)} "
                    f"{_tunit}s at the same rate.",
                    {"has_quantity":1,"conserved_work":1,
                     "asked_covered":1},
                    {"agents_before":_n1,"duration_before":_d1,
                     "agents_after":_n2,
                     "total_work":_work,
                     "duration_"+_tunit+"s":_d2},
                    f"track finished work each {_tunit}; "
                    f"{_fmt(_n2)} {_plur(_agent)} should "
                    f"complete the same {_fmt(_work)} "
                    f"{_agent}-{_tunit}s in {_fmt(_d2)} "
                    f"{_tunit}s")
                _net_rate_fires=True
        elif len(_dur_mentions)>=2 and re.search(
                r"\bhow many\b",_low_nc):
            _d2=_dur_mentions[1][0]
            if _d2>0 and _d2!=_d1:
                _n2=_work/_d2
                add("conserved-work",
                    f"The job itself is {_fmt(_work)} "
                    f"{_agent}-{_tunit}s of work "
                    f"({_fmt(_n1)} {_plur(_agent)} for "
                    f"{_fmt(_d1)} {_tunit}s). To finish "
                    f"inside {_fmt(_d2)} {_tunit}s at the "
                    f"same rate needs {_fmt(_n2)} "
                    f"{_plur(_agent)}.",
                    {"has_quantity":1,"conserved_work":1,
                     "asked_covered":1},
                    {"agents_before":_n1,"duration_before":_d1,
                     "duration_after":_d2,
                     "total_work":_work,
                     "agents_needed":_n2},
                    f"count output per {_tunit}; "
                    f"{_fmt(_n2)} {_plur(_agent)} should "
                    f"cover {_fmt(_work)} "
                    f"{_agent}-{_tunit}s in {_fmt(_d2)} "
                    f"{_tunit}s")
                _net_rate_fires=True
    _budget=None
    _bm=(re.search(r"\b(?:only|just)\s+(\d+(?:\.\d+)?)\s+"
                   r"([a-z]+)(?:\s+of\s+([a-z]+))?",_low_nc)
         or re.search(r"\b(\d+(?:\.\d+)?)\s+([a-z]+)"
                      r"(?:\s+of\s+([a-z]+))?\s+"
                      r"(?:left|remaining)\b",_low_nc))
    if _bm:
        _budget={"value":float(_bm.group(1)),
                 "unit":_sing(_bm.group(2)),
                 "resource":_sing(_bm.group(3))
                             if _bm.group(3) else ""}
    _budget_units={_budget["unit"]} if _budget else set()
    _exact_mode=None
    _em=(re.search(r"\bexactly\s+(\d+(?:\.\d+)?)\s+hours?\s+"
                   r"(?:of|must be|be)\s+([a-z]+ing)\b",_low_nc)
         or re.search(r"\b(\d+(?:\.\d+)?)\s+hours?\s+of\s+"
                      r"([a-z]+ing)\b",_low_nc))
    if _em:
        _exact_mode={"hours":float(_em.group(1)),
                     "mode":_em.group(2)}
    _block_min=None
    _bl=re.search(r"\b(?:blocks?|stretches|runs?)\b[^.]{0,32}?"
                  r"at least\s+(\d+(?:\.\d+)?)\s+hours?",
                  _low_nc) or re.search(
                  r"\bat least\s+(\d+(?:\.\d+)?)\s+hours?\s+"
                  r"at a time\b",_low_nc)
    if _bl: _block_min=float(_bl.group(1))
    _win_h=None; _win_days=None; _hpd=None
    _wm=(re.search(r"\b(\d+(?:\.\d+)?)[- ]hour\s+shift\b",
                   _low_nc)
         or re.search(r"\b(?:in|within)\s+(\d+(?:\.\d+)?)\s+"
                      r"hours?\b",_low_nc))
    if _wm: _win_h=float(_wm.group(1))
    _dm=re.search(r"\b(?:in|within)\s+(\d+(?:\.\d+)?)\s+days?\b",
                  _low_nc)
    if _dm: _win_days=float(_dm.group(1))
    _hm=re.search(r"\b(\d+(?:\.\d+)?)\s+hours?\s+"
                  r"(?:a day|per day|each day)\b",_low_nc)
    if _hm: _hpd=float(_hm.group(1))
    if _win_h is None and _win_days and _hpd:
        _win_h=_win_days*_hpd
    _rs_fires=False
    # 0B. mode/budget block schedule: solve the allocation
    # exactly; infeasible with exact shortfall is a done
    # answer, never a relaxed wall.
    if len(_mode_rates)>=2 and _win_h:
        _r1,_r2=_mode_rates[0],_mode_rates[1]
        if _r1["unit"]==_r2["unit"] and _r1["per"]=="hour" \
                and _r2["per"]=="hour":
            _res=_r1["resource"] or _r2["resource"]
            _unit=_r1["unit"]
            _d1=_d2=None; _cap_note=""
            if _exact_mode and _exact_mode["mode"] in (
                    _r1["mode"],_r2["mode"]):
                if _exact_mode["mode"]==_r1["mode"]:
                    _d1=_exact_mode["hours"]
                    _d2=_win_h-_d1
                else:
                    _d2=_exact_mode["hours"]
                    _d1=_win_h-_d2
            elif _budget and _budget["unit"]==_unit \
                    and _r1["value"]!=_r2["value"]:
                _exp,_cheap=((_r1,_r2) if _r1["value"]>
                             _r2["value"] else (_r2,_r1))
                _base=_cheap["value"]*_win_h
                _dmax=(_budget["value"]-_base)/(
                    _exp["value"]-_cheap["value"])
                _dmax=max(0.0,min(_win_h,_dmax))
                if _exp is _r1:
                    _d1,_d2=_dmax,_win_h-_dmax
                else:
                    _d2,_d1=_dmax,_win_h-_dmax
                _cap_note=(f"the {_exp['mode']} time is "
                           f"capped by the budget itself at "
                           f"{_fmt(round(_dmax,2))} hours; ")
            if _d1 is not None and _d1>=0 and _d2>=0:
                _total_res=(_r1["value"]*_d1
                            +_r2["value"]*_d2)
                def _blocks(dur):
                    if dur<=0: return []
                    if not _block_min or dur<_block_min:
                        return [dur]
                    _n=max(1,int(dur//_block_min))
                    _base_sz=dur//_n
                    _sizes=[_base_sz]*_n
                    _sizes[0]+=dur-_base_sz*_n
                    return [s for s in _sizes if s>0]
                _b1,_b2=_blocks(_d1),_blocks(_d2)
                _seq=[]; _run=0.0
                for _i in range(max(len(_b1),len(_b2))):
                    if _i<len(_b1):
                        _run+=_r1["value"]*_b1[_i]
                        _seq.append(
                            f"{_r1['mode']} {_fmt(_b1[_i])} h "
                            f"({_fmt(round(_run,2))} {_plur(_unit)} "
                            f"used so far)")
                    if _i<len(_b2):
                        _run+=_r2["value"]*_b2[_i]
                        _seq.append(
                            f"{_r2['mode']} {_fmt(_b2[_i])} h "
                            f"({_fmt(round(_run,2))} {_plur(_unit)} "
                            f"used so far)")
                _res_phrase=(f" of {_res}" if _res else "")
                if _budget and _budget["unit"]==_unit:
                    if _total_res<=_budget["value"]+1e-9:
                        _verdict=(
                            f"total {_fmt(round(_total_res,2))} "
                            f"{_plur(_unit)}{_res_phrase} "
                            f"against the "
                            f"{_fmt(_budget['value'])} "
                            f"available, leaving "
                            f"{_fmt(round(_budget['value']-_total_res,2))} "
                            f"unused")
                    else:
                        _verdict=(
                            f"this cannot fit: the stated "
                            f"hours force at least "
                            f"{_fmt(round(_total_res,2))} "
                            f"{_plur(_unit)}{_res_phrase}, "
                            f"{_fmt(round(_total_res-_budget['value'],2))} "
                            f"more than the "
                            f"{_fmt(_budget['value'])} "
                            f"available, so one stated wall "
                            f"must change by that exact amount")
                else:
                    _verdict=(f"total "
                              f"{_fmt(round(_total_res,2))} "
                              f"{_plur(_unit)}{_res_phrase} "
                              f"over the shift")
                _block_note=""
                if _block_min:
                    _allb=_b1+_b2
                    _block_note=(
                        f" Every block is at least "
                        f"{_fmt(_block_min)} hours, as "
                        f"stated." if _allb and min(_allb)
                        >=_block_min-1e-9 else
                        f" A block shorter than "
                        f"{_fmt(_block_min)} hours is "
                        f"forced by the stated hours, so "
                        f"the block wall and the exact "
                        f"hours conflict.")
                add("rate-schedule",
                    f"Run the {_fmt(_win_h)}-hour window as "
                    f"a solved block schedule, not by feel: "
                    f"{_cap_note}"+"; then ".join(_seq[:8])
                    +f". That is {_fmt(_d1)} hours "
                    f"{_r1['mode']} at {_fmt(_r1['value'])} "
                    f"{_plur(_unit)} an hour and "
                    f"{_fmt(_d2)} hours {_r2['mode']} at "
                    f"{_fmt(_r2['value'])} an hour: "
                    f"{_verdict}.{_block_note}",
                    {"typed_quantities":1,"mode_rates":1,
                     "budget_checked":1 if _budget else 0,
                     "block_wall":1 if _block_min else 0,
                     "feasibility_checked":1,
                     "schedule_blocks":min(1,len(_seq)/4)},
                    {"window_hours":_win_h,
                     "mode1_hours":_d1,"mode2_hours":_d2,
                     "resource_total":round(_total_res,2),
                     "budget":(_budget["value"]
                               if _budget else 0),
                     "blocks":len(_seq)},
                    f"read the {_res or _unit} meter after "
                    f"the first block against the running "
                    f"total above; a higher reading means a "
                    f"stated rate is wrong, not that the "
                    f"schedule needs willpower")
                _rs_fires=True
    # 0A. required-rate construction: total work + window,
    # cumulative checkpoints, capacity utilisation/slack.
    _tw=re.search(
        r"\b(?:finish|make|complete|deliver|process|produce|"
        r"bake|print|pack|sew|build|prepare|clear|move|"
        r"stitch|bind|assemble)\s+(\d+(?:\.\d+)?)\s+([a-z]+)",
        _low_nc) or re.search(
        r"\b(\d+(?:\.\d+)?)\s+([a-z]+)\s+(?:in total|to "
        r"finish|to make|to complete)\b",_low_nc)
    if not _rs_fires and _tw and (_win_h or _win_days):
        _total_w=float(_tw.group(1))
        _work_unit=_sing(_tw.group(2))
        if _work_unit not in _budget_units and _total_w>0:
            _cap=None
            for _r in _rate_mentions:
                if not _r["mode"] and _r["per"]=="hour" \
                        and _r["unit"]==_work_unit:
                    _cap=_r["value"]; break
            _workers_m=re.search(
                r"\b(\d+)\s+(workers?|helpers?|machines?|"
                r"people)\b",_low_nc)
            _workers=(float(_workers_m.group(1))
                      if _workers_m else None)
            if _win_h:
                _req=_total_w/_win_h
                _rate_phrase=(f"{_fmt(round(_req,2))} "
                              f"{_plur(_work_unit)} an hour")
                if _win_days and _hpd:
                    _rate_phrase+=(
                        f" ({_fmt(round(_total_w/_win_days,2))} "
                        f"a day over {_fmt(_win_days)} days "
                        f"at {_fmt(_hpd)} hours a day)")
            else:
                _req=_total_w/_win_days
                _rate_phrase=(f"{_fmt(round(_req,2))} "
                              f"{_plur(_work_unit)} a day")
            if _win_days and _win_days<=6 and _win_days>=2:
                _cum=", ".join(
                    f"{_fmt(round(_total_w*_k/_win_days,2))} "
                    f"by day {_k}"
                    for _k in range(1,int(_win_days)+1))
            elif _win_h and _win_h>=4:
                _cum=", ".join(
                    f"{_fmt(round(_total_w*_k/4,2))} by hour "
                    f"{_fmt(round(_win_h*_k/4,2))}"
                    for _k in range(1,5))
            else:
                _cum=f"{_fmt(_total_w)} by the end"
            _verdict=""; _util=0.0; _slack=0.0
            if _cap and _win_h:
                _util=_req/_cap
                _slack=_win_h-_total_w/_cap
                if _util<=1.0:
                    _verdict=(
                        f" The stated capacity of "
                        f"{_fmt(_cap)} an hour covers it at "
                        f"{_fmt(round(_util*100))}% "
                        f"utilisation, leaving "
                        f"{_fmt(round(_slack,2))} hours of "
                        f"slack held as one buffer at the "
                        f"end, not spread into a slower pace.")
                else:
                    _verdict=(
                        f" This cannot fit as stated: the "
                        f"required {_fmt(round(_req,2))} an "
                        f"hour exceeds the stated capacity "
                        f"of {_fmt(_cap)} an hour, a "
                        f"shortfall of "
                        f"{_fmt(round(_total_w-_cap*_win_h,2))} "
                        f"{_plur(_work_unit)}; closing it "
                        f"takes "
                        f"{_fmt(round(-_slack,2))} extra hours "
                        f"at capacity or that much parallel "
                        f"capacity, by arithmetic, not effort.")
            _worker_note=""
            if _workers and _workers>1 and _win_h:
                _worker_note=(
                    f" Split across {_fmt(_workers)} in "
                    f"parallel that is "
                    f"{_fmt(round(_req/_workers,2))} an hour "
                    f"each.")
            add("rate-schedule",
                f"Construct the pace from the totals: "
                f"{_fmt(_total_w)} {_plur(_work_unit)} inside "
                f"the stated window means {_rate_phrase} must "
                f"be finished, unpacked as {_cum}."
                f"{_worker_note}{_verdict}",
                {"typed_quantities":1,"total_work":1,
                 "window":1,
                 "capacity_checked":1 if _cap else 0,
                 "checkpoints":1,
                 "workers":1 if _workers else 0},
                {"total_work":_total_w,
                 "window_hours":_win_h or 0,
                 "required_rate":round(_req,2),
                 "capacity_rate":_cap or 0,
                 "utilisation":round(_util,3),
                 "slack_hours":round(_slack,2)},
                f"count finished {_plur(_work_unit)} at the "
                f"first checkpoint against the cumulative "
                f"figure above; behind by more than the end "
                f"buffer means the deadline is already lost")
            _rs_fires=True
    # 1. batch-by-capacity: total Q, capacity C same unit
    by_unit={}
    for q in qs:
        # Group by stated unit, else by the counted noun:
        # "190 clay pots ... trolley holds 45 pots" has no
        # _UNITS unit, but both quantities count pots.
        _key=(q["unit"] or q["noun"]).rstrip("s")
        if _key: by_unit.setdefault(_key,[]).append(q)
    # loop99-40 applicability (STRIPS preconditions, Fikes
    # & Nilsson 1971): batch needs a movable stock and a
    # container capacity FOR that stock. Duration, money,
    # percent and length quantities are never loads, however
    # capacity-like a nearby verb looks ("route takes 12
    # minutes" split a deadline into loads, live defect).
    _NON_BATCH={"hour","minute","day","second","week",
                "rupee","rs","percent","km","metre","meter"}
    for unit,group in by_unit.items():
        if unit in _NON_BATCH:
            continue
        if len(group)>=2:
            total=max(group,key=lambda q:q["value"])
            caps=[q for q in group if q is not total
                  and 0<q["value"]<total["value"]]
            # Capacity must be stated AS capacity, locally:
            # a per-recipient demand ("each house needs
            # 100 litres") is not a container size. Live
            # defect 2026-12-27 split a 6000 L tanker into
            # 60 loads of the 100 L house demand. Require a
            # capacity word near the quantity and no
            # each/per demand marker around it; otherwise
            # no batch operator (honest abstention).
            def _is_capacity(q):
                _win=low[max(0,q["at"]-48):q["at"]+48]
                # demand markers precede the quantity
                # ("each house needs 100 litres") or follow
                # as "per"; an "each" later in the next
                # clause ("holds 40 bouquets, each trip...")
                # does not make capacity into demand.
                _pre=low[max(0,q["at"]-40):q["at"]]
                _post=low[q["at"]:q["at"]+28]
                if re.search(r"\b(each|every)\b[^.]*$",_pre):
                    return False
                # loop99-45: "28 riders per trip" is a
                # container capacity, not a demand rate;
                # the per-event check must precede the
                # generic per-demand rejection below, or
                # every per-trip capacity is discarded.
                if re.search(r"^\d+(?:\.\d+)?\s*\w+\s+"
                             r"per\s+(?:trip|load|journey|"
                             r"round|pack|box|strip|carton|"
                             r"crate|sack|bag)\b",_post):
                    return True
                if re.search(r"^\d+(?:\.\d+)?\s*\w+\s+per\b",
                             _post):
                    return False
                # a rate is not a container: "9 litres a
                # day" near "holds" is daily use, not
                # capacity (loop99-38 stated-quantity).
                if re.search(r"^\d+(?:\.\d+)?\s*(?:\w+\s+)?"
                             r"(?:a|per|every|each)\s+"
                             r"(?:day|hour|week|month|"
                             r"morning|night)\b",
                             low[q["at"]:q["at"]+40]):
                    return False
                # container affordance, not verb proximity:
                # takes/take/load(s) alone are duration or
                # noun syntax, not a container relation.
                if any(re.search(r"\b"+w+r"\b",_win)
                       for w in ("holds","hold","carries",
                                 "carry","fits","fit",
                                 "capacity","seats")):
                    return True
                if re.search(r"\bloads? of\s*$",_pre):
                    return True
                if re.search(r"^\d+(?:\.\d+)?\s*\w+\s+"
                             r"per\s+(?:trip|load|journey|"
                             r"round)\b",_post):
                    return True
                return False
            caps=[q for q in caps if _is_capacity(q)]
            if caps:
                cap=max(caps,key=lambda q:q["value"])
                trips=_math.ceil(total["value"]/cap["value"])
                last=total["value"]-cap["value"]*(trips-1)
                noun=total["noun"] if total["noun"] not in (
                    "",unit,unit+"s") else ""
                _perish=any(w in low for w in
                            ("ripe","ripening","spoil","melt",
                             "expire","perish","fresh"))
                _order=("sending the ripest portion first so "
                        "the last, smallest load carries the "
                        "least spoilage risk" if _perish else
                        "sending the first loads earliest so "
                        "the final load still has slack")
                _cont=re.search(r"\b([a-z]+)\s+(?:holds|carries|fits|takes)\b",low)
                _cont=_cont.group(1) if _cont else ""
                # loop99-45 remainder interpretation: the
                # asked difference is often the spare
                # capacity on the final load (empty seats)
                # or the leftover after buying whole packs,
                # not the trip count alone. Derived from
                # the same stated total/capacity; exact
                # division leaves zero spare and says so.
                _spare=trips*cap["value"]-total["value"]
                _spare_txt=(f"the final load leaves "
                    f"{_fmt(_spare)} {unit} places unfilled"
                    if _spare>0 else
                    "the final load is exactly full, with "
                    "no places unfilled")
                _aq_b=asked_quantity(t) or {}
                _asked_unit=(_aq_b.get("noun") or "")
                _unit_head=(f"{trips} {_asked_unit}s are "
                    f"needed: " if _asked_unit in
                    ("trip","load","journey","round",
                     "batch") else "")
                add("batch-by-capacity",
                    _unit_head+
                    f"split the {_fmt(total['value'])} {unit} "
                    f"{noun+' ' if noun else ''}into {trips} loads: {trips-1} full "
                    f"loads of {_fmt(cap['value'])} {unit} and a "
                    f"final load of {_fmt(last)} {unit}, so "
                    f"{_spare_txt}, "
                    f"{_order}; "
                    f"if a load slips, only {_fmt(cap['value'])} "
                    f"{unit} is exposed, not the whole "
                    f"{_fmt(total['value'])} {unit}"
                    +(f", each load sized to the {_cont}." if _cont else "."),
                    {"has_quantity":1,"has_capacity":1,"capacity_named":1,
                     "trips":min(1,trips/8)},
                    {"total":total["value"],"capacity":cap["value"],
                     "trips":trips,"final_load":last,
                     "spare_capacity":_spare},
                    f"count loads actually moved against {trips} "
                    f"planned; the final load should carry "
                    f"{_fmt(last)} {unit} with "
                    f"{_fmt(_spare)} places unfilled")
    # 1b. pack-of capacity (loop99-45): "tablets come in
    # strips of 15", "sold in boxes of 12" -- the capacity
    # quantity carries no counted noun, so grouping by
    # noun never sees it. The container noun is the asked
    # unit; the counted noun must be named in the same
    # clause as the container phrase, or no candidate
    # (a pack size floating beside an unrelated total is
    # not a capacity for that total).
    if not any(c["operator"]=="batch-by-capacity"
               for c in cands):
        for _pm in re.finditer(
                r"\b(packs?|strips?|boxes|cartons?|crates?|"
                r"sacks?|bags?|bottles?|tins?|jars?|trays?|"
                r"baskets?|bundles?|cases?)\s+of\s+"
                r"(\d+(?:\.\d+)?)\b",low):
            _cont_n=_sing(_pm.group(1))
            _capv=float(_pm.group(2))
            _clause=low[max(0,low.rfind(".",0,_pm.start())+1):
                        _pm.start()]
            _totals=[q for q in qs
                     if q["value"]>_capv and q["noun"]
                     and _sing(q["noun"]) in
                     [_sing(w) for w in
                      re.findall(r"[a-z]+",_clause)]]
            if not _totals:
                continue
            _tot=max(_totals,key=lambda q:q["value"])
            _unit=_sing(_tot["noun"])
            _packs=_math.ceil(_tot["value"]/_capv)
            _last=_tot["value"]-_capv*(_packs-1)
            _spare=_packs*_capv-_tot["value"]
            add("batch-by-capacity",
                f"Buy {_packs} {_cont_n}s of "
                f"{_fmt(_capv)} {_unit}s for the "
                f"{_fmt(_tot['value'])} {_unit}s needed: "
                f"{_packs-1} full {_cont_n}s cover "
                f"{_fmt(_capv*(_packs-1))}, the last "
                f"{_cont_n} supplies the remaining "
                f"{_fmt(_last)}, leaving {_fmt(_spare)} "
                f"{_unit}s spare once the need is met.",
                {"has_quantity":1,"has_capacity":1,
                 "capacity_named":1,
                 "trips":min(1,_packs/8)},
                {"total":_tot["value"],"capacity":_capv,
                 "trips":_packs,"final_load":_last,
                 "spare_capacity":_spare},
                f"count {_cont_n}s opened against {_packs} "
                f"planned; {_fmt(_spare)} {_unit}s should "
                f"remain after the need is met")
            break
    # 1c. places capacity (loop99-46): "bus has 36 seats,
    # 214 students must travel, how many trips, seats empty
    # on the last" -- capacity counts PLACES, demand counts
    # PEOPLE, so same-noun grouping never sees the pair and
    # the ask fell to a definition chain ("school is used
    # for learning", false done live). One person per place
    # is the stated affordance of a seat/berth/bed; the
    # operator fires only when trips/loads are asked (or
    # empty places on the last trip), never for a hall that
    # merely has seats beside a headcount.
    if not any(c["operator"]=="batch-by-capacity"
               for c in cands) and re.search(
            r"\bhow many (?:trips|loads|journeys|rounds)\b"
            r"|\b(?:seats|places|berths|beds) (?:are )?empty\b",
            low):
        _places={"seat","berth","bed","place","spot","bunk"}
        _people={"student","passenger","rider","person",
                 "child","visitor","guest","patient",
                 "worker","traveller","traveler","pupil"}
        # seat/student parse as units, berth/passenger as
        # nouns -- the counted thing is whichever is held
        _cap_q=[q for q in qs
                if _sing(q["unit"] or q["noun"]) in _places]
        _tot_q=[q for q in qs
                if _sing(q["unit"] or q["noun"]) in _people]
        if _cap_q and _tot_q:
            _capq=max(_cap_q,key=lambda q:q["value"])
            _totq=max(_tot_q,key=lambda q:q["value"])
            if 0<_capq["value"]<_totq["value"]:
                _trips=_math.ceil(
                    _totq["value"]/_capq["value"])
                _last=_totq["value"]-_capq["value"]*(
                    _trips-1)
                _spare=_trips*_capq["value"]-_totq["value"]
                _pn=_sing(_capq["unit"] or _capq["noun"])
                _dn=_sing(_totq["unit"] or _totq["noun"])
                add("batch-by-capacity",
                    f"{_trips} trips are needed: split the "
                    f"{_fmt(_totq['value'])} {_dn}s into "
                    f"{_trips} loads of at most "
                    f"{_fmt(_capq['value'])} {_dn}s, one "
                    f"per {_pn} -- {_trips-1} full loads "
                    f"and a final load of {_fmt(_last)} "
                    f"{_dn}s, leaving {_fmt(_spare)} "
                    f"{_pn}s empty on the last trip.",
                    {"has_quantity":1,"has_capacity":1,
                     "capacity_named":1,
                     "trips":min(1,_trips/8)},
                    {"total":_totq["value"],
                     "capacity":_capq["value"],
                     "trips":_trips,"final_load":_last,
                     "spare_capacity":_spare},
                    f"count {_dn}s boarding each trip "
                    f"against {_fmt(_capq['value'])} "
                    f"{_pn}s; the final trip should carry "
                    f"{_fmt(_last)} with {_fmt(_spare)} "
                    f"{_pn}s empty")
    # 2. split-by-category: total + >=2 named subgroups
    totals=[q for q in qs if q["value"]>=20]
    subs=[q for q in qs if 2<=q["value"]<20 or
          (totals and 2<=q["value"]<totals[0]["value"])]
    if totals and len(subs)>=2:
        total=totals[0]
        _cat={"emergency","refill","regular","urgent","new",
              "old","child","children","adult","appointment",
              "repeat","first","walk-in"}
        named=[q for q in subs if q["noun"] in _cat
               or q.get("adj") in _cat][:3]
        if len(named)>=2:
            rest=total["value"]-sum(q["value"] for q in named)
            lanes="; ".join(
                f"{_fmt(q['value'])} "
                f"{q.get('adj') if q.get('adj') in _cat else q['noun']}"
                f" get their own "
                f"fast lane that never queues behind the rest"
                for q in named)
            add("split-by-category",
                f"Stop running one queue for {_fmt(total['value'])}: "
                f"{lanes}; the remaining {_fmt(max(rest,0))} take "
                f"the slow lane in arrival order, so a surge in "
                f"one kind cannot starve the others.",
                {"has_quantity":1,"categories":len(named)/3},
                {"total":total["value"],
                 "subgroups":{q["noun"]:q["value"] for q in named},
                 "remainder":max(rest,0)},
                "time each lane separately; the fast lane's wait "
                "must fall while the slow lane's stays bounded")
    # 3. rate-and-reorder: quantity per period + consumption
    m=re.search(r"(\d+(?:\.\d+)?)\s+([a-z]+)(?:\s+of\s+[a-z]+)?"
                r"\s+(?:a|per|every)\s+(day|hour|week|morning)",
                low)
    _no_resupply=bool(re.search(
        r"\bno (?:second |more |extra )?(?:supply|money|"
        r"budget|delivery)\b",low) or re.search(
        r"\bno (?:more|second|extra)\b[^.]{0,40}?"
        r"\b(?:arrive|arrives|come|comes|delivery|"
        r"supply|refill)\b",low))
    if m and not _no_resupply and not _mode_rates and not _rs_fires and not _net_rate_fires and m.group(2) in ("cup","cups","litre","litres",
            "liter","liters","kg","packet","packets","bottle",
            "bottles","box","boxes","sack","sacks","item",
            "items","unit","units","piece","pieces"):
        rate=float(m.group(1)); unit=m.group(2); per=m.group(3)
        add("rate-and-reorder",
            f"Work from the rate, not from memory: at "
            f"{_fmt(rate)} {unit} per {per}, mark the level that "
            f"one {per} consumes and reorder/prepare the moment "
            f"stock crosses that mark, so the next {per} starts "
            f"covered instead of discovered empty.",
            {"has_quantity":1,"has_rate":1},
            {"rate":rate,"unit":unit,"per":per},
            f"count stock-outs per {per} before and after the "
            f"mark is used")
    # 3b. capacity-rotation: R identical resources, window W,
    #     D demand units each needing a turn of length p.
    #     Research basis (research/loop99-34): identical
    #     parallel machines P||Cmax; feasibility needs every
    #     counting bound -- average load and longest job
    #     (Graham 1966 list-scheduling bound) -- and, when
    #     turns are indivisible, whole slots per resource
    #     floor(W/p), because the energy bound D*p<=R*W
    #     assumes splitting (bin-packing volume bound L1,
    #     Martello & Toth 1990). Construction is list
    #     scheduling in rounds. Every derived number traces
    #     to a quantity with a bound role (resource, demand,
    #     window, turn); a number with no role vetoes its
    #     candidate. All four roles must bind or no candidate.
    _roster=_roster_candidate(t)
    _roster_fires=False
    _cap_fires=False
    _durs=[]
    for _dm in re.finditer(
            r"(\d+(?:\.\d+)?)\s*-?\s*(minutes?|hours?|mins?|hrs?)\b",
            low):
        _dv=float(_dm.group(1))*(60 if _dm.group(2).startswith(
            ("hour","hr")) else 1)
        _durs.append({"min":_dv,"at":_dm.start(),
                      "ctx":low[max(0,_dm.start()-64):
                                _dm.end()+64]})
    # classify by local syntax only: a wide context window
    # let the window duration borrow the turn's "each" and
    # vice versa (45-min workshop read as the turn)
    for _d in _durs:
        _pre=low[max(0,_d["at"]-44):_d["at"]]
        _post=low[_d["at"]:_d["at"]+56]
        _d["is_turn"]=bool(
            re.search(r"^\d+(?:\.\d+)?\s*-\s*(?:minute|hour)"
                      r"\s+(?:uninterrupted\s+)?(?:turn|slot)\b",
                      _post)
            or re.search(r"^\d+(?:\.\d+)?\s+(?:minutes?|hours?)"
                         r"\s+(?:each|per person|at a|on a|in a|"
                         r"in the|at the|on the)\b",_post)
            or re.search(r"\b(?:each|every)\b[^.]{0,36}?"
                         r"\b(?:need|needs|must|get|gets|have|"
                         r"require|requires)\b[^.]{0,24}$",_pre)
            or re.search(r"\bturn of\s*$",_pre))
        _d["is_win"]=bool(
            re.search(r"\b(?:lasts?|lasting|runs? for|over|"
                      r"within|during|available for)\s*$",_pre)
            or re.search(r"^\d+(?:\.\d+)?\s*-\s*(?:minute|"
                         r"hour)\s+(?:session|workshop|block|"
                         r"window|class|period)\b",_post)
            or re.search(r"\b(?:session|workshop|block|window|"
                         r"class)\b[^.]{0,24}$",_pre))
    _turns=[_d for _d in _durs if _d["is_turn"]
            and not _d["is_win"]]
    _wins=[_d for _d in _durs if _d["is_win"]
           and not _d["is_turn"]]
    _turn=_turns[0] if _turns else None
    _win=_wins[0] if _wins else None
    if _turn is not None and _win is None:
        _rest=[_d for _d in _durs if _d is not _turn]
        _win=_rest[0] if len(_rest)==1 else None
    _counts=[]
    for _cm in re.finditer(
            r"\b(\d+|"+"|".join(_NUMWORDS)+r")\s+([a-z][a-z-]{2,})"
            r"(?:\s+([a-z][a-z-]{2,}))?\b",
            low):
        _cv=float(_NUMWORDS[_cm.group(1)]) \
            if _cm.group(1) in _NUMWORDS else float(_cm.group(1))
        # "2 practice rooms": counted head noun is the plural
        # second word, not the modifier before it
        _head=_cm.group(2)
        if _cm.group(3) and _cm.group(3).endswith("s") \
                and not _cm.group(2).endswith("s") \
                and _cm.group(3) not in ("this","glass"):
            _head=_cm.group(3)
        _cn=_sing(_head)
        if _cn in ("minute","hour","day","rupee","percent") \
                or _cm.group(2) in ("minutes","hours","days"):
            continue
        _counts.append({"value":_cv,"noun":_cn,
                        "plural":_head,"at":_cm.start(),
                        "ctx":low[max(0,_cm.start()-48):
                                  _cm.end()+72]})
    _demand=None; _resource=None
    for _c in _counts:
        # demand cue must follow this count closely; a wide
        # window let the resource count borrow the demand's
        # "each need" from the next sentence
        _after=low[_c["at"]:_c["at"]+64]
        _before=low[max(0,_c["at"]-32):_c["at"]]
        if re.search(r"^\S+\s+\S+\s+(?:each|every)\b[^.]{0,32}?"
                     r"\b(need|needs|must|get|gets|have|"
                     r"require|requires)\b",_after) \
                or re.search(r"\b(?:each|every|all) of the\s*$",
                             _before):
            if _demand is None:
                _demand=_c
    if _demand is not None:
        _turn_nouns=set()
        if _turn is not None:
            _turn_nouns={_sing(_w) for _w in re.findall(
                r"\b(?:at|on)\s+(?:a|an|the)\s+([a-z]+)\b",
                _turn["ctx"])}
        _cands_r=[_c for _c in _counts
                  if _c["noun"]!=_demand["noun"]]
        _cands_r.sort(key=lambda _c:(
            0 if _c["noun"] in _turn_nouns else
            1 if re.search(r"\b(cannot be shared|not be shared|"
                           r"no sharing|each at|one at a time)\b",
                           _c["ctx"]) else 2, _c["at"]))
        if _cands_r and (_cands_r[0]["noun"] in _turn_nouns
                or re.search(r"\b(cannot be shared|not be shared|"
                             r"no sharing|share|shared|each at|"
                             r"one at a time|available|has|have|"
                             r"there are)\b",_cands_r[0]["ctx"])):
            _resource=_cands_r[0]
    if _turn is not None and _win is not None \
            and _demand is not None and _resource is not None \
            and not _roster:
        _R=int(_resource["value"]); _D=int(_demand["value"])
        _W=_win["min"]; _p=_turn["min"]
        _indiv=not re.search(
            r"\b(can be split|may be split|split into|"
            r"in two halves|in halves|split across|"
            r"broken into parts)\b",low)
        _setup_m=re.search(
            r"(\d+(?:\.\d+)?)\s*minutes?\s+(?:to\s+)?"
            r"(?:change|changeover|setup|set up|swap|clean)",
            low)
        _setup=float(_setup_m.group(1)) if _setup_m else 0.0
        _rn=_resource["plural"]; _dn=_demand["plural"]
        _energy_ok=_D*_p<=_R*_W
        if _indiv:
            _slots=int((_W+_setup)//(_p+_setup)) if _p>0 else 0
            _cap=_R*_slots
            _feasible=_D<=_cap
        else:
            _slots=None; _cap=None; _feasible=_energy_ok
        _rounds=-(-_D//_R) if _R else 0
        _makespan=_rounds*_p+max(0,_rounds-1)*_setup
        _derived={"resources":_R,"resource_noun":_rn,
                  "demand":_D,"demand_noun":_dn,
                  "window_min":_W,"turn_min":_p,
                  "slots_per_resource":_slots,
                  "capacity_turns":_cap,
                  "feasible":1 if _feasible else 0,
                  "rounds":_rounds,"makespan_min":_makespan,
                  "energy_ok":1 if _energy_ok else 0,
                  "indivisible":1 if _indiv else 0,
                  "asked_rule":"capacity_rotation"}
        if _feasible and _indiv:
            _per_round=[min(_R,_D-_k*_R)
                        for _k in range(_rounds)]
            _round_txt=", then ".join(
                f"{_n} {_dn if _n!=1 else _sing(_dn)}"
                for _n in _per_round)
            _slack=_cap-_D
            _text=(f"Yes: {_R} {_rn} over {_fmt(_W)} minutes "
                   f"hold {_slots} whole {_fmt(_p)}-minute "
                   f"turns each, {_cap} turns against {_D} "
                   f"{_dn}. Rotate in {_rounds} rounds "
                   f"({_round_txt}), finishing in "
                   f"{_fmt(_makespan)} of the {_fmt(_W)} "
                   f"minutes"
                   +(f" with {_slack} turn"
                     f"{'s' if _slack!=1 else ''} to spare."
                     if _slack else ", exactly full."))
            _check=(f"count finished turns per round; all "
                    f"{_D} {_dn} must complete inside "
                    f"{_fmt(_W)} minutes with no {_rn.rstrip('s')} "
                    f"double-booked")
        elif _feasible:
            _text=(f"Yes, because the turns may be split: "
                   f"{_D} {_dn} need {_fmt(_D*_p)} turn-minutes "
                   f"and {_R} {_rn} over {_fmt(_W)} minutes "
                   f"supply {_fmt(_R*_W)}, so the total fits "
                   f"with {_fmt(_R*_W-_D*_p)} minutes spare; "
                   f"split only the turns that straddle a "
                   f"round boundary and keep the rest whole.")
            _check=(f"sum the minutes each of the {_D} {_dn} "
                    f"actually gets; every one must reach "
                    f"{_fmt(_p)} inside the {_fmt(_W)} minutes")
        elif _p>_W:
            _text=(f"No: one {_fmt(_p)}-minute turn is longer "
                   f"than the whole {_fmt(_W)}-minute window, "
                   f"so not even one of the {_D} {_dn} can "
                   f"finish a turn on the {_R} {_rn} inside "
                   f"the stated walls.")
            _check=(f"the longest single turn against the "
                    f"{_fmt(_W)}-minute window decides it")
        elif _indiv and _energy_ok:
            _text=(f"No, and the gap is indivisibility: "
                   f"{_D} turns of {_fmt(_p)} minutes total "
                   f"{_fmt(_D*_p)} minutes against "
                   f"{_fmt(_R*_W)} supplied by {_R} {_rn} over "
                   f"{_fmt(_W)} minutes, so the total fits, but "
                   f"each {_rn.rstrip('s')} holds only {_slots} "
                   f"whole turn{'s' if _slots!=1 else ''} -- "
                   f"{_cap} whole turns for {_D} {_dn}, "
                   f"{_D-_cap} short inside the stated walls.")
            _check=(f"count whole {_fmt(_p)}-minute turns per "
                    f"{_rn.rstrip('s')} inside {_fmt(_W)} minutes; "
                    f"the slot count, not the minute total, "
                    f"decides it")
        else:
            _text=(f"No: {_D} {_dn} need {_fmt(_D*_p)} "
                   f"turn-minutes but {_R} {_rn} over "
                   f"{_fmt(_W)} minutes supply only "
                   f"{_fmt(_R*_W)}"
                   +(f", {_cap} whole turns against {_D} "
                     f"needed, {_D-_cap} short" if _indiv
                     else "")
                   +", inside the stated walls.")
            _check=(f"total turn-minutes needed against "
                    f"{_R} {_rn} times {_fmt(_W)} minutes "
                    f"decides it")
        add("capacity-rotation",_text,
            {"has_quantity":1,"capacity_roles":4,
             "feasible":1 if _feasible else 0},
            _derived,_check)
        _cap_fires=True
    # 3c. roster construction (loop99-36): exact
    # assignment or infeasibility certificate
    if _roster:
        _rbad=[f for f in forbidden
               if f in _roster["text"].lower()]
        cands.append({"operator":"roster-construction",
            "text":_roster["text"],
            "features":_roster["features"],
            "derived":_roster["derived"],
            "check":_roster["check"],
            "wall_check":{"walls":walls,"violates":_rbad,
                          "pass":not _rbad}})
        _roster_fires=True
    # 4. deadline sequencing: quantity + time window
    win=[q for q in qs if q["unit"] in ("hour","day","minute")]
    # role veto: a duration quantity is a window or a turn,
    # never a workload -- "90 minutes session" as load made
    # deadline/checkpoint garble capacity tasks (loop99-34)
    load=[q for q in qs if q["value"]>=10
          and q["unit"] not in ("hour","day","minute")
          and (q["unit"]!=""
               or (q["noun"] and _sing(q["noun"]) not in
                   ("student","family","house","patient",
                    "customer","people","person","worker")
                   and _sing(q["noun"]) not in _PEOPLE_ROLES))]
    load=[dict(q,unit=q["unit"] or q["noun"].rstrip("s"))
          for q in load]
    if win and load and not _rs_fires and not _mode_rates and not _cap_fires and not _roster_fires:
        w=win[0]; total=load[0]
        per=total["value"]/w["value"]
        # Sales vocabulary only when a selling context is
        # actually stated. Live defect 2026-12-27: a relief
        # camp rationing task headlined "cut price or change
        # channel" -- no buyers existed. Without selling
        # words the mechanism is plain rate sequencing
        # against checkpoints, composed from the numbers.
        _selling=bool(re.search(
            r"\b(sell|sells|selling|sale|price|buyer|buyers|"
            r"market|shop|stall|customers?|revenue)\b",low))
        if _selling:
            _dtext=(f"Price the window: {_fmt(total['value'])} "
            f"{total['unit']} inside {_fmt(w['value'])} "
            f"{w['unit']}s means {_fmt(round(per,1))} "
            f"{total['unit']} per {w['unit']} must move; front-"
            f"load the first third while energy and buyers are "
            f"fresh, and treat falling behind that rate as the "
            f"signal to cut price or change channel early, not "
            f"at the end.")
        else:
            _dtext=(f"Sequence against the window: "
            f"{_fmt(total['value'])} {total['unit']} inside "
            f"{_fmt(w['value'])} {w['unit']}s means "
            f"{_fmt(round(per,1))} {total['unit']} per "
            f"{w['unit']} must be cleared; check the cleared "
            f"amount at each {w['unit']} boundary against that "
            f"rate and pull the next portion forward the "
            f"moment a boundary is missed, while there is "
            f"still window left to recover in.")
        add("deadline-sequencing",_dtext,
            {"has_quantity":1,"has_deadline":1},
            {"total":total["value"],"window":w["value"],
             "required_rate":round(per,2)},
            f"measure moved {total['unit']} after each "
            f"{w['unit']} against {_fmt(round(per,1))}")
    # 5. externalise-memory: remember/recall + people/orders,
    #    especially when a digital means is forbidden
    if re.search(r"\b(remember|recall|forget|track|record)\b",low) \
            and re.search(r"\b(customer|regular|order|patient|"
                          r"student|member|client)s?\b",low):
        _whos=re.findall(r"\b(customers?|patients?|students?|"
                         r"members?|clients?|regulars?)\b",low)
        who=_whos[-1] if _whos else "people"
        what=re.search(r"\b(orders?|names?|visits?|choices?|"
                       r"preferences?)\b",low)
        what=what.group(1) if what else "details"
        wall=(" with no phone app involved" if "app" in forbidden
              else "")
        add("externalise-memory",
            f"Move the memory out of the head and onto a surface "
            f"the {who} themselves can see{wall}: one row per "
            f"regular {who.rstrip('s')}, one mark per visit in "
            f"the column of their usual {what.rstrip('s')}; the "
            f"next visit is read off the row in seconds, and a "
            f"changed {what.rstrip('s')} is crossed out and "
            f"re-marked in front of them, so the record stays "
            f"true without anyone memorising it.",
            {"memory_task":1,"people":1,
             "forbidden_digital":1 if forbidden else 0},
            {"who":who,"what":what},
            f"time how long recalling a regular's {what} takes "
            f"and count wrong-{what} mistakes for a week")
    # 6. token/claim: limited thing + people + waiting/queue
    if re.search(r"\b(queue|waiting|wait|turn|token|slot)s?\b",low) \
            and re.search(r"\b(patients?|customers?|students?|"
                          r"people|visitors?)\b",low):
        who=re.search(r"\b(patients?|customers?|students?|"
                      r"people|visitors?)\b",low).group(1)
        add("token-claim",
            f"Give each of the {who} a numbered physical token "
            f"on arrival and call numbers in order; the token "
            f"holds their place so nobody has to stand in line "
            f"to keep it, and a missing number is skipped once "
            f"and re-called at the end instead of blocking "
            f"everyone behind it.",
            {"queue_task":1,"people":1},
            {"who":who},
            "measure standing wait and disputes over order "
            "before and after tokens")
    # 7. counterfactual premise (imagination seed fidelity):
    #    "imagine if X could Y" / "what if X Y" -- the scene
    #    must keep the premise's own subject, act and setting,
    #    then follow one consequence chain from held material.
    pm=re.search(r"\bif\s+([a-z][a-z ]{2,40}?)\s+could\s+"
                 r"([a-z][a-z ]{2,40}?)(?:\.|,| at | in | on |$)",
                 low)
    if pm or re.search(r"\bimagine\b",low):
        if pm:
            subj=pm.group(1).strip(); act=pm.group(2).strip()
            setting=re.search(r"\b(?:at|in)\s+(?:the\s+|a\s+)?"
                              r"([a-z]+(?:\s+[a-z]+)?)\b",low)
            place=(setting.group(1) if setting else "")
            if place.split()[-1:] and place.split()[-1] in (
                    "night","morning","evening","day","dark"):
                place=""
            if not place:
                _sm=re.search(r"\b(?:a|the)\s+([a-z]+)\s+"
                              r"(?:would|where|when)\b",low)
                place=_sm.group(1) if _sm else ""
            assoc=[a["word"] for a in (associations or [])
                   if a["word"] not in subj.split()+act.split()][:3]
            tail=("; what changes first is "
                  +", ".join(assoc)) if assoc else ""
            add("counterfactual-premise",
                f"Keep the premise exact: {subj} {act}"
                +(f" at {place}" if place else "")
                +f". The first {subj.split()[-1]} to {act} "
                f"changes what the next one does, because each "
                f"answer is heard by the rest{tail}; by the end "
                f"of the night the {place or 'place'} holds a "
                f"shared account no single one of them had at "
                f"the start, and the morning shows it in what "
                f"they do differently.",
                {"imagination":1,"premise_parsed":1},
                {"subject":subj,"act":act,"setting":place},
                "the scene must still name the premise subject "
                "and act; a scene about something else fails")
    # 8. triage-by-severity: mixed urgency + people waiting,
    #    no stated subgroup counts (split-by-category owns
    #    those). Evidence: fast-track/streaming reviews --
    #    sorting by severity at entry, with re-checks,
    #    shortens waits without added capacity.
    if re.search(r"\b(urgent|emergency|serious|severe|critical)\b",low) \
            and re.search(r"\b(patients?|customers?|people|visitors?|cases?)\b",low) \
            and re.search(r"\b(wait|waiting|queue|line|arriv)",low):
        who=re.search(r"\b(patients?|customers?|people|visitors?|cases?)\b",low).group(1)
        add("triage-by-severity",
            f"Sort the {who} at the door by how much harm an "
            f"hour of waiting does, not by arrival: the urgent "
            f"few go straight through, the stable many wait in "
            f"a watched row that is re-checked at fixed "
            f"intervals so anyone worsening is pulled forward; "
            f"arrival order only breaks ties inside one band.",
            {"urgency_named":1,"people":1,"waiting":1},
            {"who":who},
            f"record wait by band for the {who}; the urgent "
            f"band's wait must fall and no stable case may "
            f"worsen unnoticed between re-checks")
    # 9. hedge-buffer: stated variability + a consumable.
    #    Buffer sized from the stated rate when present.
    if re.search(r"\b(unpredictable|varies|varying|sometimes|"
                 r"uncertain|irregular|may not|might not|"
                 r"runs out|running out|stock-out|shortage)\b",low) \
            and re.search(r"\b(stock|supply|milk|flour|rice|"
                          r"medicine|fuel|water|ingredients?|"
                          r"material|goods)\b",low):
        _thing=re.search(r"\b(stock|supply|milk|flour|rice|"
                         r"medicine|fuel|water|ingredients?|"
                         r"material|goods)\b",low).group(1)
        _rate=re.search(r"(\d+(?:\.\d+)?)\s+([a-z]+)\s+"
                        r"(?:a|per|every)\s+(day|hour|week)",low)
        _size=(f"one extra { _rate.group(3)}'s worth, about "
               f"{_fmt(float(_rate.group(1)))} {_rate.group(2)}, "
               if _rate else "one cycle's worth, ")
        add("hedge-buffer",
            f"Hold a rotating buffer of {_thing}: {_size}kept "
            f"apart from daily use and always spent oldest-"
            f"first, refilled the same day it is touched; a "
            f"late or short supply then costs a refill trip, "
            f"not a closed counter, and nothing in the buffer "
            f"ages unused.",
            {"variability_named":1,"consumable":1,
             "rate_stated":1 if _rate else 0},
            {"thing":_thing,
             **({"buffer_size":float(_rate.group(1)),
                 "buffer_unit":_rate.group(2),
                 "buffer_per":_rate.group(3)}
                if _rate else {})},
            f"count days the {_thing} ran out and days buffer "
            f"stock expired unused; both must stay near zero")
    # 10. pre-commit: bookings + no-show/cancellation loss.
    #     A small stake converts a vague intention into a
    #     decision; sized from stated price when present.
    if re.search(r"\b(no-show|no show|does not come|don't come|"
                 r"cancel|cancellations?|bookings?|appointments?|"
                 r"reservations?)\b",low) \
            and re.search(r"\b(loss|lose|losing|empty|wasted|"
                          r"waste|idle|turn away)\b",low):
        _price=re.search(r"(\d+(?:\.\d+)?)\s*(?:rupees?|rs\b)",low)
        _stake=(f"about {_fmt(round(float(_price.group(1))/5))} "
                f"rupees, a fifth of the "
                f"{_fmt(float(_price.group(1)))} rupees price, "
                if _price
                else "a small part of the price, ")
        add("pre-commit",
            f"Take {_stake}at booking and return it on arrival: "
            f"the stake makes a casual booking cost something "
            f"to abandon, so chairs and slots are held only by "
            f"customers who mean to come, and a cancelled slot "
            f"is released "
            f"early enough to offer to the waiting list instead "
            f"of standing empty.",
            {"booking":1,"loss_named":1,
             "price_stated":1 if _price else 0},
            {"stake":_stake.strip()},
            "count no-shows and empty slots before and after; "
            "bookings may dip slightly while filled slots rise")
    # 11. checkpoint-feedback: long stated window + a total;
    #     fixed checkpoints with a pre-agreed correction,
    #     instead of discovering drift at the deadline.
    if win and load and not _rs_fires and not _mode_rates and not _cap_fires and not _roster_fires and w["value"]>=4:
        _chk=max(1,int(w["value"]//4))
        add("checkpoint-feedback",
            f"Divide the {_fmt(w['value'])} {w['unit']}s into "
            f"{_chk}-{w['unit']} checkpoints: at each one, "
            f"compare what has actually moved against "
            f"{_fmt(round(per*_chk,1))} {total['unit']} expected "
            f"by then, and apply the correction decided in "
            f"advance for whichever constraint is binding, "
            f"while most of the window is still left to "
            f"recover in.",
            {"has_quantity":1,"has_deadline":1,"checkpoints":1},
            {"checkpoint_every":_chk,"unit":w["unit"]},
            f"at each checkpoint record moved vs expected; "
            f"drift caught at checkpoint one must not repeat "
            f"at checkpoint two")
    # 12. shared-resource rotation: N people share one
    #     rate-limited resource inside a window. Compute
    #     total work, hours needed vs available, rotate
    #     who starts so nobody is always last, charge by
    #     use. Fairness across cycles is the mechanism.
    _share=re.search(r"(\d+|"+ "|".join(_NUMWORDS) +r")\s+"
                     r"(farmers?|families|households?|shops?|"
                     r"students?|members?|people)\s+share",low)
    _rate_h=re.search(r"(\d+(?:\.\d+)?)\s+([a-z]+)\s+per\s+hour",low)
    _each=re.search(r"each[^.]{0,40}?(\d+(?:\.\d+)?)\s+([a-z]+)",low)
    _win_d=re.search(r"(\d+)[- ]day",low)
    _cap_h=re.search(r"(\d+(?:\.\d+)?)\s+hours? a day",low)
    if _share and _rate_h and _each:
        _n=float(_NUMWORDS.get(_share.group(1),
                 _share.group(1)) if not _share.group(1).isdigit()
                 else _share.group(1))
        _who=_share.group(2); _unit=_each.group(2)
        _total_work=_n*float(_each.group(1))
        _hours=_total_work/float(_rate_h.group(1))
        _avail=(float(_win_d.group(1))*float(_cap_h.group(1))
                if _win_d and _cap_h else 0)
        _fit=(f"against {_fmt(_avail)} hours available in the "
              f"{_win_d.group(1)}-day window, leaving "
              f"{_fmt(_avail-_hours)} hours of slack for "
              f"breakdowns" if _avail else
              "booked in fixed turns")
        add("shared-rotation",
            f"Do the arithmetic first: {_fmt(_n)} {_who} with "
            f"{_fmt(float(_each.group(1)))} {_unit} each is "
            f"{_fmt(_total_work)} {_unit}, and at "
            f"{_fmt(float(_rate_h.group(1)))} {_unit} per hour "
            f"that is {_fmt(round(_hours,1))} hours of running "
            f"{_fit}. Give each of the {_who} a booked turn of "
            f"{_fmt(round(float(_each.group(1))/float(_rate_h.group(1)),1))} "
            f"hours, rotate who starts each cycle so the same "
            f"person is not last twice, and split running cost "
            f"by hours actually used, not equally.",
            {"shared":1,"rate":1,"each_amount":1,
             "window":1 if _avail else 0},
            {"people":_n,"total_work":_total_work,
             "hours_needed":round(_hours,2),
             "hours_available":_avail},
            "log each turn's start, hours and cost share; "
            "every cycle must finish inside the window with a "
            "different starter")
    # 13. storage-vs-rate: stated storage against stated
    #     daily use. When storage < one day's use, reorder
    #     advice is physically false; scheduling by
    #     essential-first blocks is the mechanism.
    _store=re.search(r"(\d+|"+ "|".join(_NUMWORDS) +r")\s+"
                     r"(tanks?|containers?|drums?|bins?)\s+of\s+"
                     r"(\d+(?:\.\d+)?)\s+([a-z]+)",low)
    _use=re.search(r"(\d+(?:\.\d+)?)\s+([a-z]+)\s+a day",low)
    if _store and _use and _store.group(4).rstrip("s")==_use.group(2).rstrip("s"):
        _cnt=float(_NUMWORDS.get(_store.group(1),
                   _store.group(1)) if not _store.group(1).isdigit()
                   else _store.group(1))
        _cap_total=_cnt*float(_store.group(3))
        _daily=float(_use.group(1)); _unit=_use.group(2)
        _cover=round(100*_cap_total/_daily) if _daily else 0
        add("storage-vs-rate",
            f"Storage is the binding number: {_fmt(_cnt)} "
            f"{_store.group(2)} of {_fmt(float(_store.group(3)))} "
            f"{_unit} hold {_fmt(_cap_total)} {_unit}, only "
            f"about {_cover}% of the {_fmt(_daily)} {_unit} "
            f"used a day, so the day cannot be covered by "
            f"storing harder. Split use into timed blocks: "
            f"essential use first while storage is full, "
            f"deferrable use in the last block before refill, "
            f"and on a half-supply day cut the deferrable "
            f"block entirely before touching the essential one.",
            {"storage":1,"daily_use":1,"deficit":1
             if _cap_total<_daily else 0},
            {"storage_total":_cap_total,"daily_use":_daily,
             "cover_percent":_cover},
            f"record {_unit} left at the last block each day; "
            f"taps running dry before refill means the "
            f"deferrable block is still too large")
    # 14. flow-rate: a stated throughput (N per minute/hour)
    #     through a passage. Convert to per-second load and
    #     batch the release so the passage never takes the
    #     whole rate as one surge.
    _flow=re.search(r"(\d+(?:\.\d+)?)\s+([a-z]+)\s+per\s+"
                    r"(minute|hour)\b",low)
    if _flow and not _mode_rates and _flow.group(2) in ("people","person","items",
            "customers","students","visitors","vehicles",
            "packets","boxes","units","patients"):
        _n=float(_flow.group(1)); _who=_flow.group(2)
        _per=_flow.group(3)
        _sec=_n/60 if _per=="minute" else _n/3600
        _batch=max(2,round(_n/10))
        add("flow-rate",
            f"At {_fmt(_n)} {_who} per {_per} the passage must "
            f"clear about {_fmt(round(_sec,1))} {_who} every "
            f"second, so do not release them as one surge: "
            f"stage the {_who} in batches of about {_batch} "
            f"and release a batch every "
            f"{_fmt(round(60*_batch/_n,1)) if _per=='minute' else _fmt(round(3600*_batch/_n))} "
            f"seconds, keeping a clear lane for anyone moving "
            f"against the flow; the rate stays the same while "
            f"the crush at the narrow point disappears.",
            {"has_quantity":1,"has_rate":1,"flow":1},
            {"rate":_n,"per":_per,"per_second":round(_sec,2),
             "batch":_batch},
            f"count {_who} through per {_per} and measure the "
            f"densest point; throughput must hold while "
            f"density falls")
    # 15. demand-vs-supply: per-recipient demand times the
    #     recipient count exceeds the stated supply of the
    #     same unit. Serving first-come until empty is the
    #     implicit ration; the mechanism declares the
    #     shortage and rations explicitly: equal share per
    #     recipient, essential floor first, remainder by
    #     stated priority -- derived from the task's own
    #     numbers, never invented supply.
    # Claims shapes (round 23 generalisation; live misses:
    # "320 families need 4 litres each a day, next tanker
    # in 2 days" and "each student is promised 2 eggs
    # every morning for 5 mornings" both escaped the one
    # each-X-needs pattern, and periods were never
    # multiplied -- stock compared against one period's
    # flow, the stock-flow error). Parse the claim, its
    # period, and the stated window separately.
    _verbs=(r"needs?|wants?|uses?|requires?|takes?|costs?|"
            r"gets?|is promised|are promised|is given|"
            r"are given|receives?|drinks?|eats?")
    _dem=re.search(r"\b(?:each|every)\s+(?:of\s+(?:the\s+)?"
                   r"\d+\s+)?([a-z]+)\b[^.]{0,40}?"
                   r"\b(?:"+_verbs+r")\s+"
                   r"(\d+(?:\.\d+)?)\s+([a-z]+)",low) or \
        re.search(r"\b([a-z]+)\s+(?:"+_verbs+r")\s+"
                  r"(\d+(?:\.\d+)?)\s+([a-z]+)\s+each\b",low) or \
        re.search(r"\b(\d+(?:\.\d+)?)\s+([a-z]+)\s+per\s+"
                  r"([a-z]+)\b",low) or \
        re.search(r"\b(?:each|every)\s+([a-z]+)\s+"
                  r"(\d+(?:\.\d+)?)\s+([a-z]+)",low)
    if _dem and _dem.re.pattern.startswith(r"\b(\d"):
        _who=_dem.group(3); _per=float(_dem.group(1))
        _unit=_dem.group(2).rstrip("s")
    elif _dem:
        _who=_dem.group(1); _per=float(_dem.group(2))
        _unit=_dem.group(3).rstrip("s")
    if _dem and _sing(_who) in ("hour","day","minute",
            "week","morning","evening","night","second"):
        _dem=None  # a rate ("2 acres per hour"), not a claim
    if _dem:
        # period + window: "4 litres a day ... in 2 days",
        # "2 eggs every morning for 5 mornings". Only
        # multiply when both a per-period marker near the
        # claim and a matching window count are stated.
        _periods=1; _per_word=""
        _pm=re.search(r"\b(?:a|per|every|each)\s+"
                      r"(day|morning|evening|night|week|hour)\b",
                      low[_dem.start():_dem.end()+40])
        if _pm:
            _per_word=_pm.group(1)
            _wm=re.search(r"\b(?:for|in|over|next|last|"
                          r"coming)\b[^.]{0,30}?"
                          r"(\d+(?:\.\d+)?)\s+"
                          +_per_word+r"s?\b",low) or \
                re.search(r"\b(\d+(?:\.\d+)?)\s+"
                          +_per_word+r"s\b",low)
            if _wm and float(_wm.group(1))>=2:
                _periods=float(_wm.group(1))
        _recip=None; _supply=None
        def _plur_c(w):
            _irr={"child":"children","person":"people",
                  "man":"men","woman":"women"}
            if w in _irr: return _irr[w]
            if w.endswith("s"): return w
            return w[:-1]+"ies" if w.endswith("y") else w+"s"
        for q in qs:
            # recipient count may sit in adj ("140 families
            # needs": noun slot took the verb)
            _key=_sing(q["unit"] or q["noun"])
            if (_key==_sing(_who)
                    or _sing(q.get("adj") or "")==_sing(_who)) \
                    and q["value"]>=2:
                _recip=q["value"]
            if _sing(q["unit"] or q["noun"])==_sing(_unit) \
                    and q["value"]>_per:
                if _supply is None or q["value"]>_supply:
                    _supply=q["value"]
        if _recip and _supply:
            # Claims problem (O'Neill 1982): estate E,
            # claims c_i, allocation x_i<=c_i, sum x_i=E.
            # Homogeneous claims: equal share = proportional
            # = constrained equal awards; name the rule so
            # the choice is explicit, verify invariants.
            _need_total=_per*_recip*_periods
            if _supply<_need_total:
                _share=_supply/(_recip*_periods)
                _cover=round(100*_supply/_need_total)
                _short=_need_total-_supply
                _win_txt=(f" over {_fmt(_periods)} "
                          f"{_per_word}s" if _periods>1 else "")
                _per_txt=(f" per {_per_word}"
                          if _periods>1 else "")
                add("demand-vs-supply",
                    f"Demand outruns supply: {_fmt(_recip)} "
                    f"{_plur_c(_who)} at {_fmt(_per)} {_unit} each"
                    f"{_per_txt} need {_fmt(_need_total)} "
                    f"{_unit}{_win_txt}, but "
                    f"only {_fmt(_supply)} {_unit} exist -- "
                    f"{_cover}% cover, {_fmt(_short)} "
                    f"{_unit} short. Do not serve first-come "
                    f"until it runs dry: declare the shortage "
                    f"and ration an equal "
                    f"{_fmt(round(_share,2))} "
                    f"{_unit} to every {_sing(_who)}"
                    f"{_per_txt} first (equal fill rate for "
                    f"every claim), then spend any remainder "
                    f"only where the need is essential, so the "
                    f"shortfall is shared by rule instead of "
                    f"landing whole on whoever comes last. "
                    f"If partial shares are useless, that is "
                    f"{int(_supply//(_per*_periods))} full "
                    f"{_plur_c(_who)} "
                    f"and the rest must shrink, wait, or be "
                    f"renegotiated -- not silently promised.",
                    {"demand":1,"supply":1,"recipients":1,
                     "deficit":1,
                     "periods":1 if _periods>1 else 0},
                    {"recipients":_recip,"per_recipient":_per,
                     "periods":_periods,"per_word":_per_word,
                     "need_total":_need_total,
                     "supply":_supply,"shortfall":_short,
                     "cover_percent":_cover,
                     "share_each":round(_share,2),
                     "allocation_sum":round(
                         _share*_recip*_periods,2),
                     "rule":"equal-share"},
                    f"record {_unit} actually received per "
                    f"{_sing(_who)}; anyone at zero while "
                    f"another got more than "
                    f"{_fmt(round(_share,1))} means the ration "
                    f"leaked")
    # 16. multi-group claims: two or more recipient groups
    # with different per-head claims on one stated supply,
    # optionally with a stated priority. Homogeneous
    # equal-share (block 15) cannot see this shape; live
    # defect 2026-12-27 abstained on a fully determined
    # priority allocation. Claims theory (O'Neill 1982):
    # priority claims are paid first (lexicographic), the
    # remainder is shared at an equal fill rate; without a
    # stated priority every claim fills at the same rate.
    _groups=[]
    for _gm in re.finditer(
            r"\b(\d+(?:\.\d+)?)\s+([a-z]+)\b[^.;]{0,32}?"
            r"\b(?:needs?|requires?|uses?|gets?|receives?|"
            r"is promised|are promised|drinks?|eats?)\s+"
            r"(\d+(?:\.\d+)?)\s+([a-z]+)",low):
        _who_g=_gm.group(2)
        if _who_g in ("elderly","young","old","sick","ill",
                      "pregnant","disabled","newborn"):
            _nx=re.match(r"\s+([a-z]+)",low[_gm.end(2):])
            if _nx and _nx.group(1) not in (
                    "need","needs","require","requires",
                    "get","gets","receive","receives"):
                _who_g=_nx.group(1)
        _g={"count":float(_gm.group(1)),"who":_who_g,
            "per":float(_gm.group(3)),
            "unit":_gm.group(4).rstrip("s"),"at":_gm.start()}
        if _sing(_g["who"]) not in ("day","hour","morning",
                "evening","week","night") and _g["count"]>=2:
            _groups.append(_g)
    _units={g["unit"] for g in _groups}
    if len(_groups)>=2 and len(_units)==1:
        _unit=_groups[0]["unit"]
        _seen=set(); _uniq=[]
        for g in _groups:
            if _sing(g["who"]) not in _seen:
                _seen.add(_sing(g["who"])); _uniq.append(g)
        _groups=_uniq
        _per_word=""; _periods=1
        _pm=re.search(r"\b(?:a|per|every|each)\s+"
                      r"(day|morning|evening|night|week|hour)\b",
                      low)
        if _pm:
            _per_word=_pm.group(1)
            _wm=re.search(r"\b(?:for|in|over|next|last|"
                          r"coming)\b[^.]{0,30}?"
                          r"(\d+(?:\.\d+)?)\s+"
                          +_per_word+r"s?\b",low) or \
                re.search(r"\b(\d+(?:\.\d+)?)\s+"
                          +_per_word+r"s\b",low)
            if _wm and float(_wm.group(1))>=2:
                _periods=float(_wm.group(1))
        _supply=None
        for q in qs:
            if _sing(q["unit"] or q["noun"])==_sing(_unit) \
                    and all(abs(q["value"]-g["per"])>1e-9
                            for g in _groups):
                if _supply is None or q["value"]>_supply:
                    _supply=q["value"]
        _need_total=sum(g["count"]*g["per"] for g in _groups) \
            *_periods
        if _supply and _supply<_need_total and len(_groups)>=2:
            _prio=None
            for g in _groups:
                # priority binds to the group it grammatically
                # serves: "infants ... served first" or
                # "priority to infants". A bare "first" before
                # the NEXT group ("served first, 200 workers")
                # is the previous group's priority, not theirs
                # (live defect round 24: workers took the
                # elderly residents' priority and the elderly
                # got zero).
                if re.search(r"\b"+re.escape(g["who"])+
                        r"\b[^.;]{0,48}\b(?:served|given|fed|"
                        r"supplied|paid)\s+first\b",low) or \
                   re.search(r"\b"+re.escape(g["who"])+
                        r"\b[^.;]{0,32}\b(?:first|priority|"
                        r"before|ahead)\b",low) or \
                   re.search(r"\bpriority\b[^.;]{0,16}\b"
                        r"(?:to|for)\s+(?:the\s+)?"
                        +re.escape(g["who"])+r"\b",low):
                    _prio=g; break
            _alloc={}; _left=_supply
            if _prio:
                _pneed=_prio["count"]*_prio["per"]*_periods
                _pgive=min(_pneed,_left); _left-=_pgive
                _alloc[_prio["who"]]=round(
                    _pgive/(_prio["count"]*_periods),3)
                _rest=[g for g in _groups if g is not _prio]
                _rneed=sum(g["count"]*g["per"]
                           for g in _rest)*_periods
                _rate=(_left/_rneed) if _rneed else 0
                for g in _rest:
                    _alloc[g["who"]]=round(g["per"]*_rate,3)
            else:
                _rate=_supply/_need_total
                for g in _groups:
                    _alloc[g["who"]]=round(g["per"]*_rate,3)
            def _plur2(w):
                _irr={"child":"children","children":"children",
                      "person":"people","people":"people",
                      "man":"men","men":"men",
                      "woman":"women","women":"women"}
                if w in _irr: return _irr[w]
                if w.endswith("s"): return w
                return w[:-1]+"ies" if w.endswith("y") \
                    else w+"s"
            _claim_txt="; ".join(
                f"{_fmt(g['count'])} {_plur2(g['who'])} at "
                f"{_fmt(g['per'])} {_unit} each"
                for g in _groups)
            _alloc_txt="; ".join(
                f"{_plur2(g['who'])} get "
                f"{_fmt(_alloc[g['who']])} {_unit} each"
                for g in _groups)
            _win=(f" over {_fmt(_periods)} {_per_word}s"
                  if _periods>1 else "")
            _per_txt=(f" per {_per_word}" if _per_word else "")
            _rule=(f"{_plur2(_prio['who'])} are served "
                   f"first in full, as stated, and the "
                   f"remaining {_fmt(round(_left,1))} "
                   f"{_unit} is shared at one equal fill "
                   f"rate" if _prio else
                   "no priority is stated, so every claim "
                   "fills at the same rate rather than "
                   "first-come emptying the supply")
            add("multi-group-claims",
                f"The claims together outrun the supply: "
                f"{_claim_txt}{_per_txt} need "
                f"{_fmt(_need_total)} {_unit}{_win}, but "
                f"only {_fmt(_supply)} {_unit} exist. "
                f"Declare the shortage and allocate by "
                f"rule: {_rule} -- {_alloc_txt}{_per_txt}. "
                f"That spends the whole "
                f"{_fmt(_supply)} {_unit} with nobody "
                f"silently promised the full claim and "
                f"then given nothing.",
                {"groups":min(1,len(_groups)/3),
                 "supply":1,"deficit":1,
                 "priority":1 if _prio else 0,
                 "periods":1 if _periods>1 else 0},
                {"groups":[{**{k:g[k] for k in
                               ("count","who","per")},
                            "allocated_each":
                                _alloc[g["who"]]}
                           for g in _groups],
                 "unit":_unit,"periods":_periods,
                 "per_word":_per_word,
                 "need_total":_need_total,"supply":_supply,
                 "shortfall":round(_need_total-_supply,2),
                 "priority":(_prio["who"] if _prio else ""),
                 "allocation_sum":round(sum(
                     _alloc[g["who"]]*g["count"]*_periods
                     for g in _groups),2),
                 "rule":("priority-then-equal-fill"
                         if _prio else "equal-fill-rate")},
                f"record {_unit} actually received per "
                f"group{_per_txt}; a group below its "
                f"allocated share while another is above "
                f"means the allocation leaked")
    # 12. aperture-fit: stated object dimension(s) vs stated
    # opening dimension. Passability is a ratio judgement
    # (Warren & Whang 1987: critical aperture/body-width
    # ratio, rotation below it, no passage below the
    # narrowest horizontal dimension); for a rigid object
    # the maximal cross-section silhouette in the chosen
    # orientation must clear the opening. Live defect
    # 2026-12-27: 72 cm deep freezer vs 68 cm stair turn,
    # upright-only, abstained without naming the geometric
    # wall. This operator compares the task's own numbers,
    # names the binding pair and deficit/clearance, and
    # never relaxes a stated prohibition.
    _dim_unit={"mm":0.1,"cm":1.0,"m":100.0,"metre":100.0,
               "metres":100.0,"meter":100.0,"meters":100.0,
               "inch":2.54,"inches":2.54,"ft":30.48,
               "foot":30.48,"feet":30.48}
    _ap_words={"door","doorway","gate","opening","turn",
               "stair","stairs","stairwell","frame","passage",
               "corridor","hatch","window","gap","entrance",
               "arch","tunnel","lift","elevator","landing",
               "hallway","aisle","slot","mouth"}
    _dim_words={"wide","deep","tall","high","long","thick",
                "width","depth","height","length","across",
                "diameter"}
    _obj_dims=[]; _ap_dims=[]
    for _m in re.finditer(
            r"(\d+(?:\.\d+)?)\s*(mm|cm|metres?|meters?|m|"
            r"inches|inch|ft|feet|foot)\b\s*([a-z]+)?",low):
        _val=float(_m.group(1))*_dim_unit[_m.group(2)]
        if not (1<=_val<=2000):
            continue
        _after=_m.group(3) or ""
        _win=low[max(0,_m.start()-64):_m.start()]
        _clause=_win.rsplit(".",1)[-1].rsplit(";",1)[-1]
        _near_ap=[w for w in sorted(
                      _ap_words,
                      key=lambda w: max(
                          (m.start() for m in re.finditer(
                              r"\b"+w+r"\b",_clause)),
                          default=-1))
                  if re.search(r"\b"+w+r"\b",_clause)]
        _entry={"cm":round(_val,1),"after":_after,
                "ap":_near_ap[-1] if _near_ap else ""}
        if _near_ap and _after not in (
                "deep","long","thick"):
            _ap_dims.append(_entry)
        elif _after in _dim_words or not _near_ap:
            _obj_dims.append(_entry)
    if _obj_dims and _ap_dims:
        _ap=min(_ap_dims,key=lambda d:d["cm"])
        _upright=bool(re.search(
            r"\b(upright|vertical|standing)\b[^.]{0,40}"
            r"\b(only|must|keep|stay)\b|\b(cannot|can't|"
            r"must not|never)\b[^.]{0,30}\b(tip\w*|tilt\w*|lay|"
            r"lie|turn on|rotate)\b",low))
        # orientation set: upright-only keeps the stated
        # horizontal faces; free rotation may present the
        # smallest stated dimension to the opening
        _faces=sorted(d["cm"] for d in _obj_dims)
        _present=_faces[0]
        _ratio=round(_ap["cm"]/_present,3) if _present else 0
        _prohib=[]
        for _pm in re.finditer(
                r"\b(?:cannot|can't|must not|never|no|"
                r"forbids?|forbidden|not allowed)\b[^.;]{0,90}",
                low):
            _p=_pm.group(0).strip(" ,")
            if len(_p)>=88:
                _p=_p.rsplit(" ",1)[0]
            if len(_p)>8 and _p not in _prohib:
                _prohib.append(_p)
        _prohib=_prohib[:3]
        _obj_noun=""
        _on=re.search(r"\b(?:the|a|an|this|that)\s+"
                      r"(?:\d+(?:\.\d+)?\s*(?:kg|kilograms?)\s+)?"
                      r"(?:upright\s+|old\s+|new\s+|big\s+|"
                      r"large\s+|heavy\s+|glass\s+|wooden\s+|"
                      r"metal\s+|steel\s+|iron\s+)*"
                      r"([a-z]{3,})\b",low)
        if _on and _on.group(1) not in _ap_words:
            _obj_noun=_on.group(1)
        _ap_name=_ap["ap"] or "opening"
        _walls_txt=("; the stated limits stay untouched: "
                    +"; ".join(_prohib) if _prohib else "")
        if _present>_ap["cm"]:
            _deficit=round(_present-_ap["cm"],1)
            _text=(f"The geometry itself is the wall: the "
                   f"narrowest stated face of the "
                   f"{_obj_noun or 'object'} is "
                   f"{_fmt(_present)} cm"
                   +(" and it must stay upright, so no "
                     "smaller face can be presented"
                     if _upright else "")
                   +f", but the {_ap_name} gives only "
                   f"{_fmt(_ap['cm'])} cm -- "
                   f"{_fmt(_deficit)} cm short, ratio "
                   f"{_ratio}. No pushing, angle or order of "
                   f"moves changes a rigid cross-section "
                   f"larger than the opening it must clear, "
                   f"so this route cannot work as stated. "
                   f"What would have to change is exact: a "
                   f"route whose narrowest point is at least "
                   f"{_fmt(_present)} cm, or the "
                   f"{_obj_noun or 'object'} reduced below "
                   f"{_fmt(_ap['cm'])} cm on its narrowest "
                   f"face; measure any other route's "
                   f"narrowest point first and compare it "
                   f"against {_fmt(_present)} cm before "
                   f"moving anything{_walls_txt}.")
            _verdict="impossible-as-stated"
        elif _faces[-1]>_ap["cm"]:
            _clear=round(_ap["cm"]-_present,1)
            _text=(f"Orientation decides it: the widest "
                   f"stated face, {_fmt(_faces[-1])} cm, "
                   f"cannot clear the {_ap_name} at "
                   f"{_fmt(_ap['cm'])} cm, but the narrowest "
                   f"face, {_fmt(_present)} cm, clears it "
                   f"with {_fmt(_clear)} cm to spare (ratio "
                   f"{_ratio}). Present that narrow face to "
                   f"the {_ap_name} before entering and hold "
                   f"the orientation through the tight "
                   f"point; the unmeasured risk is the sweep "
                   f"while turning, so check the diagonal "
                   f"and the second dimension of the "
                   f"{_ap_name} before committing the "
                   f"{_obj_noun or 'object'}{_walls_txt}.")
            _verdict="orientation-dependent"
        else:
            _clear=round(_ap["cm"]-_faces[-1],1)
            _text=(f"It fits on the stated numbers: the "
                   f"widest stated face of the "
                   f"{_obj_noun or 'object'}, "
                   f"{_fmt(_faces[-1])} cm, clears the "
                   f"{_ap_name} at {_fmt(_ap['cm'])} cm with "
                   f"{_fmt(_clear)} cm to spare. Keep the "
                   f"widest face square to the {_ap_name} so "
                   f"the clearance is not spent on an angle, "
                   f"and re-measure the narrowest point of "
                   f"the whole route, not just the "
                   f"{_ap_name}, before moving"
                   f"{_walls_txt}.")
            _verdict="fits"
        add("aperture-fit",_text,
            {"object_dimension":1,"aperture_dimension":1,
             "prohibitions":min(1,len(_prohib)/2),
             "upright_only":1 if _upright else 0},
            {"object_faces_cm":_faces,
             "aperture_cm":_ap["cm"],"aperture":_ap_name,
             "presented_cm":_present,"ratio":_ratio,
             "deficit_cm":round(max(0.0,_present-_ap["cm"]),1),
             "clearance_cm":round(_ap["cm"]-_present,1),
             "verdict":_verdict},
            f"measure the {_ap_name} narrowest point and "
            f"the {_obj_noun or 'object'} narrowest face "
            f"with a tape; if either differs from "
            f"{_fmt(_ap['cm'])} cm / {_fmt(_present)} cm "
            f"the verdict must be recomputed")

    # 13. values-tradeoff: judgement under conflicting
    # criteria, decided only by what the task states.
    # Literature (round 26 research): elimination-by-
    # aspects / lexicographic (Tversky 1972) -- thresholds
    # eliminate, most important attribute decides, no
    # compensation across a failed aspect; satisficing
    # aspiration levels (Simon 1955); Pareto dominance;
    # MAUT weighted sum only with stated weights (Keeney
    # & Raiffa 1976 -- weights are the decider's, never
    # invented); protected/sacred values (Tetlock) only
    # when stated non-negotiable, never inferred from
    # topic; regret = the sacrifice named against each
    # loser (Loomes & Sugden 1982). No stated priority,
    # weights, dominance or threshold => no candidate:
    # counting criterion wins would invent equal weights.
    _crit_def={
        "cost":(-1,("cost","costs","price","priced")),
        "life":(1,("life","lifespan","lasts","durability",
                   "warranty")),
        "speed":(1,("speed",)),
        "duration":(-1,("duration","takes","delivery")),
        "reliability":(1,("reliability","reliable")),
        "safety":(1,("safety","safe")),
        "quality":(1,("quality",)),
        "weight":(-1,("weight","weighs")),
        "noise":(-1,("noise","loudness")),
        "capacity":(1,("capacity","holds","carries")),
        "range":(1,("range",)),
        "efficiency":(1,("efficiency",)),
        "comfort":(1,("comfort",)),
        "risk":(-1,("risk",)),
        "maintenance":(-1,("maintenance","upkeep")),
        "strength":(1,("strength",)),
        "battery":(1,("battery",)),
        "power":(1,("power",)),
    }
    _crit_syn={"price":"cost","lifespan":"life",
               "durability":"life","warranty":"life",
               "quietness":"noise","loudness":"noise",
               "upkeep":"maintenance","time":"duration",
               "schedule":"duration","fast":"speed"}
    for _cn in _crit_def: _crit_syn.setdefault(_cn,_cn)
    _comp_map={
        "cheaper":("cost",1),"more expensive":("cost",-1),
        "pricier":("cost",-1),"faster":("speed",1),
        "slower":("speed",-1),"safer":("safety",1),
        "less safe":("safety",-1),
        "more reliable":("reliability",1),
        "less reliable":("reliability",-1),
        "stronger":("strength",1),"weaker":("strength",-1),
        "lighter":("weight",1),"heavier":("weight",-1),
        "quieter":("noise",1),"louder":("noise",-1),
        "more efficient":("efficiency",1),
        "less efficient":("efficiency",-1),
        "riskier":("risk",-1),"more comfortable":("comfort",1),
        "longer lasting":("life",1),
        "longer-lasting":("life",1),
    }
    _opt_marks=[(m.start(),m.end(),m.group(1))
                for m in re.finditer(
                    r"\boption\s+([a-z0-9]+)\b",low)
                if m.group(1) not in (
                    "is","should","to","the","or",
                    "and","that","this","would","could")]
    _opt_names=[]
    for _s0,_e0,_nm in _opt_marks:
        # "one option is to..." / "which option should"
        # are discourse, not labels; treating is/should
        # as option names starved the unlabelled binding
        if _nm in ("is","should","to","the","or",
                   "and","that","this","would","could"):
            continue
        if _nm not in _opt_names: _opt_names.append(_nm)
    if len(_opt_names)>=2:
        _opts={}
        for _i,(_s0,_e0,_nm) in enumerate(_opt_marks):
            if _nm in _opts: continue
            _end=(_opt_marks[_i+1][0]
                  if _i+1<len(_opt_marks) else len(low))
            _seg=low[_e0:min(_end,_e0+260)]
            _vals={}; _ord={}
            for _cn,(_dir,_aliases) in _crit_def.items():
                for _al in _aliases:
                    _vm=re.search(r"\b"+_al+r"\b[^0-9.;]{0,14}"
                                  r"(\d+(?:\.\d+)?)(?![\d%]|\s*%)",_seg)
                    if _vm:
                        _vals[_cn]=float(_vm.group(1)); break
            for _phrase,(_cn,_better) in _comp_map.items():
                if re.search(r"\b"+re.escape(_phrase)+r"\b",
                             _seg):
                    _ord[_cn]=_better
            _opts[_nm]={"values":_vals,"ordinal":_ord}
        _comparable=[_cn for _cn in _crit_def
                     if sum(1 for _o in _opts.values()
                            if _cn in _o["values"])>=2
                     or (len(_opts)==2 and any(
                         _cn in _o["ordinal"]
                         for _o in _opts.values()))]
        def _better(_a,_b,_cn):
            # +1 a better, -1 b better, 0 tie/unknown
            _va=_opts[_a]["values"].get(_cn)
            _vb=_opts[_b]["values"].get(_cn)
            if _va is not None and _vb is not None:
                _d=_crit_def[_cn][0]*(_va-_vb)
                return 1 if _d>1e-9 else -1 if _d<-1e-9 else 0
            _oa=_opts[_a]["ordinal"].get(_cn)
            _ob=_opts[_b]["ordinal"].get(_cn)
            if _oa is not None: return _oa
            if _ob is not None: return -_ob
            return 0
        def _crit_txt(_nm,_cn):
            _v=_opts[_nm]["values"].get(_cn)
            return (f"{_cn} {_fmt(_v)}" if _v is not None
                    else _cn)
        # stated priority order (ordinal only, never
        # converted to numeric weights)
        _priority=[]
        for _pat in (r"\b([a-z]+)\s+matters most\b",
                     r"\bmost important is\s+([a-z]+)\b",
                     r"\bpriorit\w*\s+([a-z]+)\b",
                     r"\b([a-z]+)\s+first\s*(?:,|then\b)"):
            _pm=re.search(_pat,low)
            if _pm and _pm.group(1) in _crit_syn:
                _c=_crit_syn[_pm.group(1)]
                if _c not in _priority: _priority.append(_c)
        _pm=re.search(r"\b([a-z]+)\s+then\s+([a-z]+)\b",low)
        if _pm:
            for _g in _pm.groups():
                if _g in _crit_syn:
                    _c=_crit_syn[_g]
                    if _c not in _priority:
                        _priority.append(_c)
        _pm=re.search(r"\b([a-z]+)\s+over\s+([a-z]+)\b",low)
        if (_pm and _pm.group(1) in _crit_syn
                and _pm.group(2) in _crit_syn
                and re.search(r"\b(priorit|prefer|matters|"
                              r"important|first)\b",low)):
            for _g in _pm.groups():
                _c=_crit_syn[_g]
                if _c not in _priority: _priority.append(_c)
        # stated weights only
        _weights={}
        for _wm in re.finditer(
                r"\b([a-z]+)\b[^.;]{0,24}?"
                r"(\d+(?:\.\d+)?)\s*%",low):
            if _wm.group(1) in _crit_syn:
                _weights[_crit_syn[_wm.group(1)]]=float(
                    _wm.group(2))
        for _wm in re.finditer(
                r"(\d+(?:\.\d+)?)\s*%[^.;]{0,16}?\b([a-z]+)\b",
                low):
            if _wm.group(2) in _crit_syn:
                _weights.setdefault(
                    _crit_syn[_wm.group(2)],
                    float(_wm.group(1)))
        for _wm in re.finditer(
                r"\b([a-z]+)\b[^.;]{0,20}?\b(twice|double|"
                r"half)\b[^.;]{0,16}?\bimportant\b",low):
            if _wm.group(1) in _crit_syn:
                _weights[_crit_syn[_wm.group(1)]]=(
                    2.0 if _wm.group(2) in ("twice","double")
                    else 0.5)
        # thresholds are gates, never weighted terms
        _thresh={}
        _bm=re.search(r"\b(?:budget|cap|spend|spending)\b"
                      r"[^0-9.;]{0,20}(\d+(?:\.\d+)?)",low)
        if _bm: _thresh["cost"]=("<=",float(_bm.group(1)))
        for _tm in re.finditer(
                r"\b([a-z]+)\b[^.;]{0,16}?\b(at least|"
                r"minimum of|no less than)\s+"
                r"(\d+(?:\.\d+)?)",low):
            if _tm.group(1) in _crit_syn:
                _thresh[_crit_syn[_tm.group(1)]]=(
                    ">=",float(_tm.group(3)))
        for _tm in re.finditer(
                r"\b([a-z]+)\b[^.;]{0,16}?\b(at most|"
                r"no more than|under|below)\s+"
                r"(\d+(?:\.\d+)?)",low):
            if _tm.group(1) in _crit_syn:
                _thresh[_crit_syn[_tm.group(1)]]=(
                    "<=",float(_tm.group(3)))
        _lm=re.search(r"\bat least\s+(\d+(?:\.\d+)?)\s+"
                      r"(?:years?|months?)\b",low)
        if _lm and "life" not in _thresh:
            _thresh["life"]=(">=",float(_lm.group(1)))
        # protected only when stated non-negotiable
        _protected=[]
        for _pat in (r"\bnever\s+(?:trade|sacrifice|"
                     r"compromise)\s+(?:[a-z]+\s+)?([a-z]+)\b",
                     r"\bmust not compromise\s+"
                     r"(?:[a-z]+\s+)?([a-z]+)\b",
                     r"\b([a-z]+)\s+is non-?negotiable\b",
                     r"\bnon-?negotiable\s+(?:[a-z]+\s+)?"
                     r"([a-z]+)\b"):
            for _pm2 in re.finditer(_pat,low):
                if _pm2.group(1) in _crit_syn:
                    _c=_crit_syn[_pm2.group(1)]
                    if _c not in _protected:
                        _protected.append(_c)
        if _comparable:
            _viol={}
            for _nm in _opt_names:
                _v=[]
                for _cn,(_op,_lim) in _thresh.items():
                    _val=_opts[_nm]["values"].get(_cn)
                    if _val is None: continue
                    if ((_op=="<=" and _val>_lim)
                            or (_op==">=" and _val<_lim)):
                        _v.append(f"{_cn} {_fmt(_val)} "
                                  f"against the stated "
                                  f"{_op} {_fmt(_lim)}")
                if _v: _viol[_nm]=_v
            _survivors=[n for n in _opt_names
                        if n not in _viol]
            _winner=None; _rule=""; _decisive=""
            _scores={}; _margin=0.0
            if _thresh and not _survivors:
                _rule="all-walls-violated"
                _parts="; ".join(
                    f"option {n} breaks "+", ".join(_viol[n])
                    for n in _opt_names if n in _viol)
                _text=(f"No option survives the stated "
                       f"limits, and no limit gets relaxed "
                       f"to force a winner: {_parts}. The "
                       f"choice cannot be made as stated -- "
                       f"the exact missing piece is which "
                       f"of those stated limits may move, "
                       f"and by how much.")
                add("values-tradeoff",_text,
                    {"options":min(1,len(_opt_names)/3),
                     "criteria":min(1,len(_comparable)/3),
                     "thresholds":1,"conflict_named":1},
                    {"rule":_rule,
                     "options":len(_opt_names),
                     "criteria":len(_comparable),
                     "margin":0,
                     "violations":{n:_viol[n]
                                   for n in _viol}},
                    "recheck each option against the "
                    "stated limits; a winner appears only "
                    "when a limit is explicitly moved")
            else:
                _pool=_survivors or list(_opt_names)
                if len(_pool)==1 and _viol:
                    _winner=_pool[0]; _rule="sole-survivor"
                    _decisive=("the only option inside "
                               "every stated limit")
                if _winner is None and _protected:
                    _alive=list(_pool)
                    for _cn in _protected:
                        _best=[n for n in _alive
                               if all(_better(n,m,_cn)>=0
                                      for m in _alive
                                      if m!=n)]
                        _worse=[n for n in _alive
                                if any(_better(m,n,_cn)>0
                                       for m in _alive
                                       if m!=n)]
                        if _best and _worse:
                            _alive=[n for n in _alive
                                    if n not in _worse]
                            _decisive=(
                                f"{_cn} was stated "
                                f"non-negotiable, so no "
                                f"gain elsewhere compensates "
                                f"for losing on it")
                            _rule="protected-value"
                    if len(_alive)==1:
                        _winner=_alive[0]
                    elif _rule:
                        _pool=_alive
                if _winner is None:
                    for _n in _pool:
                        _others=[m for m in _pool if m!=_n]
                        if _others and all(
                                all(_better(_n,m,_cn)>=0
                                    for _cn in _comparable)
                                and any(_better(_n,m,_cn)>0
                                        for _cn in _comparable)
                                for m in _others):
                            _winner=_n; _rule="dominance"
                            _decisive=(
                                "no worse on any compared "
                                "criterion and better on "
                                "at least one")
                            break
                if _winner is None and _priority:
                    _alive=list(_pool)
                    for _cn in _priority:
                        if _cn not in _comparable:
                            continue
                        _best=[n for n in _alive
                               if all(_better(n,m,_cn)>=0
                                      for m in _alive
                                      if m!=n)
                               and any(_better(n,m,_cn)>0
                                       for m in _alive
                                       if m!=n)]
                        if _best and len(_best)<len(_alive):
                            _alive=_best
                            _rule="lexicographic"
                            _decisive=(
                                f"{_cn} was stated to "
                                f"come first, and it "
                                f"separates the options "
                                f"before any later "
                                f"criterion is consulted")
                            if len(_alive)==1:
                                break
                    if len(_alive)==1 and _rule:
                        _winner=_alive[0]
                if (_winner is None and _weights
                        and all(_cn in _weights
                                for _cn in _comparable)
                        and all(_cn in _opts[n]["values"]
                                for n in _pool
                                for _cn in _comparable)):
                    _wsum=sum(_weights[_cn]
                              for _cn in _comparable) or 1.0
                    for _n in _pool:
                        _sc=0.0
                        for _cn in _comparable:
                            _vs=[_opts[m]["values"][_cn]
                                 for m in _pool]
                            _lo,_hi=min(_vs),max(_vs)
                            _norm=(0.5 if _hi==_lo else
                                   (_opts[_n]["values"][_cn]
                                    -_lo)/(_hi-_lo))
                            if _crit_def[_cn][0]<0:
                                _norm=1.0-_norm
                            _sc+=(_weights[_cn]/_wsum)*_norm
                        _scores[_n]=round(_sc,4)
                    _ranked=sorted(_scores.items(),
                                   key=lambda kv:-kv[1])
                    if (len(_ranked)>=2
                            and _ranked[0][1]>_ranked[1][1]):
                        _winner=_ranked[0][0]
                        _margin=round(_ranked[0][1]
                                      -_ranked[1][1],4)
                        _rule="weighted-stated"
                        _decisive=(
                            "the stated weights, applied "
                            "to each criterion scaled "
                            "between the options' own "
                            "stated values, put it ahead "
                            f"by {_fmt(_margin)}")
                if _winner is not None:
                    _losers=[n for n in _opt_names
                             if n!=_winner]
                    _sac=[]
                    for _cn in _comparable:
                        for _m in _losers:
                            if _better(_m,_winner,_cn)>0:
                                if (_cn in _opts[_m]["values"]
                                        and _cn in _opts[
                                            _winner]["values"]):
                                    _sac.append(
                                        f"option {_m} beats "
                                        f"it on "
                                        f"{_crit_txt(_m,_cn)}"
                                        f" against "
                                        f"{_crit_txt(_winner,_cn)}")
                                else:
                                    _sac.append(
                                        f"option {_m} beats "
                                        f"it on {_cn}, stated "
                                        f"only as a comparison "
                                        f"with no magnitude")
                                break
                    _win_vals=", ".join(
                        _crit_txt(_winner,_cn)
                        for _cn in _comparable
                        if _cn in _opts[_winner]["values"])
                    _sac_txt=(
                        "; what is given up is exact: "
                        +"; ".join(_sac) if _sac else
                        "; nothing compared is given up, "
                        "the losers win on no stated "
                        "criterion")
                    _elim_txt=(
                        "; eliminated by the stated "
                        "limits: "+", ".join(
                            f"option {n} ({'; '.join(_viol[n])})"
                            for n in _viol)
                        if _viol and _rule!="sole-survivor"
                        else "")
                    if _rule=="sole-survivor":
                        _text=(
                            f"Option {_winner} is the "
                            f"choice because it is "
                            f"{_decisive}"
                            + (f" ({_win_vals})"
                               if _win_vals else "")
                            + "; eliminated: "
                            + ", ".join(
                                f"option {n} ({'; '.join(_viol[n])})"
                                for n in _viol)
                            + _sac_txt + ".")
                    elif _rule=="weighted-stated":
                        _score_txt=", ".join(
                            f"option {n} {_fmt(_scores[n])}"
                            for n in _pool)
                        _weight_txt=", ".join(
                            f"{_cn} counts "
                            f"{_fmt(_weights[_cn])}"
                            +("%" if _weights[_cn]>2
                              else "x")
                            for _cn in _comparable)
                        _text=(
                            f"Choose option {_winner}: "
                            f"{_weight_txt}; weighing the "
                            f"stated figures gives "
                            f"{_score_txt}, and {_decisive}"
                            + _sac_txt + _elim_txt + ".")
                    else:
                        _text=(
                            f"Choose option {_winner}: "
                            f"{_decisive}"
                            + (f"; its stated figures are "
                               f"{_win_vals}"
                               if _win_vals else "")
                            + _sac_txt + _elim_txt + ".")
                    add("values-tradeoff",_text,
                        {"options":min(1,len(_opt_names)/3),
                         "criteria":min(1,
                                        len(_comparable)/3),
                         "rule_decisive":1,
                         "sacrifice_named":1,
                         "priority_stated":1 if _priority
                         else 0,
                         "weights_stated":1 if _weights
                         else 0,
                         "protected_stated":1 if _protected
                         else 0},
                        {"rule":_rule,"winner":_winner,
                         "options":len(_opt_names),
                         "criteria":len(_comparable),
                         "margin":_margin,
                         "scores":_scores,
                         "sacrifice":_sac,
                         "priority":_priority,
                         "weights":_weights,
                         "protected":_protected},
                        f"verify option {_winner} against "
                        f"every stated limit and the "
                        f"decisive comparison; if any "
                        f"stated figure changes, the "
                        f"{_rule} verdict must be "
                        f"recomputed, not carried over")

    # 13b. unlabelled two-course tradeoff: the same
    # decision core, bound from discourse instead of
    # "option X" labels. Research basis (loop99-35):
    # dominance decides without weights (Keeney & Raiffa
    # 1976); thresholds eliminate, strengths elsewhere do
    # not compensate (Tversky 1972 EBA); two options invite
    # compensatory comparison, not abstention (Payne et al.
    # 1993); a conditional recommendation is a complete
    # answer -- the switch point, not a forced winner
    # (Pauker & Kassirer 1980 threshold approach, NEJM
    # 302:1109-17); information is worth naming only when
    # it could flip the action (Howard 1966, Information
    # Value Theory -- EVPI needs probabilities/payoffs and
    # is never fabricated here, only the flip fact is
    # named); minimax-regret default only when one
    # downside is unrecoverable inside a stated wall and
    # the other's is recoverable, rule+precondition named.
    # Slots keep the task's own phrases; an unstated slot
    # is said unstated, never filled from commonsense.
    if len(_opt_names)<2:
        _frame_m=re.search(
            r"\bwhich\b[^?]{0,60}\bshould\b"
            r"|\bwhat should\b[^?]{0,60}\b(?:choose|do|pick)\b"
            r"|\bshould\b[^?]{0,90}\bor\b[^?]{0,50}\?"
            r"|\bwhich\b[^?]{0,40}\bis better\b",low)
        _segs=None
        if _frame_m:
            for _p1,_p2 in (
                (r"\bone\s+(?:course|option|way|choice|plan|path)\b"
                 r"[^.;]{0,24}?(?:is\s+to\s+|is\s+|:)?",
                 r"\bthe other\b[^.;]{0,24}?(?:is\s+to\s+|is\s+|:)?"),
                (r"\bthe first\b[^.;]{0,24}?(?:is\s+to\s+|is\s+|:)?",
                 r"\bthe second\b[^.;]{0,24}?(?:is\s+to\s+|is\s+|:)?"),
                (r"\beither\b",r"\bor\b")):
                _m1=re.search(_p1,low)
                _m2=(re.search(_p2,low[_m1.end():])
                     if _m1 else None)
                if _m1 and _m2:
                    _segs=[low[_m1.end():_m1.end()+_m2.start()],
                           low[_m1.end()+_m2.end():]]
                    break
        if _segs:
            _clean=[]
            for _s in _segs:
                _s=re.split(
                    r"\bwhich\b[^.]*\?|\bwhat should\b[^.]*\?"
                    r"|\bshould\b[^.]*\?",_s)[0]
                _s=re.sub(r"^(?:is\s+to\s+|is\s+)","",
                          _s.strip(" .;:,-"))
                _clean.append(_s)
            _segs=_clean
        if _segs and all(len(_s.split())>=3 for _s in _segs):
            _no_borrow=bool(re.search(
                r"\b(?:cannot|can not|no|never|must not)\b"
                r"[^.;]{0,20}\b(?:borrow|borrowing|credit|loan)\b"
                r"|\bonly one\s+(?:grant|loan|chance|payment)\b",
                low))
            _alts=[]
            for _s in _segs:
                _clauses=[_c.strip(" .;:,")
                          for _c in re.split(
                              r";|\bbut\b|,",_s)
                          if len(_c.split())>=2]
                _gains=[]; _risks=[]
                for _c in _clauses:
                    if re.search(
                            r"\b(?:may|might|could)\b"
                            r"|\bleaving nothing\b"
                            r"|\bno reserve\b|\bnothing left\b"
                            r"|\brisk\b",_c):
                        _risks.append(_c)
                    elif re.search(
                            r"\b(?:keeps?|ensures?|lasts?|saves?"
                            r"|gives?|protects?|covers?|finishes?"
                            r"|completely|enough|reserve|will"
                            r"|should)\b",_c):
                        _gains.append(_c)
                _name=" ".join(
                    (_clauses[0] if _clauses else _s)
                    .split()[:7]).strip(" .;:,")
                _reserve=(1 if re.search(
                        r"\bkeeps?\b[^.;]{0,30}\breserve\b"
                        r"|\breserve\b[^.;]{0,20}\b(?:to|for|left)\b"
                        r"|\bmoney left\b|\bleft over\b",_s)
                    else -1 if re.search(
                        r"\bleaving nothing\b|\bno reserve\b"
                        r"|\bnothing left\b"
                        r"|\bspends?\b[^.;]{0,16}\ball\b"
                        r"|\buses?\b[^.;]{0,16}\ball\b",_s)
                    else 0)
                _cert=None
                if _gains:
                    _g0=" ".join(_gains)
                    _cert=(0 if re.search(
                               r"\b(?:may|might|could)\b",_g0)
                           else 1 if re.search(
                               r"\b(?:should|likely|probably)\b",
                               _g0)
                           else 2)
                _ord={}
                for _phrase,(_cn,_better) in _comp_map.items():
                    if re.search(r"\b"+re.escape(_phrase)+r"\b",
                                 _s):
                        _ord[_cn]=_better
                _wall_break=""
                for _means,_fam in (
                        ("borrow","borrow|credit|loan"),
                        ("hire","hire")):
                    _wallpat=(r"\b(?:cannot|no|never|must not)"
                              r"\b[^.;]{0,20}\b(?:"+_fam+r")\b")
                    if (re.search(_wallpat,low)
                            and re.search(
                                r"\b(?:"+_fam+r")\b",_s)
                            and not re.search(
                                r"\b(?:no|not|without|never)\b"
                                r"[^.;]{0,16}\b(?:"+_fam+r")\b",
                                _s)):
                        _wall_break=_means
                _alts.append({
                    "name":_name,"seg":_s,"gains":_gains,
                    "risks":_risks,"reserve":_reserve,
                    "certainty":_cert,"ordinal":_ord,
                    "wall_break":_wall_break,
                    "terminal":bool(_reserve<0 and _no_borrow),
                    "recoverable":bool(_reserve>0)})
            _bound=all(_a["gains"] or _a["risks"]
                       for _a in _alts)
            if _bound:
                _a0,_a1=_alts
                def _slot_txt(_a):
                    _parts=[]
                    if _a["gains"]:
                        _g=[_x[len(_a["name"]):].strip(" ,")
                            if _x.startswith(_a["name"])
                            else _x
                            for _x in _a["gains"][:2]]
                        _g=[_x for _x in _g if _x] or \
                            _a["gains"][:1]
                        _parts.append("gains "+"; ".join(_g))
                    else:
                        _parts.append(
                            "its gain is unstated in the task")
                    if _a["risks"]:
                        _parts.append("risks "
                            +"; ".join(_a["risks"][:2]))
                    else:
                        _parts.append(
                            "no downside is stated for it")
                    return (f"{_a['name']} "
                            +" and ".join(_parts))
                _rule=""; _default=None; _flip=[]
                _broken=[_a for _a in _alts
                         if _a["wall_break"]]
                if len(_broken)==1:
                    _rule="wall-elimination"
                    _default=[_a for _a in _alts
                              if not _a["wall_break"]][0]
                if not _rule:
                    # dominance on attributes stated for
                    # both sides only; unstated is unknown,
                    # never a zero that manufactures a win
                    def _attrs(_a,_b):
                        _d={}
                        if (_a["certainty"] is not None
                                and _b["certainty"] is not None):
                            _d["gain certainty"]=_a["certainty"]
                        if _a["reserve"] and _b["reserve"]:
                            _d["reserve kept"]=_a["reserve"]
                        for _cn in _crit_def:
                            if (_cn in _a["ordinal"]
                                    or _cn in _b["ordinal"]):
                                _d[_cn]=_a["ordinal"].get(
                                    _cn,-_b["ordinal"].get(
                                        _cn,0))
                        return _d
                    _d0=_attrs(_a0,_a1); _d1=_attrs(_a1,_a0)
                    for _win,_lose,_dw,_dl in (
                            (_a0,_a1,_d0,_d1),
                            (_a1,_a0,_d1,_d0)):
                        # guard attributes (certainty,
                        # reserve) can veto dominance but
                        # never create it alone: gain
                        # content differs in kind, so a
                        # shared stated criterion must
                        # separate the courses
                        if (_dw and any(
                                _k in _crit_def for _k in _dw)
                                and all(
                                _dw[_k]>=_dl[_k] for _k in _dw)
                                and any(_dw[_k]>_dl[_k]
                                        for _k in _dw)):
                            _rule="dominance"; _default=_win
                            break
                if not _rule:
                    _flip=[_r for _a in _alts
                           for _r in _a["risks"]]
                    _term=[_a for _a in _alts if _a["terminal"]]
                    _rec=[_a for _a in _alts
                          if _a["recoverable"]
                          and not _a["terminal"]]
                    if len(_term)==1 and len(_rec)==1:
                        _rule="conditional"
                        _default=_rec[0]
                    elif _flip:
                        _rule="conditional"
                    else:
                        _rule="gain-risk"
                _both=(f"{_slot_txt(_a0)}; "
                       f"{_slot_txt(_a1)}")
                if _rule=="wall-elimination":
                    _b=_broken[0]
                    _text=(
                        f"Choose {_default['name']}: "
                        f"{_b['name']} breaks the cannot-"
                        f"{_b['wall_break']} wall the task "
                        f"states, and a failed wall is not "
                        f"compensated by strengths elsewhere. "
                        f"Stated plainly, {_both}.")
                elif _rule=="dominance":
                    _lose=[_a for _a in _alts
                           if _a is not _default][0]
                    _text=(
                        f"Choose {_default['name']}: on every "
                        f"attribute the task states for both "
                        f"courses it is no worse than "
                        f"{_lose['name']} and better on at "
                        f"least one, so no weights need "
                        f"inventing. Stated plainly, {_both}.")
                elif _rule=="conditional" and _default:
                    _term=[_a for _a in _alts
                           if _a["terminal"]][0]
                    _text=(
                        f"Default to {_default['name']}, "
                        f"conditionally: {_both}. The default "
                        f"rests on minimax regret inside the "
                        f"stated wall -- {_term['name']} spends "
                        f"the reserve inside the cannot-borrow "
                        f"wall, so its downside cannot be "
                        f"recovered, while "
                        f"{_default['name']} keeps a reserve. "
                        f"The choice flips if the stated risks "
                        f"resolve the other way: "
                        +"; ".join(_flip[:3])+". No "
                        f"probabilities or weights were stated, "
                        f"so none were invented.")
                elif _rule=="conditional":
                    _text=(
                        f"Neither course dominates and no "
                        f"priority or weights are stated, so "
                        f"the honest answer is conditional: "
                        f"{_both}. The facts that would flip "
                        f"the choice are exactly the stated "
                        f"risks -- "+"; ".join(_flip[:3])
                        +". If those risks are likely or "
                        f"severe, favour the course that does "
                        f"not carry them; if they are remote, "
                        f"the stated gains decide. No default "
                        f"is claimed without that information.")
                else:
                    _text=(
                        f"Side by side, {_both}. No downside, "
                        f"priority or weights are stated for "
                        f"either course, so the exact missing "
                        f"piece is what each course risks or "
                        f"which gain matters more; naming that "
                        f"is what would decide between them.")
                add("values-tradeoff",_text,
                    {"options":2/3,
                     "gain_slots":min(1,sum(
                         len(_a["gains"]) for _a in _alts)/3),
                     "risk_slots":min(1,sum(
                         len(_a["risks"]) for _a in _alts)/3),
                     "rule_decisive":1 if _default else 0,
                     "conditional":1 if _rule=="conditional"
                     else 0},
                    {"rule":_rule,
                     "alternatives":[_a["name"]
                                     for _a in _alts],
                     "options":2,
                     "gain_slots":sum(len(_a["gains"])
                                      for _a in _alts),
                     "risk_slots":sum(len(_a["risks"])
                                      for _a in _alts),
                     "flip_facts":_flip[:4],
                     "default":(_default["name"]
                                if _default else None),
                     "asked_rule":"course_tradeoff"},
                    "resolve the named flip facts or state "
                    "a priority; if either course's stated "
                    "gain or risk changes, the conditional "
                    "verdict must be recomputed, not "
                    "carried over")

    # 9. asked-quantity composition + mode comparison.
    # The unknown is composed from the typed quantities by
    # unit-cancelling steps (rate x time x good-fraction ->
    # per-unit capacity -> ceil to whole units; budget
    # allocation enumerated exactly, mixed modes included:
    # density-greedy strands budget with indivisible
    # repetitions). Yield/loss fractions are typed here;
    # a rate denominator ("84 pots in 7 hours") is never
    # the delivery horizon. Wording is assembled from the
    # steps that actually ran and the binding constraint,
    # so different numbers/walls read differently.
    _aq=asked_quantity(t)
    if _aq:
        _nw={"one":1,"two":2,"three":3,"four":4,"five":5,
             "six":6,"seven":7,"eight":8,"nine":9,"ten":10,
             "eleven":11,"twelve":12}
        def _numw(x):
            return float(_nw[x]) if x in _nw else float(x)
        _loss=0.0; _loss_txt=""
        _lm=re.search(
            r"\b(\d+|one|two|three|four|five)\s+in\s+"
            r"(\d+|two|three|four|five|six|seven|eight|nine|"
            r"ten|eleven|twelve)\b[^.]{0,32}?\b(cracks?|"
            r"spoils?|burns?|reject\w*|leaks?|breaks?|"
            r"fails?|wasted?|lost|damaged?|tears?|rips?|"
            r"shrinks?|evaporates?)\b",_low_nc)
        if _lm and _numw(_lm.group(2))>0:
            _loss=_numw(_lm.group(1))/_numw(_lm.group(2))
            _loss_txt=(f"{_lm.group(1)} in {_lm.group(2)} "
                       f"{_lm.group(3)}")
        else:
            _pm=re.search(
                r"\b(\d+(?:\.\d+)?)\s*(?:%|percent)\b"
                r"[^.]{0,24}?\b(spoil\w*|reject\w*|waste\w*|"
                r"lost|damage\w*|break\w*|fail\w*)\b",
                _low_nc)
            if _pm:
                _loss=float(_pm.group(1))/100.0
                _loss_txt=(f"{_fmt(float(_pm.group(1)))}% "
                           f"{_pm.group(2)}")
        _good=max(0.0,1.0-_loss)
        # per-unit rate: "N noun in H hours/minutes" (rate
        # denominator) or "N noun per/an hour" or
        # "each X verbs N noun an hour"
        _rate=None; _rate_noun=""; _rate_unit=""
        _rm=re.search(
            r"\beach\s+([a-z]+)\b[^.]{0,24}?\b(\d+"
            r"(?:\.\d+)?)\s+([a-z]+)\s+(?:per|an|a|"
            r"every)\s+(hour|minute)\b",_low_nc)
        if _rm:
            _rate_unit=_sing(_rm.group(1))
            _rate=float(_rm.group(2))*(60.0 if
                  _rm.group(4)=="minute" else 1.0)
            _rate_noun=_sing(_rm.group(3))
        if _rate is None:
            _rm=re.search(
                r"\b(\d+(?:\.\d+)?)\s+([a-z]+)\s+in\s+"
                r"(\d+(?:\.\d+)?)\s+(hours?|minutes?)\b",
                _low_nc)
            if _rm and _sing(_rm.group(2)) not in (
                    "hour","day","minute"):
                _per=float(_rm.group(3))*(1.0 if
                     _rm.group(4).startswith("hour")
                     else 1.0/60.0)
                if _per>0:
                    _rate=float(_rm.group(1))/_per
                    _rate_noun=_sing(_rm.group(2))
        if _rate is None:
            for _r in _rate_mentions:
                if _r["per"] in ("hour","minute") and \
                        not _r["mode"]:
                    _rate=_r["value"]*(60.0 if
                          _r["per"]=="minute" else 1.0)
                    _rate_noun=_r["unit"]; break
        # demand for the produced noun
        _demand=None
        if _rate_noun:
            _noun_pat=(re.escape(_rate_noun)+r"(?:s|es)?"
                +(r"|"+re.escape(_rate_noun[:-1])+r"ves"
                  if _rate_noun.endswith("f") else "")
                +(r"|"+re.escape(_rate_noun[:-1])+r"ies"
                  if _rate_noun.endswith("y") else ""))
            # demand is the stated total, not the rate's
            # own numerator: largest mention that is not
            # immediately followed by a rate phrase
            _best=None
            for x in re.finditer(
                    r"\b(\d+(?:\.\d+)?)\s+(?:good\s+|"
                    r"finished\s+)?(?:"+_noun_pat+r")\b",
                    _low_nc):
                _tail=_low_nc[x.end():x.end()+16]
                if re.match(r"\s+(?:in\s+\d+\s+"
                            r"(?:hours?|minutes?)\b|per\b|"
                            r"an\s+hour|a\s+hour|every\b)",
                            _tail):
                    continue
                _v=float(x.group(1))
                if _best is None or _v>_best: _best=_v
            _demand=_best
        _hor_h=None
        if _win_days and _hpd:
            _hor_h=_win_days*_hpd
        elif _win_days and _aq["kind"]=="count_needed":
            _hor_h=None
        _yield_note=(f"; {_loss_txt}, so only "
                     f"{_fmt(round(_good*100))}% count as good"
                     if _loss else "")
        if _aq["kind"]=="count_needed" and _rate and \
                _demand and _hor_h and _good>0:
            _per_unit=_rate*_hor_h*_good
            if _per_unit>0:
                _units=int(_math.ceil(_demand/_per_unit-1e-9))
                _short=_demand-(_units-1)*_per_unit
                _unit_noun=_aq["noun"]
                add("asked-quantity",
                    f"{_fmt(_units)} "
                    f"{_unit_noun if _units==1 else _plur(_unit_noun)}: one "
                    f"{_unit_noun} makes "
                    f"{_fmt(round(_rate,2))} "
                    f"{_plur(_rate_noun)} an hour over "
                    f"{_fmt(_hpd)} hours a day for "
                    f"{_fmt(_win_days)} days"
                    f"{_yield_note}, which is "
                    f"{_fmt(round(_per_unit,2))} good "
                    f"{_plur(_rate_noun)} per {_unit_noun} "
                    f"against the {_fmt(_demand)} needed; "
                    +(f"{_fmt(_units-1)} would leave "
                      f"{_fmt(round(_short,2))} short, so "
                      f"the " if _units>1 else
                      "one exactly covers it, so the ")
                    +f"count rounds up to whole "
                    f"{_plur(_unit_noun)}, never down.",
                    {"asked_covered":1,"typed_quantities":1,
                     "yield_typed":1 if _loss else 0,
                     "horizon":1,"ceil_whole_units":1},
                    {"asked_value":_units,
                     "asked_unit":_unit_noun,
                     "asked_rule":"count_needed",
                     "per_unit_good":round(_per_unit,2),
                     "demand":_demand,
                     "good_fraction":round(_good,4),
                     "short_with_one_less":round(_short,2)},
                    f"count good {_plur(_rate_noun)} after "
                    f"the first day against "
                    f"{_fmt(round(_per_unit/_win_days,2))} "
                    f"per {_unit_noun}; below that, the "
                    f"stated rate or yield is wrong and the "
                    f"count must be recomputed")
        elif _aq["kind"]=="duration" and _rate and \
                _good>0:
            _tm=re.search(
                r"\b(\d+(?:\.\d+)?)[-](?:litre|liter|kg|"
                r"unit)s?\b",_low_nc) or re.search(
                r"\b(?:fill|reach|hold|target of)\b[^.]{0,24}?"
                r"(\d+(?:\.\d+)?)\s+(litres?|liters?|kg)"
                r"\b",_low_nc)
            _target=None; _tunit=_rate_noun
            if _tm:
                _target=float(_tm.group(1))
                _tunit="litre"
            elif _demand:
                _target=_demand
            if _target:
                _net=_rate*_good
                _mins=_target/_net*60.0
                add("asked-quantity",
                    f"About {_fmt(round(_mins))} minutes: "
                    f"the gross rate is "
                    f"{_fmt(round(_rate,2))} "
                    f"{_plur(_tunit)} an hour"
                    f"{_yield_note}, so the net rate that "
                    f"actually accumulates is "
                    f"{_fmt(round(_net,2))} an hour, and "
                    f"{_fmt(_target)} divided by that net "
                    f"rate is {_fmt(round(_mins,1))} "
                    f"minutes; the loss, not the gross "
                    f"rate, sets the time.",
                    {"asked_covered":1,"typed_quantities":1,
                     "yield_typed":1 if _loss else 0,
                     "net_rate":1},
                    {"asked_value":round(_mins,1),
                     "asked_unit":"minute",
                     "asked_rule":"duration",
                     "net_rate_per_hour":round(_net,3),
                     "target":_target,
                     "good_fraction":round(_good,4)},
                    f"mark the level after 30 minutes; it "
                    f"should sit near "
                    f"{_fmt(round(_net/2,1))} "
                    f"{_plur(_tunit)}, and a lower mark "
                    f"means the loss is worse than stated")
        elif _aq["kind"]=="feasibility" and _rate and \
                _good>0 and _aq.get("target"):
            _um=re.search(
                r"\b(\d+|one|two|three|four|five|six|"
                r"seven|eight|nine|ten)\s+([a-z]+)s?\s+"
                r"each\b",_low_nc)
            _hm2=re.search(r"\bfor\s+(\d+(?:\.\d+)?)"
                           r"\s+hours?\b",_low_nc) or \
                (re.search(r"\b(\d+(?:\.\d+)?)\s+hours?"
                           r"\s+a day\b",_low_nc))
            if _um and _hm2:
                _nunits=_numw(_um.group(1))
                _hrs=float(_hm2.group(1))
                _total=_nunits*_rate*_hrs*_good
                _tgt=_aq["target"]
                _unit_noun=_sing(_um.group(2))
                if _total>=_tgt-1e-9:
                    _verdict=(f"yes, with "
                        f"{_fmt(round(_total-_tgt,2))} to "
                        f"spare")
                    _rule="feasible"
                else:
                    _extra=(_tgt-_total)/(_rate*_good)
                    _verdict=(f"no: that is "
                        f"{_fmt(round(_tgt-_total,2))} short, "
                        f"and closing it takes "
                        f"{_fmt(round(_extra,2))} more "
                        f"{_unit_noun}-hours at the stated "
                        f"rate, not more effort inside the "
                        f"same hours")
                    _rule="infeasible_exact_shortfall"
                add("asked-quantity",
                    f"{_verdict[0].upper()+_verdict[1:]}: "
                    f"{_fmt(_nunits)} {_plur(_unit_noun)} at "
                    f"{_fmt(round(_rate,2))} "
                    f"{_plur(_rate_noun)} an hour for "
                    f"{_fmt(_hrs)} hours"
                    f"{_yield_note} gives "
                    f"{_fmt(round(_total,2))} good "
                    f"{_plur(_rate_noun)} against the "
                    f"{_fmt(_tgt)} asked for.",
                    {"asked_covered":1,"typed_quantities":1,
                     "yield_typed":1 if _loss else 0,
                     "feasibility_checked":1},
                    {"asked_value":round(_total,2),
                     "asked_unit":_rate_noun,
                     "asked_rule":_rule,
                     "target":_tgt,
                     "shortfall":round(max(0.0,_tgt-_total),2),
                     "good_fraction":round(_good,4)},
                    f"count good {_plur(_rate_noun)} after "
                    f"one hour against "
                    f"{_fmt(round(_nunits*_rate*_good,2))}; "
                    f"the verdict stands or falls on that "
                    f"hourly count")
        # mode comparison: unnamed modes, exact allocation
        if _aq["kind"]=="choice":
            _bm2=re.search(
                r"\b(?:with|budget(?: of)?)\s+"
                r"(\d+(?:\.\d+)?)\s*(?:rupees|rs)\b",
                _low_nc) or re.search(
                r"\bfor\s+(\d+(?:\.\d+)?)\s*"
                r"(?:rupees|rs)\b[^.]{0,24}?\b(?:in total|"
                r"altogether|a month|per month)\b",
                _low_nc) or re.search(
                r"\b(\d+(?:\.\d+)?)\s*(?:rupees|rs)\b"
                r"[^.]{0,24}?\b(?:budget|month|weeks?)\b",
                _low_nc)
            _weeks=None; _assume=""
            _wm2=re.search(r"\b(\d+(?:\.\d+)?)\s+weeks?\b",
                           _low_nc)
            if _wm2: _weeks=float(_wm2.group(1))
            elif re.search(r"\b(?:a|per|each|one)\s+month\b",
                           _low_nc):
                _weeks=4.0
                _assume=(" (a month counted as 4 weeks, "
                         "named because the task did not "
                         "state the count)")
            _segs=re.split(r"\bor\b|;",_low_nc)
            _modes=[]
            for _seg in _segs:
                _cm=re.search(r"\b(\d+(?:\.\d+)?)\s*"
                              r"(?:rupees|rs)\b",_seg)
                if not _cm: continue
                _cost=float(_cm.group(1))
                _ym=None
                for _cand in re.finditer(
                        r"\b(\d+(?:\.\d+)?)\s+([a-z]+)\b",
                        _seg):
                    _yn=_sing(_cand.group(2))
                    if _yn in ("rupee","rs","day","week",
                               "hour","month") or \
                            float(_cand.group(1))==_cost:
                        continue
                    if _aq["noun"] and _yn!=_aq["noun"]:
                        continue
                    _ym=_cand; break
                if not _ym: continue
                _day=re.search(
                    r"\b(monday|tuesday|wednesday|thursday|"
                    r"friday|saturday|sunday|weekday|"
                    r"weekend)\b",_seg)
                _cap=None
                if _day and _weeks:
                    _cap=int(_weeks*(5 if _day.group(1)==
                             "weekday" else 2 if
                             _day.group(1)=="weekend" else 1))
                _modes.append({
                    "cost":_cost,
                    "yield":float(_ym.group(1)),
                    "yield_noun":_sing(_ym.group(2)),
                    "day":_day.group(1) if _day else "",
                    "cap":_cap})
            if _bm2 and len(_modes)>=2:
                _budget_v=float(_bm2.group(1))
                for _md in _modes:
                    if _md["cap"] is None:
                        _md["cap"]=int(_budget_v//_md["cost"])
                _best=None; _pure=[]
                for _md in _modes:
                    _n=min(_md["cap"],
                           int(_budget_v//_md["cost"]))
                    _pure.append(_n*_md["yield"])
                # exact enumeration over repetitions
                # (bounded knapsack; density-greedy can
                # strand budget with whole occasions)
                def _enum(i,spent,yld,counts):
                    nonlocal _best
                    if i==len(_modes):
                        if _best is None or yld>_best[0]:
                            _best=(yld,spent,tuple(counts))
                        return
                    _md=_modes[i]
                    _maxn=min(_md["cap"],int(
                        (_budget_v-spent)//_md["cost"]))
                    for _n in range(_maxn+1):
                        _enum(i+1,spent+_n*_md["cost"],
                              yld+_n*_md["yield"],
                              counts+[_n])
                if all(_md["cap"]<=60 for _md in _modes) \
                        and len(_modes)<=4:
                    _enum(0,0.0,0.0,[])
                if _best:
                    _yld,_spent,_counts=_best
                    _yn=_modes[0]["yield_noun"]
                    _parts=[]
                    for _md,_n in zip(_modes,_counts):
                        if _n:
                            _parts.append(
                                f"{_fmt(_n)} x the "
                                f"{_fmt(_md['cost'])}-rupee"
                                +(f" {_md['day']}" if
                                  _md["day"] else "")
                                +f" mode ({_fmt(_md['yield'])} "
                                f"{_plur(_yn)} each)")
                    _left=_budget_v-_spent
                    _margin=_yld-max(_pure)
                    _bind=("the calendar cap binds first"
                           if any(_n>=_md["cap"] and
                                  _md["day"] for _md,_n in
                                  zip(_modes,_counts))
                           else "the budget binds first")
                    add("mode-compare",
                        f"The most {_plur(_yn)} is "
                        f"{_fmt(_yld)}: "+" plus ".join(_parts)
                        +f", spending {_fmt(_spent)} of the "
                        f"{_fmt(_budget_v)} rupees and "
                        f"leaving {_fmt(_left)} unspent"
                        f"{_assume}; {_bind}. Either mode "
                        f"alone gives at most "
                        f"{_fmt(max(_pure))} "
                        f"{_plur(_yn)}, so the mixed "
                        f"allocation wins by "
                        f"{_fmt(_margin)} because whole "
                        f"occasions cannot be split and the "
                        f"leftover buys the other mode.",
                        {"asked_covered":1,
                         "typed_quantities":1,
                         "exact_allocation":1,
                         "modes":min(1,len(_modes)/2)},
                        {"asked_value":_yld,
                         "asked_unit":_yn,
                         "asked_rule":"mode_compare_max",
                         "spend":_spent,"leftover":_left,
                         "best_pure":max(_pure),
                         "margin_over_pure":_margin,
                         "counts":list(_counts)},
                        f"after the first occasion, check "
                        f"the actual {_plur(_yn)} against "
                        f"the stated per-occasion yield; "
                        f"the allocation is exact only "
                        f"while those yields hold")

    # loop99-44: depth-2 composition over typed derived
    # nodes; a verdict chain outranks pace fragments on a
    # feasibility ask (asked-sort gate inside the pass)
    try:
        _composition_pass(t, low, cands, add)
    except Exception:
        pass
    # loop99-40 choice-shape gate: two alternatives + >=2
    # criterion dimensions + a decision ask means the asked
    # difference is WHICH alternative (means-ends relevance,
    # Newell & Simon). Quantity operators that never compare
    # the alternatives (batch, checkpoint, deadline-seq...)
    # are not candidates at all on this shape -- suppressing
    # beats discounting (Chow reject pricing). Values-
    # tradeoff / asked-quantity choice candidates survive;
    # if none survive, honest abstention follows.
    _aq0=asked_quantity(t)
    _crit=0
    if re.search(r"\d\s*(?:%|percent)",low): _crit+=1
    if re.search(r"\d+\s*(?:minutes?|hours?|days?)\b",low): _crit+=1
    if re.search(r"\d+\s*(?:rupees?|rs\b|dollars?)",low): _crit+=1
    if re.search(r"\b(?:faster|slower|cheaper|costlier|safer|"
                 r"riskier|more|less)\b[^.]{0,30}\b(?:fuel|"
                 r"cost|time|money|risk|waste|energy|effort)\b",
                 low): _crit+=1
    _alts=bool(re.search(r"\b(?:either|or|versus|vs)\b",low)
               or re.search(r"\b(?:fast|slow|first|second|"
                            r"one|other)\s+(?:route|option|"
                            r"course|method|way|plan|machine|"
                            r"press|pump)\b",low))
    if _aq0 and _aq0.get("kind")=="choice" and _alts and _crit>=2:
        _keep={"values-tradeoff","asked-quantity","mode-compare"}
        _supp=[c["operator"] for c in cands
               if c["operator"] not in _keep]
        cands=[c for c in cands if c["operator"] in _keep]
        for c in cands:
            c.setdefault("suppressed_operators",_supp)
    # loop99-41 mechanism-ask gate: a how-mechanism question
    # with stated resources/walls asks WHAT arrangement of
    # those resources works; deadline-sequencing and
    # checkpoint-feedback only restate the required pace
    # (count/window) and append walls as "inside ..." --
    # wall-append is not wall-handling, and a pace is not a
    # mechanism (means-ends relevance). Live defect: peach
    # crates + rope/pulley/sled headlined done 0.68 with
    # zero stated resources used. Suppress the two pace
    # operators on this shape; a genuine schedule ask
    # (sequenced/schedule/pace/rate/checkpoint named) keeps
    # them, as does a task with no stated wall/resource.
    _mech_ask=bool(re.search(
        r"\bhow (?:can|do|does|to|should)\b|\bwhat (?:keeps|"
        r"gets|moves|carries|holds)\b|\bdesign a way\b|"
        r"\bhow\b[^?]{0,60}\b(?:stay|get|move|reach|keep|"
        r"cross|lift|carry)\b",low))
    _sched_ask=bool(re.search(
        r"\b(?:sequenc\w*|schedul\w*|pace|checkpoint\w*|"
        r"per (?:hour|day|minute)|rate|deadline|timetable|"
        r"order should|plan the)\b",low))
    _resource_stated=bool(walls) or bool(re.search(
        r"\b(?:only|has|have|with|using|available)\b[^.]{0,40}"
        r"\b(?:rope|plank\w*|ladder|wheelbarrow|cart|sled|"
        r"pulley|helper|neighbour|neighbor|bucket|barrel|"
        r"tool\w*|machine|vehicle|boat|bridge|path|room|"
        r"space|staff|worker\w*|volunteer\w*)\b",low))
    if _mech_ask and not _sched_ask and _resource_stated:
        # loop99-43: required-rate rate-schedule (total/window
        # restated as pace + checkpoints) is the same defect
        # family -- live false-done 0.68, resources/walls
        # unaddressed. A solved block schedule (mode rates +
        # budget checked) is a real mechanism and survives.
        def _is_pace(c):
            if c["operator"] in ("deadline-sequencing",
                                 "checkpoint-feedback"):
                return True
            return (c["operator"]=="rate-schedule"
                    and (c.get("features") or {}).get(
                        "total_work")
                    and not (c.get("features") or {}).get(
                        "schedule_blocks"))
        _supp2=[c["operator"] for c in cands if _is_pace(c)]
        if _supp2:
            cands=[c for c in cands if not _is_pace(c)]
            for c in cands:
                c.setdefault("suppressed_operators",_supp2)
    # ranking: precondition completeness in the stated task in the stated task
    for c in cands:
        score=1.0+sum(float(v) for v in c["features"].values())
        if not c["wall_check"]["pass"]:
            score-=5.0
        c["score"]=round(score,4)
    # selection is lexicographic on the asked quantity
    # first (strategy follows task structure, Payne et al.
    # 1993): a candidate that answers the asked unit
    # outranks a better-formed candidate that answers a
    # question nobody asked
    _aq_rank=asked_quantity(t)
    if _aq_rank:
        cands.sort(key=lambda c:(
            1 if c.get("unaccounted_critical") else 0,
            0 if (c.get("derived") or {}).get("asked_rule")
            else 1,-c["score"]))
    else:
        cands.sort(key=lambda c:(
            1 if c.get("unaccounted_critical") else 0,
            -c["score"]))
    return [c for c in cands if c["wall_check"]["pass"]]



# --- counterfactual world elimination (loop99-37) ---------
# Research basis (research/loop99-37): Dynamic Epistemic
# Logic / Public Announcement Logic (Plaza 1989; SEP entry):
# a Kripke model is possible worlds plus, per agent, the
# worlds she cannot tell apart; she knows her value iff it
# is the same at every world indistinguishable to her. A
# truthful public announcement deletes every world where it
# is false; a public denial ("I don't know") is itself an
# announcement deleting every world where the speaker WOULD
# have known. Silence is data. The computation is exact and
# tiny (<=2^7 worlds), so it belongs at tier 0: the task
# text alone decides the answer, or decides that no unique
# answer exists, or is inconsistent. Wording is composed
# from the elimination trace (agent role/names, attribute
# words, world counts, derived bounds from THIS task), never
# a fixed frame; unparseable slots abstain naming the slot.
# Confidence grades the parse, not the logic: exact
# conditional on parsed structure + stated assumptions, so
# implicit assumptions cap it and are named in the headline.
_ORD={"first":0,"second":1,"third":2,"fourth":3,"fifth":4,
      "sixth":5,"seventh":6,"eighth":7}
_ROLE_NOUNS={"keeper","clerk","gardener","singer","child",
    "sage","logician","guard","student","player","friend",
    "monk","prisoner","dancer","baker","teacher","worker",
    "person","people","man","woman","boy","girl","sister",
    "brother","neighbour","neighbor","volunteer","nurse",
    "doctor","driver","cook","seller","member","trainee",
    "assistant","attendant","operator","helper","mentor",
    "pupil","farmer","fisher","weaver","potter","mason",
    "sailor","pilot","judge","lawyer","artist","writer"}
_OBJ_NOUNS={"hat","badge","scarf","ribbon","card","coin",
    "token","shirt","cap","band","sticker","mark","dot",
    "forehead","head","face","sleeve","glove","sock","shoe",
    "flag","lamp","ball","stone","bead","button","patch",
    "sash","mug","cup","plate","key","ring","coin"}
_WE_STOP_PAIR={"know","not","see","say","yes","no","true",
    "false","more","less","first","then","own","other",
    "same","different","sure","able","willing","ready"}

def _we_num(s):
    s=str(s).strip().lower()
    if s.isdigit():
        return int(s)
    return _NUMWORDS.get(s)

def _we_result(status, conf, text, reason, curiosity, info):
    return {"status":status,"confidence":conf,"text":text,
            "reason":reason,"curiosity":curiosity,
            "epistemic_worlds":info}

def world_elimination(task):
    """Counterfactual world-elimination over a stated
    seeing/hearing + announcement/denial structure, or
    None when the shape is not recognised (deliberation
    proceeds unchanged). Outcomes: determined (done),
    underdetermined / inconsistent / unparseable-slot
    (low_confidence naming the exact alternatives, the
    emptying event, or the missing slot)."""
    raw=str(task or "")
    low=raw.lower().replace(","," ")
    low=re.sub(r"\s+"," ",low)
    if re.search(r"\b(design|invent|devise|plan to|"
                 r"how to (?:reduce|increase|sell|grow|"
                 r"improve))\b", low):
        return None
    # shape gate: denial/knows speech + announcement or
    # binary attribute alternatives must both be present
    denial=bool(re.search(
        r"(does ?n'?t know|does not know|do not know|"
        r"don'?t know|cannot tell|can'?t tell|nobody knows|"
        r"no one knows|none knows|nobody answers|"
        r"no one answers|stays silent|stay silent|"
        r"nobody steps|no one steps|silence)", low))
    knows_ev=bool(re.search(
        r"\b(knows?|steps? forward|can tell)\b", low))
    if not (denial or knows_ev):
        return None
    # --- agents: counted role group or named list
    agents=None; role=""; inferred=False
    cands=[]
    for m in re.finditer(
            r"\b(two|three|four|five|six|seven|eight|nine|"
            r"ten|\d+)\s+([a-z][a-z-]{2,})"
            r"(?:\s+([a-z][a-z-]{2,}))?\b", low):
        n=_we_num(m.group(1))
        if not n:
            continue
        # role noun may sit behind an adjective ("five
        # lighthouse keepers"); stopwords/units never agents
        noun=None; noun_word=""
        for tok in (m.group(2),m.group(3)):
            if tok and _sing_word(tok) in _ROLE_NOUNS:
                noun=_sing_word(tok); noun_word=tok; break
        if noun is None:
            tok=m.group(2)
            if tok in _COPULAS or tok in (
                    "the","and","other","others","round",
                    "time","way","day","hour","minute",
                    "more","least","most") or \
                    _sing_word(tok) in _UNITS or \
                    not tok.endswith("s"):
                continue
            noun=_sing_word(tok); noun_word=tok
        score=0
        if noun in _ROLE_NOUNS:
            score+=3
        if noun in _OBJ_NOUNS:
            score-=3
        if re.search(r"\b"+re.escape(noun_word)+
                     r"\b[^.]{0,40}\b(see|sees|hear|hears|"
                     r"say|says|know|knows|wear|wears|each)\b",
                     low):
            score+=2
        if re.search(r"\beach\b[^.]{0,30}\b"+
                     re.escape(noun), low):
            score+=1
        cands.append((score,m.start(),n,noun))
    named=[]
    nm=re.search(r"\b([A-Z][a-z]+(?:\s*,\s*[A-Z][a-z]+)+"
                 r"(?:\s*,?\s+and\s+[A-Z][a-z]+)?)\b", raw)
    if nm:
        named=[x.strip() for x in re.split(
            r",|\band\b", nm.group(1)) if x.strip()]
        named=[x for x in named if x.lower() not in
               ("the","each","everyone","nobody")]
    if cands:
        cands.sort(key=lambda c:(-c[0],c[1]))
        if cands[0][0]>0:
            _,_,n,role=cands[0]
            agents=[f"{role} {i+1}" for i in range(n)]
    if agents is None and len(named)>=2:
        agents=named; role="person"
    if agents is None:
        return None
    n=len(agents)
    if n>7:
        info={"agents":agents,"attribute":[],"visibility":"",
              "announcement":"","events":[],
              "surviving_worlds":None,"asked":"",
              "answer_or_alternatives":None,
              "assumptions_stated":False}
        return _we_result(
            "low_confidence",0.35,"",
            f"{n} {role}s would need {2**n} possible "
            "assignments enumerated; my world-elimination "
            "cap is 7 agents (128 worlds), so I will not "
            "guess past it",
            f"Can the group be split, or is there a pool "
            f"constraint that cuts the {2**n} assignments "
            "down?", info)
    # --- binary attribute pair, stated in the task
    pair=None; pool=None; obj=""
    pm=re.search(r"\b(two|three|four|five|six|seven|\d+)\s+"
                 r"([a-z][a-z-]{2,})\s+and\s+"
                 r"(two|three|four|five|six|seven|\d+)\s+"
                 r"([a-z][a-z-]{2,})\s+([a-z][a-z-]{2,})\b",
                 low)
    if pm and _sing_word(pm.group(5)) in _OBJ_NOUNS:
        pair=[pm.group(2),pm.group(4)]
        pool={pair[0]:_we_num(pm.group(1)),
              pair[1]:_we_num(pm.group(3))}
        obj=_sing_word(pm.group(5))
    if pair is None:
        for m in re.finditer(
                r"\b(?:either\s+)?([a-z][a-z-]{2,})\s+or\s+"
                r"(not\s+)?([a-z][a-z-]{2,})\b", low):
            a,b=m.group(1),m.group(3)
            if a in _WE_STOP_PAIR or b in _WE_STOP_PAIR:
                continue
            if m.group(2) and a==b:
                pair=[a,"not "+a]; inferred=True
            elif a!=b:
                pair=[a,b]
            if pair:
                # object noun near the pair, if stated
                seg=low[max(0,m.start()-60):m.end()+40]
                for w in re.findall(r"[a-z]+",seg):
                    if _sing_word(w) in _OBJ_NOUNS:
                        obj=_sing_word(w); break
                break
    # announcement / public constraint
    ann=None; ann_text=""
    am=re.search(r"\b(at least|at most|exactly|no more "
                 r"than|no fewer than)\s+"
                 r"(one|two|three|four|five|six|seven|\d+)\b"
                 r"[^.]{0,60}?\b([a-z][a-z-]{2,})\b", low)
    if am:
        k=_we_num(am.group(2)); val=am.group(3)
        kind={"at least":"at_least","no fewer than":"at_least",
              "at most":"at_most","no more than":"at_most",
              "exactly":"exactly"}[am.group(1)]
        if pair is None and val not in _WE_STOP_PAIR \
                and _sing_word(val) not in _OBJ_NOUNS:
            pair=[val,"not "+val]; inferred=True
        if pair and val in pair:
            ann=(kind,k,val)
            ann_text=f"{am.group(1)} {k} {val}"
        elif pair:
            # "at least one hat is green": value follows
            vm=re.search(r"\bis\s+([a-z][a-z-]{2,})\b",
                         low[am.start():am.end()+30])
            if vm and vm.group(1) in pair:
                ann=(kind,k,vm.group(1))
                ann_text=(f"{am.group(1)} {k} "
                          f"{vm.group(1)}")
                if not obj and val not in pair:
                    obj=_sing_word(val)
    if pair is None:
        return None
    if not (ann or pool):
        # no public constraint: denials alone still
        # eliminate, but only with explicit visibility
        # (checked below); otherwise not this shape
        pass
    v,w=pair
    if not obj:
        om=re.search(r"\b(?:each|every|their|her|his|own)\s+"
                     r"(?:\w+\s+)?([a-z][a-z-]{2,})\b", low)
        if om and _sing_word(om.group(1)) in _OBJ_NOUNS:
            obj=_sing_word(om.group(1))
    # --- visibility topology
    visibility=""; sees=None
    if re.search(r"(in a (line|queue|row)|standing in line|"
                 r"sees? only (those|the ones|the \w+) "
                 r"(in front|ahead)|only (those|the ones) "
                 r"(in front|ahead))", low):
        visibility="line"
        # order as listed: first = back of the line,
        # each sees those ahead (higher index)
        sees={i:[j for j in range(n) if j>i]
              for i in range(n)}
    elif re.search(
            r"(each (?:one )?(?:can )?sees? (?:the )?other|"
            r"each (?:can )?sees? (?:all )?(?:the )?others|"
            r"everyone (?:can )?sees? everyone else|"
            r"each (?:can )?sees? every other|"
            r"sees? each other'?s|"
            r"all (?:can )?see each other|"
            r"each sees? the other \w+|"
            r"can see (?:the )?others?'?|"
            r"sees? (?:the )?others?'? \w+ but not|"
            r"each (?:\w+ )?sees? (?:the )?rest)", low):
        visibility="all-see-all-but-own"
        sees={i:[j for j in range(n) if j!=i]
              for i in range(n)}
    elif named and len(agents)==len(named):
        sees={i:[] for i in range(n)}; found=False
        for i,name in enumerate(named):
            sm=re.search(re.escape(name)+
                         r"\s+(?:can\s+)?sees?\s+([^.]{0,60})",
                         raw)
            if sm:
                for j,other in enumerate(named):
                    if j!=i and other in sm.group(1):
                        sees[i].append(j); found=True
        if found:
            visibility="stated-pairs"
        else:
            sees=None
    info_base={"agents":agents,"attribute":pair,
               "visibility":visibility,
               "announcement":ann_text or
                   (f"pool {pool}" if pool else ""),
               "events":[],"surviving_worlds":None,
               "asked":"","answer_or_alternatives":None,
               "assumptions_stated":False}
    if sees is None:
        if ann or pool:
            thing=obj or "attribute"
            return _we_result(
                "low_confidence",0.35,"",
                f"who can see whose {thing} is not stated; "
                "the denials only eliminate assignments "
                "once that visibility is fixed, so any "
                f"count of {v} would be a guess",
                f"Who can see whose {thing} -- does each "
                f"{role} see all the others but not their "
                "own, or only some of them?", info_base)
        return None
    # assumptions: truthful + logical + public hearing
    logical=bool(re.search(r"(perfectly logical|perfect "
                 r"logicians?|perfectly rational|flawless "
                 r"reasoning)", low))
    truthful=bool(re.search(r"(truthful|nobody lies|no one "
                  r"lies|always honest|never lie)", low))
    public=bool(re.search(r"(everyone hears|all hear|"
                r"announced publicly|publicly announced|"
                r"told (?:them|everyone|all)|in front of "
                r"(?:all|everyone)|hears every)", low))
    assumptions_stated=logical and truthful
    # --- speech events, in text order
    events=[]  # (pos, label, mode, speakers, kind, value)
    # simultaneous rounds: nobody/no one knows|answers
    for m in re.finditer(
            r"\b(nobody|no one|none of them|not one of them)"
            r"\s+(knows|answers|steps forward|speaks|"
            r"can tell)\b", low):
        pre=low[max(0,m.start()-70):m.start()]
        rm=re.search(r"(first|second|third|fourth|fifth|"
                     r"round\s*\d+|\d+(?:st|nd|rd|th)\s+round)"
                     r"[^.]*$", pre)
        label=(rm.group(1)+" round silence" if rm and
               "round" not in rm.group(1) else
               (rm.group(1)+" silence" if rm else
                "a silent round"))
        events.append((m.start(),label,"simultaneous",
                       list(range(n)),"denial",None))
    # value-group knows: "the striped keepers know"
    for val in pair:
        for m in re.finditer(
                r"\bthe\s+"+re.escape(val)+r"\s+"
                r"(?:\w+\s+)?(know|knows|step forward|"
                r"steps forward|answer|answers)\b", low):
            only=bool(re.search(r"\bonly\s+the\s+"
                      +re.escape(val)+r"\b",
                      low[max(0,m.start()-10):m.start()+10]))
            events.append((m.start(),
                f"the {val} {role}s know","value-group",
                val,"knows-only" if only else "knows",val))
    # everyone/all know
    for m in re.finditer(r"\b(everyone|all of them|each one)"
                         r"\s+(knows|answers)\b", low):
        events.append((m.start(),"everyone knows",
                       "simultaneous",list(range(n)),
                       "knows",None))
    # ordinal sequential denial / knows
    for m in re.finditer(
            r"\bthe\s+(first|second|third|fourth|fifth|"
            r"sixth|seventh|last)(?:\s+\w+)?\s+"
            r"(?:says?\s+(?:she\s+|he\s+|they\s+)?|"
            r"answers?\s+)?"
            r"(does ?n'?t know|does not know|cannot tell|"
            r"can'?t tell|stays silent|does not answer|"
            r"knows?(?:\s+(?:hers|his|theirs|her|his|their)"
            r"(?:\s+\w+)?\s+is\s+([a-z][a-z-]{2,}))?|"
            r"says?\s+(?:hers|his|theirs)\s+is\s+"
            r"([a-z][a-z-]{2,}))", low):
        idx=(n-1 if m.group(1)=="last"
             else _ORD[m.group(1)])
        if idx>=n:
            continue
        body=m.group(2)
        val=m.group(3) or m.group(4)
        if body.startswith(("knows","know","says")) and \
                "know" in body or val:
            kind="knows"
        else:
            kind="denial"
        if "know" in body and ("n't" in body or
                               "not" in body):
            kind="denial"; val=None
        label=(f"the {m.group(1)} {role} "+
               ("knows"+(f" theirs is {val}" if val else "")
                if kind=="knows" else "does not know"))
        events.append((m.start(),label,"sequential",
                       [idx],kind,val))
    # "first two say they don't know" (sequential pair)
    for m in re.finditer(
            r"\bthe\s+first\s+(two|three|four)\s+"
            r"(?:\w+\s+)?(?:say|says)\s+(?:they\s+)?"
            r"(?:do ?n'?t know|does not know|do not know)",
            low):
        k=_we_num(m.group(1)) or 2
        for i in range(min(k,n)):
            events.append((m.start()+i,
                f"{agents[i]} does not know","sequential",
                [i],"denial",None))
    # named speakers
    if named and agents==named:
        for i,name in enumerate(named):
            for m in re.finditer(
                    re.escape(name)+r"\s+(?:says\s+)?"
                    r"(does ?n'?t know|does not know|"
                    r"cannot tell|knows?(?:\s+(?:hers|his|"
                    r"theirs)(?:\s+\w+)?\s+is\s+"
                    r"([a-z][a-z-]{2,}))?)", raw):
                body=m.group(1); val=m.group(2)
                kind=("denial" if ("n't" in body or
                      "not" in body or "cannot" in body)
                      else "knows")
                events.append((m.start(),
                    f"{name} "+("knows"+(f" theirs is {val}"
                    if val else "") if kind=="knows"
                    else "does not know"),
                    "sequential",[i],kind,val))
    # dedupe overlapping (same pos bucket + kind)
    events.sort(key=lambda e:e[0])
    dedup=[]
    for e in events:
        if dedup and abs(e[0]-dedup[-1][0])<25 and \
                e[4]==dedup[-1][4] and e[2]==dedup[-1][2]:
            continue
        dedup.append(e)
    events=dedup
    if not events:
        if denial and (ann or pool):
            return _we_result(
                "low_confidence",0.35,"",
                "someone is said not to know, but who spoke "
                "and in what order (together in rounds, or "
                "one after another) is not stated; that "
                "order changes which assignments the "
                "denials eliminate",
                "Were they asked together in rounds, or "
                "one after another -- and who said they "
                "did not know, in what order?", info_base)
        return None
    # --- elimination core
    worlds=[tuple((bits>>i)&1 for i in range(n))
            for bits in range(2**n)]  # 1 = v, 0 = w
    trace=[]
    if pool:
        before=len(worlds)
        worlds=[x for x in worlds
                if sum(x)<=pool.get(v,n)
                and (n-sum(x))<=pool.get(w,n)]
        trace.append((f"the shown pool ({pool.get(v)} {v}, "
                      f"{pool.get(w)} {w})",
                      before,len(worlds)))
    if ann:
        kind,k,val=ann
        vi=1 if val==v else 0
        def _cnt(x):
            return sum(1 for b in x if b==vi)
        before=len(worlds)
        if kind=="at_least":
            worlds=[x for x in worlds if _cnt(x)>=k]
        elif kind=="at_most":
            worlds=[x for x in worlds if _cnt(x)<=k]
        else:
            worlds=[x for x in worlds if _cnt(x)==k]
        trace.append((f"the announcement ({ann_text})",
                      before,len(worlds)))
    def knows_own(world, s, pool_worlds):
        mine={x[s] for x in pool_worlds
              if all(x[j]==world[j] for j in sees[s])}
        return mine  # singleton => knows that value
    empty_at=None
    for ei,(pos,label,mode,speakers,kind,val) in \
            enumerate(events):
        before=len(worlds)
        survivors=[]
        for world in worlds:
            ok=True
            if mode=="value-group":
                vi=1 if speakers==v else 0
                for s in range(n):
                    mine=knows_own(world,s,worlds)
                    if world[s]==vi:
                        if mine!={vi}:
                            ok=False; break
                    elif kind=="knows-only" and len(mine)==1:
                        ok=False; break
            else:
                for s in speakers:
                    mine=knows_own(world,s,worlds)
                    if kind=="denial" and len(mine)==1:
                        ok=False; break
                    if kind=="knows":
                        if len(mine)!=1:
                            ok=False; break
                        if val in pair and \
                                world[s]!=(1 if val==v else 0):
                            ok=False; break
            if ok:
                survivors.append(world)
        worlds=survivors
        counts=sorted({sum(x) for x in worlds})
        trace.append((label,before,len(worlds),
                      counts))
        if not worlds:
            empty_at=(ei,label)
            break
    # --- asked quantity
    asked_kind="assignments"; asked_val=v; asked_agent=None
    hm=re.search(r"\bhow many\b[^?]{0,50}?\b("+
                 re.escape(v)+r"|"+re.escape(w)+r")\b", low)
    if hm or re.search(r"\bhow many\b", low):
        asked_kind="count"
        asked_val=hm.group(1) if hm else v
    elif re.search(r"\b(who|which)\b[^?]{0,50}\b("+
                   re.escape(v)+r"|"+re.escape(w)+r")\b",
                   low):
        asked_kind="who"
        asked_val=re.search(r"\b(who|which)\b[^?]{0,50}\b("+
                   re.escape(v)+r"|"+re.escape(w)+r")\b",
                   low).group(2)
    else:
        om=re.search(r"\b(?:what|which)\b[^?]{0,40}?"
                     r"\b(first|second|third|fourth|fifth|"
                     r"sixth|seventh|last)\b", low)
        if om:
            asked_kind="agent-value"
            asked_agent=(n-1 if om.group(1)=="last"
                         else _ORD[om.group(1)])
    def answer_of(world):
        if asked_kind=="count":
            vi=1 if asked_val==v else 0
            return sum(1 for b in world if b==vi)
        if asked_kind=="who":
            vi=1 if asked_val==v else 0
            return tuple(agents[i] for i in range(n)
                         if world[i]==vi)
        if asked_kind=="agent-value" and \
                asked_agent is not None and asked_agent<n:
            return v if world[asked_agent]==1 else w
        return world
    info=dict(info_base)
    info.update({
        "visibility":visibility,
        "events":[{"speaker":e[1],"type":e[4],
                   "mode":e[2],
                   "worlds_before":t[1],
                   "worlds_after":t[2]}
                  for e,t in zip(events,
                      [x for x in trace
                       if len(x)==4])],
        "surviving_worlds":len(worlds),
        "asked":asked_kind,
        "assumptions_stated":assumptions_stated})
    thing=({"scarf":"scarves"}.get(obj,obj+"s")
           if obj else "attributes")
    # trace clauses composed from actual counts/bounds
    clauses=[]
    for t in trace:
        if len(t)==3:
            clauses.append(f"{t[0]} left {t[2]} of {t[1]} "
                           "assignments")
        else:
            label,before,after,counts=t
            bound=""
            if counts and len(counts)>1:
                bound=(f", so the {v} count is now between "
                       f"{counts[0]} and {counts[-1]}")
            elif counts:
                bound=f", so the {v} count is now {counts[0]}"
            clauses.append(f"{label} removed {before-after} "
                           f"of {before} assignments "
                           f"({before} -> {after}){bound}")
    trace_text="; ".join(clauses)
    assume_note=("" if assumptions_stated else
        "Assuming truthful, perfectly logical speakers "
        "who all hear every answer: ")
    if empty_at is not None:
        ei,label=empty_at
        info["answer_or_alternatives"]=[]
        return _we_result(
            "low_confidence",0.35,"",
            f"no assignment survives: {label} emptied the "
            f"set ({trace_text}). So one stated assumption "
            f"fails -- someone could see their own "
            f"{obj or 'attribute'}, an answer was not "
            "truthful, or the announcement was not heard "
            "by all",
            "Which of those could be wrong -- own-"
            "visibility, truthfulness, or everyone hearing "
            "the announcement and answers?", info)
    answers={answer_of(x) for x in worlds}
    if len(answers)==1:
        ans=next(iter(answers))
        info["answer_or_alternatives"]=(
            list(ans) if isinstance(ans,tuple) else ans)
        if asked_kind=="count":
            head=(f"Exactly {ans} of the {n} {role}s "
                  f"have {asked_val} {thing}.")
        elif asked_kind=="who":
            head=(f"The {asked_val} {role}s are "
                  f"{', '.join(ans) if ans else 'none of them'}.")
        elif asked_kind=="agent-value":
            head=(f"{agents[asked_agent]} has the {ans} "
                  f"{obj or 'attribute'}.")
        else:
            desc=", ".join(f"{agents[i]} {v if b else w}"
                           for i,b in enumerate(ans))
            head=f"The surviving assignment is {desc}."
        conf=0.74
        if inferred:
            conf=min(conf,0.68)
        if not assumptions_stated:
            conf=min(conf,0.62)
        text=(assume_note+head+" Elimination: "
              +trace_text+".")
        return _we_result("done",conf,text,None,"",info)
    # underdetermined: name surviving alternatives and
    # compute whether one more round would settle it
    alt=sorted(answers, key=lambda a:str(a))
    info["answer_or_alternatives"]=[
        list(a) if isinstance(a,tuple) else a for a in alt]
    agreed=[f"{agents[i]} is {v if worlds[0][i] else w}"
            for i in range(n)
            if len({x[i] for x in worlds})==1]
    agreed_text=(" What every surviving assignment agrees "
                 "on: "+"; ".join(agreed)+"." if agreed
                 else "")
    if asked_kind=="count":
        alt_text=" or ".join(str(a) for a in alt)
        reason=(f"the stated events do not fix the count: "
                f"{alt_text} {asked_val} {thing} all "
                f"survive ({len(worlds)} assignments; "
                f"{trace_text}).{agreed_text}")
    elif asked_kind=="who":
        alt_text="; or ".join(
            ", ".join(a) if a else "none" for a in alt)
        reason=(f"more than one set survives everything "
                f"stated: {alt_text} ({len(worlds)} "
                f"assignments; {trace_text}).{agreed_text}")
    else:
        reason=(f"{len(worlds)} assignments survive "
                f"everything stated and they disagree on "
                f"the asked value ({trace_text})")
    # next-round settling check, computed not asserted
    patterns={}
    for world in worlds:
        pat=tuple(1 if len(knows_own(world,s,worlds))==1
                  else 0 for s in range(n))
        patterns.setdefault(answer_of(world),set()).add(pat)
    pat_sets=list(patterns.values())
    settles=all(not (pat_sets[i]&pat_sets[j])
                for i in range(len(pat_sets))
                for j in range(i+1,len(pat_sets)))
    if settles and len(pat_sets)>1:
        curiosity=("One more simultaneous round settles "
                   "it: who would know next round differs "
                   "between the surviving cases. What "
                   "happens in that round?")
    else:
        curiosity=(f"What is one more stated fact -- a "
                   f"further answer, or the exact {v} "
                   "count? The surviving assignments "
                   "differ only there.")
    return _we_result("low_confidence",0.35,"",reason,
                      curiosity,info)


# --- underdetermined-quantity fast path (loop99-37) -------
# Research basis (research/loop99-37): underdetermination
# is unknowns > independent relations; the operational
# proof is two completions satisfying every stated
# condition but giving different asked values -- the
# variables differing between witnesses are exactly the
# missing operands. Rehder (1999): missing-information
# detection needs a deliberate gate, and the hint also
# causes false abstention on solvable problems, so this
# gate runs its schema solver first (derivable => None,
# the operator path owns the answer) and cross-checks
# operator coverage when several numerals are stated.
# Chow (1970) / selective classification: a reject decided
# from the text must be cheap and exact -- milliseconds,
# naming operands, never grounding vocabulary. Wording is
# composed from the bound schema's roles, the task's own
# nouns/units and the verified witness pair.
def _uq_result(schema, asked_name, dof, missing, witnesses,
               witness_texts, asked_values, sufficient,
               curiosity_ask):
    """Verify witnesses differ on the asked value, then
    compose the abstention from them. Witness relation
    checks happen in each schema before this is called."""
    if len(set(asked_values))<2:
        return None
    miss_text=" and ".join(missing)
    suff_text="; ".join(
        "stating "+" plus ".join(s)+" settles it"
        for s in sufficient)
    reason=(f"the stated facts do not fix {asked_name}: "
            f"{miss_text} {'is' if len(missing)==1 else 'are'} "
            f"not stated. Both completions fit everything "
            f"stated -- {witness_texts[0]}; "
            f"{witness_texts[1]} -- but they give different "
            f"values for {asked_name} "
            f"({_fmt(asked_values[0])} vs "
            f"{_fmt(asked_values[1])}). {suff_text}.")
    return {"status":"low_confidence","confidence":0.35,
            "text":"","reason":reason,
            "curiosity":curiosity_ask,
            "underdetermination":{
                "asked":asked_name,"schema":schema,
                "degrees_of_freedom":dof,
                "missing_operands":missing,
                "witnesses":witnesses,
                "sufficient_additions":sufficient}}

def _uq_nums(low):
    return [float(x) for x in re.findall(
        r"\b\d+(?:\.\d+)?\b", low)]

def _uq_unit(low):
    m=re.search(r"\b(cm|mm|metres?|meters?|litres?|liters?|"
                r"kg|grams?|rupees?|dollars?|pounds?|euros?|"
                r"hours?|minutes?|seconds?|km)\b", low)
    return _sing_word(m.group(1)) if m else ""

def underdetermined_quantity(task):
    """Exact missing-operand abstention for a pure quantity
    question whose bound relation schema is underdetermined,
    or None (no schema bound, derivable from stated
    operands, design/walls task, or operator already covers
    the asked quantity). Never invents a default operand,
    never relaxes a stated comparative/constraint."""
    raw=str(task or "")
    low=raw.lower().replace(","," ")
    low=re.sub(r"\s+"," ",low)
    if len(low.split())>55:
        return None
    if re.search(r"\b(design|invent|devise|recruit|hire|"
                 r"strategy|mechanism|plan|organise|"
                 r"organize|reduce|increase|improve|grow|"
                 r"should we|how to)\b", low):
        return None
    if not re.search(r"\b(how|what|which)\b", low):
        return None
    nums=_uq_nums(low)
    unit=_uq_unit(low)
    u=(" "+unit+("" if unit in ("cm","mm","kg","km")
                  or unit.endswith("s") else "s")
       if unit else "")
    res=None
    # ---- percent of base
    pm=re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", low)
    # probability percent is not percent-of-base: a
    # forecast chance ("70 percent chance of rain") has
    # no original price; reading it as price arithmetic
    # misstates what the task even is
    _prob_ctx = bool(re.search(
        r"\b(chance|forecast|probability|likely|odds|"
        r"certain|uncertain)\b", low)) and not re.search(
        r"\b(price|discount|sale|cost|rupees?|rs)\b", low)
    if pm and not _prob_ctx and re.search(
            r"\b(reduced|discount|off|sale|"
            r"increase|increased|more|less|of)\b",
            low):
        pct=float(pm.group(1))
        base_m=re.search(
            r"(?:originally|original price(?: is| was)?|"
            r"costs?|priced at|price is|was)\s*"
            r"(\d+(?:\.\d+)?)", low)
        part_m=re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent)"
                         r"\s+of\s+(?:a|the|some)\b[^?]{0,40}"
                         r"\bis\s+(\d+(?:\.\d+)?)", low)
        if base_m or part_m:
            return None  # derivable
        noun_m=re.search(r"\b(?:a|an|the)\s+([a-z]+)\s+is\s+"
                         r"(?:reduced|discounted)", low)
        thing=noun_m.group(1) if noun_m else "item"
        reduced=bool(re.search(r"\b(reduced|discount|off|"
                               r"less|sale)\b", low))
        asked_name=(f"the sale price of the {thing}"
                    if reduced else
                    f"the resulting amount for the {thing}")
        missing=[f"the original price of the {thing}"]
        wits=[]; texts=[]; vals=[]
        for base in (1000.0,500.0):
            val=base*(1-pct/100.0) if reduced else \
                base*(1+pct/100.0)
            assert abs(val-base*(1-pct/100.0 if reduced
                                 else 1+pct/100.0))<1e-9
            wits.append({"original_price":base,
                         "asked_value":val})
            texts.append(f"an original price of {_fmt(base)}"
                         f"{u} gives {_fmt(val)}{u}")
            vals.append(val)
        res=_uq_result("percent-of-base",asked_name,1,
            missing,wits,texts,vals,[missing],
            f"What was the original price of the {thing}? "
            f"With that one number the {_fmt(pct)}% change "
            "fixes the answer exactly.")
    # ---- average: individual asked, distribution missing
    if res is None:
        am=re.search(r"\b(two|three|four|five|six|seven|"
                     r"eight|nine|ten|\d+)\s+([a-z][a-z-]{2,})"
                     r"(?:\s+([a-z][a-z-]{2,}))?"
                     r"[^.]{0,40}?\baverage(?:s|d)?\s+"
                     r"(\d+(?:\.\d+)?)", low)
        if am and re.search(r"\b(highest|lowest|best|worst|"
                            r"first|last|one of|each)\b", low):
            n=_we_num(am.group(1))
            noun=_sing_word(am.group(3) or am.group(2))
            mean=float(am.group(4))
            if n and n>=2:
                extreme=("highest" if re.search(
                    r"\b(highest|best)\b",low) else
                    "lowest" if re.search(
                    r"\b(lowest|worst)\b",low) else "first")
                step=10.0 if mean>=20 else max(1.0,mean/4)
                if extreme=="lowest":
                    w1=[mean]*n
                    w2=[mean-(n-1)*step]+[mean+step]*(n-1)
                    vals=[min(w1),min(w2)]
                elif extreme=="highest":
                    w1=[mean]*n
                    w2=[mean+(n-1)*step]+[mean-step]*(n-1)
                    vals=[max(w1),max(w2)]
                else:
                    w1=[mean]*n
                    w2=[mean+(n-1)*step]+[mean-step]*(n-1)
                    vals=[w1[0],w2[0]]
                for wset in (w1,w2):
                    assert abs(sum(wset)/n-mean)<1e-9
                asked_name=f"the {extreme} {noun}"
                missing=[f"the individual {noun}s "
                         f"(how the total is distributed "
                         f"among the {n})"]
                texts=[f"all {n} at {_fmt(mean)} gives "
                       f"{extreme} {_fmt(vals[0])}",
                       f"{_fmt(w2[0])} with the rest at "
                       f"{_fmt(w2[1])} also averages "
                       f"{_fmt(mean)} but gives {extreme} "
                       f"{_fmt(vals[1])}"]
                res=_uq_result("average",asked_name,n-1,
                    missing,
                    [{"values":w1,"asked_value":vals[0]},
                     {"values":w2,"asked_value":vals[1]}],
                    texts,vals,
                    [[f"the other {n-1} {noun}s"]],
                    f"What are the other {noun}s? The "
                    f"average {_fmt(mean)} over {n} fixes "
                    f"only their total ({_fmt(mean*n)}), "
                    f"not the {extreme} one.")
        elif am and re.search(r"\btotal\b", low):
            return None  # mean x n derivable
    # ---- rectangle
    if res is None and "rectangle" in low:
        area_m=re.search(r"area\s+(?:is\s+|of\s+)?"
                         r"(\d+(?:\.\d+)?)", low)
        per_m=re.search(r"perimeter\s+(?:is\s+|of\s+)?"
                        r"(\d+(?:\.\d+)?)", low)
        side_m=re.search(r"\b(length|width)\s+(?:is\s+)?"
                         r"(\d+(?:\.\d+)?)", low)
        diff_m=re.search(r"length\s+is\s+(\d+(?:\.\d+)?)\s*"
                         r"(?:\w+\s+)?(?:more|greater|longer)"
                         r"\s+than\s+(?:the\s+)?width", low)
        _qseg=next((x for x in reversed(low.split("."))
                    if "?" in x), low)
        asked_side=re.search(r"\b(width|length|side)\b",
                             _qseg)
        if area_m and (side_m or diff_m):
            return None
        if per_m and (side_m or diff_m):
            return None
        if asked_side and area_m and not side_m:
            area=float(area_m.group(1))
            other="length" if asked_side.group(1)=="width" \
                else "width"
            wits=[];texts=[];vals=[]
            for div in (4.0,5.0):
                side=area/div if div else area
                assert abs(side*div-area)<1e-9
                wits.append({other:div,"asked_value":side})
                texts.append(f"{other} {_fmt(div)}{u} gives "
                             f"{asked_side.group(1)} "
                             f"{_fmt(side)}{u}")
                vals.append(side)
            missing=[f"the {other} of the rectangle"]
            res=_uq_result("rectangle",
                f"the {asked_side.group(1)}",1,missing,
                wits,texts,vals,[missing],
                f"What is the {other}? Area {_fmt(area)} "
                f"alone is one equation in two sides.")
        elif asked_side and per_m and not side_m:
            per=float(per_m.group(1)); half=per/2
            wits=[];texts=[];vals=[]
            for frac in (0.25,0.4):
                side=half*frac; other_v=half-side
                assert abs(2*(side+other_v)-per)<1e-9
                wits.append({"other_side":other_v,
                             "asked_value":side})
                texts.append(f"sides {_fmt(side)}{u} and "
                             f"{_fmt(other_v)}{u} give "
                             f"perimeter {_fmt(per)}{u}")
                vals.append(side)
            missing=["one side of the rectangle"]
            res=_uq_result("rectangle",
                f"the {asked_side.group(1)}",1,missing,
                wits,texts,vals,[missing],
                f"What is one side? Perimeter {_fmt(per)} "
                "fixes only length plus width "
                f"({_fmt(half)}).")
        elif asked_side and diff_m and not area_m \
                and not per_m:
            diff=float(diff_m.group(1))
            wits=[];texts=[];vals=[]
            for width in (10.0,20.0):
                length=width+diff
                assert abs(length-width-diff)<1e-9
                val=width if asked_side.group(1)=="width" \
                    else length
                wits.append({"width":width,"length":length,
                             "asked_value":val})
                texts.append(f"width {_fmt(width)}{u} and "
                             f"length {_fmt(length)}{u} "
                             f"differ by {_fmt(diff)}")
                vals.append(val)
            missing=["the area or perimeter (or one side) "
                     "of the rectangle"]
            res=_uq_result("rectangle",
                f"the {asked_side.group(1)}",1,missing,
                wits,texts,vals,
                [["the area"],["the perimeter"],
                 ["one side"]],
                "What is the area, the perimeter, or one "
                f"side? The {_fmt(diff)} difference alone "
                "anchors neither side.")
        elif re.search(r"\barea\b[^?]*\?", low) \
                and not side_m and not area_m:
            wits=[{"length":3,"width":4,"asked_value":12},
                  {"length":5,"width":6,"asked_value":30}]
            for wit in wits:
                assert wit["length"]*wit["width"]== \
                    wit["asked_value"]
            missing=["the length and the width of the "
                     "rectangle"]
            res=_uq_result("rectangle","the area",2,missing,
                wits,["3 by 4 gives area 12",
                      "5 by 6 gives area 30"],[12,30],
                [["the length","the width"]],
                "What are the length and width? Neither "
                "side is stated.")
    # ---- part-whole split
    if res is None and re.search(
            r"\b(cut|split|divided|divide|sawn|broken)\b"
            r"[^.]{0,40}\binto\s+(two|2)\s+(parts|pieces)\b",
            low):
        obj_m=re.search(r"\b(?:a|an|the)\s+([a-z]+)\s+"
                        r"(?:\d+(?:\.\d+)?\s*\w*\s+)?"
                        r"(?:is\s+)?(?:cut|split|divided)",
                        low)
        obj=obj_m.group(1) if obj_m else "whole"
        total_m=re.search(r"(\d+(?:\.\d+)?)\s*"
                          r"(cm|mm|metres?|meters?|kg|grams?|"
                          r"litres?)?\s+(?:\w+\s+)?"
                          r"(?:is\s+)?(?:cut|split|divided)",
                          low)
        part_m=re.search(r"(longer|shorter|other)\s+part\s+"
                         r"is\s+(\d+(?:\.\d+)?)", low)
        diff_m=re.search(r"(?:differ(?:ence)?\s+(?:is\s+|of\s+)?|"
                         r"longer\s+by\s+|shorter\s+by\s+)"
                         r"(\d+(?:\.\d+)?)", low)
        asked_m=re.search(r"\b(shorter|longer)\s+part\b[^?]*\?",
                          low)
        asked_total=bool(re.search(r"\b(total|whole|"
                                   r"original)\b[^?]*\?", low))
        if total_m and (part_m or diff_m):
            return None  # derivable
        if part_m and diff_m:
            return None
        shorter_asked=not asked_m or \
            asked_m.group(1)=="shorter"
        asked_name=(f"the {'shorter' if shorter_asked else 'longer'} "
                    "part" if not asked_total else
                    f"the total length of the {obj}")
        total_name=f"the total length of the {obj}"
        diff_name="the difference between the two parts"
        if total_m and not part_m and not diff_m:
            total=float(total_m.group(1))
            wits=[];texts=[];vals=[]
            for frac in (0.4,0.3):
                shorter=total*frac; longer=total-shorter
                assert abs(shorter+longer-total)<1e-9
                assert longer>shorter
                val=shorter if shorter_asked else longer
                wits.append({"total":total,
                             "shorter":shorter,
                             "longer":longer,
                             "asked_value":val})
                texts.append(f"parts {_fmt(shorter)}{u} and "
                             f"{_fmt(longer)}{u} sum to "
                             f"{_fmt(total)}{u}")
                vals.append(val)
            missing=[diff_name]
            res=_uq_result("part-whole-split",asked_name,1,
                missing,wits,texts,vals,
                [[diff_name],["the ratio of the parts"],
                 ["either part"]],
                f"By how much is one part longer? The total "
                f"{_fmt(total)}{u} alone leaves the split "
                "free.")
        elif diff_m and not total_m and not part_m:
            diff=float(diff_m.group(1))
            wits=[];texts=[];vals=[]
            for total in (diff*5,diff*7):
                shorter=(total-diff)/2; longer=total-shorter
                assert abs(longer-shorter-diff)<1e-9
                val=(total if asked_total else
                     shorter if shorter_asked else longer)
                wits.append({"total":total,
                             "shorter":shorter,
                             "longer":longer,
                             "asked_value":val})
                texts.append(f"total {_fmt(total)}{u} gives "
                             f"parts {_fmt(shorter)}{u} and "
                             f"{_fmt(longer)}{u}")
                vals.append(val)
            missing=[total_name]
            res=_uq_result("part-whole-split",asked_name,1,
                missing,wits,texts,vals,
                [[total_name],["either part"]],
                f"What is {total_name}? The difference "
                f"{_fmt(diff)}{u} alone anchors neither "
                "part.")
        elif not total_m and not part_m and not diff_m:
            wits=[];texts=[];vals=[]
            for total,diff in ((30.0,6.0),(30.0,10.0)):
                shorter=(total-diff)/2; longer=total-shorter
                assert longer>shorter and \
                    abs(shorter+longer-total)<1e-9
                val=(total if asked_total else
                     shorter if shorter_asked else longer)
                if asked_total:
                    total=total if diff==6.0 else 40.0
                    shorter=(total-diff)/2
                    longer=total-shorter
                    val=total
                wits.append({"total":total,"difference":diff,
                             "shorter":shorter,
                             "longer":longer,
                             "asked_value":val})
                texts.append(f"total {_fmt(total)}{u} with "
                             f"difference {_fmt(diff)}{u} "
                             f"gives shorter "
                             f"{_fmt(shorter)}{u}")
                vals.append(val)
            missing=[total_name,diff_name]
            res=_uq_result("part-whole-split",asked_name,2,
                missing,wits,texts,vals,
                [[total_name,diff_name],
                 [total_name,"the ratio of the parts"],
                 ["either part",diff_name]],
                f"What is {total_name}, and by how much "
                "is one part longer? Either alone still "
                "leaves the split free; together they fix "
                "it.")
    # ---- ratio without total/other part
    if res is None:
        rm=re.search(r"\b([a-z][a-z-]{2,})\s+and\s+"
                     r"([a-z][a-z-]{2,})\b[^.]{0,40}?"
                     r"\b(\d+(?:\.\d+)?)\s*(?:to|:)\s*"
                     r"(\d+(?:\.\d+)?)\b", low)
        if rm and re.search(r"\bhow (?:much|many)\b", low):
            a_name,b_name=rm.group(1),rm.group(2)
            ra,rb=float(rm.group(3)),float(rm.group(4))
            total_m=re.search(r"total[^.]{0,30}?"
                              r"(\d+(?:\.\d+)?)|"
                              r"(\d+(?:\.\d+)?)\s*\w*\s+"
                              r"(?:in total|altogether|of mix)",
                              low)
            part_m=re.search(r"(\d+(?:\.\d+)?)\s*\w*\s+of\s+"
                             r"(?:"+a_name+r"|"+b_name+r")\b",
                             low)
            if total_m or part_m:
                return None
            asked_b=b_name in low.split("?")[0].split(
                "how")[-1] if "how" in low else False
            asked_name=(f"the amount of {b_name if asked_b else a_name}")
            share=(rb if asked_b else ra)/(ra+rb)
            wits=[];texts=[];vals=[]
            for total in ((ra+rb)*100,(ra+rb)*200):
                val=total*share
                assert abs(val/total-share)<1e-9
                wits.append({"total":total,
                             "asked_value":val})
                texts.append(f"a total of {_fmt(total)}{u} "
                             f"gives {_fmt(val)}{u} of "
                             f"{b_name if asked_b else a_name}")
                vals.append(val)
            other=a_name if asked_b else b_name
            missing=["the total amount of the mix"]
            res=_uq_result("ratio",asked_name,1,missing,
                wits,texts,vals,
                [missing,[f"the amount of {other}"]],
                f"What is the total amount, or the amount "
                f"of {other}? The {_fmt(ra)} to {_fmt(rb)} "
                "ratio fixes shares, not amounts.")
    # ---- remainder / added, start missing
    if res is None and re.search(
            r"\b(poured out|taken out|removed|spent|gave away|"
            r"given away|sold|used up|drank|ate|lost|"
            r"poured in|added|put in)\b", low) and \
            re.search(r"\b(remain|remains|remaining|left|"
                      r"now|have)\b[^?]*\?", low):
        change_m=re.search(r"(\d+(?:\.\d+)?)\s*"
                           r"(litres?|liters?|kg|grams?|"
                           r"rupees?|dollars?|items?|"
                           r"[a-z]+)?\s+(?:are\s+|is\s+|were\s+)?"
                           r"(?:poured out|taken out|removed|"
                           r"spent|gave away|given away|sold|"
                           r"used up|poured in|added|put in)",
                           low)
        start_m=re.search(r"(?:holds?|has|had|contains?|"
                          r"starts? with|started with)\s+"
                          r"(\d+(?:\.\d+)?)", low)
        if start_m and change_m:
            return None  # derivable
        cont_m=re.search(r"\b(?:a|an|the)\s+([a-z]+)\s+"
                         r"(?:holds|has|contains)", low)
        cont=cont_m.group(1) if cont_m else "container"
        added=bool(re.search(r"\b(poured in|added|put in)\b",
                             low))
        asked_name=("how much is there now" if added
                    else "how much remains")
        if change_m and not start_m:
            change=float(change_m.group(1))
            wits=[];texts=[];vals=[]
            for remain in (7.0,15.0):
                start=remain-change if added else \
                    remain+change
                if start<=0:
                    start=change+remain
                    remain=start+change if added else remain
                check=start+change if added else \
                    start-change
                assert abs(check-remain)<1e-9
                wits.append({"starting_amount":start,
                             "change":change,
                             "asked_value":remain})
                texts.append(f"starting from {_fmt(start)}{u} "
                             f"gives {_fmt(remain)}{u}")
                vals.append(remain)
            missing=[f"the starting amount in the {cont}"]
            res=_uq_result("remainder",asked_name,1,missing,
                wits,texts,vals,[missing],
                f"How much did the {cont} hold at the "
                f"start? The {_fmt(change)}{u} "
                f"{'added' if added else 'removed'} alone "
                "cannot fix what remains.")
        elif not change_m and not start_m:
            wits=[{"starting_amount":20,"change":5,
                   "asked_value":25 if added else 15},
                  {"starting_amount":30,"change":5,
                   "asked_value":35 if added else 25}]
            for wit in wits:
                check=wit["starting_amount"]+(
                    wit["change"] if added
                    else -wit["change"])
                assert check==wit["asked_value"]
            missing=[f"the starting amount in the {cont}",
                     "the amount "+
                     ("added" if added else "removed")]
            res=_uq_result("remainder",asked_name,2,missing,
                wits,
                [f"starting 20{u} gives "
                 f"{wits[0]['asked_value']}{u}",
                 f"starting 30{u} gives "
                 f"{wits[1]['asked_value']}{u}"],
                [w["asked_value"] for w in wits],
                [missing],
                f"How much did the {cont} hold at the "
                "start, and how much was "+
                ("added?" if added else "removed?"))
    # ---- rate x time
    if res is None and re.search(
            r"\b(fills?|filling|empties|emptying|pumps?|"
            r"prints?|produces?|travels?|moves?)\b", low) and \
            re.search(r"\bhow long\b", low):
        rate_m=re.search(r"(\d+(?:\.\d+)?)\s*"
                         r"(litres?|liters?|kg|items?|pages?|"
                         r"km|metres?|meters?)?\s*"
                         r"(?:per|a|an|each)\s+"
                         r"(minute|hour|second|day)", low)
        vol_m=re.search(r"(\d+(?:\.\d+)?)[-\s]"
                        r"(litres?|liters?|kg|pages?|km)\s+"
                        r"(?:tank|container)\b|"
                        r"(?:tank|container|holds?|contains?)"
                        r"[^.]{0,25}?(\d+(?:\.\d+)?)\s*"
                        r"(litres?|liters?|kg|pages?|km)", low)
        if rate_m and vol_m:
            return None  # derivable duration
        cont_m=re.search(r"\b(?:a|an|the)\s+([a-z]+)\b[^.]{0,30}"
                         r"\b(?:tank|container)\b", low)
        tank="tank" if "tank" in low else "container"
        pump="pump" if "pump" in low else "machine"
        if rate_m and not vol_m:
            rate=float(rate_m.group(1)); per=rate_m.group(3)
            wits=[];texts=[];vals=[]
            for mins in (10.0,25.0):
                vol=rate*mins
                assert abs(vol/rate-mins)<1e-9
                wits.append({"volume":vol,
                             "asked_value":mins})
                texts.append(f"a volume of {_fmt(vol)}{u} "
                             f"takes {_fmt(mins)} {per}s")
                vals.append(mins)
            missing=[f"the volume of the {tank}"]
            res=_uq_result("rate-time","the filling time",
                1,missing,wits,texts,vals,[missing],
                f"What is the volume of the {tank}? At "
                f"{_fmt(rate)}{u} per {per} the time is "
                "volume divided by rate, and the volume "
                "is not stated.")
        elif vol_m and not rate_m:
            vol=float(vol_m.group(1) or vol_m.group(3))
            wits=[];texts=[];vals=[]
            for mins in (10.0,25.0):
                rate=vol/mins
                assert abs(vol/rate-mins)<1e-9
                wits.append({"rate_per_minute":rate,
                             "asked_value":mins})
                texts.append(f"a rate of {_fmt(rate)}{u} a "
                             f"minute takes {_fmt(mins)} "
                             "minutes")
                vals.append(mins)
            missing=[f"the rate of the {pump}"]
            res=_uq_result("rate-time","the filling time",
                1,missing,wits,texts,vals,[missing],
                f"How fast does the {pump} move it? The "
                f"volume {_fmt(vol)}{u} alone cannot fix "
                "a time.")
        elif not rate_m and not vol_m and \
                re.search(r"\b(pump|tank|machine|printer)\b",
                          low):
            wits=[{"volume":100,"rate_per_minute":10,
                   "asked_value":10},
                  {"volume":250,"rate_per_minute":10,
                   "asked_value":25}]
            for wit in wits:
                assert wit["volume"]/wit["rate_per_minute"]\
                    ==wit["asked_value"]
            missing=[f"the volume of the {tank}",
                     f"the rate of the {pump}"]
            res=_uq_result("rate-time","the filling time",
                2,missing,wits,
                ["volume 100 at rate 10 a minute takes "
                 "10 minutes",
                 "volume 250 at the same rate takes "
                 "25 minutes"],[10,25],[missing],
                f"What is the volume of the {tank}, and "
                f"how fast does the {pump} fill it? "
                "Neither operand is stated.")
    # ---- unit price
    if res is None and re.search(
            r"\bhow much\b[^?]{0,40}\b(cost|costs|pay)\b|"
            r"\bwhat (?:is|does)\b[^?]{0,40}\bcost\b", low):
        _qseg2=next((x for x in reversed(low.split("."))
                     if "?" in x), low)
        count_m=re.search(r"\b(\d+(?:\.\d+)?)\s+([a-z][a-z-]{2,})"
                          r"\b[^?]{0,30}\bcost", _qseg2)
        if count_m and _sing_word(count_m.group(2)) in (
                "rupee","dollar","pound","euro","litre",
                "kg","gram"):
            count_m=None
        price_m=re.search(r"(\d+(?:\.\d+)?)\s*"
                          r"(rupees?|dollars?|pounds?|euros?)?"
                          r"\s*(?:each|per\s+\w+|a\s+\w+)", low)
        if count_m and price_m:
            return None
        if count_m and not price_m:
            count=float(count_m.group(1))
            noun=_sing_word(count_m.group(2))
            wits=[];texts=[];vals=[]
            for price in (10.0,25.0):
                total=count*price
                assert abs(total/count-price)<1e-9
                wits.append({"price_each":price,
                             "asked_value":total})
                texts.append(f"at {_fmt(price)}{u} each, "
                             f"{_fmt(count)} {noun}s cost "
                             f"{_fmt(total)}{u}")
                vals.append(total)
            missing=[f"the price of one {noun}"]
            res=_uq_result("unit-price",
                f"the cost of {_fmt(count)} {noun}s",1,
                missing,wits,texts,vals,[missing],
                f"What does one {noun} cost? The count "
                f"{_fmt(count)} alone cannot fix a total.")
        elif price_m and not count_m:
            price=float(price_m.group(1))
            noun_m=re.search(r"\b([a-z][a-z-]{2,})s?\s+cost",
                             low)
            noun=_sing_word(noun_m.group(1)) if noun_m \
                else "item"
            wits=[];texts=[];vals=[]
            for count in (4.0,9.0):
                total=count*price
                wits.append({"count":count,
                             "asked_value":total})
                texts.append(f"{_fmt(count)} {noun}s cost "
                             f"{_fmt(total)}{u}")
                vals.append(total)
            missing=[f"how many {noun}s"]
            res=_uq_result("unit-price","the total cost",1,
                missing,wits,texts,vals,[missing],
                f"How many {noun}s? At {_fmt(price)}{u} "
                "each the total is count times price, and "
                "the count is not stated.")
    # ---- sum of parts
    if res is None and re.search(
            r"\b(in total|altogether|combined|all together)\b",
            low) and re.search(r"\bhow many\b", low):
        both=re.findall(r"(\d+(?:\.\d+)?)\s+([a-z][a-z-]{2,})",
                        low)
        pair_m=re.search(r"\b(?:has|have|contains?)\s+"
                         r"(?:\d+\s+)?([a-z][a-z-]{2,})\s+and\s+"
                         r"(?:\d+\s+|some\s+)?([a-z][a-z-]{2,})",
                         low)
        if pair_m and len(both)>=2:
            return None  # both parts stated
        if pair_m:
            a_name=_sing_word(pair_m.group(1))
            b_name=_sing_word(pair_m.group(2))
            known=None; known_name=""
            for val,name in both:
                if _sing_word(name) in (a_name,b_name):
                    known=float(val); known_name=_sing_word(name)
            if known is not None:
                other=b_name if known_name==a_name else a_name
                wits=[];texts=[];vals=[]
                for other_v in (3.0,8.0):
                    total=known+other_v
                    wits.append({known_name:known,
                                 other:other_v,
                                 "asked_value":total})
                    texts.append(f"{_fmt(other_v)} {other}s "
                                 f"gives total "
                                 f"{_fmt(total)}")
                    vals.append(total)
                missing=[f"the number of {other}s"]
                res=_uq_result("sum-of-parts","the total",1,
                    missing,wits,texts,vals,[missing],
                    f"How many {other}s are there? Only the "
                    f"{_fmt(known)} {known_name}s are "
                    "stated.")
            else:
                wits=[{a_name:3,b_name:4,"asked_value":7},
                      {a_name:5,b_name:4,"asked_value":9}]
                missing=[f"the number of {a_name}s",
                         f"the number of {b_name}s"]
                res=_uq_result("sum-of-parts","the total",2,
                    missing,wits,
                    [f"3 {a_name}s and 4 {b_name}s total 7",
                     f"5 {a_name}s and 4 {b_name}s total 9"],
                    [7,9],[missing],
                    f"How many {a_name}s and how many "
                    f"{b_name}s? Neither part is counted.")
    # ---- difference anchor: a - b = d, anchor missing
    if res is None:
        dm=re.search(r"\b([a-z][a-z-]{2,})\s+is\s+"
                     r"(\d+(?:\.\d+)?)\s*(?:\w+\s+)?"
                     r"(more|greater|heavier|older|taller|"
                     r"less|fewer|lighter|younger|shorter)"
                     r"\s+than\s+(?:the\s+|a\s+)?"
                     r"([a-z][a-z-]{2,})", low)
        if dm and re.search(r"\bhow (?:much|many|old|tall|"
                            r"heavy)\b|\bwhat\b", low) and \
                "rectangle" not in low and \
                not re.search(r"\b(cut|split|divided)\b", low):
            a_name,b_name=dm.group(1),dm.group(4)
            diff=float(dm.group(2))
            sign=1 if dm.group(3) in ("more","greater",
                    "heavier","older","taller") else -1
            # anchor value stated elsewhere?
            anchor_m=re.search(re.escape(b_name)+
                               r"\s+is\s+(\d+(?:\.\d+)?)", low)
            if anchor_m:
                return None
            wits=[];texts=[];vals=[]
            for anchor in (10.0,20.0):
                val=anchor+sign*diff
                assert abs((val-anchor)-sign*diff)<1e-9
                wits.append({b_name:anchor,
                             "asked_value":val})
                texts.append(f"if the {b_name} is "
                             f"{_fmt(anchor)}{u}, the "
                             f"{a_name} is {_fmt(val)}{u}")
                vals.append(val)
            missing=[f"the value for the {b_name} "
                     "(the anchor)"]
            res=_uq_result("difference-anchor",
                f"the {a_name}",1,missing,wits,texts,vals,
                [missing],
                f"What is the {b_name}? Being "
                f"{_fmt(diff)}{u} {dm.group(3)} than an "
                "unstated anchor fixes neither side.")
    if res is None:
        return None
    # operator-cover guard (Rehder false-abstention): with
    # several stated numerals an operator may already cover
    # the asked quantity derivably; never abstain over it.
    if len(nums)>=2 and res["underdetermination"][
            "schema"] not in ("percent-of-base","ratio",
                              "average"):
        try:
            words=low.split()
            ops=operator_candidates(
                task, problem_root(task,words,[]), words, [])
            for o in ops:
                der=o.get("derived") or {}
                if der.get("asked_rule") and isinstance(
                        der.get("asked_value"),(int,float)) \
                        and len(der)>=2:
                    return None
        except Exception:
            pass
    return res

# --- stated-quantity ledger (loop99-38).
# Research basis (research/loop99-38): Kintsch & Greeno
# 1985 -- solvers build a situation model (set frames:
# object, quantity, role) before choosing operations;
# keyword/direct-translation routing collapses when the
# surface nouns change. Kennedy units-as-types (ESOP
# 1994; POPL 1997): composition is type checking over a
# unit algebra -- count[G] x (X/count[G]) -> X, a rate
# times a horizon is a need, unlike sorts never compose
# and no conversion is invented. Stock-flow is an
# identity (end = stock + net x horizon); solving it for
# each stated bound enumerates the closing levers.
# Chow 1970 reject option: when the asked sort is not
# derivable from stated operands, abstain naming the
# exact missing operand instead of guessing -- and make
# that reject cheap (tier-0, milliseconds), not seconds
# of association ending in a grounding-blame reason.
# Defect closed: stock-flow / capacity-product /
# aggregate stated products routed by surface nouns --
# false-done ration headlines without verdicts, feasible
# aggregates emitting nothing, novel nouns vetoing
# arithmetic that never needed the graph. Every operand
# here traces to a stated span; wording composes from
# the ledger actually derived (verdict, derivation in
# dependency order, walls, smallest closing changes),
# or the mind abstains naming the missing piece.
_SQL_TIME={"hour":1.0/24,"hours":1.0/24,"day":1.0,"days":1.0,
           "week":7.0,"weeks":7.0,"month":30.0,"months":30.0,
           "morning":1.0,"night":1.0,
           "minute":1.0/1440,"minutes":1.0/1440,
           "second":1.0/86400,"seconds":1.0/86400}
_SQL_EVENTS={"trip","load","round","journey","run","visit",
             "crossing","shuttle","batch","sailing","flight",
             "delivery","pass"}
_SQL_SCALE={"g":("kg",0.001),"gram":("kg",0.001),
            "grams":("kg",0.001),"kilogram":("kg",1.0),
            "kilograms":("kg",1.0),"kg":("kg",1.0),
            "ml":("litre",0.001),"litre":("litre",1.0),
            "litres":("litre",1.0),"liter":("litre",1.0),
            "liters":("litre",1.0)}
_SQL_STOP={"a","an","the","and","or","of","to","in","on","for",
           "with","per","each","every","is","are","was","were",
           "will","would","can","could","must","should","at",
           "by","from","into","over","under","than","then",
           "that","this","it","its","be","been","has","have",
           "had","do","does","did","not","no","more","most",
           "all","any","one","two","day","days","hour","hours",
           "week","weeks","month","months"}

def _sql_norm_noun(w):
    w=_sing_word(str(w or ""))
    if w in _SQL_SCALE: return _SQL_SCALE[w][0]
    return w

def _sql_result(status,conf,text,reason,curiosity,ledger,
                verdict):
    return {"status":status,"confidence":conf,"text":text,
            "reason":reason,"curiosity":curiosity,
            "quantity_ledger":ledger,
            "quantity_verdict":verdict}

def stated_quantity_ledger(task):
    """Typed quantity ledger over stated operands only.
    Returns done (verdict + derivation), low_confidence
    naming the exact missing operand, or None (shape not
    present -- pipeline unchanged)."""
    low=str(task or "").lower().replace(",","")
    asked=asked_quantity(task)
    if not asked or asked["kind"] not in (
            "feasibility","duration","count_needed",
            "amount"):
        return None
    if re.search(r"\b(design|invent|imagine|create a|"
                 r"how (?:can|do|to) (?:we|i|you) (?:reduce|"
                 r"improve|make|build))\b",low) and \
            asked["kind"]!="feasibility":
        return None
    nodes=[]; relations=[]; missing=[]; unassigned=[]
    def node(role,value,noun,sort,bound,span,extra=None):
        n={"id":len(nodes)+1,"role":role,"value":value,
           "noun":noun,"sort":sort,"bound":bound,
           "span":span.strip()[:90]}
        if extra: n.update(extra)
        nodes.append(n); return n
    approx=bool(re.search(r"\b(about|roughly|around|nearly|"
                          r"almost|approx\w*)\s+\d",low))
    inflow_wall=bool(re.search(
        r"\bno (?:more |second |extra |further )?"
        r"(?:delivery|deliveries|refill|resupply|supply|"
        r"stock|water|fuel)?\b[^.]{0,30}?"
        r"\b(?:arrive|arrives|come|comes|delivery|refill|"
        r"resupply|possible|allowed)\b",low) or re.search(
        r"\b(?:without|cannot|can't|can not|no)\b[^.]{0,25}?"
        r"\b(?:refill|resupply|delivery|deliveries|"
        r"restock)\b",low))
    # --- flow: NUM NOUN (a|per|every|each) TIME, signed by
    # the NEAREST governing verb in its own clause
    # (loop99-41). The old first-match lookback crossed
    # clause boundaries: "trucks add 90 an hour and the
    # mill uses 130 an hour" signed both flows inflow, and
    # a parsed inflow was stored and never read, so cover
    # used gross outflow -- a silent wrong answer, worse
    # than abstention (stock-flow is net accumulation:
    # Cronin, Gonzalez & Sterman 2009). Nearest verb wins;
    # every signed flow of the stock noun enters the net.
    flow=None; flows=[]
    _IN_V=r"(?:arriv\w*|refill\w*|deliver\w*|add\w*|bring\w*|suppl\w*|pump\w*|fill\w*|pour\w*|flow\w* in|comes? in|gain\w*|let\w* in|allow\w* in|admit\w*|feed\w*|return\w*|enter\w*|inflow|in-flow|intake|replenish\w*|inbound|charging)"
    _OUT_V=r"(?:us\w*|burn\w*|eat\w*|consum\w*|need\w*|draw\w*|spend\w*|drink\w*|lose\w*|loss|leak\w*|drain\w*|goes through|runs? on|takes?|sell\w*|ship\w*|seep\w*|escap\w*|evaporat\w*|vent\w*|overflow\w*|spill\w*|drip\w*|outflow|out-flow|discharge\w*|remov\w*|outbound|withdraw\w*)"
    for m in re.finditer(
            r"(\d+(?:\.\d+)?)\s+([a-z]+)(?:\s+of\s+[a-z]+)?"
            r"\s+(?:a|an|per|every|each)\s+"
            r"(day|hour|week|month|morning|night|minute|second)s?\b",low):
        noun=_sql_norm_noun(m.group(2))
        if noun in _SQL_STOP: continue
        pre=low[max(0,m.start()-90):m.start()]
        pre=re.split(r"[.;,]|\band\b|\bwhile\b|\bbut\b",
                     pre)[-1]
        _last={}
        for _sgn,_pat in ((1,_IN_V),(-1,_OUT_V)):
            for _vm in re.finditer(r"\b"+_pat+r"\b",pre):
                _last[_sgn]=_vm.start()
        if _last:
            sign=max(_last,key=lambda s:_last[s])
        else:
            post=low[m.end():m.end()+45]
            if re.search(r"\b(?:are|is|were|was)?\s*"
                         r"(?:added|delivered|brought|"
                         r"supplied|refilled)\b",post) or \
                    re.search(r"\b(?:flow\w*|enter\w*|"
                              r"comes?)\s+in\b",post):
                sign=1
            elif re.search(r"\b(?:are|is|were|was)?\s*"
                           r"(?:used|consumed|burned|"
                           r"drawn|lost|leaked|drained)\b",
                           post) or \
                    re.search(r"\b(?:flow\w*|leak\w*|"
                              r"drains?|goes?)\s+out\b",post):
                sign=-1
            else:
                sign=0
        val=float(m.group(1))*_SQL_SCALE.get(
            m.group(2),(None,1.0))[1]
        _mult=1.0
        _mm=re.search(r"\b(\d+(?:\.\d+)?|one|two|three|"
                      r"four|five|six|seven|eight|nine|ten)"
                      r"\s+(?:[a-z]+\s+){0,2}?each\b",pre)
        if _mm:
            _mult=float({"one":1,"two":2,"three":3,
                "four":4,"five":5,"six":6,"seven":7,
                "eight":8,"nine":9,"ten":10}.get(
                _mm.group(1),_mm.group(1)))
        val=val*_mult
        per_day=val/_SQL_TIME[m.group(3)]
        cand=node("flow",per_day,noun,
                  noun+"/day","exact",m.group(0),
                  {"sign":sign,"stated_value":float(m.group(1)),
                   "stated_unit":m.group(2),
                   "multiplier":_mult,
                   "period":m.group(3)})
        flows.append(cand)
        if sign<0 and flow is None: flow=cand
        elif sign>0:
            relations.append({"rule":"inflow",
                              "operands":[cand["id"]]})
    # --- horizon: for/over/next NUM TIME; NUM TIME with
    # last/cover nearby.
    horizon=None
    for pat in (r"\b(?:for|over|in|next|lasting|lasts?)\s+"
                r"(?:the\s+)?(?:next\s+)?(\d+(?:\.\d+)?)\s+"
                r"(day|hour|week|month)s?\b",
                r"(\d+(?:\.\d+)?)\s+(day|week|month)s?\b"
                r"[^.]{0,30}?\b(?:last|cover|without|until)\b"):
        m=re.search(pat,low)
        if m:
            horizon=node("horizon",
                float(m.group(1))*_SQL_TIME[m.group(2)],
                "day","time","exact",m.group(0),
                {"stated_value":float(m.group(1)),
                 "stated_unit":m.group(2)})
            break
    # --- per-event capacity + event bound + demand.
    per_event=None; event_bound=None; demand=None
    for m in re.finditer(
            r"(\d+(?:\.\d+)?)\s+([a-z]+)\s+(?:a|per|each|"
            r"every)\s+([a-z]+)\b",low):
        ev=_sing_word(m.group(3))
        if ev in _SQL_EVENTS and \
                _sql_norm_noun(m.group(2)) not in _SQL_STOP:
            per_event=node("capacity_per_event",
                float(m.group(1)),_sql_norm_noun(m.group(2)),
                _sql_norm_noun(m.group(2))+"/event["+ev+"]",
                "at_most",m.group(0),{"event":ev})
            break
    if per_event is None:
        m=re.search(r"\beach\s+([a-z]+)\b[^.]{0,40}?"
                    r"\b(?:holds|carries|fits|takes|seats|"
                    r"moves)\s+(?:at most\s+|up to\s+)?"
                    r"(\d+(?:\.\d+)?)\s+([a-z]+)\b",low)
        if m and _sing_word(m.group(1)) in _SQL_EVENTS:
            per_event=node("capacity_per_event",
                float(m.group(2)),_sql_norm_noun(m.group(3)),
                _sql_norm_noun(m.group(3))+"/event["+
                _sing_word(m.group(1))+"]","at_most",
                m.group(0),{"event":_sing_word(m.group(1))})
    if per_event is not None:
        ev=per_event["event"]
        m=re.search(r"\b(?:exactly|at most|up to|only|"
                    r"will make|can make|makes?|making|"
                    r"allowed)\s+(?:make\s+)?(\d+(?:\.\d+)?)"
                    r"\s+"+re.escape(ev)+r"s?\b",low) or \
          re.search(r"(\d+(?:\.\d+)?)\s+"+re.escape(ev)+
                    r"s?\b[^.]{0,25}?\b(?:allowed|in all|"
                    r"in total|maximum|at most|only)\b",low)
        if m:
            event_bound=node("event_bound",float(m.group(1)),
                ev,"event["+ev+"]",
                "exact" if "exactly" in m.group(0)
                else "at_most",m.group(0),{"event":ev})
    # --- group products: NUM GROUP ... NUM NOUN each;
    # each GROUP ... NUM NOUN (with NUM GROUP stated).
    groups=[]
    for m in re.finditer(
            r"(\d+(?:\.\d+)?)\s+([a-z]+)\b[^.]{0,60}?"
            r"(\d+(?:\.\d+)?)\s+([a-z]+)\s+each\b",low):
        g=_sing_word(m.group(2)); noun=_sql_norm_noun(
            m.group(4))
        if g in _SQL_STOP or noun in _SQL_STOP or \
                g in _SQL_EVENTS or noun==g:
            continue
        groups.append(node("group_product",
            float(m.group(1))*float(m.group(3)),noun,
            "count["+noun+"]","exact",m.group(0),
            {"groups":float(m.group(1)),"group_noun":g,
             "per_group":float(m.group(3))}))
    if not groups:
        for m in re.finditer(
                r"\beach\s+(?:of\s+the\s+)?([a-z]+)\b"
                r"[^.]{0,50}?(\d+(?:\.\d+)?)\s+([a-z]+)\b",
                low):
            g=_sing_word(m.group(1))
            noun=_sql_norm_noun(m.group(3))
            if g in _SQL_STOP or noun in _SQL_STOP or \
                    noun in ("day","hour","week"):
                continue
            gm=re.search(r"(\d+(?:\.\d+)?)\s+"+
                         re.escape(m.group(1))+r"\b",low)
            if not gm: continue
            groups.append(node("group_product",
                float(gm.group(1))*float(m.group(2)),noun,
                "count["+noun+"]","exact",m.group(0),
                {"groups":float(gm.group(1)),
                 "group_noun":g,
                 "per_group":float(m.group(2))}))
            break
    # --- stock / total capacity: holds|has|stored|available
    # NUM NOUN; NUM NOUN in store/on hand/available.
    stock=None
    for m in re.finditer(
            r"\b(?:holds?|has|have|contains?|stored|"
            r"available|in store|on hand|stock of|"
            r"capacity of|capacity is|total of)\s+"
            r"(?:exactly\s+|at most\s+|up to\s+)?"
            r"(\d+(?:\.\d+)?)\s+([a-z]+)\b",low):
        noun=_sql_norm_noun(m.group(2))
        if noun in _SQL_STOP or noun in _SQL_TIME: continue
        # a per-event capacity is not a stock
        tail=low[m.end():m.end()+30]
        if re.match(r"\s+(?:a|per|each|every)\s+[a-z]+",
                    tail):
            continue
        cand=node("stock",float(m.group(1))*
                  _SQL_SCALE.get(m.group(2),(None,1.0))[1],
                  noun,"count["+noun+"]","exact",m.group(0))
        if stock is None: stock=cand
        elif cand["noun"]==stock["noun"] and \
                cand["value"]!=stock["value"]:
            missing.append("which of the two stated "+
                noun+" quantities governs")
    if stock is None:
        m=re.search(r"(\d+(?:\.\d+)?)\s+([a-z]+)\s+"
                    r"(?:in store|on hand|available|stored|"
                    r"in stock)\b",low)
        if m and _sql_norm_noun(m.group(2)) not in _SQL_STOP:
            stock=node("stock",float(m.group(1)),
                _sql_norm_noun(m.group(2)),
                "count["+_sql_norm_noun(m.group(2))+"]",
                "exact",m.group(0))
    # --- demand: must/need/move/carry NUM NOUN; NUM NOUN
    # must/waiting/to move/in total (not group/stock spans).
    used_spans=[n["span"] for n in nodes]
    for m in re.finditer(
            r"\b(?:must|needs? to|have to|has to|move|"
            r"carry|deliver|transport|serve|shift)\s+"
            r"(?:all\s+)?(\d+(?:\.\d+)?)\s+([a-z]+)"
            r"(?:\s+([a-z]+))?\b",low):
        noun=_sql_norm_noun(m.group(2))
        _phrase=False
        if noun in _SQL_EVENTS and m.group(3) and \
                _sql_norm_noun(m.group(3)) not in _SQL_STOP:
            noun=_sql_norm_noun(m.group(3)); _phrase=True
        if noun in _SQL_STOP or (noun in _SQL_EVENTS
                and not _phrase): continue
        if any(m.group(0) in s or s in m.group(0)
               for s in used_spans): continue
        demand=node("demand",float(m.group(1)),noun,
                    "count["+noun+"]","at_least",m.group(0))
        break
    if demand is None:
        for m in re.finditer(
                r"(\d+(?:\.\d+)?)\s+([a-z]+)"
                r"(?:\s+([a-z]+))?\b[^.]{0,30}?"
                r"\b(?:must|waiting|to move|to carry|"
                r"in total|in all|altogether)\b",low):
            noun=_sql_norm_noun(m.group(2))
            _phrase=False
            if noun in _SQL_EVENTS and m.group(3) and \
                    _sql_norm_noun(m.group(3)) \
                    not in _SQL_STOP:
                noun=_sql_norm_noun(m.group(3))
                _phrase=True
            if noun in _SQL_STOP or (noun in _SQL_EVENTS
                    and not _phrase) or \
                    noun in _SQL_TIME: continue
            if any(str(int(float(m.group(1)))) in s and
                   noun in s for s in used_spans): continue
            demand=node("demand",float(m.group(1)),noun,
                        "count["+noun+"]","at_least",
                        m.group(0))
            break
    # --- loop99-42 determined-quantity composition nodes.
    # Research basis (research/loop99-42): situation model
    # before operations (Kintsch & Greeno 1985), direct
    # translation is the failure mode (Hegarty et al. 1995),
    # multiplicative structures are one conceptual field
    # (Vergnaud 1983), sequential percentages compound on a
    # changing base (Chen & Rao 2007), feasible interval is
    # intersection of possibility sets (Johnson-Laird 2010;
    # interval constraint propagation, Hyvonen 1989). Typed
    # nodes first; composition rules over sorts after; a
    # chain headlines only if its derived sort answers the
    # asked unknown and every stated numeral is assigned.
    def _clause(pos):
        a=max(low.rfind(".",0,pos),low.rfind(";",0,pos))+1
        b=low.find(".",pos)
        return low[a:b if b>=0 else len(low)]
    def _plur(w):
        if w in ("person","people"): return "people"
        if w=="loaf": return "loaves"
        return w if w.endswith("s") else w+"s"
    # per-person cap + people total + unavailable
    cap_node=None; people_node=None; unavail_node=None
    _cap_pats=(
        (r"\beach\s+([a-z]+)\b[^.]{0,50}?\b(at most|up to|"
         r"no more than|maximum of|exactly)\s+"
         r"(\d+(?:\.\d+)?)\s+([a-z]+)(?:\s+([a-z]+s))?\b",
         (1,2,3,4,5)),
        (r"(\d+(?:\.\d+)?)\s+([a-z]+)\b[^.]{0,40}?\beach\b"
         r"[^.]{0,30}?\b(at most|up to|no more than|exactly)"
         r"\s+(\d+(?:\.\d+)?)\s+([a-z]+)(?:\s+([a-z]+s))?\b",
         (2,3,4,5,6)))
    for _pat,_g in _cap_pats:
        m=re.search(_pat,low)
        if not m: continue
        _grp=_sing_word(m.group(_g[0]))
        _noun=_sql_norm_noun(m.group(_g[3]))
        if _grp in _SQL_STOP or _noun in _SQL_STOP: continue
        _phrase=_noun
        if m.group(_g[4]) and _sing_word(m.group(_g[4])) \
                not in _SQL_STOP:
            _phrase=_noun+" "+_sing_word(m.group(_g[4]))
        cap_node=node("per_person_cap",float(m.group(_g[2])),
            _noun,_noun+"/count["+_grp+"]",
            "exact" if m.group(_g[1])=="exactly"
            else "at_most",m.group(0),
            {"group_noun":_grp,"phrase":_phrase,
             "at":m.start(),"end":m.end()})
        if _g[0]==2:
            people_node=node("people_total",
                float(m.group(1)),_grp,"count["+_grp+"]",
                "exact",m.group(0),{"at":m.start()})
        break
    if cap_node is not None and people_node is None:
        for m in re.finditer(r"(\d+(?:\.\d+)?)\s+"
                +re.escape(cap_node["group_noun"])+r"s?\b",low):
            if cap_node["at"]<=m.start()<cap_node["end"] \
                    and float(m.group(1))==cap_node["value"]:
                continue
            people_node=node("people_total",float(m.group(1)),
                cap_node["group_noun"],
                "count["+cap_node["group_noun"]+"]","exact",
                m.group(0),{"at":m.start()})
            break
    if cap_node is not None:
        m=re.search(r"(\d+(?:\.\d+)?)\s+(?:of them\s+)?"
            r"(?:[a-z]+\s+)?(?:are\s+|is\s+)?(?:on leave|"
            r"absent|unavailable|away|sick|off duty)\b",low)
        if m and not (cap_node["at"]<=m.start()
                      <cap_node["end"]):
            unavail_node=node("unavailable",float(m.group(1)),
                cap_node["group_noun"],
                "count["+cap_node["group_noun"]+"]","exact",
                m.group(0),{"at":m.start()})
    # reserve fraction / percent, split groups
    _RES_V=r"(?:reserv\w*|kept back|keep back|held back|set aside|put aside)"
    reserve_node=None
    _FRAC={"half":0.5,"third":1.0/3,"quarter":0.25,
           "fifth":0.2,"sixth":1.0/6,"eighth":0.125,
           "tenth":0.1}
    for m in re.finditer(r"\b(?:a|one|an)\s+(half|third|"
            r"quarter|fifth|sixth|eighth|tenth)\b",low):
        if re.search(_RES_V,_clause(m.start())):
            reserve_node=node("reserve_fraction",
                _FRAC[m.group(1)],"","dimensionless",
                "exact",m.group(0),
                {"label":"a "+m.group(1),"at":m.start()})
            break
    if reserve_node is None:
        m=re.search(r"\bone in\s+(\d+(?:\.\d+)?)\b",low)
        if m and float(m.group(1))>0 and re.search(
                _RES_V,_clause(m.start())):
            reserve_node=node("reserve_fraction",
                1.0/float(m.group(1)),"","dimensionless",
                "exact",m.group(0),
                {"label":"one in "+_fmt(float(m.group(1))),
                 "stated_value":float(m.group(1)),
                 "at":m.start()})
    if reserve_node is None:
        for m in re.finditer(r"(\d+(?:\.\d+)?)\s*"
                             r"(?:%|percent\b)",low):
            if re.search(_RES_V,_clause(m.start())):
                reserve_node=node("reserve_fraction",
                    float(m.group(1))/100.0,"",
                    "dimensionless","exact",m.group(0),
                    {"label":_fmt(float(m.group(1)))+"%",
                     "stated_value":float(m.group(1)),
                     "at":m.start()})
                break
    split_node=None
    m=re.search(r"\b(?:split|shared|divided|share|divide)\b"
                r"[^.]{0,30}?\b(?:among|between)\s+"
                r"(\d+(?:\.\d+)?)\s+([a-z]+)\b",low)
    if m and _sing_word(m.group(2)) not in _SQL_STOP:
        split_node=node("split_groups",float(m.group(1)),
            _sing_word(m.group(2)),
            "count["+_sing_word(m.group(2))+"]","exact",
            m.group(0),{"at":m.start()})
    # enumerated parts of one noun (chain context only:
    # reserve or split present disambiguates parts from
    # rival totals, which keep the conflict treatment)
    parts=[]
    if reserve_node is not None or split_node is not None:
        _occ={}
        for m in re.finditer(r"(\d+(?:\.\d+)?)\s+([a-z]+)\b",
                             low):
            _n=_sql_norm_noun(m.group(2))
            if _n in _SQL_STOP or _n in _SQL_TIME: continue
            _tail=low[m.end():m.end()+24]
            if re.match(r"\s+(?:a|an|per|each|every)\s+"
                        r"[a-z]+",_tail): continue
            _pre=low[max(0,m.start()-32):m.start()]
            if re.search(r"\b(?:at most|at least|up to|must|"
                         r"need\w*|move|deliver|cover)\s*$",
                         _pre.strip()+" "): continue
            if "?" in _clause(m.start()): continue
            if split_node is not None and _n==split_node[
                    "noun"] and float(m.group(1))== \
                    split_node["value"]: continue
            _occ.setdefault(_n,[]).append(
                (float(m.group(1)),m))
        _cand=[n for n,v in _occ.items() if len(v)>=2]
        if _cand:
            _pn=asked.get("noun") if asked.get("noun") \
                in _cand else max(_cand,
                    key=lambda n:len(_occ[n]))
            for _v,_m in _occ[_pn]:
                parts.append(node("part",_v,_pn,
                    "count["+_pn+"]","exact",_m.group(0),
                    {"at":_m.start()}))
            missing=[x for x in missing if _pn not in x]
    # sequential yield stages (percent + governing verb;
    # base reference carried per stage, Chen & Rao)
    stages=[]
    _LOSS_V=(r"scrap\w*|fail\w*|reject\w*|lost|lose\w*|"
             r"damag\w*|spoil\w*|discard\w*|removed|die\w*|"
             r"dropped|broken|wasted")
    _SURV_V=(r"pass\w*|surviv\w*|remain\w*|accepted|kept|"
             r"succeed\w*")
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*"
                         r"(?:%|percent\b)",low):
        if reserve_node is not None and \
                reserve_node.get("at")==m.start():
            continue
        _cl=_clause(m.start())
        _off=m.start()-(max(low.rfind(".",0,m.start()),
                            low.rfind(";",0,m.start()))+1)
        _hits=[]
        for _kind,_pat in (("loss",_LOSS_V),
                           ("survival",_SURV_V)):
            for _vm in re.finditer(r"\b(?:"+_pat+r")\b",_cl):
                _hits.append((abs(_vm.start()-_off),_kind,
                              _vm.group(0)))
        if not _hits: continue
        _hits.sort()
        _pct=float(m.group(1))
        if not 0<_pct<=100: continue
        _kind=_hits[0][1]
        _factor=(1-_pct/100.0) if _kind=="loss" \
            else _pct/100.0
        _base_ref="original" if re.search(
            r"\bof the (?:original|total|starting)\b",_cl) \
            else "sequential"
        _explicit=bool(re.search(
            r"\bof the (?:rest|remaining|survivors|original|"
            r"total|starting)\b|\bof those\b",_cl))
        stages.append(node("yield_stage",_pct,"",
            "dimensionless","exact",m.group(0),
            {"factor":_factor,"stage_kind":_kind,
             "verb":_hits[0][2],"base_ref":_base_ref,
             "base_explicit":_explicit,"at":m.start()}))
    base_node=None
    if len(stages)>=2:
        _first=stages[0]["at"]
        _best=None
        for m in re.finditer(r"(\d+(?:\.\d+)?)\s+([a-z]+)\b",
                             low[:_first]):
            _n=_sql_norm_noun(m.group(2))
            if _n in _SQL_STOP or _n in _SQL_TIME: continue
            _pre=low[max(0,m.start()-40):m.start()]
            _score=0
            if asked.get("noun") and _n==asked["noun"]:
                _score+=2
            if re.search(r"\b(?:makes?|starts? with|begins? "
                         r"with|produces?|has|holds?|starts?|"
                         r"begins?)\b[^.]*$",_pre):
                _score+=1
            if _score and (_best is None
                           or _score>=_best[0]):
                _best=(_score,m,_n)
        if _best:
            base_node=node("base_count",
                float(_best[1].group(1)),_best[2],
                "count["+_best[2]+"]","exact",
                _best[1].group(0),{"at":_best[1].start()})
    # feasible-interval bounds + incumbent (sort discipline:
    # a numeral claimed by the per-person cap is not a bound)
    _lows=[]; _highs=[]
    for _role,_pat,_lst in (
            ("bound_low",r"\b(?:at least|no less than|"
             r"not less than|minimum(?: of)?)\s+"
             r"(\d+(?:\.\d+)?)\s+([a-z]+)\b",_lows),
            ("bound_high",r"\b(?:at most|no more than|"
             r"not more than|up to|maximum(?: of)?|"
             r"cannot exceed)\s+(\d+(?:\.\d+)?)\s+"
             r"([a-z]+)\b",_highs)):
        for m in re.finditer(_pat,low):
            if cap_node is not None and cap_node["at"]<= \
                    m.start()<cap_node["end"]:
                continue
            _u=_sql_norm_noun(m.group(2))
            if _u in _SQL_STOP or _u in _SQL_TIME: continue
            if re.match(r"\s+(?:a|an|per|each|every)\s+"
                        r"[a-z]+",low[m.end():m.end()+24]) \
                    and _u not in ("rupee","dollar","pound",
                                   "euro","kg","litre"):
                continue
            _lst.append(node(_role,float(m.group(1)),_u,
                "count["+_u+"]",
                "at_least" if _role=="bound_low"
                else "at_most",m.group(0),{"at":m.start()}))
    incumbent_node=None
    m=re.search(r"\b(asking|currently|current|now|"
                r"priced at|asks? for)\b[^.]{0,30}?"
                r"(\d+(?:\.\d+)?)\s+([a-z]+)\b",low) or \
      re.search(r"\b(rent|price|value|figure) is\s+"
                r"(\d+(?:\.\d+)?)\s+([a-z]+)\b",low)
    if m and _sql_norm_noun(m.group(3)) not in _SQL_STOP:
        incumbent_node=node("incumbent",float(m.group(2)),
            _sql_norm_noun(m.group(3)),
            "count["+_sql_norm_noun(m.group(3))+"]","exact",
            m.group(0),{"label":m.group(1),"at":m.start()})
    # initial level + target level (stock-flow endpoints):
    # a duration-to-full/empty computation that ignores the
    # stated start or target is a false-done, so both are
    # typed nodes and enter the coverage accounting.
    initial_node=None; target_node=None
    m=re.search(r"\b(?:starts?|begins?|opening|initial\w*|"
                r"currently|at present|now holds?|stands at|"
                r"already (?:has|holds?|contains?))\b"
                r"[^.;]{0,32}?(\d+(?:\.\d+)?)\s+([a-z]+)\b",
                low) or re.search(
                r"(\d+(?:\.\d+)?)\s+([a-z]+)\b[^.;]{0,24}?"
                r"\b(?:at the start|to begin with|already in)\b",
                low)
    if m and _sql_norm_noun(m.group(2)) not in _SQL_STOP \
            and _sql_norm_noun(m.group(2)) not in _SQL_TIME:
        initial_node=node("initial_level",float(m.group(1)),
            _sql_norm_noun(m.group(2)),
            "count["+_sql_norm_noun(m.group(2))+"]","exact",
            m.group(0),{"at":m.start()})
    m=re.search(r"\b(?:target|reach\w*|get to|rise to|"
                r"fill to|full at|capacity(?: of| is)?)\b"
                r"[^.;]{0,24}?(\d+(?:\.\d+)?)\s+([a-z]+)\b",
                low) or re.search(
                r"\bholds?\s+(\d+(?:\.\d+)?)\s+([a-z]+)"
                r"\s+when full\b",low)
    if m and _sql_norm_noun(m.group(2)) not in _SQL_STOP \
            and _sql_norm_noun(m.group(2)) not in _SQL_TIME:
        target_node=node("target_level",float(m.group(1)),
            _sql_norm_noun(m.group(2)),
            "count["+_sql_norm_noun(m.group(2))+"]","exact",
            m.group(0),{"at":m.start()})
    ledger={"quantities":[{k:n[k] for k in
                ("id","role","value","noun","sort","bound",
                 "span")} for n in nodes],
            "relations":relations,"derived":{},
            "comparison":{},"smallest_changes":[],
            "missing":missing,"unassigned":unassigned,
            "inflow_wall":inflow_wall,"asked":asked}
    bound=[n for n in nodes if n["role"]!="flow" or
           n.get("sign")]
    if approx and len(bound)>=2:
        return _sql_result("low_confidence",0.35,"",
            "an operand is stated approximately, so an "
            "exact verdict would invent precision the task "
            "did not give",
            "What is the exact quantity, without the "
            "approximation?",ledger,"underdetermined")
    if missing:
        return _sql_result("low_confidence",0.35,"",
            "the stated quantities conflict: "+missing[0],
            "Which stated quantity should govern?",
            ledger,"underdetermined")
    def verdict_text(feasible,need,supply,noun,clauses,
                     changes,check):
        head=("It fits" if feasible else "It does not fit")
        parts=[head+": need "+_fmt(need)+" "+noun+
               " against "+_fmt(supply)+" "+noun+
               (" available" if feasible else
                " at most")+
               (", leaving "+_fmt(supply-need)+" "+noun+
                " spare" if feasible and supply>need else
                ", short by "+_fmt(need-supply)+" "+noun
                if not feasible else "")+"."]
        parts.extend(c if c.endswith(".") else c+"."
                     for c in clauses)
        if changes:
            parts.append("Smallest closing changes, each "
                "on its own: "+"; ".join(changes)+".")
        parts.append("Check: "+check+".")
        return " ".join(parts)
    # numeral-coverage gate BEFORE any done return: the
    # stock-flow identity previously returned done before
    # the coverage check below, silently ignoring stated
    # start/target/multiplier numerals (false-done).
    def _unassigned_numerals():
        _assigned=[]
        for n in nodes:
            if n["role"]=="group_product":
                _assigned += [n.get("groups"),
                              n.get("per_group")]
            elif n["role"]=="flow":
                _assigned.append(n.get("stated_value"))
                if n.get("multiplier") not in (None,1.0):
                    _assigned.append(n["multiplier"])
            elif n["role"] in ("reserve_fraction",):
                if n.get("stated_value") is not None:
                    _assigned.append(n["stated_value"])
            else:
                _assigned.append(n["value"])
                if n.get("stated_value") is not None:
                    _assigned.append(n["stated_value"])
        if asked.get("target") is not None:
            _assigned.append(asked["target"])
        _assigned=[a for a in _assigned if a is not None]
        _out=[]
        for m in re.finditer(r"(\d+(?:\.\d+)?)(?:\s+"
                             r"([a-z]+))?",low):
            _v=float(m.group(1)); _w=m.group(2) or ""
            if _w in _SQL_TIME: continue
            if _w in ("g","gram","grams","ml"): continue
            _hit=None
            for i,a in enumerate(_assigned):
                if abs(a-_v)<1e-9:
                    _hit=i; break
            if _hit is not None:
                _assigned.pop(_hit)
            elif 1900<=_v<=2100 and _v==int(_v):
                continue
            else:
                _out.append((_v,_w))
        return _out
    def _coverage_block():
        _un=_unassigned_numerals()
        if not _un: return None
        ledger["unassigned"]=[{"value":v,"noun":w}
                              for v,w in _un]
        _v,_w=_un[0]
        return _sql_result("low_confidence",0.35,"",
            "the stated "+_fmt(_v)+(" "+_w if _w else "")+
            " is not assigned to any quantity in the "
            "derivation, so it could bear on the answer "
            "and a verdict would silently ignore it",
            "What does the "+_fmt(_v)+
            (" "+_w if _w else "")+" govern?",
            ledger,"underdetermined")
    # ===== stock-flow identity (net accumulation) =====
    _sf_flows=[f for f in flows if stock is not None
               and f["noun"]==stock["noun"]]
    if stock is not None and _sf_flows and \
            any(not f.get("sign") for f in _sf_flows):
        return _sql_result("low_confidence",0.35,"",
            "a stated flow of "+stock["noun"]+" has no "
            "governing direction in the task, so the net "
            "rate cannot be signed from what was stated",
            "Does that flow add to the stock or draw "
            "from it?",ledger,"underdetermined")
    # duration between stated levels at the signed net rate
    _lvl_flows=[f for f in flows if target_node is not None
                and f["noun"]==target_node["noun"]]
    if target_node is not None and _lvl_flows and \
            asked["kind"] in ("duration","count_needed",
                              "feasibility","amount"):
        if any(not f.get("sign") for f in _lvl_flows):
            return _sql_result("low_confidence",0.35,"",
                "a stated flow of "+target_node["noun"]+
                " has no governing direction in the task, "
                "so the net rate cannot be signed",
                "Does that flow add to the level or draw "
                "from it?",ledger,"underdetermined")
        _blk=_coverage_block()
        if _blk: return _blk
        _in_d=sum(f["value"] for f in _lvl_flows
                  if f["sign"]>0)
        _out_d=sum(f["value"] for f in _lvl_flows
                   if f["sign"]<0)
        _net_d=_in_d-_out_d
        _init=(initial_node["value"]
               if initial_node is not None and
               initial_node["noun"]==target_node["noun"]
               else 0.0)
        _tgt=target_node["value"]; _noun=target_node["noun"]
        _per=_lvl_flows[0].get("period") or "day"
        _per_days=_SQL_TIME.get(_per,1.0)
        _ask_unit=asked.get("noun") or _per
        if _ask_unit not in _SQL_TIME:
            _ask_unit=_per
        _flow_txt="; ".join(
            ((str(int(f["multiplier"]))+" sources x "
              if f.get("multiplier") not in (None,1.0)
              else "")+
             _fmt(f["stated_value"])+" "+_noun+" per "+_per+
             (" in" if f["sign"]>0 else " out"))
            for f in _lvl_flows)
        ledger["derived"]["net_per_day"]=round(_net_d,4)
        ledger["derived"]["initial_level"]=_init
        ledger["derived"]["target_level"]=_tgt
        if _net_d>0 and _tgt>_init:
            _dur_d=(_tgt-_init)/_net_d
            _dur=round(_dur_d/_SQL_TIME[_ask_unit],4)
            ledger["derived"]["duration_"+_ask_unit+"s"]=round(
                _dur,4)
            return _sql_result("done",0.68,
                "Only the net flow moves the level: "+
                _flow_txt+", a net gain of "+
                _fmt(_net_d*_per_days)+" "+_noun+" per "+
                _per+". From the stated start "+
                _fmt(_init)+" "+_noun+" to the target "+
                _fmt(_tgt)+" "+_noun+" is "+
                _fmt(_tgt-_init)+" "+_noun+", which at "+
                "that net rate takes "+_fmt(_dur)+" "+
                _ask_unit+"s. Check first if it fills slower: "
                "whether every inflow source is fully open, "
                "then whether the outflow grew, because the "
                "net is the signed difference.",
                None,"",ledger,"feasible")
        if _net_d<=0 and _tgt>_init:
            return _sql_result("done",0.68,
                "It never reaches the target at these "
                "rates: "+_flow_txt+", so the net change is "+
                _fmt(_net_d*_per_days)+" "+_noun+" per "+
                _per+" and the level cannot climb from "+
                _fmt(_init)+" to "+_fmt(_tgt)+" "+_noun+
                " until inflow beats outflow.",
                None,"",ledger,"infeasible")
        if _net_d<0 and _tgt<_init:
            _dur=round((_init-_tgt)/abs(_net_d)/_SQL_TIME[_ask_unit],4)
            ledger["derived"]["duration_"+_ask_unit+"s"]=round(
                _dur,4)
            return _sql_result("done",0.68,
                "Only the net flow moves the level: "+
                _flow_txt+", a net loss of "+
                _fmt(abs(_net_d)*_per_days)+" "+_noun+
                " per "+_per+". From "+_fmt(_init)+" to "+
                _fmt(_tgt)+" "+_noun+" takes "+_fmt(_dur)+
                " "+_ask_unit+"s at that net rate.",
                None,"",ledger,"feasible")
    if stock is not None and _sf_flows:
        _blk=_coverage_block()
        if _blk: return _blk
        s=stock["value"]; noun=stock["noun"]
        _out=sum(f["value"] for f in _sf_flows
                 if f["sign"]<0)
        _in=sum(f["value"] for f in _sf_flows
                if f["sign"]>0)
        rate=_out-_in  # net outflow per day; may be <=0
        ledger["derived"]["gross_out_per_day"]=round(_out,4)
        ledger["derived"]["inflow_per_day"]=round(_in,4)
        ledger["derived"]["net_out_per_day"]=round(rate,4)
        if rate<=0:
            ledger["comparison"]={"need":0,"supply":s,
                "verdict":"feasible"}
            _net_txt=(_fmt(_in)+" "+noun+" a day arriving "
                "against "+_fmt(_out)+" "+noun+" a day "
                "leaving" if _out else
                _fmt(_in)+" "+noun+" a day arriving with "
                "no stated outflow")
            return _sql_result("done",0.68,
                "It does not run down while those flows "
                "hold: "+_net_txt+" is a net gain of "+
                _fmt(-rate)+" "+noun+" a day on the "+
                _fmt(s)+" "+noun+" held. Check: recount "
                "the "+noun+" each day; it should rise by "+
                _fmt(-rate)+" a day, and the verdict "
                "flips only if outflow passes inflow.",
                None,"",ledger,"feasible")
        cover=s/rate
        ledger["derived"]["cover_days"]=round(cover,4)
        ledger["derived"]["ration_per_day"]=\
            round(s/horizon["value"],4) if horizon else None
        clauses=[_fmt(s)+" "+noun+" at a net "+_fmt(rate)+
                 " "+noun+" a day covers "+_fmt(cover)+
                 " days"]
        if _in:
            clauses.append("the net is "+_fmt(_out)+" "+
                noun+" a day leaving minus "+_fmt(_in)+" "+
                noun+" a day arriving")
        if horizon is not None:
            need=rate*horizon["value"]
            ledger["comparison"]={"need":need,"supply":s,
                "verdict":"feasible" if need<=s+1e-9
                else "infeasible"}
            clauses.append("the stated horizon needs "+
                _fmt(rate)+" x "+_fmt(horizon["value"])+
                " = "+_fmt(need)+" "+noun)
            if inflow_wall:
                clauses.append("no resupply arrives inside "
                    "the horizon, so the stock alone must "
                    "carry it")
            changes=[]
            if need>s:
                changes.append("add "+_fmt(need-s)+" "+noun+
                    " of stock")
                changes.append("cut use to "+
                    _fmt(s/horizon["value"])+" "+noun+
                    " a day")
                changes.append("shorten the horizon to "+
                    _fmt(cover)+" days")
                if not inflow_wall:
                    changes.append("bring in "+_fmt(need-s)+
                        " "+noun+" during the horizon")
            ledger["smallest_changes"]=changes
            return _sql_result("done",0.68,
                verdict_text(need<=s+1e-9,need,s,noun,
                    clauses,changes,
                    "recount the "+noun+" left each day; "
                    "it should fall by "+_fmt(rate)+
                    " a day and reach "+
                    _fmt(max(s-need,0))+" at the horizon"),
                None,"",ledger,
                ledger["comparison"]["verdict"])
        if asked["kind"] in ("duration","feasibility") or \
                (asked["kind"]=="count_needed" and
                 asked.get("noun") in ("day","hour","week",
                                       "month","morning",
                                       "night","minute",
                                       "second")):
            # answer in the asked unit when one is
            # named: hours asked, hours answered --
            # the cover is derived in days, converted
            # by the same time table the flows used
            _ask_unit=asked.get("noun") or "day"
            if _ask_unit not in _SQL_TIME:
                _ask_unit="day"
            _cover_ask=round(cover/_SQL_TIME[_ask_unit],4)
            ledger["derived"]["duration_"+_ask_unit+"s"]=\
                round(_cover_ask,4)
            _conv_txt=("" if _ask_unit=="day" else
                ", which is "+_fmt(_cover_ask)+" "+
                _ask_unit+"s")
            return _sql_result("done",0.68,
                "It lasts "+_fmt(_cover_ask)+" "+
                _ask_unit+"s: "+
                "; ".join(clauses)+_conv_txt+
                ". Check: recount the "+noun+
                " left each day; it should reach zero near "+
                "day "+_fmt(cover)+".",None,"",ledger,
                "feasible")
    # ===== loop99-42 composition chains =====
    # Numeral-coverage gate: a done headline requires every
    # stated numeral assigned to a node (or the asked
    # target); an unassigned numeral is named, never
    # silently ignored (anti-direct-translation gate).
    def _unassigned_numerals():
        _assigned=[]
        for n in nodes:
            if n["role"]=="group_product":
                _assigned += [n.get("groups"),
                              n.get("per_group")]
            elif n["role"]=="flow":
                _assigned.append(n.get("stated_value"))
            elif n["role"] in ("reserve_fraction",):
                if n.get("stated_value") is not None:
                    _assigned.append(n["stated_value"])
            else:
                _assigned.append(n["value"])
                if n.get("stated_value") is not None:
                    _assigned.append(n["stated_value"])
        if asked.get("target") is not None:
            _assigned.append(asked["target"])
        _assigned=[a for a in _assigned if a is not None]
        _out=[]
        for m in re.finditer(r"(\d+(?:\.\d+)?)(?:\s+"
                             r"([a-z]+))?",low):
            _v=float(m.group(1)); _w=m.group(2) or ""
            if _w in _SQL_TIME: continue
            if _w in ("g","gram","grams","ml"): continue
            _hit=None
            for i,a in enumerate(_assigned):
                if abs(a-_v)<1e-9:
                    _hit=i; break
            if _hit is not None:
                _assigned.pop(_hit)
            elif 1900<=_v<=2100 and _v==int(_v):
                continue
            else:
                _out.append((_v,_w))
        return _out
    def _coverage_block():
        _un=_unassigned_numerals()
        if not _un: return None
        ledger["unassigned"]=[{"value":v,"noun":w}
                              for v,w in _un]
        _v,_w=_un[0]
        return _sql_result("low_confidence",0.35,"",
            "the stated "+_fmt(_v)+(" "+_w if _w else "")+
            " is not assigned to any quantity in the "
            "derivation, so it could bear on the answer "
            "and a verdict would silently ignore it",
            "What does the "+_fmt(_v)+
            (" "+_w if _w else "")+" govern?",
            ledger,"underdetermined")
    # --- feasible interval intersection
    _units={n["noun"] for n in _lows} & \
           {n["noun"] for n in _highs}
    if _units and asked["kind"]=="feasibility":
        _unit=sorted(_units)[0]
        _lo=max(n["value"] for n in _lows
                if n["noun"]==_unit)
        _hi=min(n["value"] for n in _highs
                if n["noun"]==_unit)
        _blk=_coverage_block()
        if _blk: return _blk
        ledger["derived"]["feasible_interval"]=[_lo,_hi]
        relations.append({"rule":"interval_intersect",
            "operands":[n["id"] for n in _lows+_highs
                        if n["noun"]==_unit],
            "value":[_lo,_hi]})
        _u=_plur(_unit)
        if _lo>_hi:
            _gap=_lo-_hi
            ledger["comparison"]={"need":_lo,"supply":_hi,
                "verdict":"infeasible"}
            ledger["smallest_changes"]=[
                "the lower side comes down by "+_fmt(_gap)+
                " "+_u+" to "+_fmt(_hi),
                "the upper side goes up by "+_fmt(_gap)+
                " "+_u+" to "+_fmt(_lo)]
            return _sql_result("done",0.68,
                "No value works: the lower bound "
                +_fmt(_lo)+" "+_u+" sits above the upper "
                "bound "+_fmt(_hi)+" "+_u+", so the "
                "feasible interval is empty by "+_fmt(_gap)+
                " "+_u+". Smallest closing changes, each "
                "on its own: "+
                "; ".join(ledger["smallest_changes"])+
                ". Check: the two bounds as stated; any "
                "value meeting one breaks the other by at "
                "least "+_fmt(_gap)+" "+_u+".",
                None,"",ledger,"infeasible")
        _inc=incumbent_node if incumbent_node is not None \
            and incumbent_node["noun"]==_unit else None
        if _inc is None:
            ledger["comparison"]={"need":_lo,"supply":_hi,
                "verdict":"feasible"}
            return _sql_result("done",0.68,
                "Any value from "+_fmt(_lo)+" to "
                +_fmt(_hi)+" "+_u+" works: the lower "
                "bound is "+_fmt(_lo)+" and the upper "
                "bound is "+_fmt(_hi)+", so their "
                "intersection is that whole range. Check: "
                "a value at either end meets both bounds; "
                "one step outside either end breaks one.",
                None,"",ledger,"feasible")
        _iv=_inc["value"]
        _label=_inc.get("label","current")
        if _iv>_hi:
            _dist=_iv-_hi
            ledger["derived"]["incumbent_distance"]=_dist
            ledger["comparison"]={"need":_iv,"supply":_hi,
                "verdict":"infeasible"}
            ledger["smallest_changes"]=[
                "the "+_label+" value comes down by "+
                _fmt(_dist)+" "+_u+" to "+_fmt(_hi)]
            return _sql_result("done",0.68,
                "The feasible range is "+_fmt(_lo)+" to "
                +_fmt(_hi)+" "+_u+". The "+_label+" value "
                +_fmt(_iv)+" "+_u+" sits "+_fmt(_dist)+
                " "+_u+" above the top of that range, so "
                "the "+_label+" side has to move down by "
                +_fmt(_dist)+" "+_u+" to "+_fmt(_hi)+
                " before both bounds hold. Check: at "
                +_fmt(_hi)+" "+_u+" both bounds are met; "
                "above it the upper bound breaks.",
                None,"",ledger,"infeasible")
        if _iv<_lo:
            _dist=_lo-_iv
            ledger["derived"]["incumbent_distance"]=-_dist
            ledger["comparison"]={"need":_lo,"supply":_iv,
                "verdict":"infeasible"}
            ledger["smallest_changes"]=[
                "the "+_label+" value goes up by "+
                _fmt(_dist)+" "+_u+" to "+_fmt(_lo)]
            return _sql_result("done",0.68,
                "The feasible range is "+_fmt(_lo)+" to "
                +_fmt(_hi)+" "+_u+". The "+_label+" value "
                +_fmt(_iv)+" "+_u+" sits "+_fmt(_dist)+
                " "+_u+" below the bottom of that range, "
                "so it has to move up by "+_fmt(_dist)+
                " "+_u+" to "+_fmt(_lo)+" before both "
                "bounds hold. Check: at "+_fmt(_lo)+" "+_u+
                " both bounds are met; below it the lower "
                "bound breaks.",
                None,"",ledger,"infeasible")
        ledger["derived"]["incumbent_distance"]=0
        ledger["comparison"]={"need":_lo,"supply":_hi,
            "verdict":"feasible"}
        return _sql_result("done",0.68,
            "The feasible range is "+_fmt(_lo)+" to "
            +_fmt(_hi)+" "+_u+", and the "+_label+" value "
            +_fmt(_iv)+" "+_u+" already sits inside it, "
            +_fmt(_iv-_lo)+" "+_u+" above the lower bound "
            "and "+_fmt(_hi-_iv)+" "+_u+" below the upper "
            "bound, so nobody has to move. Check: both "
            "bounds hold at "+_fmt(_iv)+" "+_u+".",
            None,"",ledger,"feasible")
    # --- people minus unavailable, times per-person cap,
    # compared with demand (supply ceiling: at_most
    # propagates; feasibility headlines only with the
    # fungibility check stated)
    if cap_node is not None and people_node is not None \
            and asked["kind"]=="feasibility":
        _grp=cap_node["group_noun"]
        _phrase=cap_node.get("phrase",cap_node["noun"])
        _unav=unavail_node["value"] if unavail_node else 0
        _avail=people_node["value"]-_unav
        _dem=None
        if demand is not None and (demand["noun"]==
                cap_node["noun"] or demand["noun"] in
                _phrase.split()):
            _dem=demand["value"]
        elif asked.get("target") is not None:
            _dem=asked["target"]
        if _avail<0:
            return _sql_result("low_confidence",0.35,"",
                "more "+_plur(_grp)+" are stated "
                "unavailable ("+_fmt(_unav)+") than are "
                "stated in total ("+
                _fmt(people_node["value"])+"), so the "
                "available count cannot be derived",
                "How many "+_plur(_grp)+" are there in "
                "all?",ledger,"underdetermined")
        _ceiling=_avail*cap_node["value"]
        ledger["derived"]["available_people"]=_avail
        ledger["derived"]["supply_ceiling"]=_ceiling
        relations.append({"rule":"supply_ceiling",
            "operands":[people_node["id"],cap_node["id"]]+
            ([unavail_node["id"]] if unavail_node else []),
            "value":_ceiling})
        _clauses=[_fmt(people_node["value"])+" "+_plur(_grp)+
            (" minus "+_fmt(_unav)+" unavailable leaves "+
             _fmt(_avail)+" available" if _unav else
             " are available"),
            _fmt(_avail)+" available x "+_fmt(
                cap_node["value"])+" "+_plur(_phrase)+
            " each gives a ceiling of "+_fmt(_ceiling)+
            " "+_plur(_phrase)]
        if _dem is None:
            ledger["missing"]=["the number of "+
                               _plur(_phrase)+" needed"]
            return _sql_result("low_confidence",0.35,"",
                "; ".join(_clauses)+", but the number of "+
                _plur(_phrase)+" needed is not stated, so "
                "whether the ceiling covers it cannot be "
                "derived",
                "How many "+_plur(_phrase)+" must be "
                "covered?",ledger,"underdetermined")
        _per_day=bool(re.search(
            r"\bat most\s+\d+(?:\.\d+)?\s+(?:per|a) day\b|"
            r"\bno more than\s+\d+(?:\.\d+)?\s+(?:per|a) "
            r"day\b|\bper-day\b",low))
        if _ceiling>=_dem and _per_day:
            return _sql_result("low_confidence",0.35,"",
                "; ".join(_clauses)+" against a need of "+
                _fmt(_dem)+", but a per-day limit is also "
                "stated and the day-by-day distribution of "
                "the need is not, so the ceiling alone "
                "cannot prove the roster works",
                "How is the need spread across the days?",
                ledger,"underdetermined")
        _blk=_coverage_block()
        if _blk: return _blk
        _feas=_ceiling>=_dem-1e-9
        ledger["comparison"]={"need":_dem,
            "supply":_ceiling,
            "verdict":"feasible" if _feas
                      else "infeasible"}
        _changes=[]
        if not _feas:
            _short=_dem-_ceiling
            if cap_node["value"]>0:
                _changes.append("add "+str(_math.ceil(
                    _short/cap_node["value"]))+" more "+
                    "available "+_plur(_grp))
            if _avail>0:
                _changes.append("raise the cap to "+
                    _fmt(_math.ceil(_dem/_avail))+" "+
                    _plur(_phrase)+" each")
            _changes.append("cut the need by "+
                            _fmt(_short)+" "+_plur(_phrase))
        ledger["smallest_changes"]=_changes
        _clauses.append("this treats the "+_plur(_phrase)+
            " as interchangeable; a per-day or per-skill "
            "limit would need its own count")
        return _sql_result("done",0.68,
            verdict_text(_feas,_dem,_ceiling,_plur(_phrase),
                _clauses,_changes,
                "count "+_plur(_phrase)+" per "+_grp+
                "; nobody may pass "+_fmt(cap_node["value"])+
                " and the total may not pass "+
                _fmt(_ceiling)),
            None,"",ledger,ledger["comparison"]["verdict"])
    # --- part sum, reserve fraction, equal split
    if len(parts)>=2 and (reserve_node is not None
                          or split_node is not None):
        _pn=parts[0]["noun"]
        if asked["kind"] in ("count_needed","amount") and \
                (not asked.get("noun")
                 or asked["noun"]==_pn):
            _total=sum(p["value"] for p in parts)
            _frac=reserve_node["value"] if reserve_node \
                else 0.0
            _res_amt=_total*_frac
            _dist=_total-_res_amt
            ledger["derived"]["part_total"]=_total
            ledger["derived"]["reserve_amount"]=round(
                _res_amt,4)
            ledger["derived"]["after_reserve"]=round(
                _dist,4)
            relations.append({"rule":"part_sum",
                "operands":[p["id"] for p in parts],
                "value":_total})
            _chain=" + ".join(_fmt(p["value"])
                              for p in parts)+\
                " = "+_fmt(_total)+" "+_plur(_pn)
            if reserve_node is not None:
                _chain+="; reserving "+reserve_node[
                    "label"]+" ("+_fmt(_res_amt)+") leaves "+\
                    _fmt(_dist)+" "+_plur(_pn)
                relations.append({"rule":"after_reserve",
                    "operands":[reserve_node["id"]],
                    "value":_dist})
            if split_node is None:
                ledger["missing"]=["the number of groups "
                                   "to split among"]
                return _sql_result("low_confidence",0.35,"",
                    "the parts give "+_chain+", but the "
                    "number of groups to split among is "
                    "not stated, so the per-group share "
                    "cannot be derived",
                    "Among how many groups is the rest "
                    "split?",ledger,"underdetermined")
            _g=split_node["value"]; _gn=split_node["noun"]
            if _g<=0:
                return None
            _per=_dist/_g
            ledger["derived"]["per_group"]=round(_per,4)
            relations.append({"rule":"per_group_split",
                "operands":[split_node["id"]],"value":_per})
            if abs(_per-round(_per))>1e-9:
                _rem=_dist-_math.floor(_per)*_g
                return _sql_result("low_confidence",0.35,"",
                    "the parts give "+_chain+"; split among "+
                    _fmt(_g)+" "+_plur(_gn)+" that is "+
                    _fmt(_per)+" "+_plur(_pn)+" each, "
                    "leaving a remainder of "+_fmt(_rem)+
                    " "+_plur(_pn)+" that an equal split "
                    "cannot place",
                    "Which "+_gn+" takes the extra "+
                    _pn+", or should the reserve change?",
                    ledger,"underdetermined")
            _blk=_coverage_block()
            if _blk: return _blk
            ledger["comparison"]={"need":_dist,
                "supply":_dist,"verdict":"feasible"}
            return _sql_result("done",0.68,
                _fmt(_per)+" "+_plur(_pn)+" per "+_gn+": "+
                _chain+"; split equally among "+_fmt(_g)+
                " "+_plur(_gn)+" gives "+_fmt(_per)+" "+
                _plur(_pn)+" each. Check: recount per "+
                _gn+"; the shares plus the reserve must "
                "sum back to "+_fmt(_total)+" "+_plur(_pn)+
                ".",None,"",ledger,"feasible")
    # --- sequential yield stages on a changing base
    if len(stages)>=2 and asked["kind"] in (
            "count_needed","amount"):
        if base_node is None:
            ledger["missing"]=["the starting count the "
                               "percentages act on"]
            return _sql_result("low_confidence",0.35,"",
                "the stage percentages ("+", ".join(
                    _fmt(s["value"])+"%" for s in stages)+
                ") are stated but the starting count they "
                "act on is not, so the survivors cannot "
                "be derived from percentages alone",
                "How many are there at the start?",
                ledger,"underdetermined")
        _bn=base_node["noun"]
        if asked.get("noun") and asked["noun"]!=_bn:
            pass
        else:
            _cur=base_node["value"]; _bases=[]; _clauses=[]
            _noted=False
            for _i,_s in enumerate(stages):
                _bases.append(_cur)
                if _s["base_ref"]=="original" and \
                        _s["stage_kind"]=="loss":
                    _loss=base_node["value"]*(
                        1-_s["factor"])
                    _before=_cur; _cur=round(_cur-_loss,6)
                    _clauses.append("stage "+str(_i+1)+
                        " takes "+_fmt(_s["value"])+
                        "% of the original "+
                        _fmt(base_node["value"])+
                        ", removing "+_fmt(round(_loss,4))+
                        " and leaving "+_fmt(_cur))
                elif _s["base_ref"]=="original":
                    return _sql_result("low_confidence",
                        0.35,"",
                        "a survival stage is stated as a "
                        "share of the original while other "
                        "stages act in sequence, so which "
                        "base governs that stage is "
                        "ambiguous from what was stated",
                        "Is that stage a share of the "
                        "original or of the survivors?",
                        ledger,"underdetermined")
                else:
                    _before=_cur
                    _cur=round(_cur*_s["factor"],6)
                    _cl=_fmt(_s["value"])+"% "+_s["verb"]+\
                        " on a base of "+_fmt(_before)+\
                        " leaves "+_fmt(_cur)
                    if _i>0 and not _s["base_explicit"] \
                            and not _noted:
                        _cl+=" (read as acting on the "\
                            "survivors, since no other "\
                            "base is stated)"
                        _noted=True
                    _clauses.append(_cl)
                relations.append({"rule":"yield_stage",
                    "operands":[base_node["id"],_s["id"]],
                    "value":_cur})
            _blk=_coverage_block()
            if _blk: return _blk
            ledger["derived"]["survivors"]=round(_cur,4)
            ledger["derived"]["stage_bases"]=_bases
            ledger["comparison"]={"need":base_node["value"],
                "supply":_cur,"verdict":"feasible"}
            return _sql_result("done",0.68,
                _fmt(_cur)+" "+_plur(_bn)+" remain: "+
                "; ".join(_clauses)+". The percentages "
                "compound on the changing base rather "
                "than adding. Check: recount after each "
                "stage; the bases should read "+
                ", ".join(_fmt(b) for b in _bases)+".",
                None,"",ledger,"feasible")
    # ===== capacity product vs demand =====
    if per_event is not None and demand is not None and \
            per_event["noun"]==demand["noun"]:
        cap=per_event["value"]; d=demand["value"]
        noun=demand["noun"]; ev=per_event["event"]
        needed=_math.ceil(d/cap) if cap>0 else 0
        ledger["derived"]["events_needed"]=needed
        if event_bound is not None:
            e=event_bound["value"]; supply=cap*e
            ledger["comparison"]={"need":d,"supply":supply,
                "verdict":"feasible" if d<=supply+1e-9
                else "infeasible"}
            clauses=[_fmt(e)+" "+ev+"s at "+_fmt(cap)+" "+
                noun+" a "+ev+" carry at most "+
                _fmt(supply)+" "+noun,
                "moving "+_fmt(d)+" "+noun+" needs "+
                str(needed)+" "+ev+"s at that size"]
            changes=[]
            if d>supply:
                changes.append("allow "+str(needed-e)+
                    " more "+ev+"s ("+str(needed)+" in all)")
                changes.append("raise each "+ev+" to "+
                    _fmt(_math.ceil(d/e))+" "+noun)
                changes.append("leave "+_fmt(d-supply)+" "+
                    noun+" behind")
            ledger["smallest_changes"]=changes
            return _sql_result("done",0.68,
                verdict_text(d<=supply+1e-9,d,supply,noun,
                    clauses,changes,
                    "count "+noun+" loaded per "+ev+
                    "; no "+ev+" may pass "+_fmt(cap)),
                None,"",ledger,
                ledger["comparison"]["verdict"])
        if asked["kind"]=="count_needed" and \
                _sing_word(asked.get("noun") or "")==ev:
            last=d-cap*(needed-1)
            return _sql_result("done",0.68,
                str(needed)+" "+ev+"s: "+str(needed-1)+
                " full "+ev+"s of "+_fmt(cap)+" "+noun+
                " and a final "+ev+" of "+_fmt(last)+" "+
                noun+" move the "+_fmt(d)+" "+noun+
                ". Check: count "+noun+" per "+ev+
                "; the last load should hold "+_fmt(last)+
                ".",None,"",ledger,"feasible")
    # ===== aggregate group products vs stock/capacity =====
    if groups:
        noun=groups[0]["noun"]
        same=[g for g in groups if g["noun"]==noun]
        total=sum(g["value"] for g in same)
        ledger["derived"]["group_need_total"]=total
        clauses=[" + ".join(
            _fmt(g["groups"])+" "+g["group_noun"]+"s x "+
            _fmt(g["per_group"])+" "+noun+" = "+
            _fmt(g["value"]) for g in same)+
            " "+noun+" needed in all"]
        supply=None; supply_clause=""
        if stock is not None and stock["noun"]==noun:
            supply=stock["value"]
            supply_clause="the stated stock is "+_fmt(supply)+\
                " "+noun
        elif per_event is not None and \
                event_bound is not None and \
                per_event["noun"]==noun:
            supply=per_event["value"]*event_bound["value"]
            supply_clause=_fmt(event_bound["value"])+" "+\
                per_event["event"]+"s at "+\
                _fmt(per_event["value"])+" "+noun+" carry "+\
                _fmt(supply)+" "+noun
        if supply is not None:
            ledger["comparison"]={"need":total,
                "supply":supply,"verdict":"feasible"
                if total<=supply+1e-9 else "infeasible"}
            clauses.append(supply_clause)
            changes=[]
            if total>supply:
                changes.append("add "+_fmt(total-supply)+
                    " "+noun)
                for g in same:
                    if g["groups"]>0:
                        changes.append("cut each "+
                            g["group_noun"]+" by "+
                            _fmt(_math.ceil(
                                (total-supply)/g["groups"]))+
                            " "+noun)
            ledger["smallest_changes"]=changes
            return _sql_result("done",0.68,
                verdict_text(total<=supply+1e-9,total,
                    supply,noun,clauses,changes,
                    "recount "+noun+" handed to each group "
                    "against the "+_fmt(total)+" total"),
                None,"",ledger,
                ledger["comparison"]["verdict"])
        if asked["kind"]=="feasibility":
            ledger["missing"]=["the available "+noun]
            return _sql_result("low_confidence",0.35,"",
                "the groups need "+_fmt(total)+" "+noun+
                " in all ("+clauses[0]+"), but the "
                "available "+noun+" is not stated, so "
                "whether it fits cannot be derived",
                "How many "+noun+" are available in all?",
                ledger,"underdetermined")
        if asked["kind"] in ("count_needed","amount") and \
                _sing_word(asked.get("noun") or "")==noun:
            return _sql_result("done",0.68,
                _fmt(total)+" "+noun+": "+clauses[0]+
                ". Check: recount per group; the parts "
                "must sum to "+_fmt(total)+".",
                None,"",ledger,"feasible")
    # ===== underdetermined stock-flow: exact missing piece
    if asked["kind"] in ("feasibility","duration"):
        if stock is not None and horizon is not None and \
                flow is None:
            ledger["missing"]=["the daily use of "+
                               stock["noun"]]
            return _sql_result("low_confidence",0.35,"",
                "the daily use is not stated, so cover "
                "cannot be derived from the "+
                _fmt(stock["value"])+" "+stock["noun"]+
                " and "+_fmt(horizon["value"])+" days",
                "How many "+stock["noun"]+" are used a "
                "day?",ledger,"underdetermined")
        if flow is not None and horizon is not None and \
                stock is None:
            ledger["missing"]=["the stock of "+flow["noun"]]
            return _sql_result("low_confidence",0.35,"",
                "the stock is not stated, so whether "+
                _fmt(flow["value"])+" "+flow["noun"]+
                " a day for "+_fmt(horizon["value"])+
                " days can be carried cannot be derived",
                "How many "+flow["noun"]+" are in stock?",
                ledger,"underdetermined")
    return None

# --- aggregate multi-part ledger (failure-fix round).
# "What is / how many" aggregates were misrouted to simple
# recall and no operator composed their parts: count x unit
# price products summed against fixed + per-unit costs
# (profit/net), per-event count x event frequency x window
# (capacity chain), and parallel rates with a stated outage
# (piecewise work). Roles are quantity-typed, labels pair
# parts, and every stated numeral must be accounted or the
# shape returns None -- never a partial-sum done.
def aggregate_ledger(task):
    low=str(task or "").lower().replace(",","")
    nums=[float(x) for x in re.findall(r"\d+(?:\.\d+)?",low)]
    if len(nums)<3:
        return None
    def accounted(used):
        rest=list(used)
        for v in nums:
            hit=next((u for u in rest
                      if abs(u-v)<1e-9),None)
            if hit is None:
                return False
            rest.remove(hit)
        return True
    def result(text,derived,kind):
        return {"status":"done","confidence":0.68,
                "text":text,"reason":"","curiosity":"",
                "quantity_ledger":{"kind":kind,
                    "derived":derived,
                    "unassigned":[]},
                "quantity_verdict":"feasible"}
    # 1. piecewise parallel rates with a stated outage
    rates=[]
    for m in re.finditer(
            r"(\d+(?:\.\d+)?)\s+(?:([a-z]+)\s+)?"
            r"(?:per|an|a)\s+"
            r"(hour|day|minute)\b(?:\s+on\s+(?:the\s+)?"
            r"([a-z]+(?:\s+[a-z])?))?",low):
        # a bare second rate ("and 30 per hour on line B")
        # inherits the first rate's noun
        _noun=_sing_word(m.group(2)) if m.group(2) else \
            (rates[0]["noun"] if rates else "")
        if not _noun or _noun in ("per","hour","day"):
            continue
        rates.append({"value":float(m.group(1)),
            "noun":_noun,
            "per":m.group(3),
            "label":(m.group(4) or "").strip()})
    if len(rates)>=2 and len({r["noun"] for r in rates})==1 \
            and len({r["per"] for r in rates})==1:
        noun=rates[0]["noun"]; per=rates[0]["per"]
        total_m=re.search(
            r"\b(?:has|have|order of|total of|needs?|"
            r"contains?)\b[^.;]{0,24}?(\d+(?:\.\d+)?)\s+"
            +re.escape(noun)+r"s?\b",low)
        brk=re.search(
            r"\b([a-z]+(?:\s+[a-z])?)\s+breaks?\s+after\s+"
            r"(\d+(?:\.\d+)?)\s+(hours?|days?|minutes?)\b"
            r"[^.;]{0,48}?\b(?:repaired|fixed|back|returns?)\s+"
            r"(\d+(?:\.\d+)?)\s+(hours?|days?|minutes?)"
            r"(?:\s+later)?\b",low)
        if total_m and brk:
            label=brk.group(1).strip()
            # label may carry a leading article/noun phrase;
            # match by last token against rate labels
            down=[r for r in rates if r["label"] and
                  (r["label"] in label or
                   label.endswith(r["label"]) or
                   r["label"].split()[-1]==
                   label.split()[-1])]
            if len(down)==1:
                total=float(total_m.group(1))
                t1=float(brk.group(2)); t2=float(brk.group(4))
                if brk.group(3).startswith(per) and \
                        brk.group(5).startswith(per):
                    full=sum(r["value"] for r in rates)
                    solo=full-down[0]["value"]
                    done1=full*t1; done2=solo*t2
                    if done1+done2<total and full>0:
                        t3=(total-done1-done2)/full
                        used=[r["value"] for r in rates]+[
                            total,t1,t2]
                        if accounted(used):
                            return result(
                                "Phase by phase: all sources "
                                "together make "+_fmt(full)+
                                " "+noun+"s per "+per+", so "+
                                _fmt(t1)+" "+per+"s make "+
                                _fmt(done1)+"; with "+
                                label+" down the rest make "+
                                _fmt(solo)+" per "+per+", so "+
                                _fmt(t2)+" "+per+"s make "+
                                _fmt(done2)+"; the remaining "+
                                _fmt(total-done1-done2)+" at "+
                                _fmt(full)+" per "+per+
                                " take "+_fmt(round(t3,4))+
                                " "+per+"s. Total "+
                                _fmt(round(t1+t2+t3,4))+" "+
                                per+"s. Check: count finished "+
                                noun+"s at each phase "
                                "boundary against "+
                                _fmt(done1)+" and "+
                                _fmt(done1+done2)+".",
                                {"full_rate":full,
                                 "solo_rate":solo,
                                 "phase1_done":done1,
                                 "phase2_done":done2,
                                 "duration_"+per+"s":
                                     round(t1+t2+t3,4)},
                                "piecewise-rate")
    # 2. capacity chain: per-event x frequency x window
    m=re.search(r"(\d+(?:\.\d+)?)\s+([a-z]+)\s+per\s+"
                r"([a-z]+)\b",low)
    if m:
        per_event=float(m.group(1))
        noun=_sing_word(m.group(2)); event=_sing_word(m.group(3))
        iv=re.search(r"\b(?:one|a|an)\s+"+re.escape(event)+
                     r"s?\b[^.;]{0,32}?\bevery\s+"
                     r"(\d+(?:\.\d+)?)\s+"
                     r"(seconds?|minutes?|hours?)\b",low) or \
            re.search(r"\bevery\s+(\d+(?:\.\d+)?)\s+"
                      r"(seconds?|minutes?|hours?)\b",low)
        win=re.search(r"\b(?:runs?|open|operates?)\b"
                      r"[^.;]{0,24}?(\d+(?:\.\d+)?)\s+"
                      r"(hours?|minutes?)\s+(?:a|per|each)\s+"
                      r"(day|week)\b",low)
        if iv and win:
            iv_s=float(iv.group(1))*{
                "second":1,"seconds":1,"minute":60,
                "minutes":60,"hour":3600,"hours":3600
                }[iv.group(2)]
            win_s=float(win.group(1))*(
                3600 if win.group(2).startswith("hour")
                else 60)
            if iv_s>0 and accounted([per_event,
                    float(iv.group(1)),float(win.group(1))]):
                events=win_s/iv_s
                total=per_event*events
                return result(
                    _fmt(per_event)+" "+noun+" per "+event+
                    ", one "+event+" every "+
                    _fmt(float(iv.group(1)))+" "+iv.group(2)+
                    ", over "+_fmt(float(win.group(1)))+" "+
                    win.group(2)+" a "+win.group(3)+": "+
                    _fmt(events)+" "+event+"s x "+
                    _fmt(per_event)+" = "+_fmt(total)+" "+
                    noun+" per "+win.group(3)+" if every "+
                    event+" is full. In practice loading "
                    "gaps, stops and partly filled "+event+
                    "s cut that ceiling. Check: count "+
                    event+"s in one hour against "+
                    _fmt(3600/iv_s)+".",
                    {"per_event":per_event,"events":events,
                     "total":total},"capacity-chain")
    # 3. count x unit-price products vs fixed/per-unit costs
    if re.search(r"\b(profit|net|revenue|takings|"
                 r"how much|what is)\b",low):
        prices=[]  # (label_words, noun, price, unit)
        for m in re.finditer(
                r"([a-z]+)\s+([a-z]+)s?\s+costs?\s+"
                r"(\d+(?:\.\d+)?)\s+([a-z]+)\b",low):
            prices.append({"label":m.group(1),
                "noun":_sing_word(m.group(2)),
                "price":float(m.group(3)),
                "unit":_sing_word(m.group(4))})
        counts=[]
        for m in re.finditer(
                r"(\d+(?:\.\d+)?)\s+([a-z]+)s?\b"
                r"(?:\s+in the\s+([a-z]+)|\s+([a-z]+))?",
                low):
            _cn=_sing_word(m.group(2))
            if _cn in ("in","at","on","per","each") and counts:
                # "60 in the evening" inherits the noun
                _cn=counts[-1]["noun"]
            counts.append({"value":float(m.group(1)),
                "noun":_cn,
                "label":m.group(3) or m.group(4) or "",
                "at":m.start()})
        products=[]; used=[]
        for pr in prices:
            cand=[c for c in counts
                  if c["noun"]==pr["noun"] and
                  c["value"] not in used]
            pick=None
            for c in cand:
                ctx=low[max(0,c["at"]-32):c["at"]+48]
                if pr["label"] in ctx:
                    pick=c; break
            if pick is None and len(cand)==1:
                pick=cand[0]
            if pick is None:
                products=None; break
            products.append((pick,pr,
                             pick["value"]*pr["price"]))
            used += [pick["value"],pr["price"]]
        if products:
            unit=prices[0]["unit"]
            revenue=sum(p[2] for p in products)
            costs=[]; 
            for m in re.finditer(
                    r"\bpays?\s+(\d+(?:\.\d+)?)\s+"
                    +re.escape(unit)+r"s?\s+([a-z]+)\b",low):
                if float(m.group(1)) not in used:
                    costs.append((m.group(2),
                                  float(m.group(1))))
                    used.append(float(m.group(1)))
            for m in re.finditer(
                    r"(\d+(?:\.\d+)?)\s+"+re.escape(unit)+
                    r"s?\s+per\s+([a-z]+)s?\b",low):
                per_noun=_sing_word(m.group(2))
                cnt=[c for c in counts
                     if c["noun"]==per_noun and
                     c["value"] not in used]
                if cnt:
                    costs.append((per_noun+"s",
                        float(m.group(1))*cnt[0]["value"]))
                    used += [float(m.group(1)),
                             cnt[0]["value"]]
            if accounted(used):
                total_cost=sum(c[1] for c in costs)
                prod_txt=" + ".join(
                    _fmt(c["value"])+" x "+_fmt(pr["price"])+
                    " = "+_fmt(v) for c,pr,v in products)
                if costs and "profit" in low or \
                        costs and "net" in low:
                    cost_txt=" + ".join(
                        _fmt(v)+" "+name
                        for name,v in costs)
                    return result(
                        "Revenue: "+prod_txt+" = "+
                        _fmt(revenue)+" "+unit+"s. Costs: "+
                        cost_txt+" = "+_fmt(total_cost)+
                        " "+unit+"s. Profit = "+
                        _fmt(revenue)+" - "+
                        _fmt(total_cost)+" = "+
                        _fmt(revenue-total_cost)+" "+unit+
                        "s. Check: recount each part; the "
                        "products and costs must sum to "+
                        "those totals.",
                        {"revenue":revenue,
                         "costs":total_cost,
                         "profit":revenue-total_cost},
                        "aggregate-profit")
                return result(
                    "Total: "+prod_txt+" = "+_fmt(revenue)+
                    " "+unit+"s. Check: recount each part; "
                    "the products must sum to that total.",
                    {"revenue":revenue},"aggregate-sum")
    return None

# ---- Round-2 structured judgement (2026-12-29) ----
# General classes only: multi-criteria tradeoff from stated
# options/criteria, epistemic known/unknown structure,
# creative recombination over task entities, seed-bound
# scene transitions. No domain criteria are hardcoded:
# criteria, options, entities and frequencies are parsed
# from the task; direction words are generic semantics
# (cost/use lower-is-better, lasts/capacity higher).
# Output is a structured record + text assembled from the
# parsed slots; provenance tier is derived/speculative,
# never stored/book. Contamination guard: these paths read
# only the current task text, so no prior-task word can
# enter without a stated bridge in this task.

_NUMWORD = {"one": 1, "two": 2, "three": 3, "four": 4,
            "five": 5, "six": 6, "seven": 7, "eight": 8,
            "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
            "twenty": 20, "thirty": 30}


def _num(tok):
    tok = str(tok).lower().replace(",", "")
    if tok in _NUMWORD:
        return float(_NUMWORD[tok])
    try:
        return float(tok)
    except Exception:
        return None


def _clean_phrase(s):
    s = re.sub(r"\s+", " ", (s or "").strip(" .,;:?"))
    s = re.sub(r"^(?:a|an|the)\s+", "", s)
    return s[:90]


def structured_tradeoff(task):
    """Multi-criteria comparison from task-stated material.

    Shapes: (a) labelled options with numeric criteria
    (scorecard, dominance, derived running cost, payback /
    weight-flip sensitivity); (b) either/or qualitative
    choice with stated event frequencies (expected-loss
    comparison, quantified exposure, flip threshold);
    (c) shared-resource batching (fixed batch cost vs
    waiting delay -> threshold-or-deadline policy).
    Abstains (low_confidence + gap) only when options or
    criteria are truly missing."""
    low = " " + (task or "").lower().strip() + " "
    decision = bool(re.search(
        r"\b(?:which|choose|choice|decide|should|either|"
        r"schedule|how should)\b", low))
    if not decision:
        return None

    # (c) batching: shared resource, fixed cost per batch,
    # waiting delay stated.
    mb = re.search(
        r"shares?\s+one\s+([a-z][a-z ]{1,30}?)[.;]", low)
    if mb and re.search(r"\b(?:full|batch|half)\b", low) \
            and re.search(r"\b(?:waiting|wait|delay\w*)\b", low) \
            and re.search(r"\bsame\b[^.]{0,60}\b(?:cost|"
                          r"fuel|electricity|power|energy)\b",
                          low):
        res = _clean_phrase(mb.group(1))
        members = "members"
        mm = re.search(r"\b(members?|users?|households?|"
                       r"families|teams?|groups?)\b", low)
        if mm:
            members = mm.group(1)
        text = (
            f"Run the {res} on a threshold-or-deadline rule: "
            f"start a batch when it is about four-fifths full "
            f"OR when the oldest waiting item reaches its "
            f"agreed deadline, whichever comes first. Charge "
            f"per slot actually used, so a part-full batch "
            f"pays for the wasted capacity it causes, and let "
            f"an urgent {members[:-1] if members.endswith('s') else members} "
            f"pay that waste as a surcharge instead of making "
            f"everyone wait. Why: the batch cost is fixed, so "
            f"waiting only saves money until the delay cost "
            f"to the oldest item exceeds the wasted-capacity "
            f"cost; the deadline caps that delay, the "
            f"threshold caps the waste. Sensitivity: if "
            f"delay matters less, raise the fullness "
            f"threshold; if the fixed cost rises, lengthen "
            f"the deadline. Unknowns: the actual fixed cost "
            f"per batch and how much a day of delay costs "
            f"each of the {members} -- measure both for two "
            f"weeks and set the two numbers from that log.")
        return {"status": "done", "confidence": 0.56,
                "text": text, "kind": "batching-tradeoff",
                "provenance_tier": "derived",
                "tradeoff": {
                    "options": ["wait-to-fill",
                                "run-part-full"],
                    "criteria": ["fixed_batch_cost",
                                 "waiting_delay"],
                    "rule": "threshold_or_deadline",
                    "sensitivity": "threshold/deadline "
                                   "trade against fixed "
                                   "cost vs delay cost",
                    "unknowns": ["fixed_cost_per_batch",
                                 "delay_cost_per_member"]}}

    # (a) labelled options: "Engine A costs ..., uses ...,
    # lasts ... Engine B costs ..."
    opt_marks = list(re.finditer(
        r"\b([a-z][a-z ]{0,24}?)\s+([a-z]|\d)"
        r"(?:\s+|:\s*)"
        r"(?=costs?|uses?|lasts?|holds?|carries|weighs|"
        r"needs?|takes?|runs?|produces?|delivers?|is|"
        r"price|battery|weight|mileage|for\s+\d)\b",
        low))
    # keep marks sharing the same head noun, distinct labels
    options = []
    if len(opt_marks) >= 2:
        heads = {}
        for m in opt_marks:
            head = _clean_phrase(m.group(1)).split()[-1]
            heads.setdefault(head, []).append(m)
        best = max(heads.values(), key=len)
        labels = []
        for m in best:
            if m.group(2) not in labels:
                labels.append(m.group(2))
                options.append(m)
        if len(labels) < 2:
            options = []
    if len(options) >= 2:
        segs = []
        for i, m in enumerate(options[:3]):
            end = (options[i + 1].start()
                   if i + 1 < len(options) else len(low))
            head = _clean_phrase(m.group(1)).split()[-1]
            segs.append((f"{head} {m.group(2)}",
                         low[m.start():end]))
        lower_better = {"cost", "costs", "price", "uses",
                        "use", "consumes", "needs", "weighs",
                        "weight", "takes", "risk",
                        "maintenance"}
        crit = {}
        for name, seg in segs:
            # number group must not eat a trailing comma
            # ("costs 40000, uses 2..." -- the comma made the
            # unit group capture "uses" and finditer
            # consumption silently ate the use criterion,
            # Farhan audit §5); unit capture refuses
            # criterion verbs and conjunctions for the
            # same reason ("costs 2000 and uses 75 watts")
            for cm in re.finditer(
                    r"\b(costs?|price|uses?|consumes?|lasts?|"
                    r"holds?|carries|weighs|weight|needs?|"
                    r"takes?|produces?|delivers?|capacity|"
                    r"life|lifespan|speed|range|power|"
                    r"battery|mileage|reliability|quality|"
                    r"safety|efficiency)"
                    r"\b[^0-9]{0,12}?"
                    r"(\d(?:[\d,]*\d)?(?:\.\d+)?)\s*"
                    r"((?!(?:uses?|costs?|lasts?|holds?|"
                    r"carries|weighs|needs?|takes?|and|or|"
                    r"with|but)\b)"
                    r"[a-z]+(?:\s+per\s+[a-z]+)?)?", seg):
                key = cm.group(1)
                key = {"costs": "cost", "uses": "use",
                       "lasts": "life", "lifespan": "life",
                       "holds": "capacity",
                       "carries": "capacity"}.get(key, key)
                # first stated value per criterion wins:
                # later global prices (fuel per litre) are
                # not the option's own cost
                if name in crit.get(key, {}):
                    continue
                crit.setdefault(key, {})[name] = {
                    "value": _num(cm.group(2)),
                    "unit": (cm.group(3) or "").strip(),
                    "lower_better": key in lower_better
                    or cm.group(1) in lower_better}
        for name, seg in segs:
            # "Scooter A for 80000 with mileage 45": the
            # for-price is the cost criterion
            fm = re.search(
                r"\bfor\s+(\d(?:[\d,]*\d)?"
                r"(?:\.\d+)?)\b", seg)
            if fm and name not in crit.get("cost", {}):
                crit.setdefault("cost", {})[name] = {
                    "value": _num(fm.group(1)),
                    "unit": "", "lower_better": True}
        # single-sided criteria are surfaced, never silently
        # dropped: stated for one option, unstated for the
        # other is an unknown that can flip the choice
        single_sided = {k: v for k, v in crit.items()
                        if len(v) == 1}
        crit = {k: v for k, v in crit.items()
                if len(v) >= 2}
        if crit:
            names = [n for n, _ in segs]
            # a tie is not a win for both sides (Mahnoor
            # fix: equal capacity counted as a win for each
            # and sensitivity claimed weighting could flip
            # on the tied criterion). Wins are strict;
            # tied criteria are named as ties.
            wins = {n: [] for n in names}
            ties = []
            for key, vals in crit.items():
                lb = next(iter(vals.values()))["lower_better"]
                best_v = (min if lb else max)(
                    v["value"] for v in vals.values())
                leaders = [n for n, v in vals.items()
                           if v["value"] == best_v]
                if len(leaders) > 1:
                    ties.append(key)
                else:
                    wins[leaders[0]].append(key)
            dominated = [n for n in names
                         if not wins[n]
                         and any(wins[o] for o in names
                                 if o != n)]
            # derived running cost: per-hour use x price per
            # unit x hours per year, all stated outside or
            # inside the option segments.
            derived = {}
            price = re.search(
                r"\b(?:costs?|price)\s+(\d+(?:\.\d+)?)"
                r"\s+(?:[a-z]+\s+)?per\s+([a-z]+)\b",
                low)
            hours = re.search(
                r"(\d[\d,]*)\s+hours?\s+per\s+year\b", low)
            if "use" in crit and price and hours:
                for n in names:
                    if n in crit["use"]:
                        derived[n] = (
                            crit["use"][n]["value"]
                            * _num(price.group(1))
                            * _num(hours.group(1)))
            card = "; ".join(
                f"{key}: " + ", ".join(
                    f"{n} {_fmt(vals[n]['value'])}"
                    f"{' ' + vals[n]['unit'] if vals[n]['unit'] else ''}"
                    for n in names if n in vals)
                for key, vals in crit.items())
            rec, sens = None, ""
            _score_tie = False
            if derived and len(derived) >= 2 and "cost" in crit:
                cheap_run = min(derived, key=derived.get)
                cheap_buy = min(
                    crit["cost"],
                    key=lambda n: crit["cost"][n]["value"])
                annual_save = (max(derived.values())
                               - min(derived.values()))
                extra = abs(
                    crit["cost"][names[0]]["value"]
                    - crit["cost"][names[1]]["value"])
                if annual_save > 0:
                    payback = extra / annual_save
                    rec = cheap_run
                    sens = (
                        f"Running cost decides it: "
                        + ", ".join(
                            f"{n} {_fmt(derived[n])} per year"
                            for n in names)
                        + f"; the {_fmt(extra)} extra upfront "
                        f"is repaid in about "
                        f"{payback:.2f} years of the "
                        f"{_fmt(annual_save)} yearly saving. "
                        f"The choice flips only if the "
                        f"horizon is shorter than that payback, "
                        f"capital cannot cover the extra "
                        f"upfront, or yearly hours fall enough "
                        f"that the saving no longer repays it.")
            if rec is None and dominated and len(names) == 2:
                rec = [n for n in names
                       if n not in dominated][0]
                sens = (f"{rec} dominates: it is at least as "
                        f"good on every stated criterion and "
                        f"better on "
                        f"{', '.join(wins[rec])}, so no "
                        f"weighting of the stated criteria "
                        f"flips it; only a criterion not "
                        f"stated here could.")
            if rec is None:
                # weight-flip sensitivity on normalised
                # criteria, equal weights as the neutral
                # reference -- named as an assumption.
                scores = {n: 0.0 for n in names}
                for key, vals in crit.items():
                    lb = next(iter(vals.values()))[
                        "lower_better"]
                    vs = [v["value"] for v in vals.values()]
                    span = max(vs) - min(vs) or 1.0
                    for n, v in vals.items():
                        scores[n] += (
                            (max(vs) - v["value"]) / span
                            if lb else
                            (v["value"] - min(vs)) / span)
                _top = max(scores.values())
                _leaders = [n for n in names
                            if scores[n] == _top]
                _score_tie = len(_leaders) > 1
                rec = _leaders[0]
                other = [n for n in names if n != rec]
                _ratios = "; ".join(
                    f"{key} differs "
                    f"{max(v['value'] for v in vals.values()) / max(1e-9, min(v['value'] for v in vals.values())):.2f}x"
                    for key, vals in crit.items()
                    if key not in ties
                    and min(v["value"]
                            for v in vals.values()) > 0)
                _tie_txt = (f" Tied on {', '.join(ties)}: "
                            f"no weighting of a tied "
                            f"criterion separates them."
                            if ties else "")
                if len(_leaders) > 1:
                    sens = (
                        f"The stated criteria tie "
                        f"({' and '.join(_leaders)}; "
                        f"{'; '.join(n + ' wins ' + (', '.join(wins[n]) or 'nothing') for n in names)}"
                        + (f"; magnitudes: {_ratios}"
                           if _ratios else "")
                        + f").{_tie_txt} No weighting of "
                        f"the stated criteria breaks a "
                        f"dead tie by itself; an unstated "
                        f"criterion must decide it.")
                elif other and not wins[other[0]]:
                    sens = (
                        f"{rec} leads on the stated "
                        f"criteria (wins "
                        f"{', '.join(wins[rec]) or 'nothing'}; "
                        f"{other[0]} wins nothing stated)."
                        f"{_tie_txt} Weighting cannot flip "
                        f"it to {other[0]} on stated "
                        f"criteria alone; only an unstated "
                        f"criterion could.")
                else:
                    sens = (
                        f"No option dominates ({'; '.join(n + ' wins ' + (', '.join(wins[n]) or 'nothing') for n in names)}; "
                        f"magnitudes: {_ratios}). "
                        f"With equal weight on each stated "
                        f"criterion {rec} leads; it flips "
                        f"to {other[0]} if the criteria "
                        f"{other[0]} wins "
                        f"({', '.join(wins[other[0]])}) "
                        f"are weighted heavily enough to "
                        f"outweigh {', '.join(wins[rec])}."
                        f"{_tie_txt} That weighting is "
                        f"the decider's, not stated here.")
            single_txt = ""
            single_unknowns = []
            for key, vals in single_sided.items():
                (only_name, only_val), = vals.items()
                missing_names = [n for n in names
                                 if n not in vals]
                single_txt += (
                    f" Stated for one side only: {key} "
                    f"{only_name} "
                    f"{_fmt(only_val['value'])}"
                    f"{' ' + only_val['unit'] if only_val['unit'] else ''}"
                    f" ({', '.join(missing_names)} "
                    f"unstated) -- not scored, and it can "
                    f"flip the choice once stated.")
                single_unknowns.append(
                    f"{key}_for_"
                    + "_".join(missing_names))
            _tied_all = _score_tie or (
                len(names) == 2 and not any(
                    wins.values()))
            text = (f"Scorecard from the stated criteria -- "
                    f"{card}. "
                    + (f"Either option: the stated "
                       f"criteria do not separate them. "
                       if _tied_all
                       else f"Choose {rec}. ")
                    + f"{sens}{single_txt} "
                    f"Criteria not stated here are "
                    f"unknowns; if they differ enough "
                    f"they enter the same scorecard and "
                    f"can flip the result.")
            return {"status": "done", "confidence": 0.62,
                    "text": text, "kind": "criteria-tradeoff",
                    "provenance_tier": "derived",
                    "tradeoff": {
                        "options": names,
                        "criteria": {k: {n: v["value"]
                                         for n, v in
                                         vals.items()}
                                     for k, vals in
                                     crit.items()},
                        "wins": wins,
                        "dominated": dominated,
                        "derived_annual_cost": derived,
                        "recommendation": rec,
                        "sensitivity": sens,
                        "single_sided_criteria": {
                            k: {n: v["value"]
                                for n, v in vals.items()}
                            for k, vals in
                            single_sided.items()},
                        "ties": ties,
                        "unknowns": single_unknowns + [
                                     "unstated_criteria"]}}

    # (b) either/or qualitative with stated frequencies.
    me = re.search(
        r"\beither\s+(.+?)\s+or\s+(.+?)(?:,|\.|;|\bnot both\b)",
        low)
    if me and re.search(r"\bwhich\b|\bchoose\b|\bdecide\b",
                        low):
        opt_a = _clean_phrase(me.group(1))
        opt_b = _clean_phrase(me.group(2))
        freqs = []
        for fm in re.finditer(
                r"\b(?:about\s+|roughly\s+)?"
                r"(\d+|one|two|three|four|five|six|seven|"
                r"eight|nine|ten|twenty|thirty)\s+times?\s+"
                r"(?:a|per)\s+(month|year|week)\b"
                r"(?:\s+for\s+(\d+|one|two|three|four|five|"
                r"six)\s+(hours?|days?))?", low):
            per_year = {"month": 12, "year": 1,
                        "week": 52}[fm.group(2)]
            n = _num(fm.group(1)) * per_year
            dur = _num(fm.group(3)) if fm.group(3) else None
            freqs.append({"per_year": n,
                          "duration": dur,
                          "duration_unit": fm.group(4),
                          "exposure_per_year":
                              n * dur if dur else None})
        constraint = ("not both" in low
                      or "cannot" in low or "can either" in low)
        if opt_a and opt_b and freqs:
            exp_txt = ""
            quantified = [f for f in freqs
                          if f["exposure_per_year"]]
            if quantified:
                f0 = quantified[0]
                exp_txt = (
                    f" The stated disruption is quantified: "
                    f"about {_fmt(f0['per_year'])} times a "
                    f"year for {_fmt(f0['duration'])} "
                    f"{f0['duration_unit']} each is roughly "
                    f"{_fmt(f0['exposure_per_year'])} "
                    f"{f0['duration_unit']} of exposure a "
                    f"year, every year, not a rare event.")
            elif freqs:
                exp_txt = (
                    " Stated frequencies: "
                    + ", ".join(
                        f"about {_fmt(f['per_year'])} times "
                        f"a year" for f in freqs) + ".")
            text = (
                f"Decide by expected loss, not by which "
                f"option sounds bigger: for each option, "
                f"multiply how often the failure it prevents "
                f"happens by what one occurrence costs, and "
                f"fund the larger yearly loss first, since "
                f"only one of '{opt_a}' and '{opt_b}' can be "
                f"had.{exp_txt} On the stated facts, protect "
                f"against the recurring, quantified loss "
                f"first; the other option wins only if its "
                f"prevented loss per year -- frequency times "
                f"cost per incident, including any borrowed "
                f"or shared cover that already exists -- "
                f"exceeds that recurring exposure. "
                f"Sensitivity: the flip point is exactly "
                f"that comparison; get the two incident "
                f"costs and the existing fallback cover, and "
                f"the arithmetic decides. Unknowns: cost "
                f"per incident for each failure, how "
                f"effective each option is when it is "
                f"needed, and what cover can be borrowed -- "
                f"none of those is stated, so no stronger "
                f"verdict is honest yet.")
            return {"status": "done", "confidence": 0.52,
                    "text": text,
                    "kind": "expected-loss-tradeoff",
                    "provenance_tier": "derived",
                    "tradeoff": {
                        "options": [opt_a, opt_b],
                        "criteria": ["event_frequency",
                                     "loss_per_incident",
                                     "existing_fallback"],
                        "frequencies": freqs,
                        "rule": "expected_loss_per_year",
                        "sensitivity": "flips when the "
                                       "other option's "
                                       "frequency x loss "
                                       "exceeds the stated "
                                       "recurring exposure",
                        "unknowns": ["loss_per_incident",
                                     "effectiveness",
                                     "fallback_cover"]}}
        # options present, criteria truly missing: gap
        return {"status": "low_confidence",
                "confidence": 0.35, "text": "",
                "kind": "tradeoff-gap",
                "provenance_tier": "derived",
                "reason": (f"the options are stated "
                           f"('{opt_a}' vs '{opt_b}') but no "
                           f"criterion is: no frequency, "
                           f"cost, loss or priority is given "
                           f"for either, so any winner would "
                           f"invent the deciding criterion"),
                "curiosity": ("What does one failure of "
                              "each kind cost, and how "
                              "often does each happen?"),
                "tradeoff": {"options": [opt_a, opt_b],
                             "criteria": [],
                             "unknowns": ["criterion",
                                          "frequency",
                                          "loss_per_incident"]}}
    return None


def epistemic_structure(task):
    """Known / unknown / assumed from the task itself.

    Either/or quantity with an uncounted container and a
    possibly conflicting label: possibilities are known,
    the actual value is unknown, no base rate is stated so
    no probability is assigned (absence of a count is not
    a 50/50), and the evidence that would change the
    conclusion is named. Structured uncertainty, not a
    bare abstain and never an averaged invention."""
    low = " " + (task or "").lower().strip() + " "
    m = re.search(
        r"\beither\s+(\d+(?:\.\d+)?)\s+or\s+"
        r"(\d+(?:\.\d+)?)\s+([a-z]+)\b", low)
    if not m:
        return None
    a, b, noun = _num(m.group(1)), _num(m.group(2)), m.group(3)
    label = None
    lm = re.search(
        r"\b(?:label|stencil|sign|tag|note)\b[^.]{0,40}?"
        r"\b(?:says?|reads?|shows?)\s+(\d+(?:\.\d+)?)\b", low)
    if lm:
        label = _num(lm.group(1))
    uncounted = bool(re.search(
        r"\bnobody has (?:counted|opened|checked)\b|"
        r"\bnot (?:been )?(?:counted|opened|checked)\b|"
        r"\bsealed\b|\bunopened\b", low))
    if not (uncounted or label is not None):
        return None
    known = [f"the count is either {_fmt(a)} or {_fmt(b)} "
             f"{noun}"]
    if label is not None:
        known.append(f"a label says {_fmt(label)}")
    conflict = label is not None and label not in (a, b)
    assumed = ["nothing about which possibility is more "
               "likely -- no base rate is stated, so no "
               "probability can be assigned honestly"]
    if conflict:
        assumed.append(
            f"the label cannot be taken at face value: "
            f"{_fmt(label)} is neither stated possibility, "
            f"so at least one of the label and the "
            f"either/or statement is wrong")
    text = (
        f"Known: {'; '.join(known)}. Unknown: which of "
        f"{_fmt(a)} or {_fmt(b)} {noun} it actually is"
        + (f", and whether the {_fmt(label)} label or the "
           f"either/or statement is the wrong one"
           if conflict else "")
        + f". Assumed: {'; '.join(assumed)}. Do not "
        f"average the possibilities -- the average is a "
        f"third value the task rules out. What would "
        f"change the conclusion: opening and counting the "
        f"{noun}, or a trustworthy record of what was put "
        f"in; until then the honest answer is the pair "
        f"of possibilities, not a single number.")
    return {"status": "low_confidence", "confidence": 0.35,
            "text": "", "kind": "epistemic-structure",
            "provenance_tier": "derived",
            "reason": text,
            "curiosity": (f"Can the {noun} be counted, or "
                          f"is there a record of what was "
                          f"put in?"),
            "epistemic": {
                "known": known,
                "unknown": [f"actual count: {_fmt(a)} or "
                            f"{_fmt(b)} {noun}"],
                "assumed": assumed,
                "possibilities": [a, b],
                "label": label,
                "label_conflicts": conflict,
                "base_rate": None,
                "evidence_that_would_change":
                    ["direct count",
                     "trustworthy packing record"]}}


def creative_recombination(task):
    """Composition moves over two task-stated concepts.

    Requires >=2 anchored concepts and an objective.
    Bridge requirement: each candidate names the shared
    relation/function it transfers (operating cycle,
    route/intake loop, state encoding) -- a candidate
    with no bridge is not emitted. Speculative tier,
    assumptions/unknowns structured. Only task words are
    used, so prior-task contamination cannot enter."""
    low = " " + (task or "").lower().strip() + " "
    m = re.search(
        r"\bcombine\s+(?:a|an|the)?\s*(.+?)\s+with\s+"
        r"(?:a|an|the)?\s*(.+?)\s+to\s+"
        r"(?:invent|create|design|make)\s+"
        r"(?:a|an|the)?\s*(.+?)(?:\.|\?|$)", low)
    if not m:
        m = re.search(
            r"\bcombine\s+(?:a|an|the)?\s*(.+?)\s+and\s+"
            r"(?:a|an|the)?\s*(.+?)\s+to\s+"
            r"(?:invent|create|design|make)\s+"
            r"(?:a|an|the)?\s*(.+?)(?:\.|\?|$)", low)
    if not m:
        return None
    c1 = _clean_phrase(m.group(1))
    c2 = _clean_phrase(m.group(2))
    objective = _clean_phrase(m.group(3))
    if not c1 or not c2 or not objective or c1 == c2:
        return None
    # strip trailing mechanism/service framing from c1
    c1_core = re.sub(r"\s+(mechanism|system|machine)$", "",
                     c1)
    candidates = [
        {"move": "cycle_drives_service",
         "bridge": "shared operating cycle: both run in "
                   "repeated rounds with a start, a working "
                   "phase and a handover",
         "mechanism": (
             f"Let the {c1_core}'s operating cycle set the "
             f"rhythm of the {c2}: each cycle of the "
             f"{c1_core} triggers one round of the {c2}'s "
             f"service for the {objective}, so users time "
             f"their arrival to a cycle they can already "
             f"see or hear, and the keeper of the "
             f"{c1_core} runs both in one visit.")},
        {"move": "route_carries_intake",
         "bridge": "shared route/intake loop: both take "
                   "things in at points along a round and "
                   "return them later",
         "mechanism": (
             f"Ride the {c2}'s intake and return loop on "
             f"the {c1_core}'s round: items for the {c2} "
             f"are collected and handed back at the same "
             f"stops where the {c1_core} already pauses, "
             f"metered out in fixed amounts per stop so "
             f"nothing is promised that the round cannot "
             f"carry, serving the {objective} without a "
             f"separate trip.")},
        {"move": "state_encoding",
         "bridge": "shared state encoding: both have a "
                   "visible state that can carry a signal",
         "mechanism": (
             f"Use the {c1_core}'s visible state as the "
             f"{c2}'s signal board for the {objective}: "
             f"agreed positions or speeds of the "
             f"{c1_core} encode what the {c2} has ready, "
             f"what it needs and when the next round "
             f"starts, readable from a distance by people "
             f"who cannot come and ask.")},
    ]
    text = (
        f"Three bridged combinations of the {c1} and the "
        f"{c2} for the {objective}, strongest first. "
        + " ".join(
            f"({i + 1}) {c['mechanism']} Bridge: "
            f"{c['bridge']}."
            for i, c in enumerate(candidates))
        + f" Assumptions: the {c1_core} runs regularly "
        f"enough to carry a rhythm, and one keeper can "
        f"work both sides. Unknowns: how much extra load "
        f"the {c2} side adds per round, and whether users "
        f"of the {objective} will trust a signal or a "
        f"schedule tied to the {c1_core} -- test the "
        f"first candidate for one week and count users "
        f"before building the others.")
    return {"status": "derived", "confidence": 0.35,
            "text": text, "kind": "creative-recombination",
            "provenance_tier": "speculative",
            "recombination": {
                # Phase 2 honesty demotion: this path is
                # template-only (fixed moves, concepts spliced
                # in). It ranks below model-simulated
                # mechanism candidates wherever ranking
                # happens, and an analogy here is not proof.
                "template_only": True,
                "analogy_is_proof": False,
                "rank_below": "model_simulated_candidates",
                "concepts": [c1, c2],
                "objective": objective,
                "candidates": candidates,
                "assumptions": ["regular operating cycle",
                                "single keeper"],
                "unknowns": ["extra load per round",
                             "user trust in signal"]}}


def imagine_scene(task):
    """Seed-bound scene: causal transitions from stated
    seed relations. Entities and states come from the
    seed clauses; the transition is the stated pending
    trigger (not yet / before / waiting / queue) resolving,
    queued agents advancing, stacked/placed items being
    taken up. Fidelity is honest: seed-bound schematic,
    invented element is only the trigger timing."""
    low = " " + (task or "").lower().strip() + " "
    if not re.search(r"^\s*imagine\b|\bimagine\b", low):
        return None
    if not re.search(r"\bwhat happens\b|\bwhat next\b|"
                     r"\bnext\b", low):
        return None
    body = re.split(r"\bwhat happens\b|\bwhat next\b",
                    low)[0]
    body = re.sub(r"^\s*imagine\s+", "", body)
    clauses = [c.strip(" .,;:?")
               for c in re.split(r"[:;,]", body)
               if len(c.strip()) > 8]
    if len(clauses) < 2:
        return None
    scene = clauses[0]
    states = clauses[1:]
    pending = None
    for c in states + [scene]:
        pm = re.search(
            r"(.+?)\s+(?:has not|have not|had not|not yet|"
            r"before)\s+(.+)", c)
        if pm:
            pending = c
            break
    queued = [c for c in states
              if re.search(r"\b(queue|wait\w*|line up|"
                           r"stand\w*|watch\w*)\b", c)]
    placed = [c for c in states
              if re.search(r"\b(stack\w*|cool\w*|lean\w*|"
                           r"sit\w*|rest\w*|hang\w*|"
                           r"settle\w*|circle\w*|turn\w*)\b",
                           c)]
    transitions = []
    if pending:
        transitions.append(
            f"the pending state resolves -- {pending} "
            f"gives way, and that is the trigger everything "
            f"else was waiting on")
    if queued:
        transitions.append(
            f"those waiting ({'; '.join(queued)}) move "
            f"forward in order toward the focus of the "
            f"scene as space opens, rather than all at once")
    if placed:
        transitions.append(
            f"what is placed and ready ({'; '.join(placed)}) "
            f"is taken up, moved on or used next, in the "
            f"order it was set down")
    if not transitions:
        transitions.append(
            "the stated states run their course: what is "
            "in motion continues, what is waiting is "
            "reached in turn, and the scene settles into "
            "its next routine state")
    text = (
        f"Scene as stated: {scene}; "
        + "; ".join(states) + ". Next, in causal order: "
        + "; then ".join(transitions)
        + ". This is a seed-bound schematic from the "
        "stated relations only -- the entities and states "
        "are the seed's, the one invented element is that "
        "the pending trigger resolves within the window; "
        "no lived detail is claimed.")
    return {"status": "derived", "confidence": 0.35,
            "text": text, "kind": "imagine-scene",
            "provenance_tier": "derived",
            "scene": {"setting": scene, "states": states,
                      "pending_trigger": pending,
                      "transitions": transitions,
                      "fidelity": "seed_bound_schematic",
                      "invented": ["trigger timing"]}}


def structured_judgement(task):
    """Dispatch over the round-2 general classes. Order:
    epistemic quantity, tradeoff, recombination, scene.
    Returns None when no class binds -- the existing
    pipeline then decides, unchanged."""
    for fn in (epistemic_structure, structured_tradeoff,
               creative_recombination, imagine_scene):
        try:
            r = fn(task)
        except Exception:
            r = None
        if r:
            return r
    return None
