"""The main part: an agent brings a command/task. The mind does
what a human mind does with work:
  1. Look at the whole task - what is it really asking?
  2. Break it into pieces (sub-questions).
  3. Connect with everything it already knows (episodes, graph).
  4. Go out to the internet for what it does not know.
  5. Dive deep: sentence-dive into the pieces, build new links,
     imagine combinations that do not exist yet.
  6. Judge with common sense, then hand back something new:
     an out-of-the-box direction + concrete steps for the body.
Every step is traced and logged, so the owner can watch it think.
"""
import time, threading
from predict import words_of
from explore import research_word
from commonsense import feasibility

def _pieces(task):
    text = task.strip().rstrip(".?!")
    parts = []
    for sep in [" and ", " then ", ", ", "; ", " or "]:
        if sep in text.lower():
            parts = [p.strip() for p in text.split(sep) if len(p.strip()) > 8]
            break
    if len(parts) < 2:
        words = words_of(text)
        parts = [text]
        if words:
            parts.append(f"What is the real goal behind '{words[0]}'?")
            parts.append("What would make this different from the obvious way?")
    return parts[:5]

def _timed(fn, seconds, default=None):
    """Run a step with a hard time budget; a slow step is skipped,
    never allowed to hang the whole task (free-tier CPU is slow and
    background streams compete for the same lock)."""
    box = {}
    def run():
        try:
            box["v"] = fn()
        except Exception:
            box["v"] = default
    th = threading.Thread(target=run, daemon=True)
    th.start(); th.join(seconds)
    return box.get("v", default)

def think_task(mind, agent, task, gateway=None):
    trace = []
    def step(name, detail):
        trace.append({"step": name, "detail": str(detail)[:600],
                      "ts": time.time()})
        if gateway:
            gateway.log(agent, "task-step", "mind-thinking",
                        question=task if name == "understand" else "",
                        answer=f"[{name}] {detail}")

    # 1. Understand the whole
    obs = _timed(lambda: mind.observe(task, person=agent, source="agent-task"), 6, {}) or {}
    step("understand", f"Whole task received. Surprise "
                       f"{obs.get('surprise')}. Feeling: "
                       f"{mind.feelings.express()}")
    # 2. Break into pieces
    pieces = _pieces(task)
    step("break-down", "Pieces: " + " | ".join(pieces))
    # 3. Connect with past data
    memories = []
    for w in words_of(task)[:5]:
        r = _timed(lambda: mind.recall(w), 3, None)
        if isinstance(r, dict) and r.get("found"):
            for m in r.get("memories", [])[:1]:
                if m.get("source") != "agent-task":
                    memories.append(f"[{m.get('source')}] {m.get('text','')[:200]}")
    step("connect-past", memories or
         "No direct memory yet - this is new territory, curiosity rises.")
    # 4. Internet for the unknown
    known = set()
    try:
        known = {n["name"] for n in (_timed(lambda: mind.store.graph(150), 5, {"nodes": []}) or {"nodes": []})["nodes"]}
    except Exception:
        pass
    stop = {"without","with","from","that","this","what","when","where",
            "which","would","could","should","about","there","their",
            "them","then","than","into","over","under","more","most",
            "some","such","only","also","just","like","make","help"}
    unknown = [w for w in words_of(task)
               if w not in known and w not in stop and len(w) > 4][:1]
    found = []
    for w in unknown:
        try:
            info = _timed(lambda: research_word(w), 4, None)
            if info:
                found.append(f"{w}: {str(info)[:220]}")
                _timed(lambda: mind.observe(str(info), source="internet-research"), 3, None)
        except Exception:
            pass
    step("internet", found or
         "Already knows the key words; no outside search needed.")
    # 5. Dive deep: sentence-dive + new link + imagination
    dives = []
    # the task itself enters lived text, so diving grows sentences
    # around the task's own words, not random corpus
    try:
        _timed(lambda: mind.sentence_dive.ingest(task + ". " + ". ".join(pieces), weight=12.0), 3, None)
    except Exception:
        pass
    drive = {w: 6.0 for w in words_of(task)}
    # fresh dive for this task: do not continue an old unrelated stack
    try:
        sd = mind.sentence_dive
        with sd.lock, sd._db() as _c:
            _c.execute("DELETE FROM sent_stack")
    except Exception:
        pass
    for _ in range(4):
        d = _timed(lambda: mind.sentence_dive.step(
            drive_words=drive, curiosity_words=set(words_of(task))), 4, {}) or {}
        if d.get("sentence"):
            dives.append(d["sentence"])
    step("dive-deep", dives)
    link = None
    try:
        link = _timed(mind.build_new_link, 3, None)
        step("new-link", link.get("thought") if isinstance(link, dict)
             else link)
    except Exception as e:
        step("new-link", f"skipped: {e}")
    imagined = None
    try:
        imagined = _timed(mind.imagine, 3, None)
        step("imagine", imagined.get("thought") if isinstance(imagined, dict)
             else imagined)
    except Exception as e:
        step("imagine", f"skipped: {e}")

    # 5b. Creative search (research-based): generate many, evaluate, select
    # Remote associates: distant concepts in memory that could connect.
    graph = _timed(lambda: mind.store.graph(150), 5, {"nodes": []}) or {"nodes": []}
    task_words = set(words_of(task))
    fields = {}
    good_fields = {"life","tech","mind","feelings","education","health",
                   "business","art","world","nature","sport","science",
                   "creator","general"}
    for n in graph["nodes"]:
        if n.get("field") in good_fields and n["name"].isalpha() \
                and len(n["name"]) > 3 :
            fields.setdefault(n["field"], []).append(n["name"])
    remote = []
    for f, names in fields.items():
        far = [n for n in names if n not in task_words]
        if far:
            remote.append((f, far[len(far) // 2]))
    remote = remote[:6]
    step("remote-associates",
         [f"{f}: {w}" for f, w in remote] or "memory still small")
    # Bisociation: collide the task frame with an unrelated domain frame.
    candidates = []
    for f, w in remote[:4]:
        candidates.append({
            "idea": f"Treat this like a {f} problem: bring '{w}' into "
                    f"'{pieces[0]}' and see what structure transfers.",
            "source": "bisociation", "novelty": 0.85})
    # Reformulation: invert + relax a constraint (insight research).
    candidates.append({
        "idea": f"Invert it: what would guarantee failure at "
                f"'{pieces[0]}'? Do the opposite of each cause.",
        "source": "inversion", "novelty": 0.7})
    candidates.append({
        "idea": "Drop the biggest assumed constraint and re-solve; "
                "the constraint may be fixation, not reality.",
        "source": "constraint-relax", "novelty": 0.75})
    if dives:
        candidates.append({"idea": dives[-1], "source": "sentence-dive",
                           "novelty": 0.6})
    if isinstance(imagined, dict) and imagined.get("thought"):
        candidates.append({"idea": imagined["thought"],
                           "source": "imagination", "novelty": 0.8})
    # Evaluate: novelty x usefulness(task-word overlap) x feasibility
    for cand in candidates:
        overlap = len(task_words & set(words_of(cand["idea"])))
        cand["usefulness"] = round(min(1.0, 0.35 + overlap * 0.18), 2)
        cand["score"] = round(cand["novelty"] * cand["usefulness"], 3)
    candidates.sort(key=lambda c: -c["score"])
    step("generate-evaluate",
         [f"{c['source']} score={c['score']}: {c['idea'][:110]}"
          for c in candidates[:4]])
    best = candidates[0] if candidates else None
    # 6. Judge + hand back something new
    feas = feasibility(words_of(task)[:6])
    novel = (best["idea"] if best else None) or task
    plan = [f"Start from the piece: {pieces[0]}",
            "Use the new connection the mind built, not the obvious route.",
            "Act in small steps, report each result back to /agent/report "
            "so the mind learns what worked."]
    if len(pieces) > 1:
        plan.insert(1, f"Then: {pieces[1]}")
    result = {
        "task": task,
        "mind_understanding": pieces,
        "connected_memory": memories,
        "internet_found": found,
        "deep_dive": dives,
        "new_idea": novel,
        "candidates": candidates,
        "remote_associates": [f"{f}: {w}" for f, w in remote],
        "feasibility": feas,
        "plan_for_body": plan,
        "feelings": mind.feelings.express(),
        "trace": trace,
        "instruction": "Body: execute the plan with your power, then "
                       "POST /agent/report with what happened."}
    step("hand-back", f"New idea: {novel}")
    if gateway:
        gateway.log(agent, "task-done", "mind->agent",
                    question=task, answer=str(novel),
                    power="plan: " + " ; ".join(plan))
    return result

def think_task_fast(mind, agent, task, gateway=None):
    """Spreading activation: task words light up memory, activation
    spreads two hops through weighted links, distant lit concepts
    from other fields become remote associates. Candidates are
    grounded in real remembered sentences, not a template."""
    words = [w for w in words_of(task) if len(w) > 2]
    act = {w: 1.0 for w in words}
    try:
        for hop in range(2):
            nxt = dict(act)
            for w, a in list(act.items()):
                if a < 0.15:
                    continue
                for nb in mind.store.neighbours(w)[:12]:
                    name = nb["name"] if isinstance(nb, dict) else nb[0]
                    wt = nb.get("weight", 0.5) if isinstance(nb, dict) else 0.5
                    nxt[name] = nxt.get(name, 0) + a * min(wt, 2) * 0.35
            act = nxt
    except Exception:
        pass
    graph = _timed(lambda: mind.store.graph(250), 5, {"nodes": []}) or {"nodes": []}
    field_of = {n["name"]: n.get("field", "general") for n in graph["nodes"]}
    lit = sorted(((a, w) for w, a in act.items()
                  if w not in words and w.isalpha() and len(w) > 3),
                 reverse=True)
    remote, seen_fields = [], set()
    for a, w in lit:
        f = field_of.get(w, "general")
        if f in seen_fields:
            continue
        seen_fields.add(f)
        remote.append((f, w, round(a, 2)))
        if len(remote) >= 6:
            break
    if not remote:  # cold memory: diverse fields, skip news names
        seen = set()
        for n in graph["nodes"]:
            f = n.get("field", "general")
            if f in seen or f == "world":
                continue
            if n["name"] not in words and n["name"].isalpha() and len(n["name"]) > 3:
                seen.add(f)
                remote.append((f, n["name"], 0))
            if len(remote) >= 5:
                break
    # Grounded candidates: real remembered sentences about remote words
    candidates = []
    for f, w, a in remote[:4]:
        mem = _timed(lambda w=w: mind.recall(w), 3, None)
        if isinstance(mem, dict) and mem.get("remembered"):
            candidates.append(
                f"Memory lit up by '{w}' ({f}, activation {a}): "
                f"{str(mem['remembered'])[:220]} — what structure "
                f"from this fits '{task}'?")
        else:
            candidates.append(
                f"'{w}' ({f}) lit up from your task words through "
                f"memory links. How could '{w}' change '{task}'?")
    candidates.append(
        f"Invert: what would guarantee failure at '{task}'? "
        "Do the opposite of each cause.")
    feelings = ""
    try:
        feelings = mind.feelings.express()
    except Exception:
        pass
    result = {
        "agent": agent, "task": task, "status": "done",
        "activated": [w for a, w in lit[:10]],
        "remote_associates": [f"{f}: {w}" for f, w, a in remote],
        "new_idea": candidates[0] if candidates else task,
        "candidates": candidates,
        "feelings": feelings,
        "inner_state": {
            "activated_memory": [w for a, w in lit[:10]],
            "remote_associates": [f"{f}: {w}" for f, w, a in remote],
            "feelings": feelings,
            "grounded_candidates": candidates,
        },
        "language_sense_task": (
            "You (the agent/body) are this mind's language sense. "
            "The mind gives you its inner state above: lit memories, "
            "distant associates, feelings. Do NOT ignore it and do "
            "NOT answer from your habits alone. Generate 10 ideas "
            "that genuinely use at least one remote associate or "
            "grounded memory, then evaluate each for novelty and "
            "usefulness, pick the best, and build the final answer "
            "on it. Report back what worked so the mind's links "
            "learn."),
        "plan": ["Start from the lit memory, not the obvious route.",
                 "Act in small steps.",
                 "Report result to /agent/report so the links "
                 "that worked grow stronger."],
    }
    if gateway:
        gateway.log(agent, "task-done", "mind->agent",
                    question=task, answer=result["new_idea"],
                    meta={"remote": result["remote_associates"],
                          "feelings": feelings})
    return result
