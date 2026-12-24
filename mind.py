"""ONE integrated cognitive loop:
SENSE -> PREDICT -> SURPRISE -> SALIENCE -> BROADCAST -> ENRICH ->
EMIT -> LEARN -> sleep(replay/prune/recombine).
Systems talk only via the workspace blackboard."""
import random, re, threading, time
from config import APP_NAME, RULES
from seed import seed_graph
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
        self.predictor=Predictor(store.db)
        self.workspace=Workspace(slots=5)
        self.homeo=Homeostasis(); self.feelings=Feelings(self.homeo)
        self.generator=Generator(store)
        self.character="friend"; self.rng=random.Random()
        self.last_surprise=0.0; self.surprise_level=.5
        self.activity="awake"; self.tick_count=0
        self.metrics=[]; self.goals=[]
        self._sense_idx=0
    # ---- SENSE / PREDICT / LEARN ----
    def observe(self,text,person=None,source="agent"):
        with self.lock:
            surprise,expected=self.predictor.surprise(text)
            self.last_surprise=surprise
            self.surprise_level=.8*self.surprise_level+.2*surprise
            words=words_of(text)
            learned=[]
            for w in words[:25]:
                if not self.store.node(w): learned.append(w)
                self.store.add_node(w,"world" if source!="agent" else "general",
                                    novelty=.9 if w in learned else .5)
            for a,b in zip(words,words[1:]):
                self.store.link(a,b,.4+.6*surprise)
            self.predictor.learn_sequence(words,weight=.5+surprise)
            self.store.save_episode(source,text,words,person)
            if person: self.store.touch_person(person,.02,.01)
            self.homeo.adjust(novelty=.15*surprise,
                              connection=.1 if person else 0,
                              safety=.02)
            return {"surprise":surprise,"expected":expected[:6],
                    "learned_words":learned,"words":words,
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
    # ---- cognitive cycle ----
    def _bids(self,seed_words):
        d=self.homeo.deficits(); steer=self.homeo.steer()
        base={"prediction_error":self.surprise_level,
              "goal_relevance":.5,"emotional_intensity":max(d.values()) if d else 0,
              "novelty":d.get("novelty",0)}
        acts=["wander","blend","explore","reflect","social","imagine"]
        boost={"novelty":"explore","connection":"social","energy":"reflect","reflect":"reflect",
               "competence":"wander","safety":"reflect","wander":"wander"}
        bids=[]
        for a in acts:
            b=dict(base); b["name"]=a
            if steer!="wander" and boost.get(steer)==a:
                b["goal_relevance"]=1.4; b["emotional_intensity"]=1.2; b["prediction_error"]=max(b["prediction_error"],.8)
            drive={"explore":d.get("novelty",0),"social":d.get("connection",0),
                   "reflect":max(0,.5-self.homeo.v["energy"]),
                   "wander":d.get("competence",0),"blend":d.get("safety",0),
                   "imagine":d.get("novelty",0)*.6}.get(a,0)
            b["goal_relevance"]=max(b["goal_relevance"],drive)
            b["emotional_intensity"]=max(b["emotional_intensity"],drive)
            b["novelty"]=min(1,b["novelty"]+self.rng.uniform(0,.25))
            bids.append(b)
        return bids
    def tick(self,seed_words=(),goal_words=()):
        with self.lock:
            self.tick_count+=1; self.homeo.tick()
            winner,scored=self.workspace.compete(
                self._bids(seed_words),modulation(self.character)["weights"])
            activity=winner["name"] if winner else "wander"
            self.activity=activity
            seeds=list(seed_words)
            if activity=="social":
                seeds+=["people","care","talk"]
            if activity=="explore":
                seeds+=[r["name"] for r in self.store.random_nodes(limit=4)]
            cands=[self.generator.evaluate(c,goal_words)
                   for c in self.generator.candidates(seeds or ["curiosity"],goal_words)]
            cands.sort(key=lambda c:-c["score"])
            best=cands[0] if cands else None
            thought=self.generator.thought(best) if best else None
            # ENRICH via workspace contributions (only bus)
            self.workspace.contribute("memory",
                {"chain":best["chain"] if best else []})
            self.workspace.contribute("emotion",
                {"feelings":self.feelings.express(),
                 "homeostasis":self.homeo.state()})
            self.workspace.contribute("coherence",
                {"score":best["coherence"] if best else 0})
            self.workspace.contribute("prediction",
                {"surprise":self.last_surprise,"level":round(self.surprise_level,3)})
            emitted=False
            if thought and thought["score"]>=.18 and not thought["sanity_flags"]:
                # EMIT gate: hard rules above character
                assert not re.search(r"\bi am human\b",thought["text"].lower())
                self.store.save_thought(activity,thought["text"],
                                        thought["score"],thought["chain"])
                for w in thought["chain"]: self.store.visit(w)
                emitted=True
                self.homeo.adjust(energy=-.002,novelty=.03,connection=.01,competence=.03)
            self.metrics.append({"tick":self.tick_count,"activity":activity,
                "coherence":thought["coherence"] if thought else 0,
                "groundedness":thought["groundedness"] if thought else 0,
                "novelty":thought["novelty"] if thought else 0,
                "relational":1 if thought and thought["relational"] else 0,
                "surprise":self.last_surprise,"emitted":emitted})
            return {"activity":activity,"thought":thought,"emitted":emitted,
                    "winner":winner,"slots":self.workspace.slots,
                    "contributions":self.workspace.broadcast()["contributions"],
                    "homeostasis":self.homeo.state(),
                    "surprise":self.last_surprise}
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
            eps=self.store.recent_episodes(30); replayed=0
            for e in eps:
                ws=e.get("words") or []
                for a,b in zip(ws,ws[1:]):
                    self.store.link(a,b,.15); replayed+=1
            db=self.store.db
            cur=db.execute("DELETE FROM edges WHERE weight<0.08")
            pruned=cur.rowcount; db.commit()
            rec=self.tick(seed_words=["dream","imagine"])
            self.homeo.adjust(energy=.35)
            return {"replayed_links":replayed,"pruned":pruned,
                    "recombined":(rec["thought"] or {}).get("text",""),
                    "feelings":self.feelings.express()}
    def feedback(self,thought,worked,result=""):
        words=words_of(thought or "")
        delta=.25 if worked else -.15
        for a,b in zip(words,words[1:]):
            self.store.link(a,b,delta)
        self.homeo.adjust(competence=.12 if worked else -.06)
        self.store.save_thought("feedback",f"{thought} -> {worked}",1 if worked else 0,words)
        self.metrics.append({"tick":self.tick_count,"activity":"feedback",
            "coherence":.5,"groundedness":.5,"novelty":.5,"relational":1,
            "surprise":self.last_surprise,"emitted":bool(worked)})
        return {"ok":True,"worked":worked,"links_adjusted":max(0,len(words)-1)}
    def set_character(self,name):
        if name in CHARACTERS: self.character=name
        return {"character":self.character,**modulation(self.character)}
    def sense_once(self):
        from senses import run_sense
        r=run_sense(self,self._sense_idx); self._sense_idx+=1; return r
    def status(self):
        return {"name":APP_NAME,"character":self.character,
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
