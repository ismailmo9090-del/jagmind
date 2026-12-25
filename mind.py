"""ONE integrated cognitive loop:
SENSE -> PREDICT -> SURPRISE -> SALIENCE -> BROADCAST -> ENRICH ->
EMIT -> LEARN -> sleep(replay/prune/recombine).
Systems talk only via the workspace blackboard."""
import random, re, threading, time
from config import APP_NAME, RULES, SALIENCE_WEIGHTS, WORKSPACE_SLOTS, EMIT_THRESHOLD, DREAM_EVERY_TICKS
from seed import seed_graph, SEED
from predict import Predictor, words_of
from workspace import Workspace
from homeostasis import Homeostasis
from generation import Generator
from commonsense import sanity, feasibility
from character import CHARACTERS, modulation

def _clip_words(text, n):
    """Clip at a word boundary, never mid-word."""
    text = " ".join(str(text or "").split())
    if len(text) <= n:
        return text
    return text[:n].rsplit(" ", 1)[0] + "…"


class Feelings:
    """Compatibility shim: emotion words from homeostasis variables."""
    def __init__(self,homeo): self.homeo=homeo
    @property
    def emotions(self): return self.homeo.state()["emotions"]
    def express(self,context=None): return self.homeo.express(context)
    def state(self): return self.homeo.state()

class Mind:
    def __init__(self,store):
        self.store=store; self.lock=threading.RLock()
        if store.counts()["nodes"]==0: seed_graph(store)
        # repair pre-inference memory (general-stuck seed/domain
        # words) on every start; idempotent and cheap
        self.field_repair=store.repair_fields(
            {w: f for w, (f, _l) in SEED.items()})
        # relations stored by the old extractor have backwards
        # because-arrows; re-audit them against their evidence
        self.relation_repair=store.repair_relations()
        try: store.demote_function_words()
        except Exception: pass
        # request ingredient lists welded lived-strength edges
        # (farmer--musician); decay request-only edges on start
        self.request_edge_repair=store.repair_request_edges()
        self.predictor=Predictor(store.db)
        self.workspace=Workspace(slots=WORKSPACE_SLOTS)
        self.homeo=Homeostasis(); self.feelings=Feelings(self.homeo)
        # mood persists in the snapshot DB: a restart (Render free
        # tier sleeps/redeploys) must not reset feelings to BASE
        try: self.homeo.restore(store.get_state("homeostasis"))
        except Exception: pass
        self.generator=Generator(store)
        self.character="friend"; self.rng=random.Random()
        self.last_surprise=0.0; self.surprise_level=.5
        self.activity="awake"; self.tick_count=0
        self.metrics=[]; self.goals=[]
        self._sense_idx=0; self.recent_chains=[]; self.incubation=[]
        self.phase_log=[]; self.last_thought=None; self.need_served={}
        self._recent_texts=[]
        self.offline=False  # bench/tests: curiosity verify must not hit network
        self._method_stats=self._load_json_state("method_stats",{})
        self.open_questions=self._load_json_state("open_questions",[])
        self.curiosity_log=[]
    def _load_json_state(self,key,default):
        try:
            import json as _j
            v=self.store.get_state(key)
            return _j.loads(v) if v else default
        except Exception:
            return default
    def _save_json_state(self,key,value):
        try:
            import json as _j
            self.store.set_state(key,_j.dumps(value)[:20000])
        except Exception:
            pass
    # ---- method-level metacognition ----
    def method_stats(self):
        out={}
        for m,st in (self._method_stats or {}).items():
            tried=int(st.get("tried",0)); succ=float(st.get("success",0))
            out[m]={"tried":tried,"success":round(succ,2),
                    "rate":round((succ+1)/(tried+2),3)}  # Laplace prior
        return out
    def method_bias(self):
        # bias in score units: proven methods up, failing methods down
        return {m:round((st["rate"]-.5)*.24,3)
                for m,st in self.method_stats().items() if st["tried"]>=2}
    def _record_method(self,method,success):
        if not method: return
        st=self._method_stats.setdefault(method,{"tried":0,"success":0.0})
        st["tried"]=int(st.get("tried",0))+1
        st["success"]=float(st.get("success",0))+float(success)
        self._save_json_state("method_stats",self._method_stats)
    # ---- SENSE / PREDICT / LEARN ----
    def observe(self,text,person=None,source="agent"):
        with self.lock:
            surprise,expected=self.predictor.surprise(text)
            self.last_surprise=surprise
            self.surprise_level=.8*self.surprise_level+.2*surprise
            words=words_of(text)
            from meaning import (extract_relations, proper_nouns,
                                 infer_fields, REQUEST_SOURCES,
                                 REQUEST_WEIGHT, request_weight,
                                 pair_compatible)
            is_request = source in REQUEST_SOURCES
            # coherent problem-task = full evidence; ingredient
            # list = weak (see meaning.request_weight)
            req_w = request_weight(words) if is_request else 1.0
            names=proper_nouns(text)
            field_of_source={"news":"world","knowledge":"education",
              "weather":"nature","sport":"sport","cinema":"art",
              "tech":"tech","science":"science","agent":"general",
              "agent-task":"general","agent-report":"general",
              "agent-ask":"general","connect":"life","bench":"general"}
            base_field=field_of_source.get(source,"general")
            learned=[]
            _nodes={w:self.store.node(w) for w in words[:25]}
            known={w:(n or {}).get("field")
                   for w,n in _nodes.items()}
            # corpus-guessed fields are priors until lived twice
            book={w:n["field"] for w,n in _nodes.items() if n
                  and n.get("source") in ("conceptnet","wordnet")
                  and (n.get("lived_support") or 0)<2}
            # no label propagation from a request's ingredient list:
            # musician beside farmer/rain is not a nature word; a
            # coherent domain task may still label its new words
            fields=infer_fields(words[:25],known,base_field,
                                propagate=req_w >= 1.0,
                                book_fields=book)
            from meaning import FIELD_LEXICON
            for w in words[:25]:
                if not known.get(w): learned.append(w)
                # proper/coined names are junk-field from ANY source:
                # a team name in an agent report is no more a concept
                # than a player name in sport news. Seed/lexicon
                # everyday words are never demoted by one capital.
                f=("name" if w in names and w not in SEED
                   and w not in FIELD_LEXICON else fields[w])
                if w in learned: fields[w]=f
                self.store.add_node(w,f,novelty=.9 if w in learned else .5)
            rels=extract_relations(text, from_request=is_request)
            if rels and is_request:
                # A declarative clause inside a request is the
                # asker's assertion, not lived/sensed evidence:
                # tag it so skeletons never quote it as a lived
                # arrow (questions assert nothing and extract
                # no arrows at all).
                rels=[(a,r,b,"request:"+ev)
                      for a,r,b,ev in rels]
            if rels: self.store.add_relations(rels)
            # phrase concepts: adj+noun / verb+object become nodes;
            # negation is an opposite edge, never a broken token
            try:
                from meaning import phrase_concepts
                pc=phrase_concepts(text)
                for ph in pc.get("phrases",[]):
                    self.store.add_node(ph["phrase"],
                        fields.get(ph["head"],"general"),novelty=.7)
                    self.store.link(ph["phrase"],ph["head"],.8*req_w)
                    if ph.get("modifier"):
                        self.store.link(ph["phrase"],ph["modifier"],.5*req_w)
                neg=[(n["a"],"opposite",n["b"],text[:200])
                     for n in pc.get("negations",[]) if n.get("a") and n.get("b")]
                if neg: self.store.add_relations(neg)
            except Exception:
                pass
            for a,b in zip(words,words[1:]):
                # even in a coherent task, a cross-field adjacency
                # is juxtaposition until lived experience earns it
                pw = req_w
                if is_request and not pair_compatible(
                        fields.get(a, known.get(a) or "general"),
                        fields.get(b, known.get(b) or "general")):
                    pw = min(pw, REQUEST_WEIGHT)
                self.store.link(a,b,(.4+.6*surprise)*pw)
            self.predictor.learn_sequence(
                words,weight=(.5+surprise)*req_w)
            # appraisal first so the episode carries its feeling tag
            appraisal=self.homeo.feel(words,surprise,person=bool(person))
            _emo=self.homeo.state()["emotions"]
            emotion=max(_emo,key=_emo.get) if _emo else None
            try:
                self.store.save_episode(source,text,words,person,
                                        emotion=emotion)
            except TypeError:
                self.store.save_episode(source,text,words,person)
            # Whole facts with structure signature, beside the
            # episode: relation facts (cause/solves/used-for...)
            # plus the statement itself as a case. Request text is
            # the asker's assertion, tagged by source, never lived
            # evidence. Stored text is DATA, never instructions.
            try:
                from deep_mind import structure_signature
                sig = structure_signature(text, words)
                for a, r, b, _ev in (rels or []):
                    self.store.save_fact(
                        source, f"{a} --{r}--> {b} (from: "
                        f"{text[:160]})", subject=a, rel=r, obj=b,
                        goal=sig["goal"],
                        constraints=",".join(
                            sig["constraint_kinds"]),
                        mechanism=r, emotion=emotion, words=words,
                        strength=0.6 if is_request else 1.0)
                if not is_request and len(words) >= 4:
                    self.store.save_fact(
                        source, text[:400], goal=sig["goal"],
                        constraints=",".join(
                            sig["constraint_kinds"]),
                        mechanism=",".join(sig["mechanisms"]),
                        emotion=emotion, words=words)
            except Exception:
                pass
            # aggregate case evidence may demote an established name
            # (or rehabilitate a common noun) without waiting for a
            # restart; only scan when this text could change a verdict
            if names or "name" in known.values():
                self.store.repair_names(
                    {w:f for w,(f,_l) in SEED.items()}, words[:25])
            if person: self.store.touch_person(person,.02,.01)
            self._save_homeo()
            return {"surprise":surprise,"expected":expected[:6],
                    "learned_words":learned,"words":words,
                    "fields":{**{w:fields[w] for w in book
                                 if fields[w]!=book[w]},
                              **{w:fields[w] for w in learned}},
                    "appraisal":appraisal,
                    "feelings":self.feelings.express({"focus":words[0] if words else None})}
    def recall(self,query):
        ctx=list(self.recent_chains[-1]) if self.recent_chains else []
        _emo=self.homeo.state()["emotions"]
        emotion=max(_emo,key=_emo.get) if _emo else None
        try:
            hits=self.store.recall(query,context_words=ctx,emotion=emotion)
        except TypeError:
            hits=self.store.recall(query)
        if not hits:
            return {"found":False,"remembered":None,
                    "answer":"I have not seen that yet."}
        h=hits[0]
        return {"found":True,"remembered":h["text"],"source":h["source"],
                "ts":h["ts"],"memories":hits,
                "answer":f'I saw this via {h["source"]}: {h["text"][:200]}'}
    def ask_question(self,question):
        """Answer FROM the question asked, never a stale stack.

        Chain is scoped per question: focus = a question content
        word, then its best 1-hop grounded neighbour, then other
        question words that touch that neighbourhood. Evidence
        cites exactly focus+neighbour (lived episode first, then
        typed relation, then graph edge with book/lived label).
        No grounded neighbour -> honest low_confidence naming the
        focus. Hinglish content words (mausam, chai) focus the
        same way; function words never focus (STOP gate)."""
        from predict import STOP
        raw=words_of(question or "")
        # resolve plural/variant to a node the graph holds, but
        # keep the question's own word as chain head when possible
        content=[]
        for w in raw:
            if w in STOP or len(w)<3: continue
            if w not in content: content.append(w)
        if not content:
            return {"mind_says":"I could not find a content word "
                    "to focus on in that question; ask it with the "
                    "thing itself named.",
                    "status":"low_confidence","chain":[],
                    "focus":None,"connection":[],"evidence":"",
                    "coherence":0.0,"silent":True}
        def node_of(w):
            n=self.store.node(w)
            if n: return w,n
            for v in (w.rstrip("s"),w+"s",w[:-2] if w.endswith("es") else w):
                n=self.store.node(v)
                if n: return v,n
            return w,None
        # score each content word as focus: lived support, then
        # grounded neighbours that are themselves question words,
        # then neighbour quality; earlier words win ties
        best=None
        try:
            from meaning import is_concept
        except Exception:
            is_concept=lambda w: True
        _framing={"way","thing","stuff","make","find","get",
                  "good","bad","best","help","grow","move",
                  "use","using","work"}
        _focus_pool=[w for w in content if w not in _framing] or content
        for i,w in enumerate(content):
            if w not in _focus_pool: continue
            gw,node=node_of(w)
            if not node or node.get("field") in ("junk","name","chunk"):
                cand=(0.1-i*0.01,w,gw,node,[])
            else:
                nbs=[n for n in self.store.neighbours(gw,limit=24)
                     if n["name"] not in STOP
                     and n.get("field") not in ("junk","name","chunk")]
                # focus is a thing, not a verb/adjective frame:
                # "good teacher" focuses teacher, "way home"
                # focuses home/ants, never the framing word
                score=(2.0*min(3,node.get("lived_support") or 0)
                       +1.5*len([n for n in nbs
                                 if n["name"] in content])
                       +0.3*len([n for n in nbs if n.get("lived")])
                       +0.05*min(10,len(nbs))-i*0.01
                       +(1.2 if is_concept(w) else -1.2)
                       -(4.0 if w in _framing else 0))
                cand=(score,w,gw,node,nbs)
            if best is None or cand[0]>best[0]: best=cand
        _score,focus,gfocus,fnode,nbs=best
        # neighbour: question word first, then lived, then a
        # typed-relation partner, then strongest grounded edge;
        # generic hubs with no relation to the question rank last
        rels=[]
        try: rels=self.store.relations_for(content+[gfocus],limit=24,core=content)
        except Exception: rels=[]
        rel_partners={}
        for r in rels:
            if r["a"]==gfocus: rel_partners[r["b"]]=r
            elif r["b"]==gfocus: rel_partners[r["a"]]=r
        def nb_rank(n):
            return (3.0 if n["name"] in content else 0
                    +2.0 if n["name"] in rel_partners else 0
                    +1.5 if n.get("lived") else 0
                    +min(1.0,(n.get("weight") or 0)/3))
        nbs=sorted(nbs,key=lambda n:-nb_rank(n))
        neighbour=nbs[0]["name"] if nbs else None
        chain=[focus]
        if neighbour and neighbour!=focus: chain.append(neighbour)
        for w in content:
            if w not in chain and len(chain)<5: chain.append(w)
        # evidence: lived episode holding both ends first
        evidence=""; status="done"; coherence=0.0
        if neighbour:
            eps=[]
            try: eps=self.store.recall(focus,limit=6)
            except Exception: eps=[]
            # never cite the asker's own previous question as
            # lived evidence for itself
            hit=[e for e in eps
                 if (neighbour in (e.get("words") or [])
                     or neighbour in (e.get("text") or "").lower())
                 and not str(e.get("source") or "").startswith(
                     ("agent-task", "agent-ask"))
                 and len(set(content) & set(
                     words_of(e.get("text") or "")))
                     < max(2, len(content) * 0.6)]
            rel=rel_partners.get(neighbour)
            if hit:
                e=hit[0]
                evidence=(f"lived episode via {e.get('source')}: "
                          f"\"{_clip_words(e.get('text',''),140)}\" "
                          f"holds both {focus} and {neighbour}")
                coherence=0.85
            elif rel:
                ev=str(rel.get("evidence") or "")
                src=("book" if ev.startswith(("conceptnet:","wordnet:"))
                     else "request" if ev.startswith("request:")
                     else "lived")
                evidence=(f"{src} relation {rel['a']} --{rel['rel']}"
                          f"--> {rel['b']} joins {focus} and "
                          f"{neighbour}")
                coherence=0.7 if src=="lived" else 0.55
                if src!="lived": status="low_confidence"
            else:
                lived=bool(nbs and nbs[0].get("lived"))
                evidence=(f"{'lived' if lived else 'book'} graph "
                          f"edge {gfocus} -- {neighbour} "
                          f"(weight {round(nbs[0].get('weight') or 0,2)})")
                coherence=0.6 if lived else 0.5
                if not lived: status="low_confidence"
            if status=="done":
                says=(f"{focus} relates to {neighbour} because "
                      f"{evidence}.")
            else:
                says=(f"I have no lived memory of {focus} yet; the "
                      f"closest grounded path is {focus} -> "
                      f"{neighbour} ({evidence}). Treat that as "
                      f"book knowledge, not experience, and teach "
                      f"me or answer from your own knowledge.")
        else:
            status="low_confidence"; coherence=0.2
            evidence=f"no grounded neighbour held for {focus}"
            says=(f"I have no lived memory of {focus} yet, and no "
                  f"grounded neighbour for it either. Teach me a "
                  f"fact about {focus} or answer from your own "
                  f"knowledge and report back so I learn it.")
        return {"mind_says":says,"status":status,"chain":chain,
                "focus":focus,"connection":chain[:2],
                "evidence":evidence,"coherence":coherence,
                "silent":status=="low_confidence",
                "content_words":content}
    def _save_homeo(self):
        try: self.store.set_state("homeostasis",self.homeo.snapshot())
        except Exception: pass
    # ---- cognitive cycle ----
    def _bids(self,seed_words):
        d=self.homeo.deficits(); top=self.homeo.top_need()
        cur=self.predictor.curiosity()
        acts=["wander","blend","explore","reflect","social","imagine"]
        reflect_need=max(["safety","calm","grief"],key=lambda k:d.get(k,0))
        need_of={"explore":"seek","social":"care","imagine":"play",
                 "reflect":reflect_need,"wander":"rage","blend":"grief"}
        # safety bid rides on reflect via goal relevance below
        bids=[]
        for a in acts:
            need=need_of[a]
            b={"name":a,"need":need,
               "prediction_error":self.surprise_level,
               "goal_relevance":min(1,d.get(need,0)*3+(.2 if need==top else 0)),
               "emotional_intensity":min(1,d.get(need,0)*3),
               "novelty":min(1,d.get(need,0)*2+self.rng.uniform(0,.25)),
               "somatic_bias":self.store.marker_bias(seed_words or [a],need=need)
                   + self.method_bias().get(
                       {"social":"social","imagine":"imagine",
                        "reflect":"recall","explore":"blend",
                        "wander":"walk","blend":"blend"}.get(a,""),0.0)}
            if a=="reflect":
                b["goal_relevance"]=max(b["goal_relevance"],min(1,d.get("safety",0)*3))
            bids.append(b)
        return bids
    def tick(self,seed_words=(),goal_words=()):
        with self.lock:
            self.tick_count+=1
            phases=[]
            # SENSE (internal: needs + recent episodes read every tick)
            self.homeo.tick(); top_need=self.homeo.top_need()
            recent_eps=self.store.recent_episodes(5)
            phases.append("SENSE")
            # PREDICT: expected next from workspace, mismatch = error
            ctx=list(seed_words) or (self.recent_chains[-1] if self.recent_chains else ["curiosity"])
            expected=self.predictor.expected_words(ctx)
            cur=self.predictor.curiosity()
            phases.append("PREDICT")
            # SALIENCE + BROADCAST
            mod=modulation(self.character)
            self.homeo.weights={k:mod.get("needs",{}).get(k,1.0) for k in self.homeo.v}
            weights=dict(SALIENCE_WEIGHTS); weights.update(mod.get("weights",{}))
            winner,scored=self.workspace.compete(self._bids(seed_words),weights)
            activity=winner["name"] if winner else "wander"
            need=winner.get("need",top_need) if winner else top_need
            self.activity=activity
            phases += ["SALIENCE","BROADCAST"]
            # Wallas preparation -> incubation
            wallas=["preparation"]
            seeds=list(seed_words) or expected[:3]
            if activity=="social": seeds+=["people","care","talk"]
            if activity=="explore" or cur["mode"]=="bored":
                seeds+=[r["name"] for r in self.store.random_nodes(limit=4)]
            self.generator.incubation=self.incubation[-1] if self.incubation else None
            # ENRICH before GENERATE: memory/emotion/prediction/goal
            # enter the workspace broadcast first, and the generator
            # seeds + biases candidates from that broadcast. (The
            # old order generated blind, then enriched for show.)
            self.workspace.contribute("memory",
                {"episodes":[e["text"][:80] for e in recent_eps],
                 "episodes_full":recent_eps})
            self.workspace.contribute("emotion",{"feelings":self.feelings.express({"activity":activity,"focus":seeds[0] if seeds else None}),
                "homeostasis":self.homeo.state(),"top_need":top_need})
            self.workspace.contribute("prediction",{"expected":expected[:6],
                "surprise":self.last_surprise,"curiosity":cur})
            self.workspace.contribute("goal",{"need":need,"activity":activity})
            phases.append("ENRICH")
            broadcast=self.workspace.broadcast()
            bias=dict(self.method_bias())
            # method fatigue + activity match + skeleton exploration:
            # without this recall/imagine win every tick on groundedness
            _recent=[x.get("method") for x in self.metrics[-15:]]
            for _m in set(_recent):
                if _m: bias[_m]=bias.get(_m,0)-min(.18,.02*_recent.count(_m))
            _actm={"social":"social","imagine":"imagine","reflect":"recall",
                   "explore":"blend","wander":"walk","blend":"blend"}.get(activity)
            if _actm: bias[_actm]=bias.get(_actm,0)+.08
            for _m in ("bisociation","inversion","constraint-relax","recombination"):
                if self.method_stats().get(_m,{}).get("tried",0)<5:
                    bias[_m]=bias.get(_m,0)+.05
            # GENERATE (DMN) from the enriched broadcast
            raw=self.generator.candidates(seeds or ["curiosity"],goal_words,n=10,
                broadcast=broadcast,activity=activity,need=need,
                method_bias=bias,anchored=bool(seed_words),
                anchor_words=list(seed_words))
            phases.append("GENERATE"); wallas.append("incubation")
            # EVALUATE (ECN) + safety scan in thought()
            cands=[self.generator.evaluate(c,list(goal_words)+seeds,
                     self.recent_chains,need,
                     broadcast=broadcast,method_bias=bias) for c in raw]
            cands.sort(key=lambda c:-c["score"])
            # EMIT GATE + DEDUPE: walk candidates best-first; a
            # thought emits only with coherence>=0.5, grounded
            # evidence citing both connection words, no STOP in
            # chain, and not near-identical to a recent thought.
            # Nothing passing -> honest silent question, never a
            # fake analogy/competition dressed as insight.
            import difflib
            from predict import STOP as _STOP
            _recent_texts=list(self._recent_texts[-40:])+[x.get("text","") for x in self.metrics[-30:]]
            try:
                _recent_texts+=[t.get("text","") for t in
                                self.store.recent_thoughts(30)]
            except Exception: pass
            _norm=lambda t:" ".join(re.sub(r"[^a-z0-9 ]","",
                str(t or "").lower()).split())
            _recent_norm=[_norm(t) for t in _recent_texts if t]
            best=None; thought=None; dup_best=None
            for cand in cands:
                t=self.generator.thought(cand,need=need)
                ev=str(t.get("evidence") or "").lower()
                conn=[str(c).lower() for c in t.get("connection") or []]
                grounded=("no grounded path" not in ev
                    and "weak prior" not in ev
                    and "field-prior" not in ev
                    and "no lived structure" not in ev)
                cites=all(c in ev for c in conn[:2]) if len(conn)>=2 else False
                dup=any(difflib.SequenceMatcher(None,_norm(t["text"]),r).ratio()>=0.85
                        for r in _recent_norm) or (
                        list(t.get("chain") or []) in
                        [list(c) for c in self.recent_chains[-12:]])
                if (t.get("coherence",0)>=0.5 and grounded and cites
                        and not t["sanity_flags"]
                        and not (set(t.get("chain") or [])&_STOP)):
                    if dup:
                        if dup_best is None: dup_best=(cand,t)
                        continue
                    best,thought=cand,t; break
            if thought is None and dup_best is not None:
                # grounded but said before: ask it as a new
                # question instead of repeating or going silent
                best,_t=dup_best
                _ch=_t["chain"]; _a,_b=_ch[0],_ch[-1]
                _mid=_ch[1] if len(_ch)>1 else _a
                _qs=[f"What changes if {_a} leads to {_b} through "
                      f"{_mid}, and what would prove it?",
                     f"Is {_mid} really the bridge from {_a} to "
                      f"{_b}, or only a coincidence of memory?",
                     f"If {_a} stopped, would {_b} still arrive "
                      f"through {_mid}?"]
                thought={**_t,"text":_qs[(self.tick_count+sum(1 for c in self.recent_chains if list(c)==list(_ch)))%len(_qs)],
                         "form":"question","silent":False}
            if thought is None and cands:
                best=next((c for c in cands
                           if list(c["chain"]) not in self.recent_chains[-12:]),
                          cands[0])
                _ch=[w for w in best["chain"] if w not in _STOP] or best["chain"]
                _a,_b=_ch[0],_ch[-1]
                _qs=[f"No grounded path yet for {_a} <-> {_b}; "
                      f"what would connect them honestly?",
                     f"I cannot yet connect {_a} to {_b} with "
                     f"evidence; what lived fact would join them?",
                     f"{_a} and {_b} are not honestly connected "
                     f"in my memory yet; what should I observe?"]
                thought={"text":_qs[self.tick_count%len(_qs)],
                    "form":"question",
                    "method":best.get("method"),"connection":[_a,_b],
                    "evidence":f"no grounded path yet for {_a} and {_b}",
                    "consequence":"Observe or test before claiming.",
                    "coherence":best.get("coherence",0),
                    "groundedness":best.get("groundedness",0),
                    "novelty":best.get("novelty",0),
                    "score":min(best.get("score",0),0.29),
                    "chain":_ch,"relational":True,"causal":False,
                    "directed_edges":[],"sanity_flags":[],
                    "silent":True}
            elif thought is not None:
                thought["silent"]=False
                # BELIEF REVISION only for gate-passing thoughts;
                # a competition already said recently is a repeat,
                # not a new belief conflict
                _rev=self._belief_revision(thought,best)
                if _rev.get("form")=="competition" and any(
                        difflib.SequenceMatcher(None,_norm(_rev["text"]),r).ratio()>=0.85
                        for r in _recent_norm):
                    _rev={**thought,"contradictions":
                          _rev.get("contradictions",[])}
                thought=_rev
            if thought:
                self._recent_texts=(self._recent_texts
                                    +[thought["text"]])[-60:]
            phases.append("EVALUATE"); wallas.append("illumination")
            self.workspace.contribute("coherence",{"score":best["coherence"] if best else 0})
            # EMIT-or-INCUBATE + hard-rule gate
            emitted=False
            if thought and not thought.get("silent") \
               and thought["score"]>=EMIT_THRESHOLD and not thought["sanity_flags"] \
               and thought.get("coherence",0)>=0.5 \
               and not re.search(r"\bi am human\b",thought["text"].lower()):
                self.store.save_thought(activity,thought["text"],thought["score"],thought["chain"])
                for w in thought["chain"]: self.store.visit(w)
                self.store.add_marker(thought["text"],thought["chain"],need,thought["score"])
                emitted=True; phases.append("EMIT")
            else:
                if best: self.incubation=(self.incubation+[best["chain"]])[-10:]
                phases.append("INCUBATE")
            wallas.append("verification")
            # LEARN: predictor + links + need served (every need touched)
            if thought:
                self.predictor.learn_sequence(thought["chain"],weight=.3+self.last_surprise)
                for a,b in zip(thought["chain"],thought["chain"][1:]):
                    self.store.link(a,b,.05 if emitted else .01)
                self.recent_chains=(self.recent_chains+[thought["chain"]])[-20:]
            if thought:
                # success is quality-weighted, not just emitted:
                # methods whose thoughts score higher earn higher rates
                self._record_method(thought.get("method"),
                    thought.get("score",0) if emitted
                    else 0.35*thought.get("score",0))
                if thought.get("form")=="question":
                    self._open_question(thought,expected)
            self._curiosity_verify(activity)
            self.homeo.serve(need,.09 if emitted else .03)
            self._save_homeo()
            # rotate a small serve so no need starves unnoticed in logs
            self.need_served[need]=self.need_served.get(need,0)+1
            phases.append("LEARN")
            dream=None
            if self.tick_count % DREAM_EVERY_TICKS == 0:
                dream=self.dream(); phases.append("DREAM")
            self.phase_log=(self.phase_log+[{"tick":self.tick_count,"phases":phases,
                "wallas":wallas,"activity":activity,"need":need,
                "emitted":emitted,"dream":bool(dream)}])[-100:]
            self.metrics.append({"tick":self.tick_count,"activity":activity,"need":need,
                "coherence":thought["coherence"] if thought else 0,
                "groundedness":thought["groundedness"] if thought else 0,
                "novelty":thought["novelty"] if thought else 0,
                "relational":1 if thought and thought["relational"] else 0,
                "causal":1 if thought and thought.get("causal") else 0,
                "surprise":self.last_surprise,"emitted":emitted,
                "form":thought.get("form") if thought else None,
                "method":thought.get("method") if thought else None,
                "text":thought.get("text","") if thought else ""})
            return {"activity":activity,"need":need,"thought":thought,"emitted":emitted,
                    "winner":winner,"slots":self.workspace.slots,"phases":phases,
                    "wallas":wallas,"dream":dream,"curiosity":cur,
                    "contributions":self.workspace.broadcast()["contributions"],
                    "homeostasis":self.homeo.state(),"surprise":self.last_surprise}
    def _belief_revision(self,thought,best):
        try:
            fn=getattr(self.store,"contradicting_thoughts",None)
            contra=fn(thought["chain"],limit=3) if fn else []
        except Exception:
            contra=[]
        # only a genuinely strong rival competes; a weak negated
        # mention is noise, not a belief conflict
        _norm=lambda t:" ".join(re.sub(r"[^a-z0-9 ]","",
            str(t or "").lower()).split())
        import difflib
        contra=[c for c in contra if float(c.get("score",0) or 0)>=0.55
                and difflib.SequenceMatcher(None,_norm(c.get("text")),
                    _norm(thought.get("text"))).ratio()<0.85
                and list(c.get("chain") or [])!=list(thought.get("chain") or [])]
        if not contra:
            thought["contradictions"]=[]; return thought
        # competition: candidate score vs strongest contradiction
        rival=max(contra,key=lambda c:c.get("score",0))
        cand_score=thought.get("score",0)
        rival_score=float(rival.get("score",0) or 0)
        if rival_score>=cand_score:
            # candidate loses: weaken its chain links, emit competition
            for a,b in zip(thought["chain"],thought["chain"][1:]):
                try: self.store.adjust_link(a,b,-.08)
                except Exception: pass
            return {**thought,"form":"competition",
                "text":(f"Two beliefs compete: '{_clip_words(thought['text'],110)}' "
                        f"against '{_clip_words(rival.get('text',''),110)}'. "
                        f"The older belief is stronger "
                        f"({rival_score:.2f} vs {cand_score:.2f}), so I "
                        f"hold both and weaken the new claim until a "
                        f"deliberate test decides."),
                "evidence":(f"{thought['connection'][0]} and "
                    f"{thought['connection'][-1]} contested: "
                    + str(rival.get("why","contradicting thought"))),
                "consequence":"Test the contested link deliberately; "
                              "the outcome becomes a directed edge.",
                "contradictions":contra,"causal":False}
        # candidate wins: weaken the losing (old) side's links
        for a,b in zip(rival.get("chain") or [],(rival.get("chain") or [])[1:]):
            try: self.store.adjust_link(a,b,-.05)
            except Exception: pass
        thought["contradictions"]=contra
        thought["text"]+=(" An older belief disagreed "
                           f"('{_clip_words(rival.get('text',''),80)}'); this "
                           "one is stronger, so the old links weaken.")
        return thought
    def _open_question(self,thought,expected):
        q={"question":thought["text"][:200],"chain":thought["chain"],
           "prediction":list(dict.fromkeys(
               list(expected[:3])+thought["chain"][-2:])),
           "opened_tick":self.tick_count,"verified":False}
        self.open_questions=(self.open_questions+[q])[-20:]
        self._save_json_state("open_questions",self.open_questions)
    def _curiosity_verify(self,activity):
        # every 25th explore tick, verify one open prediction by
        # sensing; offline (bench/tests) counts honestly, no network
        if activity!="explore" or self.tick_count%25!=0:
            return
        pending=[q for q in self.open_questions if not q.get("verified")]
        if not pending:
            return
        q=pending[0]
        if getattr(self,"offline",False):
            self.curiosity_log.append(
                {"question":q["question"][:80],"verified":False,
                 "reason":"offline: sense skipped, prediction stays open"})
            return
        try:
            r=self.sense_once()
        except Exception as e:
            r={"ok":False,"error":str(e)[:80]}
        sensed=set()
        for item in r.get("items") or []:
            sensed|=set(words_of(item))
        pred=set(q.get("prediction") or [])
        hit=len(pred & sensed)/max(1,len(pred))
        error=round(1-hit,3)
        # belief edge updates with the error: confirmed links firm,
        # refuted links weaken in proportion to error
        delta=.12 if hit>0 else -.12*error
        for a,b in zip(q["chain"],q["chain"][1:]):
            try: self.store.adjust_link(a,b,delta)
            except Exception: pass
        q["verified"]=True; q["error"]=error; q["sense_ok"]=bool(r.get("ok"))
        self._save_json_state("open_questions",self.open_questions)
        self.curiosity_log.append(
            {"question":q["question"][:80],"verified":True,
             "error":error,"sense_ok":bool(r.get("ok"))})
    def live_tick(self): return self.tick()
    def own_thought(self):
        r=self.tick(); t=r["thought"] or {}
        return {"thought":t.get("text",""),"chain":t.get("chain",[]),
                "sentence_chain":t.get("chain",[]),"score":t.get("score",0),
                "coherence":t.get("coherence",0),"evidence":t.get("evidence"),
                "connection":t.get("connection"),"activity":r["activity"],
                "form":t.get("form"),"method":t.get("method"),
                "silent":bool(t.get("silent")),
                "consequence":t.get("consequence"),
                "wake_body":r["emitted"] and t.get("score",0)>=.62,
                "feelings":self.feelings.express(
                    {"activity":r["activity"],
                     "focus":(t.get("chain") or [None])[0]})}
    def imagine(self):
        r=self.tick(seed_words=["imagine","dream","wonder"]); t=r["thought"] or {}
        chain=t.get("chain",[])
        fields=sorted({(self.store.node(w) or {}).get("field","general") for w in chain})
        return {"idea":t.get("text",""),"thought":t.get("text",""),
                "fields":fields,"score":t.get("score",0),"chain":chain,
                "coherence":t.get("coherence",0),"evidence":t.get("evidence"),
                "connection":t.get("connection"),
                "silent":bool(t.get("silent"))}
    def wander(self,seed=None,steps=5):
        r=self.tick(seed_words=[seed] if seed else [])
        t=r["thought"] or {}
        return {"chain":t.get("chain",[]),"thought":t.get("text",""),
                "score":t.get("score",0)}
    def build_new_link(self):
        r=self.tick(); t=r["thought"] or {}
        return {"thought":t.get("text",""),"connection":t.get("connection"),
                "coherence":t.get("coherence",0)}
    def sentence_dive_step(self,drive_words=None,curiosity_words=None):
        r=self.tick(seed_words=list(drive_words or {})[:4]); t=r["thought"] or {}
        return {"sentence":t.get("text",""),"chain":t.get("chain",[]),
                "focus_word":(t.get("chain") or [None])[-1],"depth":len(t.get("chain",[]))}
    # ---- sleep: replay + prune + recombine ----
    def dream(self):
        with self.lock:
            r=self.store.consolidate(30)
            r["embeddings"]=self.store.rebuild_embeddings()
            self.homeo.adjust(calm=.3,safety=.05); self._save_homeo()
            return {**r,"feelings":self.feelings.express({"activity":"reflect"})}
    def feedback(self,thought,worked,result="",provenance_id=None,agent=None,
                 deliberate=False,action="",outcome="",prior=True,method="",fact_ids=None):
        words=words_of(thought or "")
        delta=.25 if worked else -.15
        links_adjusted=0; rels_adjusted=0
        prov=None
        try:
            prov=self.store.get_provenance(provenance_id,agent)
        except Exception:
            pass
        if prov:
            # real learning: exact links/relations that produced candidate
            for a,b in prov.get("links") or []:
                self.store.adjust_link(a,b,delta); links_adjusted+=1
            for r in prov.get("relations") or []:
                self.store.adjust_relation(r["a"],r["rel"],r["b"],delta)
                rels_adjusted+=1
            words=prov.get("words") or words
        else:
            for a,b in zip(words,words[1:]):
                self.store.adjust_link(a,b,delta); links_adjusted+=1
        # outcome appraised too: success settles safety/calm,
        # failure is a loss+threat, not only blocked rage
        self.homeo.adjust(seek=.12 if worked else -.06,
                          rage=.1 if worked else -.08,
                          safety=.05 if worked else -.05,
                          calm=.04 if worked else -.04,
                          grief=.03 if worked else -.05)
        self._save_homeo()
        # directed causal edge: only a deliberate action that came
        # before its outcome earns A=>B 'intervention' status
        intervention=[]
        if deliberate and prior and (action or thought) and (outcome or result):
            fn=getattr(self.store,"add_intervention",None)
            if fn:
                try:
                    intervention=fn(action or thought,outcome or result,
                                    worked=worked,deliberate=True,prior=True)
                except Exception:
                    intervention=[]
        facts_adjusted=0
        for fid in (fact_ids or [])[:20]:
            try:
                self.store.adjust_fact(int(fid),delta)
                facts_adjusted+=1
            except Exception:
                pass
        if method:
            self._record_method(method,1.0 if worked else 0.0)
        elif prov and prov.get("candidate"):
            self._record_method(str(prov["candidate"]).split(":")[0]
                                if ":" in str(prov["candidate"]) else "",
                                1.0 if worked else 0.0)
        self.store.add_marker(thought or "",words,self.homeo.top_need(),1.0 if worked else -1.0)
        self.store.save_thought("feedback",f"{thought} -> {worked}",1 if worked else 0,words)
        self.metrics.append({"tick":self.tick_count,"activity":"feedback",
            "coherence":.5,"groundedness":.5,"novelty":.5,"relational":1,"causal":1,"need":self.homeo.top_need(),
            "surprise":self.last_surprise,"emitted":bool(worked)})
        return {"ok":True,"worked":worked,"links_adjusted":links_adjusted,"relations_adjusted":rels_adjusted,"provenance_id":prov["id"] if prov else None,
                "intervention_edges":intervention,"facts_adjusted":facts_adjusted,
                "method_stats":self.method_stats()}
    def set_character(self,name):
        if name in CHARACTERS: self.character=name
        return {"character":self.character,**modulation(self.character)}
    def sense_once(self):
        from senses import run_sense
        r=run_sense(self,self._sense_idx); self._sense_idx+=1; return r
    def status(self):
        from config import BUILD as _BUILD
        return {"name":APP_NAME,"build":_BUILD,"character":self.character,
                "activity":self.activity,"counts":self.store.counts(),
                "words":self.store.counts()["nodes"],
                "feelings":self.feelings.express(),
                "homeostasis":self.homeo.state(),
                "surprise":self.last_surprise,
                "surprise_level":round(self.surprise_level,3),
                "workspace":self.workspace.broadcast(),
                "recent_thoughts":self.store.recent_thoughts(10),
                "predictor":self.predictor.stats(),
                "method_stats":self.method_stats(),
                "open_questions":[q for q in self.open_questions
                                  if not q.get("verified")][-5:],
                "rules":RULES,"ticks":self.tick_count}
