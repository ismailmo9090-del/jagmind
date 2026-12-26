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

    # ---- selection history (persisted by the mind) ----
    def snapshot_history(self):
        return {k:dict(v) for k,v in self.priority_history.items()}

    def restore_history(self,data):
        self.priority_history={}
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

    def compete(self,bids,weights=None):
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
            s=base+history_bias
            scored.append({**b,"salience":round(s,4),
                           "priority":{"base":round(base,4),
                                       "value":round(value,4),
                                       "suppression":round(suppression,4),
                                       "history_bias":round(history_bias,4)}})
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
            self.conscious={"winner":winner,"slots":self.slots,
                            "contributions":{}, "ts":time.time()}
            self.history=(self.history+[self.conscious])[-50:]
        return winner,scored
    def contribute(self,system,content):
        if self.conscious is not None:
            self.conscious["contributions"][system]=content
        return self.conscious
    def broadcast(self):
        return self.conscious
