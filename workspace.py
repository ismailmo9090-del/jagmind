"""Global workspace: the only bus. Candidates compete by salience;
winner broadcast to all systems, each may contribute back."""
import time
class Workspace:
    def __init__(self, slots=5):
        self.slots_n=slots; self.slots=[]; self.conscious=None
        self.history=[]; self.last_winner=None
    def compete(self,bids,weights=None):
        w=weights or {}
        scored=[]
        for b in bids:
            s=(w.get("prediction_error",w.get("error",.35))*b.get("prediction_error",0)
               +w.get("goal_relevance",w.get("goal",.25))*b.get("goal_relevance",0)
               +w.get("emotional_intensity",w.get("affect",.20))*b.get("emotional_intensity",0)
               +w.get("novelty",.20)*b.get("novelty",0)
               + b.get("somatic_bias",0))
            if b["name"]==self.last_winner: s*=.55
            scored.append({**b,"salience":round(s,4)})
        scored.sort(key=lambda x:-x["salience"])
        self.slots=scored[:self.slots_n]
        winner=scored[0] if scored else None
        if winner:
            self.last_winner=winner["name"]
            self.conscious={"winner":winner,"slots":self.slots,
                            "contributions":{},"ts":time.time()}
            self.history=(self.history+[self.conscious])[-50:]
        return winner,scored
    def contribute(self,system,content):
        if self.conscious is not None:
            self.conscious["contributions"][system]=content
        return self.conscious
    def broadcast(self):
        return self.conscious
