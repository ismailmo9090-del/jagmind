"""Agent task: mind thinks deep, body LLM is language sense.
Activation = graph spreading x field prior + PPMI semantic similarity.
Inner state: problem root, lit memories, 8-12 associations with
evidence, mind's own idea skeletons, deep feelings, warnings.
Provenance stored so feedback adjusts the exact links used.
After thinking, the task itself is observed as an episode (deduped),
so domain words ground over distinct related tasks instead of the
mind answering every task from the same seed vocabulary."""
import threading
from predict import words_of
from meaning import field_weight, is_junk, is_grounded, is_concept
import deep_mind

def _timed(fn, seconds, default=None):
    box={}
    def run():
        try: box["v"]=fn()
        except Exception: box["v"]=default
    th=threading.Thread(target=run,daemon=True); th.start(); th.join(seconds)
    return box.get("v",default)

def think_task_fast(mind, agent, task, gateway=None):
    words=[w[:-1] if w.endswith("s") and len(w)>4 else w
           for w in words_of(task) if len(w)>2]
    store=mind.store
    try:
        stale = store.episode_count() - int(
            store.get_state("embeddings_episodes", 0) or 0)
        if words and store.episode_count() > 0 and (
                not store.embedding(words[0]) or stale >= 3
                or int(store.get_state("embeddings_version", 0) or 0) < 4):
            _timed(store.rebuild_embeddings, 4, None)
    except Exception:
        pass
    graph=_timed(lambda: store.graph(300),5,{"nodes":[]}) or {"nodes":[]}
    field_of={n["name"]:n.get("field","general") for n in graph["nodes"]}
    # Fan effect / specificity: hub words linked to everything carry
    # little information about THIS task, so their gain is damped.
    import math as _math
    conn={n["name"]:n.get("connections",0) for n in graph["nodes"]}
    def specificity(name):
        return 1.0/_math.sqrt(1.0+conn.get(name,0)/6.0)
    # 1) graph spreading with path evidence, junk suppressed
    from deep_mind import VERBS
    # Only concepts light memory. Modifiers/request verbs describe
    # the task ("low confidence" vs "low budget", "small shop",
    # "prepare/help") -- seeding from them bridged domains: an exam
    # task lit customers/budget/shop and recalled the tea-shop
    # episode purely through "low". They still reach problem_root
    # and appraisal via `words`; they just cannot seed activation.
    seeds=[w for w in words if w not in VERBS and is_concept(w)]
    # Framing words seed weakly: "budget" inside a stated
    # constraint ("low budget") describes HOW to solve, not WHAT
    # the task is about. At full weight it lit customers/shop/
    # earn and recalled tea-shop episodes for a farming task,
    # because budget co-occurs with every shop task ever asked.
    # The same word outside a constraint ("grow the budget")
    # keeps full domain weight.
    framing={w for c in deep_mind.constraint_phrases(task)
             for w in c.split()}
    def seed_weight(w):
        # 0.1 stays under the 0.12 spreading threshold: at 0.3
        # budget's graph neighbours (customers/earn) still lit.
        return 0.1 if w in framing or w.rstrip("s") in framing else 1.0
    seeds=seeds+[w+"s" for w in seeds]
    act={w:seed_weight(w) for w in seeds}
    paths={w:[w] for w in seeds}
    try:
        for hop in range(2):
            nxt=dict(act)
            for w,a in list(act.items()):
                # framing words never carry activation, even after
                # neighbours boost them past the seed threshold:
                # live path farm -> almost -> earn put a business
                # word atop a farming task.
                if a<0.12 or not is_concept(w) or w in framing \
                        or w.rstrip("s") in framing: continue
                for nb in store.neighbours(w)[:20]:
                    name=nb["name"]; wt=nb.get("weight",0.5)
                    # never traverse through a modifier/verb node:
                    # confidence -> low -> budget re-bridged domains
                    # even after seeding was concept-only.
                    if not is_concept(name) or name in framing \
                            or name.rstrip("s") in framing: continue
                    f=field_of.get(name,nb.get("field","general"))
                    if is_junk(name,f): continue
                    gain=a*min(wt,1.6)*0.35*field_weight(f)*specificity(name)
                    if gain>act.get(name,0)*0.5:
                        paths[name]=paths.get(w,[w])+[name]
                    nxt[name]=nxt.get(name,0)+gain
            act=nxt
    except Exception:
        pass
    # 2) semantic similarity, remember which task word lit it.
    # Content words only: request verbs ("help/get/make") co-occur
    # with everything ever asked, so help->scared lit fear for a
    # farm task. Graph spreading already seeds content-only.
    sem={}; sem_from={}
    for w in words:
        # framing words do not seed semantic search at all:
        # budget's PPMI neighbours ARE the shop domain.
        if w in VERBS or not is_concept(w) or w in framing: continue
        for nb in _timed(lambda w=w: store.semantic_neighbours(w,8),3,[]) or []:
            if not is_concept(nb["name"]) or nb["name"] in framing:
                continue
            weighted=nb["similarity"]*seed_weight(w)
            if weighted>sem.get(nb["name"],0):
                sem[nb["name"]]=weighted; sem_from[nb["name"]]=w
    for name,sim in sem.items():
        f=field_of.get(name,"general")
        if is_junk(name,f): continue
        act[name]=act.get(name,0)+sim*0.9*field_weight(f)*specificity(name)
    try:
        for name, g in store.word_grounding(list(act)).items():
            field_of.setdefault(name, g["field"])
    except Exception:
        pass
    lit=sorted(((round(a,3),w) for w,a in act.items()
                if w not in seeds and w.rstrip("s") not in words
                and w.replace("-","").isalpha() and len(w)>3
                and not is_junk(w,field_of.get(w,"general"))),reverse=True)
    assoc_words=[w for a,w in lit[:16]]
    rels=_timed(lambda: store.relations_for(words+assoc_words,14),3,[]) or []
    rel_by_word={}
    for r in rels:
        rel_by_word.setdefault(r["a"],[]).append(r)
        rel_by_word.setdefault(r["b"],[]).append(r)
    grounded_of={n["name"]: is_grounded(
        n["name"], n.get("field","general"), n.get("support",0),
        n.get("visits",0), n.get("connections",0))
        for n in graph["nodes"]}
    try:
        for name, g in store.word_grounding(
                [w for _, w in lit]).items():
            grounded_of[name] = is_grounded(
                name, g["field"], g.get("support", 0),
                g.get("visits", 0), g.get("connections", 0))
    except Exception:
        pass
    from meaning import FIELD_LEXICON
    # framing words do not make the task their field: a
    # low-budget farm task is not a business task.
    task_fields={field_of.get(w) or FIELD_LEXICON.get(w)
                 or field_of.get(w+"s") or FIELD_LEXICON.get(w+"s")
                 for w in words if w not in framing} \
        - {None, "general", "world", "name"}
    # feelings BEFORE thinking, so they steer it: appraise the task,
    # derive deficit steering, bias associates + skeleton ranking.
    # (The task is felt/observed after thinking, so no double count.)
    appraisal=mind.homeo.appraise(words)
    steering=mind.homeo.steering()
    # The task's own words are not its remote associates. Lit
    # already excludes them, but fill drew from all graph nodes
    # with seed activation 1.0 as "relevance", so shop/tea/
    # farmers/water/exams filled their own slates labelled
    # "distant on purpose, no path yet" -- echo, not association,
    # and bisociation made 'farmers'/'customers' the engine.
    # Grounding still shows in activated memories + non-task
    # domain associates (welcome/return/crops), which is the
    # honest evidence.
    associations=deep_mind.build_associations(
        lit,graph["nodes"],field_of,rel_by_word,paths,sem_from,target=8,
        grounded_of=grounded_of,task_fields=task_fields,
        field_bias=steering["field_bias"],act=act,
        exclude=framing | set(words) | {w+"s" for w in words})
    root=deep_mind.problem_root(task,words,associations)
    memories=deep_mind.activated_memories(store,task,words,act,framing=framing)
    skeletons=deep_mind.idea_skeletons(task,words,root,associations,
                                       memories,rel_by_word,
                                       method_bias=steering["method_bias"])
    feelings_deep=deep_mind.feelings_deep(mind,root,words,
                                          appraisal,steering)
    warns=deep_mind.warnings(store,task,words,skeletons)
    feelings=feelings_deep["dominant"]
    best=skeletons[0] if skeletons else None
    provenance_id=None
    if best:
        try:
            provenance_id=store.save_provenance(
                agent,task,best["core_concept"],
                best["provenance_words"],best["provenance_links"],
                [{k:r[k] for k in ("a","rel","b")}
                 for r in rels[:4]])
        except Exception:
            pass
    learned={"from_task": False, "new_words": []}
    try:
        if not store.seen_episode("agent-task", task):
            obs=mind.observe(task, person=agent, source="agent-task")
            learned={"from_task": True,
                     "new_words": obs["learned_words"][:12],
                     "fields": obs.get("fields", {})}
        from meaning import is_meta
        for w in dict.fromkeys(words + [a["word"] for a in associations]):
            if len(w) > 3 and w not in VERBS and not is_meta(w):
                store.visit(w)
    except Exception:
        pass
    public_skeletons=[{k:v for k,v in s.items()
                       if not k.startswith("provenance")}
                      for s in skeletons]
    candidates=[s["core_concept"] for s in skeletons]
    result={
        "agent":agent,"task":task,"status":"done",
        "activated":[w for a,w in lit[:6]],
        "remote_associates":[f"{a['field']}: {a['word']}"
                             for a in associations[:6]],
        "relations":[{k:r[k] for k in ("a","rel","b")}
                     for r in rels[:3]],
        "new_idea":candidates[0] if candidates else task,
        "candidates":candidates,
        "candidate_scores":[{"method":s["method"],"score":s["score"]}
                            for s in skeletons],
        "provenance_id":provenance_id,
        "learned":learned,
        "feelings":feelings,
        "inner_state":{
            "problem_root":root,
            "activated_memories":memories,
            "associations":associations,
            "idea_skeletons":public_skeletons,
            "feelings_deep":feelings_deep,
            "warnings":warns,
        },
        "language_sense_task":(
            "Mind thinks in English only; translate task in, answer "
            "back to user language. You are its language sense: it "
            "has already thought (problem_root, memories, "
            "associations, idea_skeletons, feelings, warnings). "
            "Verbalize best skeleton in feelings_deep tone, keep "
            "mechanism/first_step/risk; improve at most ONE "
            "skeleton, never ignore the mind or answer from habit. "
            "Report with provenance_id."),
        "plan":["Verbalize best skeleton, do first_step, report "
                "with provenance_id."],
    }
    if gateway:
        gateway.log(agent,"task-done","mind->agent",question=task,
                    answer=result["new_idea"],
                    meta={"remote":result["remote_associates"],
                          "feelings":feelings,
                          "provenance_id":provenance_id})
    return result
