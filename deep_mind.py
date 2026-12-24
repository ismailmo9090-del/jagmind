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
from meaning import is_junk

# generic human-need lexicon (not domain answers): task words -> need
NEED_WORDS = {
    "security": "earn money income budget cost price sell shop job rent "
                "water food farm crop customers business save waste",
    "safety": "fear scared afraid anxiety exam risk danger safe pain "
              "illness doctor health stop prevent protect",
    "competence": "learn study exam student skill practice improve "
                  "understand teach remember focus",
    "belonging": "friends people community trust love lonely together "
                 "customers regular welcome",
    "autonomy": "effort time free independent own control choice little",
    "recognition": "known famous respect name noticed reputation",
    "care": "help care child family health support heal comfort",
}
NEED_OF = {w: n for n, ws in NEED_WORDS.items() for w in ws.split()}
VERBS = set("get make stop start increase reduce improve earn grow "
            "prevent avoid build create find keep bring attract".split())

def _clip(s, n):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"

def problem_root(task, words, associations):
    low = task.lower()
    constraints = []
    for pat in (r"budget\s*(?:of\s*)?[\d,]+", r"[\d,]+\s*(?:rupees|rs|inr|\$)",
                r"without\s+\w+(?:\s+\w+)?", r"no\s+\w+(?:\s+\w+)?",
                r"(?:little|low|minimal|less)\s+(?:effort|time|cost|money)",
                r"\bsmall\b", r"\bempty\b", r"\bdaily\b", r"\bfree\b"):
        for m in re.finditer(pat, low):
            c = m.group(0).strip()
            if c not in constraints:
                constraints.append(c)
    inferred = not constraints
    if inferred:
        constraints = ["none stated; assume low cost, reversible first step"]
    needs = []
    for w in words:
        if w in NEED_OF and NEED_OF[w] not in needs:
            needs.append(NEED_OF[w])
    for a in associations:
        n = NEED_OF.get(a["word"])
        if n and n not in needs:
            needs.append(n)
    real_need = needs[0] if needs else "security"
    nouns = [w for w in words if w not in VERBS]
    lever = nouns[0] if nouns else (words[0] if words else "the task")
    verb = next((w for w in words if w in VERBS), "change")
    return {
        "goal": _clip(task, 110),
        "action": verb, "object": lever,
        "constraints": constraints[:4],
        "constraints_inferred": inferred,
        "hidden_assumption": (
            f"Assumes '{lever}' itself is the bottleneck; the real "
            f"bottleneck may be the {real_need} need underneath, or a "
            f"constraint around it, not more of the same lever."),
        "real_need_underneath": real_need,
        "also_touches": needs[1:3],
        "evidence_words": words[:6],
    }

def activated_memories(store, task, words, act, limit=4):
    """Episodes lit by activation overlap, with why."""
    scored = []
    for e in store.recent_episodes(300):
        if e["text"].strip().lower() == task.strip().lower():
            continue
        ewords = set(e.get("words") or [])
        matched = [w for w in ewords if act.get(w, 0) > 0.05]
        if not matched:
            continue
        score = sum(act[w] for w in matched) + \
            0.6 * len(set(words) & ewords)
        scored.append((score, matched, e))
    scored.sort(key=lambda x: -x[0])
    out, seen = [], set()
    for score, matched, e in scored:
        gist = _clip(e["text"], 110)
        if gist in seen:
            continue
        seen.add(gist)
        out.append({
            "gist": gist, "source": e["source"],
            "when": time.strftime("%Y-%m-%d", time.gmtime(e["ts"])),
            "why_lit": "lit via " + ", ".join(
                sorted(matched, key=lambda w: -act[w])[:4]),
            "strength": round(min(1.0, score / 3), 3)})
        if len(out) >= limit:
            break
    return out

def build_associations(lit, fill_nodes, field_of, rel_by_word,
                       paths, sem_from, target=12):
    """8-12 diverse associations, each with relation + evidence."""
    out, per_field = [], {}
    def add(word, field, strength, why):
        if word in [a["word"] for a in out] or is_junk(word, field):
            return
        rels = rel_by_word.get(word) or []
        rel = rels[0] if rels else None
        out.append({
            "word": word, "field": field,
            "strength": round(min(1.0, strength), 3),
            "relation": (f"{rel['a']} --{rel['rel']}--> {rel['b']}"
                         if rel else "co-activation"),
            "why": _clip(why, 95)})
        per_field[field] = per_field.get(field, 0) + 1
    max_act = max([a for a, w in lit] + [1.0])
    for a, w in lit:
        f = field_of.get(w, "general")
        if per_field.get(f, 0) >= 3 or f == "world":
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
    for n in fill_nodes:  # cold memory: grounded, diverse, honest low strength
        f = n.get("field", "general")
        if f in ("world", "name") or per_field.get(f, 0) >= 3:
            continue
        add(n["name"], f, 0.18,
            f"grounded {f} memory; no direct path yet, distant on purpose")
        if len(out) >= target:
            break
    return out

def feelings_deep(mind, root, words):
    st = mind.homeo.state()
    needs, deficits = st["needs"], st["deficits"]
    top = max(deficits, key=deficits.get)
    fear_words = {"fear", "scared", "afraid", "anxiety", "pain",
                  "lonely", "sad", "angry"}
    if set(words) & fear_words or deficits.get("safety", 0) > 0.12:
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
        "dominant": mind.feelings.express(),
        "mind_wants": want,
        "mind_fears": (f"that we solve the surface '{root['object']}' "
                       f"and miss the {root['real_need_underneath']} "
                       f"need underneath"),
        "tone_for_agent": tone,
    }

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
        out.append("no red flags; still test small before scaling")
    return out[:4]

# structure each field lends to a problem (transfer frames)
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
    "science": "a measured experiment; change one variable, watch the number",
    "sport": "a score and a rematch; visible ranking makes people return to improve",
    "general": "a repeatable ritual with a visible marker of progress",
}
PEOPLE = ("customers students farmers people children patients users "
          "visitors shopkeepers neighbours families workers").split()

def _beneficiary(words):
    return next((w for w in words if w in PEOPLE), "the person")

def _scores(strength, field, grounded, need_match):
    novelty = round(min(1.0, 0.45 + (0.3 if field not in
                        ("general", "world") else 0) +
                        0.25 * (1 - strength)), 3)
    usefulness = round(min(1.0, 0.45 + 0.3 * need_match +
                           (0.2 if grounded else 0)), 3)
    coherence = round(min(1.0, 0.3 + 0.5 * strength +
                          (0.2 if grounded else 0)), 3)
    return {"novelty": novelty, "usefulness": usefulness,
            "coherence": coherence,
            "score": round(.35 * novelty + .4 * usefulness +
                           .25 * coherence, 3)}

def idea_skeletons(task, words, root, associations, memories,
                   rel_by_word):
    who = _beneficiary(words)
    constraint = root["constraints"][0]
    need = root["real_need_underneath"]
    out = []
    # 1) bisociation: transfer remote structure onto the task
    used_fields = set()
    for a in associations:
        if len(out) >= 2:
            break
        if a["field"] in used_fields:
            continue
        used_fields.add(a["field"])
        w, f = a["word"], a["field"]
        rels = rel_by_word.get(w) or []
        mem = next((m for m in memories if w in m["gist"].lower()), None)
        evidence = (f"{rels[0]['a']} --{rels[0]['rel']}--> {rels[0]['b']}"
                    if rels else
                    (f"memory: {mem['gist'][:70]}" if mem else a["why"]))
        out.append({
            "method": "bisociation",
            "core_concept": f"Make '{w}' ({f}) the engine, not '{root['object']}'",
            "mechanism": _clip(
                f"Borrow the {f} structure: {FIELD_FRAME.get(f, FIELD_FRAME['general'])}. "
                f"Here: build the offer around '{w}' so {who} get {need} "
                f"every cycle, inside constraint '{constraint}'; the "
                f"{root['object']} becomes the stage, '{w}' is why they act.", 300),
            "who_it_serves": who,
            "why_it_works": _clip(
                f"Causal chain: {evidence}; that feeds {need}; people "
                f"repeat what feeds {need}, so '{root['action']}' "
                f"happens as a side effect, not by pushing.", 240),
            "first_step": f"One-cycle test with 5 {who}; measure who returns or says yes; spend nothing beyond '{constraint}'.",
            "risk": "If the second cycle drops, it was novelty, not mechanism; then strengthen the loop, not the decoration.",
            **_scores(a["strength"], f, bool(rels or mem),
                      1.0 if NEED_OF.get(w) == need else 0.4),
            "provenance_words": words + [w],
            "provenance_links": [[t, w] for t in words[:3]],
        })
    # 2) inversion: named failure causes, removed one by one
    causes = [f"ignoring the {need} need underneath",
              f"pushing '{root['object']}' harder instead of changing structure",
              "one-time novelty with no repeat loop",
              f"letting cost/effort creep past '{constraint}'",
              "no trust marker, so nobody risks the first step"]
    out.append({
        "method": "inversion",
        "core_concept": "Guarantee failure, then remove each cause",
        "mechanism": _clip(
            "Failure recipe: " + "; ".join(causes) +
            ". Mechanism is the exact opposite of each, in order: serve "
            f"{need} first, change structure not pressure, build a repeat "
            "loop, cap cost, add a trust marker.", 300),
        "who_it_serves": who,
        "why_it_works": (f"Each named cause blocks {need}; removing the "
                         f"worst one unblocks action by {who} without "
                         f"new resources."),
        "first_step": "Audit the current approach against the 5 causes; fix only the worst this week and re-measure.",
        "risk": "Fixing all five at once hides which one mattered; change one at a time.",
        **_scores(0.5, "mind", True, 0.8),
        "provenance_words": words, "provenance_links": [],
    })
    # 3) constraint-relax: borrow instead of own
    out.append({
        "method": "constraint-relax",
        "core_concept": f"Relax '{constraint}' by borrowing idle capacity",
        "mechanism": _clip(
            f"Treat '{constraint}' as a design rule, not a wall: use what "
            f"others already have idle (space, time, attention, trust) and "
            f"pay them in {need} or a share of result, so {who} get value "
            f"before you own anything.", 300),
        "who_it_serves": who,
        "why_it_works": (f"Idle capacity costs its owner nothing, so the "
                         f"exchange is win-win; {need} is served at near "
                         f"zero fixed cost."),
        "first_step": "List 3 people nearby with idle capacity; offer the exchange to one today.",
        "risk": "Dependency on others; keep the exchange written and replaceable.",
        **_scores(0.4, "business", False, 0.7),
        "provenance_words": words, "provenance_links": [],
    })
    # 4) recombination of two distant associates
    if len(associations) >= 2:
        a, b = associations[0], associations[-1]
        out.append({
            "method": "recombination",
            "core_concept": f"'{a['word']}' x '{b['word']}': two loops, one offer",
            "mechanism": _clip(
                f"Combine {a['field']} structure ({FIELD_FRAME.get(a['field'], '')}) "
                f"with {b['field']} structure ({FIELD_FRAME.get(b['field'], '')}): "
                f"'{a['word']}' brings {who} in, '{b['word']}' gives them a "
                f"reason to return, inside '{constraint}'.", 320),
            "who_it_serves": who,
            "why_it_works": (f"Attraction without return dies; return "
                             f"without attraction starves. Together they "
                             f"feed {need} every cycle."),
            "first_step": f"Prototype both loops on paper; test the return loop first with 5 {who}.",
            "risk": "Two loops can confuse; keep one visible promise.",
            **_scores((a["strength"] + b["strength"]) / 2, a["field"],
                      False, 0.6),
            "provenance_words": words + [a["word"], b["word"]],
            "provenance_links": [[t, a["word"]] for t in words[:2]] +
                                [[a["word"], b["word"]]],
        })
    out.sort(key=lambda s: -s["score"])
    return out[:5]
