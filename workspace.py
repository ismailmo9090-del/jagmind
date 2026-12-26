"""Global workspace: the only bus. Candidates compete by salience;
winner broadcast to all systems, each may contribute back.

Attention is an integrated priority map, not a goal-versus-salience
dichotomy (Awh, Belopolsky & Theeuwes 2012): current goal relevance,
prediction error / novelty and emotional intensity set the base
priority, and SELECTION HISTORY reshapes it. A bidder whose wins
were rewarded keeps a learned value that magnifies its priority and
can capture the workspace even when its current goal relevance is
low (value-driven attentional capture, Anderson, Laurent & Yantis
2011); that value extinguishes only slowly when wins stop paying.
A bidder whose wins repeatedly fail is actively suppressed below
its base priority (distractor suppression), recovering gradually
while it does not win. History is part of the competition itself:
it changes who wins, hence what the whole loop thinks next.

Working memory is the maintenance side of the same workspace, not
a second store. Following Cowan's embedded-processes view and
Oberauer's three states, the workspace keeps a region of direct
access of about four chunks bound to their current context (the
need they serve), with a single chunk in the focus of attention
(the winner). Held chunks are maintained across ticks: the focus
chunk is partly shielded, the others decay, and decay is faster
when processing load is high and when held chunks resemble each
other, because similar bindings interfere (Oberauer & Lin 2017;
time-based resource sharing, Barrouillet & Camos; Lemaire &
Portrat 2018). A held chunk therefore bids with a precision that
its similar neighbours dilute. Chunks that fall below threshold,
lose their binding, or exceed capacity are actively removed
(Ecker, Oberauer & Lewandowsky 2014), so outdated contents stop
steering the loop instead of lingering. Working memory is
short-term by design: it is not persisted across a restart.
"""
import time

class Workspace:
    def __init__(self, slots=5):
        self.slots_n=slots; self.slots=[]; self.conscious=None
        self.history=[]; self.last_winner=None
        # name -> {"value": learned reward value in [0,1],
        #          "suppression": below-baseline push in [0,1],
        #          "wins": int, "rewarded": float}
        self.priority_history={}
        # working memory: name -> {"activation","need","age",
        #   "refreshes","focus"}; capacity is the direct-access
        # region, about four chunks, whatever the slot display.
        self.wm_capacity=4
        self.wm={}
        self.wm_removed=[]

    # ---- selection history (persisted by the mind) ----
    def snapshot_history(self):
        return {k:dict(v) for k,v in self.priority_history.items()}

    def restore_history(self,data):
        self.priority_history={}
        # working memory: name -> {"activation","need","age",
        #   "refreshes","focus"}; capacity is the direct-access
        # region, about four chunks, whatever the slot display.
        self.wm_capacity=4
        self.wm={}
        self.wm_removed=[]
        if isinstance(data,dict):
            for k,v in list(data.items())[:32]:
                if isinstance(v,dict):
                    self.priority_history[str(k)]={
                        "value":max(0.0,min(1.0,float(v.get("value",0) or 0))),
                        "suppression":max(0.0,min(1.0,float(v.get("suppression",0) or 0))),
                        "wins":int(v.get("wins",0) or 0),
                        "rewarded":float(v.get("rewarded",0) or 0)}
        return self.priority_history

    def _hist(self,name):
        return self.priority_history.setdefault(
            name,{"value":0.0,"suppression":0.0,"wins":0,"rewarded":0.0})

    def learn_outcome(self,name,reward):
        """The winner's outcome teaches the priority map.

        Reward is the quality the win actually produced, in [0,1].
        Value moves toward it fast when reward exceeds value and
        slowly when it falls short: capture by a once-rewarding
        bidder persists through unrewarded wins and extinguishes
        over many, it does not switch off after one miss. A poor
        outcome also raises active suppression, so a repeatedly
        failing winner is pushed below its own base priority
        instead of re-winning every other tick on goal relevance
        alone; a good outcome releases suppression.
        """
        if not name:
            return None
        r=max(0.0,min(1.0,float(reward or 0)))
        h=self._hist(name)
        alpha=.30 if r>h["value"] else .15
        h["value"]=round(h["value"]+alpha*(r-h["value"]),4)
        if r<.35:
            h["suppression"]=round(
                h["suppression"]+.22*(1-h["suppression"])
                *(.35-r)/.35,4)
        elif r>=.60:
            h["suppression"]=round(h["suppression"]*.55,4)
        else:
            h["suppression"]=round(h["suppression"]*.85,4)
        h["wins"]=int(h.get("wins",0))+1
        h["rewarded"]=round(float(h.get("rewarded",0))+r,4)
        return dict(h)

    # ---- working memory (direct access + focus) ----
    @staticmethod
    def _similar(a,b):
        """Binding overlap between two chunks/bids: same served
        need is the strong overlap; shared name tokens weaker."""
        if a.get("name")==b.get("name"):
            return 1.0
        sim=0.7 if a.get("need") and a.get("need")==b.get("need") else 0.0
        ta=set(str(a.get("name","")).replace("_"," ").split())
        tb=set(str(b.get("name","")).replace("_"," ").split())
        if ta and tb:
            sim=max(sim,0.5*len(ta&tb)/max(len(ta),len(tb)))
        return sim

    def _wm_maintain(self,bids):
        """One tick of maintenance before competition.

        Retention is time- and load-dependent: a tick crowded
        with strong incoming bids leaves less attention for
        refreshing, so held chunks decay faster (TBRS). The
        previous focus chunk is shielded and decays slowest.
        Similar held chunks interfere and decay faster still.
        A chunk whose binding (served need) no longer matches
        its incoming bid is outdated: it is removed item by
        item, not left to compete on a stale binding.
        """
        self.wm_removed=[]
        if not self.wm:
            return
        pressure=sum(min(1.0,float(b.get("goal_relevance",0) or 0)
                             +float(b.get("prediction_error",0) or 0))
                     for b in bids)/max(1,len(bids))
        by_name={b["name"]:b for b in bids}
        held=list(self.wm.items())
        for name,ch in held:
            bid=by_name.get(name)
            if bid is not None and ch.get("need") \
                    and bid.get("need") and bid["need"]!=ch["need"]:
                del self.wm[name]
                self.wm_removed.append(
                    {"name":name,"reason":"binding_replaced"})
                continue
            interference=sum(self._similar(ch,other)*other["activation"]
                             for oname,other in held if oname!=name)
            retention=(0.78 if ch.get("focus") else 0.58)
            retention*=1.0-0.35*min(1.0,pressure)
            retention*=1.0/(1.0+0.45*interference)
            ch["activation"]=round(ch["activation"]*retention,4)
            ch["age"]=int(ch.get("age",0))+1
            ch["focus"]=False
            if ch["activation"]<0.16:
                del self.wm[name]
                self.wm_removed.append(
                    {"name":name,"reason":"decayed"})

    def _wm_precision(self,name):
        """Usable precision of a held chunk: its activation
        diluted by similar neighbours, plus the interference
        load itself. Similar contents do not each get a full
        slot of influence; they blur one another."""
        ch=self.wm.get(name)
        if not ch:
            return 0.0,0.0
        interference=sum(self._similar(ch,other)*other["activation"]
                         for oname,other in self.wm.items()
                         if oname!=name)
        return (ch["activation"]/(1.0+interference),
                interference)

    def _wm_update(self,scored,winner):
        """After competition: the strongest candidates enter or
        refresh direct access, the winner becomes the single
        focus chunk, and anything beyond capacity is evicted
        weakest-precision first (displacement, recorded)."""
        top=scored[:self.wm_capacity]
        top_names={s["name"] for s in top}
        for s in top:
            rel=(s["salience"]/winner["salience"]
                 if winner and winner["salience"]>0 else 0.0)
            act=1.0 if winner and s["name"]==winner["name"] \
                else round(0.35+0.45*max(0.0,min(1.0,rel)),4)
            ch=self.wm.get(s["name"])
            if ch:
                ch["activation"]=round(max(ch["activation"],act),4)
                ch["need"]=s.get("need"); ch["age"]=0
                ch["refreshes"]=int(ch.get("refreshes",0))+1
            else:
                self.wm[s["name"]]={"name":s["name"],
                    "activation":act,"need":s.get("need"),
                    "age":0,"refreshes":0,"focus":False}
        for name in list(self.wm):
            if name not in top_names and \
                    self.wm[name]["activation"]<0.30:
                del self.wm[name]
                self.wm_removed.append(
                    {"name":name,"reason":"displaced"})
        while len(self.wm)>self.wm_capacity:
            weakest=min(self.wm,
                        key=lambda n:self._wm_precision(n)[0])
            del self.wm[weakest]
            self.wm_removed.append(
                {"name":weakest,"reason":"capacity"})
        if winner and winner["name"] in self.wm:
            self.wm[winner["name"]]["focus"]=True

    def working_memory(self):
        chunks=[]
        for name,ch in self.wm.items():
            precision,interference=self._wm_precision(name)
            chunks.append({**ch,"precision":round(precision,4),
                           "interference":round(interference,4)})
        chunks.sort(key=lambda c:-c["precision"])
        # chunking: similar chunks share capacity, so effective
        # load is below the raw count when contents resemble
        # each other and equals it when they are distinct.
        load=round(sum(1.0/(1.0+c["interference"])
                       for c in chunks),4)
        return {"capacity":self.wm_capacity,
                "focus":next((c["name"] for c in chunks
                              if c.get("focus")),None),
                "chunks":chunks,"load":load,
                "removed":list(self.wm_removed)}


    def compete(self,bids,weights=None):
        self._wm_maintain(bids)
        w=weights or {}
        scored=[]
        for b in bids:
            base=(w.get("prediction_error",w.get("error",.35))*b.get("prediction_error",0)
               +w.get("goal_relevance",w.get("goal",.25))*b.get("goal_relevance",0)
               +w.get("emotional_intensity",w.get("affect",.20))*b.get("emotional_intensity",0)
               +w.get("novelty",.20)*b.get("novelty",0)
               + b.get("somatic_bias",0))
            if b["name"]==self.last_winner: base*=.55
            h=self.priority_history.get(b["name"]) or {}
            value=float(h.get("value",0) or 0)
            suppression=float(h.get("suppression",0) or 0)
            # learned value magnifies base priority and adds a
            # small capture term of its own, so a rewarding bidder
            # can win against a currently stronger goal; learned
            # suppression subtracts below baseline.
            history_bias=.35*value*max(base,0)+.10*value-.16*suppression
            # a maintained chunk bids from working memory with
            # its (interference-diluted) precision; heavy
            # interference from similar held chunks is itself a
            # small drag, so a crowded similar set cannot keep
            # re-winning on maintenance alone.
            precision,interference=self._wm_precision(b["name"])
            wm_bias=.07*precision-.03*min(1.0,interference)
            s=base+history_bias+wm_bias
            scored.append({**b,"salience":round(s,4),
                           "priority":{"base":round(base,4),
                                       "value":round(value,4),
                                       "suppression":round(suppression,4),
                                       "history_bias":round(history_bias,4)},
                           "wm":{"held":b["name"] in self.wm,
                                 "activation":round(
                                     (self.wm.get(b["name"]) or {})
                                     .get("activation",0),4),
                                 "precision":round(precision,4),
                                 "interference":round(interference,4),
                                 "bias":round(wm_bias,4)}})
        scored.sort(key=lambda x:-x["salience"])
        self.slots=scored[:self.slots_n]
        winner=scored[0] if scored else None
        if winner:
            self.last_winner=winner["name"]
            # bidders that did not win: value extinguishes very
            # slowly (hundreds of competitions, as in the capture
            # literature) and suppression recovers, so neither a
            # past reward nor a past failure is permanent.
            for name,h in self.priority_history.items():
                if name!=winner["name"]:
                    h["value"]=round(h["value"]*.998,4)
                    h["suppression"]=round(h["suppression"]*.97,4)
            self._wm_update(scored,winner)
            self.conscious={"winner":winner,"slots":self.slots,
                            "working_memory":self.working_memory(),
                            "contributions":{}, "ts":time.time()}
            self.history=(self.history+[self.conscious])[-50:]
        return winner,scored
    def contribute(self,system,content):
        if self.conscious is not None:
            self.conscious["contributions"][system]=content
        return self.conscious
    def broadcast(self):
        return self.conscious
