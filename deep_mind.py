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
