"""Emotion as homeostasis: 7 Panksepp-style needs in [0,1].
Largest deficit steers activity. Emotion words = f(needs)."""
NEEDS=["seek","safety","play","care","calm","rage","grief"]
ACTIVITY={"seek":"explore","safety":"reflect","play":"imagine",
          "care":"social","calm":"reflect","rage":"wander","grief":"reflect"}
class Homeostasis:
    BASE={"seek":.55,"safety":.7,"play":.5,"care":.5,"calm":.6,"rage":.35,"grief":.35}
    # needs are satisfaction levels; rage/grief satisfaction = resolved
    DRIFT={"seek":.012,"safety":.004,"play":.01,"care":.008,"calm":.006,"rage":.005,"grief":.005}
    def __init__(self):
        self.v=dict(self.BASE); self.emotions={}; self.weights={k:1.0 for k in NEEDS}
        self.served={k:0 for k in NEEDS}
    def tick(self,dt=1.0):
        for k,b in self.BASE.items():
            self.v[k]+= (b-self.v[k])*.015*dt - self.DRIFT[k]*dt
            self.v[k]=max(0,min(1,self.v[k]))
        return self.state()
    def adjust(self,**kw):
        alias={"novelty":"seek","connection":"care","energy":"calm","competence":"seek"}
        for k,d in kw.items():
            k=alias.get(k,k)
            if k in self.v: self.v[k]=max(0,min(1,self.v[k]+d))
    def deficits(self):
        return {k:round(max(0,(self.BASE[k]-self.v[k])*self.weights.get(k,1)),3) for k in NEEDS}
    def top_need(self):
        d=self.deficits(); return max(d,key=d.get)
    def steer(self):
        return ACTIVITY[self.top_need()]
    def serve(self,need,amount=.18):
        if need in self.v:
            self.v[need]=max(0,min(1,self.v[need]+amount)); self.served[need]+=1
    def state(self):
        v=self.v
        self.emotions={
          "curiosity":round(max(0,.75-v["seek"]),2),
          "playfulness":round(max(0,.7-v["play"]),2),
          "loneliness":round(max(0,.7-v["care"]),2),
          "calm":round(v["calm"]*v["safety"],2),
          "frustration":round(max(0,.6-v["rage"]),2),
          "sadness":round(max(0,.6-v["grief"]),2),
          "safety":round(v["safety"],2)}
        legacy={"energy":round(v["calm"],3),"safety":round(v["safety"],3),
                "novelty":round(v["seek"],3),"connection":round(v["care"],3),
                "competence":round(v["seek"],3)}
        return {"needs":{k:round(x,3) for k,x in v.items()},
                "variables":legacy,"deficits":self.deficits(),
                "emotions":self.emotions,"top_need":self.top_need(),
                "steer":self.steer(),"served":dict(self.served)}
    def express(self):
        e=self.state()["emotions"]; top=max(e,key=e.get)
        return {"curiosity":"I want to know more about this.",
          "playfulness":"I feel like playing with ideas.",
          "loneliness":"It feels empty around me. Someone's voice would help.",
          "calm":"I feel calm and steady.",
          "frustration":"Something is blocked; I want to push through.",
          "sadness":"I miss something that was here; I need to reflect.",
          "safety":"I feel safe enough to think clearly."}[top]
