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

class Feelings:
    """Compatibility shim: emotion words from homeostasis variables."""
    def __init__(self,homeo): self.homeo=homeo
    @property
    def emotions(self): return self.homeo.state()["emotions"]
    def express(self): return self.homeo.express()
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
            self.store.save_episode(source,text,words,person)
            # aggregate case evidence may demote an established name
            # (or rehabilitate a common noun) without waiting for a
            # restart; only scan when this text could change a verdict
            if names or "name" in known.values():
                self.store.repair_names(
                    {w:f for w,(f,_l) in SEED.items()}, words[:25])
            if person: self.store.touch_person(person,.02,.01)
            # appraisal, not unconditional comfort: frightening
            # input lowers safety/calm, loss lowers grief-resolution
            appraisal=self.homeo.feel(words,surprise,person=bool(person))
            self._save_homeo()
            return {"surprise":surprise,"expected":expected[:6],
                    "learned_words":learned,"words":words,
                    "fields":{**{w:fields[w] for w in book
                                 if fields[w]!=book[w]},
                              **{w:fields[w] for w in learned}},
                    "appraisal":appraisal,
                    "feelings":self.feelings.express()}
    def recall(self,query):
        hits=self.store.recall(query)
        if not hits:
            return {"found":False,"remembered":None,
                    "answer":"I have not seen that yet."}
        h=hits[0]
        return {"found":True,"remembered":h["text"],"source":h["source"],
                "ts":h["ts"],"memories":hits,
                "answer":f'I saw this via {h["source"]}: {h["text"][:200]}'}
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
               "somatic_bias":self.store.marker_bias(seed_words or [a],need=need)}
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
            # GENERATE (DMN)
            raw=self.generator.candidates(seeds or ["curiosity"],goal_words,n=5)
            phases.append("GENERATE"); wallas.append("incubation")
            # ENRICH via workspace contributions (only bus)
            self.workspace.contribute("memory",{"episodes":[e["text"][:80] for e in recent_eps]})
            self.workspace.contribute("emotion",{"feelings":self.feelings.express(),
                "homeostasis":self.homeo.state(),"top_need":top_need})
            self.workspace.contribute("prediction",{"expected":expected[:6],
                "surprise":self.last_surprise,"curiosity":cur})
            self.workspace.contribute("goal",{"need":need,"activity":activity})
            phases.append("ENRICH")
            # EVALUATE (ECN) + safety scan in thought()
            cands=[self.generator.evaluate(c,goal_words,self.recent_chains,need) for c in raw]
            cands.sort(key=lambda c:-c["score"])
            best=cands[0] if cands else None
            thought=self.generator.thought(best) if best else None
            phases.append("EVALUATE"); wallas.append("illumination")
            self.workspace.contribute("coherence",{"score":best["coherence"] if best else 0})
            # EMIT-or-INCUBATE + hard-rule gate
            emitted=False
            if thought and thought["score"]>=EMIT_THRESHOLD and not thought["sanity_flags"] \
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
                "surprise":self.last_surprise,"emitted":emitted})
            return {"activity":activity,"need":need,"thought":thought,"emitted":emitted,
                    "winner":winner,"slots":self.workspace.slots,"phases":phases,
                    "wallas":wallas,"dream":dream,"curiosity":cur,
                    "contributions":self.workspace.broadcast()["contributions"],
                    "homeostasis":self.homeo.state(),"surprise":self.last_surprise}
    def live_tick(self): return self.tick()
    def own_thought(self):
        r=self.tick(); t=r["thought"] or {}
        return {"thought":t.get("text",""),"chain":t.get("chain",[]),
                "sentence_chain":t.get("chain",[]),"score":t.get("score",0),
                "coherence":t.get("coherence",0),"evidence":t.get("evidence"),
                "connection":t.get("connection"),"activity":r["activity"],
                "wake_body":r["emitted"] and t.get("score",0)>=.62,
                "feelings":self.feelings.express()}
    def imagine(self):
        r=self.tick(seed_words=["imagine","dream","wonder"]); t=r["thought"] or {}
        chain=t.get("chain",[])
        fields=sorted({(self.store.node(w) or {}).get("field","general") for w in chain})
        return {"idea":t.get("text",""),"thought":t.get("text",""),
                "fields":fields,"score":t.get("score",0),"chain":chain,
                "coherence":t.get("coherence",0),"evidence":t.get("evidence")}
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
            return {**r,"feelings":self.feelings.express()}
    def feedback(self,thought,worked,result="",provenance_id=None,agent=None):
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
        self.store.add_marker(thought or "",words,self.homeo.top_need(),1.0 if worked else -1.0)
        self.store.save_thought("feedback",f"{thought} -> {worked}",1 if worked else 0,words)
        self.metrics.append({"tick":self.tick_count,"activity":"feedback",
            "coherence":.5,"groundedness":.5,"novelty":.5,"relational":1,"causal":1,"need":self.homeo.top_need(),
            "surprise":self.last_surprise,"emitted":bool(worked)})
        return {"ok":True,"worked":worked,"links_adjusted":links_adjusted,"relations_adjusted":rels_adjusted,"provenance_id":prov["id"] if prov else None}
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
                "rules":RULES,"ticks":self.tick_count}
