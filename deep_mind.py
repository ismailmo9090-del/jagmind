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
                     REQUEST_SOURCES, REL_SPECIFICITY, VAGUE_RELS)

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
    for pat in (r"budget\s*(?:of\s*)?\d[\d,]*",
                r"(?:almost\s+no|no|low|small|tight|limited|little|"
                r"minimal|less|zero)\s+(?:daily\s+)?(?:budget|cost|"
                r"money|effort|time|rent|capital|investment)",
                r"\d[\d,]*\s*(?:rupees|rs|inr|\$)",
                r"\b(?:tomorrow|tonight|today|this week|this month)\b",
                r"\b(?:within|in)\s+\d+\s+(?:hours?|days?|weeks?|months?)\b",
                r"\bdeadline\b",
                r"\b(?:costly|expensive|pricey|unaffordable)\b",
                r"\b(?:uncertain|unreliable|unpredictable)\b",
                r"\b(?:difficult|too hard|very hard)\b",
                r"without\s+\w+(?:\s+\w+)?", r"no\s+\w+(?:\s+\w+)?",
                r"\bsmall\b", r"\bempty\b", r"\bdaily\b", r"\bfree\b"):
        for m in re.finditer(pat, low):
            c = m.group(0).strip()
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
                 r"\b\d+\s+(?:hours?|days?)\b|no time|little time", c):
        return "time"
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
        return "low cost, reversible first step"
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
    _prio = {"time": 0, "uncertainty": 1, "resource": 2,
             "difficulty": 3, "inferred": 4}
    constraints = sorted(constraint_phrases(task),
                         key=lambda c: _prio[constraint_kind(c)])
    inferred = not constraints
    if inferred:
        constraints = ["none stated; assume low cost, reversible first step"]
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
    nouns = [w for w in words if w not in VERBS and w not in ADJ
             and not any(w.startswith(v) for v in VERBS)]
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
    return {
        "goal": _clip(task, 80),
        "action": verb, "object": lever,
        "constraints": constraints[:4],
        "constraints_inferred": inferred,
        "hidden_assumption": (
            f"Assumes '{lever}' is the bottleneck; maybe the "
            f"{real_need} need underneath is."),
        "real_need_underneath": real_need,
        "also_touches": needs[1:3],
    }

def activated_memories(store, task, words, act, limit=3,
                       framing=()):
    """Episodes lit by activation overlap, with why."""
    # Anchor rule: a memory is lit by a shared concept or by >=2
    # strongly activated associates, never by one generic bridge
    # word ("low/help/small" appear in every domain's episodes).
    # Framing/constraint words ("budget" in a low-budget farm
    # task) are weak anchors: alone they recalled tea-shop
    # episodes for farming. A domain anchor, or framing plus
    # >=2 strong associates, is required.
    framing = set(framing) | {w + "s" for w in framing}
    anchors = {w for w in words if is_concept(w)}
    anchors |= {w + "s" for w in anchors}
    scored = []
    for e in store.recent_episodes(300):
        if e["text"].strip().lower() == task.strip().lower():
            continue
        ewords = set(e.get("words") or [])
        matched = [w for w in ewords if act.get(w, 0) > 0.05]
        direct = anchors & ewords
        domain = direct - framing
        strong = [w for w in matched if act.get(w, 0) > 0.25]
        if not domain and len(strong) < 2:
            continue
        # Only task anchors are evidence a memory belongs here.
        # Activated associates cannot confirm the episode they were
        # activated from (circular): an insurance episode lit via
        # farmer + its own associates musician/waiting/diya scored
        # 0.894 beside real farm memories. Associates tie-break
        # with a capped contribution; anchors decide.
        echo = sum(act[w] for w in matched if w not in direct)
        score = (1.2 * len(domain)
                 + 0.15 * len(direct & framing)
                 + min(0.3, 0.2 * echo))
        scored.append((score, matched, e, direct))
    scored.sort(key=lambda x: -x[0])
    out, seen = [], set()
    from generation import whole_clause
    for score, matched, e, direct in scored:
        # a gist is quoted as a clause downstream, so it must be
        # whole clauses, not a 70-char clip severed mid-thought
        # ("...stretch the"); the limit only picks the boundary
        gist = whole_clause(e["text"], 160)
        if gist in seen:
            continue
        seen.add(gist)
        out.append({
            "gist": gist, "source": e["source"],
            "when": time.strftime("%Y-%m-%d", time.gmtime(e["ts"])),
            "why_lit": "lit via " + ", ".join(
                (sorted(direct, key=lambda w: -act.get(w, 0))
                 + sorted((w for w in matched if w not in direct),
                          key=lambda w: -act[w]))[:4]),
            "strength": round(min(1.0, score / 3), 3)})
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
    def add(word, field, strength, why):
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
        out.append({
            "word": word, "field": field,
            "strength": round(min(1.0, strength), 3),
            "relation": (f"{rel['a']} --{rel['rel']}--> {rel['b']}"
                         if rel else "co-activation"),
            "why": _clip(why, 50)})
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
            why = (f"meaning close to '{sem_from[w]}' in lived "
                   f"memory (PPMI cosine)")
        elif paths.get(w):
            why = "activation path " + " -> ".join(paths[w][-4:])
        else:
            why = f"lit by spreading activation in {f} field"
        add(w, f, a / max_act, why)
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
        why = (f"lived beside '{companion_from[w][0]}' in "
               f"{companion_from[w][1]} episode"
               f"{'s' if companion_from[w][1] != 1 else ''} "
               f"(episode recall)"
               if companion_from and w in companion_from else
               f"meaning close to '{sem_from[w]}' in lived "
               f"memory (PPMI cosine)" if w in sem_from else
               "activation path " + " -> ".join(paths[w][-4:])
               if paths.get(w) else
               f"lit by spreading activation in {f} field")
        add(w, f, a / max_act, why)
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
                _why = (f"lived beside "
                        f"'{companion_from[n['name']][0]}' in "
                        f"{companion_from[n['name']][1]} episode"
                        f"{'s' if companion_from[n['name']][1] != 1 else ''} "
                        f"(episode recall)")
                _strength = 0.16 + 0.06 * min(_act_n, 1.0) ** 0.5
            elif bridge.get(n["name"]):
                _br = bridge_rel[n["name"]]
                _why = (f"bridged to "
                        f"'{sorted(bridge[n['name']])[0]}' by "
                        f"{_br['a']} --{_br['rel']}--> {_br['b']}; "
                        f"distant {f} memory with a path")
                _strength = (0.14
                             + 0.04 * min(len(bridge[n["name"]]), 2)
                             + 0.06 * min(_act_n, 1.0) ** 0.5)
            elif _act_n >= 0.03:
                _why = (f"{'faintly lit' if _act_n < 0.2 else 'lit'} "
                        f"by this task (activation {_act_n:.2f}), "
                        f"held from lead slate; grounded {f} memory")
                _strength = 0.10 + 0.10 * min(_act_n, 1.0) ** 0.5
            else:
                _why = (f"grounded {f} memory; distant on "
                        f"purpose, no path yet")
                _strength = 0.12
            _added = add(n["name"], f, _strength, _why)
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
        why = ("activation path " + " -> ".join(paths[w][-4:])
               if paths.get(w) else
               f"lit by spreading activation in {f} field")
        add(w, f, a / max_act, why)
    return out

def feelings_deep(mind, root, words, appraisal=None, steering=None):
    st = mind.homeo.state()
    needs, deficits = st["needs"], st["deficits"]
    top = max(deficits, key=deficits.get)
    appraisal = appraisal or mind.homeo.appraise(words)
    steering = steering or mind.homeo.steering()
    if appraisal["threat"] > 0 or appraisal["loss"] > 0.3 \
            or deficits.get("safety", 0) > 0.12:
        tone = "reassure first, plan second; small safe steps, no pressure"
    elif deficits.get("care", 0) > 0.12:
        tone = "warm and personal; use names, belonging before selling"
    elif deficits.get("play", 0) > 0.12:
        tone = "playful challenge; make it a game, invite curiosity"
    else:
        tone = "calm and direct; one clear step, then check feelings"
    want = {"seek": "to discover something new here, not repeat the obvious",
            "safety": "to feel this is safe and under control",
            "play": "to play with this, try a strange combination",
            "care": "to feel connected; people matter more than the trick",
            "calm": "quiet, unhurried thinking before acting",
            "rage": "to push through whatever is blocked",
            "grief": "to honour what was lost before replacing it"}[top]
    return {
        "needs": needs, "top_deficit": top,
        "appraisal": appraisal, "steering": steering,
        "dominant": mind.feelings.express(),
        "mind_wants": want,
        "mind_fears": (f"that we solve the surface '{root['object']}' "
                       f"and miss the {root['real_need_underneath']} "
                       f"need underneath"),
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

def warnings(store, task, words, skeletons):
    from commonsense import sanity
    out = []
    for text in [task] + [s["core_concept"] + " " + s["mechanism"]
                          for s in skeletons]:
        for flag in sanity(text):
            out.append(f"sanity red flag in idea text: {flag}")
    try:
        for m in store.negative_markers(words, limit=3):
            out.append("past failure memory: " +
                       _clip(m["thought"], 90))
    except Exception:
        pass
    if not out:
        # A warning must name real failure material or admit it
        # has none: the generic "test small" line read as a
        # checked warning on fresh memory where the inversion
        # causes were untested guesses about this task.
        inv = next((s for s in skeletons
                    if s.get("method") == "inversion"), None)
        causes = (inv or {}).get("failure_causes") or []
        if causes and all(c.get("source") == "structural-prior"
                          for c in causes):
            out.append(
                f"no failure memory for "
                f"{_domain_phrase(words)} yet; "
                f"'{causes[0]['label']}' is a weak guess, "
                f"check it small before scaling")
        elif causes:
            out.append(
                f"failure material named: '{causes[0]['label']}' "
                f"({causes[0].get('source')}); remove that first, "
                f"then re-measure")
        else:
            out.append("no red flags; still test small "
                       "before scaling")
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
        if m.get("source") not in REQUEST_SOURCES:
            clauses.append(m.get("gist", ""))
    for c in cases:
        text = c.get("text", "")
        if "(from:" in text:  # quote the episode, not the arrow
            text = text.split("(from:", 1)[1].rstrip(") ")
        if text and text not in clauses:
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
    # would teach the agent to distrust its best arrow.
    for c in causes:
        ev = c.get("evidence") or ""
        m = re.match(r"(.+?) --(.+?)--> (.+)", ev)
        if c.get("source") in ("relation", "request-relation",
                               "book-relation") and m and (
                m.group(2) in ("opposite", "blocked-by") or (
                    m.group(2) == "cause"
                    and m.group(3) in BAD_OUTCOMES)):
            add_counter("inversion-cause", ev, c["source"])

    # ---- beneficiary seat ----
    if desire:
        b_wants = (f"'{desire['a']}' --{desire['rel']}--> "
                   f"'{desire['b']}': '{desire['b']}' is the pull "
                   f"to design for")
        b_src = f"{desire['a']} {desire['b']}"
    elif positive:
        b_wants = _clip(positive[0], 95)
        b_src = positive[0]
    elif need != "uncertain":
        b_wants = (f"{need} underneath "
                   f"{_domain_phrase(words, root)}; no lived "
                   f"want named beside it yet")
        b_src = " ".join(domain)
    else:
        b_wants = (f"nothing lived says what {who} want from "
                   f"{_domain_phrase(words, root)} yet; ask "
                   f"before assuming")
        b_src = " ".join(domain)
    if negative:
        b_fears = _clip(negative[0], 95)
        b_objection = (f"that pattern again -- "
                       f"{_clip(negative[0], 55)} -- and {who} "
                       f"walk away")
        b_neg_src = negative[0]
    elif stated:
        b_fears = (f"'{constraint}' turning into price or "
                   f"waiting for {who}")
        b_objection = (f"if '{constraint}' is paid by {who} in "
                       f"price or waiting, the gain is theirs "
                       f"to refuse")
        b_neg_src = constraint + " " + " ".join(domain)
    else:
        b_fears = (f"no fear material lit for {who}; the "
                   f"refusal reason is still unknown")
        b_objection = (f"untested with {who}: first refusal "
                       f"teaches more than another guess")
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
                 if constraint.split()[0] in c.get("label", "")
                 or "owning past" in c.get("label", "")
                 or "one bet" in c.get("label", "")), None)
    if payer_clauses:
        o_wants = _clip(payer_clauses[0], 95)
        o_src = payer_clauses[0]
    elif stated:
        o_wants = (f"'{constraint}' held while "
                   + ", ".join(f"'{w}'" for w in domain[:2])
                   + f" still reaches {who}")
        o_src = constraint + " " + " ".join(domain)
    else:
        o_wants = (f"no wall stated; whoever runs "
                   f"{_domain_phrase(words, root)} pays in "
                   f"time before money")
        o_src = " ".join(domain)
    if wall:
        o_fears = _clip(wall.get("cause", ""), 95)
        o_objection = (f'who carries "{wall["label"]}"? ' 
                       f"{_clip(wall.get('removal', ''), 45)} "
                       f"-- or it is not paid for")
        o_neg_src = wall.get("label", "") + " " + constraint
    elif stated:
        o_fears = (f"cost creeping past '{constraint}' after "
                   f"the first version works")
        o_objection = (f"name what stops at '{constraint}': "
                       f"an uncapped version is a different "
                       f"plan")
        o_neg_src = constraint + " " + " ".join(domain)
    else:
        o_fears = ("an unstated wall surfacing after "
                   "commitment, priced in effort")
        o_objection = ("state the wall first: budget, time or "
                       "effort -- silence is not free")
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
        s_objection = (f"already failed once: \"{thought}\" "
                       f"-- name what is different this time")
        s_fears = thought
        s_src = failures[0].get("thought", "")
    elif worst and earned:
        s_objection = (f"'{worst['label']}'"
                       + (f" ({worst['evidence']})"
                          if worst.get("evidence") else "")
                       + f": {_clip(worst.get('cause', ''), 70)}")
        s_fears = _clip(worst.get("cause", ""), 95)
        s_src = worst.get("label", "") + " " + \
            worst.get("evidence", "")
    elif worst:
        s_objection = (f"no failure memory yet; "
                       f"'{worst['label']}' is a weak guess -- "
                       f"check it before scaling")
        s_fears = _clip(worst.get("cause", ""), 95)
        s_src = worst.get("label", "")
    else:
        s_objection = (f"no failure material lit beside "
                       f"{_domain_phrase(words, root)}; the "
                       f"first check is still owed")
        s_fears = "an unnamed failure mode, found late"
        s_src = " ".join(domain)
    s_wants = (_clip(worst.get("removal", ""), 95) if worst
               and worst.get("removal") else
               f"one small check on "
               f"{_domain_phrase(words, root)} before belief")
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
    surfaced = bool(worst) and not earned and any(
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
                    best_person = (score, name, ep.get("text", ""))
    if best_person:
        _, name, ep_text = best_person
        pool |= set(_p_toks(ep_text)) | {name.lower()}
        ep_neg = _NEG_WORDS & set(_p_toks(ep_text))
        p_fears = (_clip(ep_text, 95) if ep_neg else
                   f"nothing feared in {name}'s episode; "
                   f"'{constraint}' is the wall {name} would "
                   f"feel first")
        p_objection = (
            f"{name} lived \"{_clip(ep_text, 50)}\" -- a plan "
            f"that breaks that pattern loses {name} first")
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
                 f"{support} supporting case(s)/memories and no "
                 f"counter-evidence lit beside "
                 f"{_domain_phrase(words, root)}; seek a "
                 f"disconfirming case before scaling",
                 " ".join(domain))
    if failures and support >= 2 and len(counter) == 1:
        add_flag("single_failure_availability",
                 f"one failure memory (\"{_clip(failures[0].get('thought', ''), 55)}\") "
                 f"against {support} supporting items; check "
                 f"the base rate, not only the vivid case",
                 failures[0].get("thought", ""))
    if not stated:
        add_flag("unstated_constraint",
                 f"no wall stated for "
                 f"{_domain_phrase(words, root)}; the plan may "
                 f"price in optimism about budget, time or "
                 f"effort", " ".join(domain))
    lived_mem = [m for m in memories or []
                 if m.get("source") not in REQUEST_SOURCES]
    if len(book) >= 2 and not cases and not lived_mem:
        add_flag("book_only_evidence",
                 f"{len(book)} book arrows and no lived case "
                 f"beside {_domain_phrase(words, root)}; "
                 f"treat the mechanism as untested here",
                 " ".join(b.get("fact", "") for b in book[:2]))
    return {"perspectives": perspectives,
            "counter_evidence": counter,
            "bias_flags": flags,
            "sceptic_warning": sceptic_warning}

# Weak prior only: used, and labelled as a prior, when an associate
# has no lived relation/memory structure of its own to transfer.
# Presenting this hand-written sentence as "the borrowed structure"
# for every word of a field was template thought with swapped words.
FIELD_FRAME = {
    "life": "a daily rhythm people already live by; attach to an existing habit, not a new one",
    "feelings": "a recognition loop; people return where they are known, thanked and remembered",
    "education": "a question-feedback loop; a small question, an answer, visible progress",
    "nature": "a cycle with storage; capture when abundant, release when scarce, waste becomes input",
    "business": "an exchange loop; each side gives what is cheap for it and valuable for the other",
    "mind": "curiosity with an open loop; an unanswered question pulls people back",
    "health": "a small daily dose; tiny repeatable action beats one big effort",
    "art": "a story people can retell; the retelling is the distribution",
    "tech": "a record that remembers; what is written down can be matched, reminded, reused",
    "cyber": "a gate with a guard; verify who asks, limit what one key can open, log every entry",
    "people": "a trust loop; people return where they are known, thanked and remembered",
    "science": "a measured experiment; change one variable, watch the number",
    "sport": "a score and a rematch; visible ranking makes people return to improve",
    "general": "a repeatable ritual with a visible marker of progress",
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

def _usable_rels(w, rels, task_words=()):
    """Structure relations touching w, lived before book, then
    by specificity. Book relations (ConceptNet/WordNet ingest)
    carry types the lived extractor never emits
    (isa/used-for/location/...); treating only the five lived
    types as structure left cores generic while
    structure_source claimed 'relation', and book arrows were
    quoted as 'lived' -- both dishonest. Vague types are not
    structure at all (see VAGUE_RELS)."""
    out, seen = [], set()
    for r in sorted(rels or [], key=lambda r: (
            _REL_TIER[rel_source(r)],
            REL_SPECIFICITY.get(r.get("rel"), 6),
            -float(r.get("weight") or 0))):
        a, rel, b = r.get("a"), r.get("rel"), r.get("b")
        if w not in (a, b) or (a, rel, b) in seen:
            continue
        if not is_structure_rel(r):
            continue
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

def _rel_operator(w, r):
    """(core_phrase, short_label) for one relation, direction
    matters. Covers lived and book relation types."""
    a, rel, b = r["a"], r["rel"], r["b"]
    other = b if a == w else a
    if rel == "cause":
        return ((f"Stage '{w}' so '{b}' follows",
                 f"the '{w}' trigger") if a == w else
                (f"Build the '{a}' trigger so '{w}' follows",
                 f"the '{a}' trigger for '{w}'"))
    if rel == "similar":
        return (f"Borrow what works for '{other}' to move '{w}'",
                f"the '{other}' pattern moved to '{w}'")
    if rel == "opposite":
        return (f"Use '{w}' against '{other}'",
                f"'{w}' held against '{other}'")
    if rel in ("part", "has", "has-part"):
        whole, part = (b, a) if rel == "part" else (a, b)
        return (f"Embed '{part}' inside the '{whole}' routine",
                f"'{part}' embedded in '{whole}'")
    if rel == "property":
        return (f"Make '{other}' the visible proof of '{w}'",
                f"'{other}' as proof of '{w}'")
    if rel in ("isa", "kind"):
        return (f"Use '{a}' as a kind of '{b}'",
                f"'{a}' as a kind of '{b}'")
    if rel == "used-for":
        return (f"Put '{a}' to work for '{b}'",
                f"'{a}' put to work for '{b}'")
    if rel == "capable":
        return (f"Let '{a}' do what it can do: '{b}'",
                f"what '{a}' can do ('{b}')")
    if rel in ("location", "near"):
        return (f"Stage '{a}' where '{b}' already is",
                f"'{a}' staged at '{b}'")
    if rel == "requires":
        return (f"Secure '{b}' before '{a}'",
                f"'{b}' secured before '{a}'")
    if rel in ("goal", "desires", "causes-desire"):
        return (f"Aim '{a}' at '{b}'", f"'{a}' aimed at '{b}'")
    if rel == "blocked-by":
        return (f"'{b}' is blocking '{a}': clear that path",
                f"'{b}' cleared from '{a}'")
    if rel == "subevent":
        return (f"Embed '{b}' as a step inside '{a}'",
                f"'{b}' as a step in '{a}'")
    if rel == "symbol":
        return (f"Make '{a}' the visible symbol of '{b}'",
                f"'{a}' as symbol of '{b}'")
    if rel == "created-by":
        return (f"Let '{b}' create '{a}'",
                f"'{a}' created by '{b}'")
    if rel == "entails":
        return (f"Start '{a}' so '{b}' must follow",
                f"'{a}' entailing '{b}'")
    if rel == "receives":
        return (f"Direct '{b}' onto '{a}'",
                f"'{b}' received by '{a}'")
    return (f"Use the '{a} --{rel}--> {b}' link",
            f"the '{a} --{rel}--> {b}' link")

def _lived_structure(w, field, rels, mem, task_words=()):
    """(structure_text, source) transferred from THIS word's own
    relations/memory, not its field label. Lived arrows first;
    book arrows are labelled book, never 'lived'. No structure
    -> labelled weak field prior."""
    ranked = _usable_rels(w, rels, task_words)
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
            core, _ = _rel_operator(w, r)
            parts.append(f"{kind} '{r['a']} --{r['rel']}--> "
                         f"{r['b']}': {core[0].lower()}{core[1:]}")
        source = min((rel_source(r) for r in usable),
                     key=lambda x: _REL_TIER[x])
        return "; ".join(parts), source
    if mem:
        return (f"lived: \"{_clip(mem['gist'],80)}\""), "memory"
    return (f"no lived structure for '{w}' yet; weak {field} prior "
            f"only: {FIELD_FRAME.get(field, FIELD_FRAME['general'])}"), \
        "field-prior"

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

def _structure_rank(w, rel_by_word, memories, task_words=()):
    usable = _usable_rels(w, rel_by_word.get(w) or [], task_words)
    rank = max((_STRUCTURE_RANK.get(r["rel"], 1.0)
                for r in usable), default=0.0)
    if len({r["rel"] for r in usable}) > 1:
        rank += 0.25  # a second, different mechanism adds a little
    if _lived_mem(memories, w) is not None:
        rank = max(rank, 1.5)
    return rank

# Outcomes a lived arrow can point at that count as failure here.
# Generic on purpose (harm vocabulary, not domain answers).
BAD_OUTCOMES = THREAT_WORDS | {
    "waste", "loss", "debt", "boredom", "loneliness", "failure",
    "fail", "damage", "harm", "stress", "confusion", "delay",
    "waiting", "dropout", "death", "deaths", "kill", "kills",
    "disease", "illness", "poison", "attack", "attacks"}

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
        if thought:
            add("the failed pattern",
                f"repeat the pattern that already failed: "
                f"\"{thought}\"",
                "break that exact pattern first; change one "
                "named element and re-measure",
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
                f"let '{r['a']}' keep producing '{r['b']}'",
                f"cut the '{r['a']}' -> '{r['b']}' arrow at its "
                f"cheapest point",
                rel_source(r),
                f"{r['a']} --cause--> {r['b']}")
    for r in rels:  # protective arrow: losing a reopens b
        if r["rel"] == "opposite" and r["b"] in BAD_OUTCOMES:
            add(f"losing {r['a']}",
                f"drop '{r['a']}', so '{r['b']}' returns",
                f"protect '{r['a']}' first; it is the lived "
                f"guard against '{r['b']}'",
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
    lit = sorted((a for a in associations
                  if "distant on purpose" not in a.get("why", "")),
                 key=lambda x: -x["strength"])
    context = list(words) + [a["word"] for a in associations]
    def evidence_of(w):
        mem = _lived_mem(memories, w)
        if mem:
            return "memory", f"memory: {_clip(mem['gist'],70)}"
        usable = _usable_rels(w, rel_by_word.get(w) or [], context)
        if usable:
            r = usable[0]
            return rel_source(r), f"{r['a']} --{r['rel']}--> {r['b']}"
        return None, ""
    ground = _relax_grounding(kind, associations, rel_by_word,
                              memories, context)
    gn = ground["names"]
    strong = ground["source"] in ("relation", "memory",
                                  "request-relation",
                                  "book-relation")
    named = ("'" + "', '".join(gn) + "'") if gn else ""
    parts = gn if (strong or kind in ("time", "difficulty",
                                      "inferred")) else []
    wall = {
        "time": (f"spending {constraint} evenly"
                 + (f" across {named}" if parts else ""),
                 f"give {constraint} to low-payoff parts first "
                 + (f"({named}) " if parts else "")
                 + "and rush the rest",
                 "rank "
                 + (f"{named} " if parts else "the parts ")
                 + "by payoff per minute; park the rest openly"),
        "uncertainty": (
            f"one bet: '{gn[0]}' over '{gn[1]}'"
            if strong and len(gn) >= 2
            else f"one bet on {constraint}",
            f"bet everything on '{gn[0]}' and leave '{gn[1]}' "
            f"unplanned ({ground['evidence']})"
            if strong and len(gn) >= 2
            else f"bet everything on one outcome of '{constraint}'",
            f"split into a '{gn[0]}' branch and a '{gn[1]}' "
            f"branch; buy the cheapest hedge"
            if strong and len(gn) >= 2
            else "split into branches that pay either way; "
                 "buy the cheapest hedge"),
        "difficulty": (f"the whole {constraint} at once"
                       + (f", {named} unsplit" if parts else ""),
                       f"attack '{constraint}' whole, hardest "
                       f"part first, with no small win"
                       + (f" from {named}" if parts else ""),
                       "split "
                       + (f"{named} " if parts else "")
                       + "until the first piece cannot fail"),
        "resource": (f"owning past {constraint}"
                     + (f", ignoring idle '{gn[0]}'"
                        if strong and gn else ""),
                     f"own everything upfront and let cost creep "
                     f"past '{constraint}'"
                     + (f" instead of borrowing '{gn[0]}' "
                        f"({ground['evidence']})"
                        if strong and gn else ""),
                     f"borrow idle '{gn[0]}'; cap cost in writing"
                     if strong and gn
                     else "borrow idle capacity; cap cost in writing"),
        # No wall was stated, so the failure to invert is not a
        # generic commitment slogan: it is scaling this task's
        # own route (its domain words, via the strongest lit
        # associate when one exists) before anyone has seen it
        # work once. Named task material, still a labelled
        # prior in source -- the associate is lit, not lived
        # failure evidence.
        "inferred": (
            f"untested '{gn[0]}' route for "
            f"{_domain_phrase(words, root)}"
            if parts else
            f"untested route for {_domain_phrase(words, root)}",
            (f"scale the '{gn[0]}' route for "
             f"{_domain_phrase(words, root)} before {who} have "
             f"shown it works once" if parts else
             f"scale {_domain_phrase(words, root)} before {who} "
             f"have shown it works once"),
            (f"try '{gn[0]}' once on "
             f"{_domain_phrase(words, root)}; keep only what "
             f"{who} repeat or accept" if parts else
             f"try {_domain_phrase(words, root)} once at the "
             f"smallest scale; keep only what {who} repeat "
             f"or accept")),
    }[kind]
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
            f"serve the surface '{root['object']}' and ignore "
            f"'{carrier}', which memory ties to the "
            f"{need} need {who} actually have",
            f"serve {need} through '{carrier}' first; let "
            f"'{root['object']}' be the stage", src, ev)
    else:
        add(f"ignoring {need}",
            f"serve the surface '{root['object']}' in "
            f"{_domain_phrase(words, root)} and ignore the "
            f"{need} need {who} actually have",
            f"serve {need} first in "
            f"{_domain_phrase(words, root)}; let "
            f"'{root['object']}' be the stage",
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
            f"push '{root['object']}' harder instead of changing "
            f"the structure memory holds ({ev})",
            f"change one named element of '{ev}', not the pressure",
            rel_source(mech), ev)
    else:
        add(f"pushing {root['object']} harder",
            f"push '{root['object']}' harder in "
            f"{_domain_phrase(words, root)} instead of changing "
            f"the structure around it",
            f"change one structural element around "
            f"{_domain_phrase(words, root)}, not the pressure",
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
            f"rely on one-time novelty with no repeat loop; "
            f"memory's '{loop['a']}' -> '{loop['b']}' arrow is "
            f"the second cycle left unbuilt",
            f"build the second-cycle reason around '{loop['b']}' "
            f"(via '{loop['a']}') before the first launch",
            rel_source(loop), ev)
    elif lived_w:
        mem = _lived_mem(memories, lived_w)
        add(f"one-time novelty, no '{lived_w}' loop",
            f"rely on one-time novelty with no repeat loop "
            f"through '{lived_w}', which lived memory holds",
            f"build the second-cycle reason around '{lived_w}' "
            f"before the first launch",
            "memory", f"memory: {_clip(mem['gist'],70)}")
    else:
        add("one-time novelty",
            f"rely on one-time novelty in "
            f"{_domain_phrase(words, root)} with no repeat loop",
            f"build the second-cycle reason in "
            f"{_domain_phrase(words, root)} before the first "
            f"launch",
            "structural-prior")
    return out

def _bisociation_core(w, f, rels, source, root, who, task_words=(), gist=""):
    """Core concept named by the transferred structure itself,
    not 'Make X the engine' for every associate. Priors keep the
    plain form; their mechanism already labels them weak."""
    if source in STRUCTURE_SOURCES:
        usable = _usable_rels(w, rels, task_words)
        if usable:
            return _rel_operator(w, usable[0])[0] + f" for {who}"
    if source == "memory":
        # headline is the lived moment itself, not a frame
        return _clip(gist, 90) if gist else \
            f"lived '{w}' moment, carried to {who}"
    return (f"'{w}' ({f}) as raw material for {who} "
            "(weak prior: no structure held)")

def _structure_label(w, rels, source, task_words=()):
    """Short name for the structure a word brings, from its own
    arrow -- so a recombination core says what is actually being
    joined, not 'two loops, one offer' for every pair."""
    if source in STRUCTURE_SOURCES:
        usable = _usable_rels(w, rels, task_words)
        if usable:
            label = _rel_operator(w, usable[0])[1]
            return label + ({"book-relation": " (book)",
                             "request-relation": " (asker-stated)"
                             }.get(source, ""))
    if source == "memory":
        return f"the lived '{w}' pattern"
    return f"the '{w}' loop (weak prior)"

def _relax_grounding(kind, associations, rel_by_word, memories,
                     context):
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
                     if "distant on purpose" not in a.get("why", "")),
                    key=lambda x: -x["strength"])
    names = [a["word"] for a in ranked]
    rels, seen = [], set()
    for a in ranked:
        for r in _usable_rels(a["word"],
                              rel_by_word.get(a["word"]) or [],
                              context):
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

def idea_skeletons(task, words, root, associations, memories,
                   rel_by_word, method_bias=None, failures=None,
                   echo=()):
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
    material = [a for a in associations
                if a["word"] not in echo
                and not (_domain and a["word"] in _generic
                         and a["word"] not in words)] \
        or associations
    who = _beneficiary(words)
    # Structure must bring an endpoint outside task+slate for
    # definitional links (see DEFINITIONAL_RELS); causal arrows
    # inside the slate still count.
    context = list(words) + [a["word"] for a in associations]
    constraint = constraint_label(root)
    need = root["real_need_underneath"]
    out = []
    # 1) bisociation: transfer remote structure onto the task
    used_fields = set()
    for a in sorted(material,
                    key=lambda x: (-_structure_rank(
                        x["word"], rel_by_word, memories, context),
                        -x["strength"])):
        if len(out) >= 2:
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
        structure, source = _lived_structure(w, f, rels, mem, context)
        _u = _usable_rels(w, rels, context)
        evidence = (f"{_u[0]['a']} --{_u[0]['rel']}--> {_u[0]['b']}"
                    if source in STRUCTURE_SOURCES and _u else
                    (f"memory: {_clip(mem['gist'],70)}"
                     if source == "memory" else a["why"]))
        # A field prior is a prompt, not a mechanism: shrink it
        # to the task material it would be tried on and label
        # the weakness in the mechanism itself, instead of
        # dressing the field sentence as a transfer. Earned
        # structure keeps the full transfer, grounded in the
        # task's domain words rather than the object alone.
        if source == "field-prior":
            mechanism = _clip(
                f"weak {f} prior only for '{w}' beside "
                f"{_domain_phrase(words, root)} (no lived "
                f"structure held): "
                f"{FIELD_FRAME.get(f, FIELD_FRAME['general'])}. "
                f"Use it only as a prompt for {who}, inside "
                f"'{constraint}'.", 230)
            why = (f"No evidence chain yet for '{w}'; this is a "
                   f"weak prompt to test against "
                   f"{_domain_phrase(words, root)}, not a "
                   f"reason {who} will act.")
        else:
            mechanism = _clip(
                f"{structure} "
                + (f"Carried into {_domain_phrase(words, root)}, "
                   f"that lived pattern is the opening for {who} "
                   f"inside '{constraint}'."
                   if source == "memory" else
                   f"On {_domain_phrase(words, root)} the same "
                   f"arrow runs through '{w}' for {who}, inside "
                   f"'{constraint}'."), 210)
            why = _clip(
                f"Causal chain: {evidence}; that feeds {need}; "
                f"people repeat what feeds {need}, so "
                f"'{root['action']}' happens as a side effect, "
                f"not by pushing.", 150)
        out.append({
            "method": "bisociation",
            "core_concept": _bisociation_core(
                w, f, rels, source, root, who, context,
                gist=(mem["gist"] if mem else "")),
            "mechanism": mechanism,
            "structure_source": source,
            "structure_rank": _structure_rank(
                w, rel_by_word, memories, context),
            "who_it_serves": who,
            "why_it_works": why,
            "first_step": (
                f"Re-run that lived '{w}' moment on "
                f"{_domain_phrase(words, root)} with a few {who}; "
                f"watch whether it repeats inside '{constraint}'."
                if source == "memory" else
                f"Stage '{w}' on {_domain_phrase(words, root)} "
                f"for a few {who} inside '{constraint}'; count "
                f"who returns or says yes."),
            "risk": "Second cycle drops = novelty, not mechanism; strengthen loop.",
            **_scores(a["strength"], f,
                      min(1.0, _structure_rank(
                          w, rel_by_word, memories, context) / 2),
                      1.0 if NEED_OF.get(w) == need else 0.4),
            "provenance_words": words + [w],
            "provenance_links": [[t, w] for t in words[:3]],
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
    if all_prior:
        inv_core = (f"Check '{worst['label']}' first for {who} "
                    f"(weak guess, no failure memory)")
        inv_mech = _clip(
            f"Weak guess, no failure memory for "
            f"{_domain_phrase(words, root)}: likely failure is "
            f"{worst['cause']}"
            + (f"; also {causes[1]['cause']}"
               if len(causes) > 1 else "")
            + f". First check: {worst['removal']}.", 300)
    else:
        inv_core = _clip(
            f"{worst['label']} blocks {who}"
            + (f": {worst['evidence']}" if worst.get("evidence")
               else f" -- {worst['cause']}"), 110)
        inv_mech = _clip(
            f"{worst['label']} first: " +
            "; ".join(c["cause"] for c in causes) +
            ". Removal order: " +
            "; ".join(c["removal"] for c in causes) + ".", 420)
    out.append({
        "method": "inversion",
        "core_concept": inv_core,
        "mechanism": inv_mech,
        "structure_source": inv_source,
        "failure_causes": causes,
        "who_it_serves": who,
        "why_it_works": (
            (f"Lived evidence names '{worst['label']}' "
             f"({worst['evidence']}); removing it unblocks "
             f"{need} for {who} without new resources."
             if worst["source"] in ("failure-memory", "relation")
             else
             (f"Memory grounds "
              f"{sum(1 for c in causes if c['source'] != 'structural-prior')} "
              f"of the {len(causes)} causes by name, but the "
              f"worst cause itself is untested for "
              f"{_domain_phrase(words, root)}"
              if inv_source != "structural-prior" else
              f"No lived failure evidence yet for "
              f"{_domain_phrase(words, root)}; this is a weak "
              f"guess, not a known fix")
             + f". Checking '{worst['label']}' first is the "
               f"cheapest test of whether {need} is really "
               f"blocked there.")),
        "first_step": (f"Check '{worst['label']}' once on "
                       f"{_domain_phrase(words, root)}; "
                       f"re-measure before touching the next "
                       f"cause."),
        "risk": "Changing all causes at once hides which mattered.",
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
    ground = _relax_grounding(kind, material, rel_by_word,
                              memories, context)
    gn = ground["names"]
    named = ("'" + "', '".join(gn) + "'") if gn else ""
    relax = {
        "time": (
            f"Fit '{constraint}' by cutting scope, not by rushing"
            + (f": {named} first" if gn else ""),
            (f"Rank the parts memory already holds ({named}) by "
             f"payoff per minute before {constraint}; " if gn else
             f"Rank every part by payoff per minute before {constraint}; ") +
            f"do the highest-payoff parts of "
            f"{_domain_phrase(words, root)} in timed blocks, park "
            f"the rest openly, and protect recovery -- a tired pass "
            f"over everything loses to a sharp pass over the right "
            f"half.",
            f"Each block ends with a visible check, so {need} is "
            f"measured, not hoped for, while time remains to adjust.",
            f"List the parts of {_domain_phrase(words, root)}, "
            f"mark must/park, start one timed block now.",
            "Cutting the wrong part; rank by payoff, not by comfort."),
        "uncertainty": (
            f"Design for '{constraint}': branches that pay either way"
            + (f" ({named})" if gn else ""),
            (f"Split the plan at the uncertain point memory names "
             f"({ground['evidence']}): one branch for each pole, "
             if gn else
             f"Split the plan at the uncertain point: one branch if it ") +
            f"whichever way it breaks for "
            f"{_domain_phrase(words, root)}, with a cheap hedge "
            f"bought now and a trigger that tells {who} which "
            f"branch to take; no single bet carries the outcome.",
            f"A hedge costs a little in the good outcome and saves "
            f"the {need} need in the bad one; reversibility keeps "
            f"options alive until the uncertainty resolves.",
            f"Name the uncertain event in "
            f"{_domain_phrase(words, root)}, write both branches, "
            f"buy the cheapest hedge.",
            "Hedging everything costs more than the risk; hedge the biggest loss only."),
        "difficulty": (
            f"Split '{constraint}' until each piece is easy to start"
            + (f": {named}" if gn else ""),
            (f"Break the hard part into the pieces memory holds "
             f"({named}), small enough that the " if gn else
             f"Break the hard part into pieces small enough that the ") +
            f"first piece of {_domain_phrase(words, root)} cannot "
            f"fail, order them so each finished piece teaches the "
            f"next, and let momentum -- not willpower -- carry "
            f"{who} through the genuinely hard core.",
            f"Small wins feed {need} and reveal where the real "
            f"difficulty lives, instead of guessing at the whole.",
            f"Write the pieces of {_domain_phrase(words, root)} "
            f"down; do the smallest one first, timed.",
            "Splitting forever avoids the core; cap pieces, then start."),
        "inferred": (
            (f"'{gn[0]}' beside {_domain_phrase(words, root)}: "
             f"{_clip(ground['evidence'], 60)}"
             if gn else
             f"{_domain_phrase(words, root)} at the smallest "
             f"scale first"),
            ((f"{ground['evidence'].capitalize()}. "
              f"With no wall stated, {_domain_phrase(words, root)} "
              f"gets one measured pass through '{gn[0]}' serving "
              if gn else
              f"Nothing in memory names a wall here, so "
              f"{_domain_phrase(words, root)} starts at the "
              f"smallest scale serving ") +
             f"{need} for {who}; who repeats or accepts decides "
             f"whether more is spent."),
            f"A cheap check on {_domain_phrase(words, root)} buys "
            f"real evidence; evidence, not hope, justifies the "
            f"expensive version.",
            f"Put {_domain_phrase(words, root)} in front of a "
            f"few {who} once; measure the response before "
            f"scaling.",
            "Testing too small to read; make the signal measurable."),
    }.get(kind, (
        f"Relax '{constraint}' by borrowing idle capacity"
        + (f": '{gn[0]}'" if gn else ""),
        (f"Treat '{constraint}' as a design rule, not a wall: "
         f"memory points at '{gn[0]}' ({ground['evidence']}); "
         f"borrow idle capacity around it for "
         f"{_domain_phrase(words, root)} and pay its owner in "
         f"{need} or a share of result, so {who} get value "
         f"before you own anything." if gn else
         f"Treat '{constraint}' as a design rule, not a wall: "
         f"for {_domain_phrase(words, root)}, use what others "
         f"already have idle (space, time, attention, trust) "
         f"and pay them in {need} or a share of result, so "
         f"{who} get value before you own anything."),
        f"Idle capacity costs its owner nothing, so the exchange is "
        f"win-win; {need} is served at near zero fixed cost.",
        f"Name idle capacity near "
        f"{_domain_phrase(words, root)} and offer an exchange "
        f"for it today.",
        "Dependency; keep exchange written, replaceable."))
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
    # 4) recombination of two distant associates
    if len(associations) >= 2:
        ranked = sorted(
            material or associations,
            key=lambda x: (-_structure_rank(
                x["word"], rel_by_word, memories, context),
                -x["strength"]))
        a = ranked[0]
        b = next((x for x in reversed(ranked)
                  if x["word"] != a["word"]
                  and x["field"] != a["field"]), ranked[-1])
        def _struct(x):
            mem = _lived_mem(memories, x["word"])
            return _lived_structure(x["word"], x["field"],
                                    rel_by_word.get(x["word"]) or [],
                                    mem, context)
        sa, src_a = _struct(a); sb, src_b = _struct(b)
        la = _structure_label(a["word"],
                              rel_by_word.get(a["word"]) or [], src_a,
                              context)
        lb = _structure_label(b["word"],
                              rel_by_word.get(b["word"]) or [], src_b,
                              context)
        # Two weak priors joined is still weak: shrink to the
        # two prompts and the task material, label it, and do
        # not narrate a return loop nobody has evidence for.
        if src_a == src_b == "field-prior":
            rec_mech = _clip(
                f"weak priors only for '{a['word']}' and "
                f"'{b['word']}' on {_domain_phrase(words, root)} "
                f"(no lived structure held): try {la} beside "
                f"{lb} as prompts for {who}, inside "
                f"'{constraint}'.", 210)
            rec_why = (f"No evidence either prompt moves {who} "
                       f"in {_domain_phrase(words, root)} yet; "
                       f"the join is a question, not a loop.")
        else:
            rec_mech = _clip(
                f"On {_domain_phrase(words, root)}: {sa} {sb} "
                f"'{a['word']}' is where {who} enter and "
                f"'{b['word']}' is what they come back for, "
                f"inside '{constraint}'.", 230)
            rec_why = _clip(
                f"{la.capitalize()} brings {who} in through "
                f"'{a['word']}' ({a['field']}); {lb} gives them "
                f"a reason to return through '{b['word']}' "
                f"({b['field']}). Either alone starves; together "
                f"they feed {need} every cycle.", 190)
        out.append({
            "method": "recombination",
            "core_concept": _clip(
                f"Join {la} beside {lb} on "
                f"{_domain_phrase(words, root)}", 110),
            "mechanism": rec_mech,
            "structure_source": (src_a if src_a == src_b else
                                 f"{src_a}+{src_b}"),
            "structure_rank": round((
                _structure_rank(a["word"], rel_by_word, memories,
                                context) +
                _structure_rank(b["word"], rel_by_word, memories,
                                context)) / 2, 3),
            "who_it_serves": who,
            "why_it_works": rec_why,
            "first_step": (f"Lay both prompts on "
                           f"{_domain_phrase(words, root)}; test "
                           f"the '{b['word']}' return prompt "
                           f"first with a few {who}."),
            "risk": "Two loops can confuse; keep one visible promise.",
            **_scores((a["strength"] + b["strength"]) / 2, a["field"],
                      min(1.0, (_structure_rank(
                          a["word"], rel_by_word, memories, context) +
                          _structure_rank(
                              b["word"], rel_by_word, memories,
                              context)) / 4), 0.6),
            "provenance_words": words + [a["word"], b["word"]],
            "provenance_links": [[t, a["word"]] for t in words[:2]] +
                                [[a["word"], b["word"]]],
        })
    # feelings steer ranking: a safety-hungry mind favours removing
    # failure causes, a play/seek-hungry mind favours strange
    # transfers. Bias is reported per skeleton, never hidden.
    for sk in out:
        fit = round((method_bias or {}).get(sk["method"], 0), 3)
        sk["feeling_fit"] = fit
        sk["score"] = round(max(0.0, min(1.0, sk["score"] + fit)), 3)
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
        if len(picked) >= 4:
            break
        if sk not in picked:
            picked.append(sk)
    picked.sort(key=lambda s: -s["score"])
    # Safety net only: mechanisms above already name the task's
    # domain words. If one still does not (free-thought seeds,
    # a structure quote that crowded them out), append the task
    # material it applies to -- never prepend a template head
    # that pushes the real mechanism out of the clip.
    domain = _domain_words(words, root, limit=8)
    obj = str(root.get("object") or (domain[0] if domain else ""))
    def _has(text, w):
        return bool(w and re.search(
            r"\b" + re.escape(w.lower()) + r"s?\b", text.lower()))
    for sk in picked:
        mech = sk.get("mechanism", "")
        hits = [w for w in domain if _has(mech, w)]
        if len(hits) < 2 and domain:
            mech = mech.rstrip(".") + (
                f"; applied to {_domain_phrase(words, root)}.")
        # mechanism and first step both name the object and the
        # constraint they operate inside -- a skeleton that
        # could be pasted onto any task is boilerplate, however
        # grounded its associate is
        if obj and not _has(mech, obj):
            mech = mech.rstrip(".") + f". Object: '{obj}'."
        if constraint and constraint.lower() not in mech.lower():
            mech = mech.rstrip(".") + f". Inside '{constraint}'."
        sk["mechanism"] = _clip(mech, 300)
        fs = sk.get("first_step", "")
        if not any(_has(fs, w) for w in domain):
            fs = fs.rstrip(".") + (
                f". Start with {_domain_phrase(words, root)}.")
        if obj and not _has(fs, obj):
            fs = fs.rstrip(".") + f". Object: '{obj}'."
        if constraint and constraint.lower() not in fs.lower():
            fs = fs.rstrip(".") + f". Inside '{constraint}'."
        sk["first_step"] = fs
    return picked[:4]
