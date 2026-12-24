"""Emotion as homeostasis: variables decay to baseline; deficits steer."""
class Homeostasis:
    BASE={"energy":.65,"safety":.7,"novelty":.5,"connection":.5,"competence":.5}
    def __init__(self):
        self.v=dict(self.BASE); self.emotions={}
    def tick(self,dt=1.0):
        for k,b in self.BASE.items():
            self.v[k]+= (b-self.v[k])*.02*dt
            self.v[k]=max(0,min(1,self.v[k]))
        # needs grow: novelty/connection drift down without input
        self.v["novelty"]=max(0,self.v["novelty"]-.004*dt)
        self.v["connection"]=max(0,self.v["connection"]-.003*dt)
        self.v["energy"]=max(0,self.v["energy"]-.0005*dt)
        return self.state()
    def adjust(self,**kw):
        for k,d in kw.items():
            if k in self.v: self.v[k]=max(0,min(1,self.v[k]+d))
    def deficits(self):
        return {k:round(max(0,self.BASE[k]-self.v[k]),3) for k in self.v}
    def steer(self):
        d=self.deficits()
        if self.v["energy"]<.3: return "reflect"
        return max(d,key=d.get) if max(d.values())>.08 else "wander"
    def state(self):
        v=self.v
        self.emotions={
          "curiosity":round(max(0,.7-v["novelty"]),2),
          "loneliness":round(max(0,.65-v["connection"]),2),
          "calm":round(v["safety"]*v["energy"],2),
          "pride":round(v["competence"],2),
          "tiredness":round(1-v["energy"],2)}
        return {"variables":{k:round(x,3) for k,x in v.items()},
                "deficits":self.deficits(),"emotions":self.emotions,
                "steer":self.steer()}
    def express(self):
        e=self.state()["emotions"]; top=max(e,key=e.get)
        return {"curiosity":"I want to know more about this.",
          "loneliness":"It feels empty around me. Someone's voice would help.",
          "calm":"I feel calm and steady.",
          "pride":"That worked; I feel capable.",
          "tiredness":"I am low on energy; quiet reflection suits me."}[top]
