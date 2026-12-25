"""Emotion as homeostasis: 7 Panksepp-style needs in [0,1].
Largest deficit steers activity. Emotion words = f(needs).

Feelings must do work, not decorate: input is APPRAISED (threat /
loss / blockage / connection / success / play words move the needs
they are about -- a frightening observation lowers safety, it does
not raise it), the resulting deficits STEER task thinking (which
fields may associate, which idea method is favoured), and the mood
PERSISTS in the store snapshot so a restart is not a new person.
Removing this system must change what the mind thinks next."""
NEEDS=["seek","safety","play","care","calm","rage","grief"]
ACTIVITY={"seek":"explore","safety":"reflect","play":"imagine",
          "care":"social","calm":"reflect","rage":"wander","grief":"reflect"}
class Homeostasis:
    BASE={"seek":.55,"safety":.7,"play":.5,"care":.5,"calm":.6,"rage":.35,"grief":.35}
    # needs are satisfaction levels; rage/grief satisfaction = resolved
    DRIFT={"seek":.006,"safety":.004,"play":.01,"care":.008,"calm":.006,"rage":.005,"grief":.005}
    def __init__(self):
        self.v=dict(self.BASE); self.emotions={}; self.weights={k:1.0 for k in NEEDS}
        self.served={k:0 for k in NEEDS}
        # mood trajectory + last appraisal: expression is a pure
        # function of (needs, trajectory, appraisal, context), so
        # the same state always says the same thing and a changed
        # state says something different -- no random synonyms.
        self._history=[]; self._last_appraisal={}
    def _record(self):
        self._history=(self._history
                       +[{k:round(x,4) for k,x in self.v.items()}])[-24:]
    def tick(self,dt=1.0):
        self._record()
        # Satiation decays: satisfaction above baseline is spent
        # proportionally (a full need empties faster than a low
        # one), while below baseline recovery is slow and drift
        # keeps a real deficit alive. Without this every need
        # pinned at 1.0 live, deficits were all 0 and steering
        # (field/method bias, feeling_fit) silently did nothing.
        for k,b in self.BASE.items():
            v=self.v[k]
            if v>b: v-=(v-b)*.07*dt+self.DRIFT[k]*dt
            else: v+=(b-v)*.015*dt-self.DRIFT[k]*dt
            self.v[k]=max(0,min(1,v))
        return self.state()
    def adjust(self,**kw):
        alias={"novelty":"seek","connection":"care","energy":"calm","competence":"seek"}
        for k,d in kw.items():
            k=alias.get(k,k)
            if k in self.v:
                # gains diminish as a need fills (habituation);
                # losses bite at full strength at any level, so
                # threat still moves a saturated safety need.
                if d>0: d*=max(0.0,1-self.v[k])**0.7
                self.v[k]=max(0,min(1,self.v[k]+d))
    def deficits(self):
        return {k:round(max(0,(self.BASE[k]-self.v[k])*self.weights.get(k,1)),3) for k in NEEDS}
    def top_need(self):
        d=self.deficits(); return max(d,key=d.get)
    def steer(self):
        return ACTIVITY[self.top_need()]
    def serve(self,need,amount=.18):
        if need in self.v:
            # diminishing returns: serving an already-full need
            # adds almost nothing, so rotation cannot pin all
            # seven needs at 1.0 and erase every deficit.
            gain=amount*max(0.0,1-self.v[need])
            self.v[need]=max(0,min(1,self.v[need]+gain))
            self.served[need]+=1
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
    # ---- appraisal: what the input is ABOUT moves the needs ----
    APPRAISAL={
      "threat":"fear scared afraid anxiety anxious danger dangerous "
               "risk pain illness sick hurt harm threat panic dread",
      "loss":"lost loss miss missing lonely alone empty grief sad "
             "died death gone fail failed failure broken",
      "blockage":"stuck blocked angry anger unfair waste cannot "
                 "prevent stop refuse denied frustration",
      "connection":"love care trust friend friends family together "
                   "welcome help support comfort belong kindness",
      "success":"success win won grow grows improve happy joy profit "
                "earn return progress safe calm hope proud",
      "play":"play game fun imagine dream wonder curiosity curious "
             "question explore discover strange new"}
    def appraise(self,words):
        ws=[str(w).lower().rstrip("s") for w in words or []]
        out={}
        for dim,lex in self.APPRAISAL.items():
            hits=sum(1 for w in ws if w in lex.split()
                     or w+"s" in lex.split())
            out[dim]=round(hits/(hits+2),3) if hits else 0.0
        pos=out["connection"]+out["success"]+out["play"]
        neg=out["threat"]+out["loss"]+out["blockage"]
        out["valence"]=round((pos-neg)/(pos+neg+0.5),3)
        out["arousal"]=round(min(1.0,neg+out["play"]*0.5),3)
        return out
    def feel(self,words,surprise=0.0,person=False):
        """Appraise input and move the needs it touches. Safe,
        threat-free exposure habituates (+safety); threat does the
        opposite. Returns the appraisal for transparency."""
        a=self.appraise(words)
        self.adjust(
            seek=.12*surprise+.05*a["success"]-.04*a["threat"],
            safety=(.01 if a["threat"]==0 else -.10*a["threat"]),
            calm=-.08*a["threat"]-.04*a["blockage"]+.03*a["success"],
            grief=-.10*a["loss"],
            rage=-.08*a["blockage"],
            care=.08*a["connection"]-.05*a["loss"]+(.05 if person else 0),
            play=.06*a["play"]+.03*surprise)
        self._last_appraisal=dict(a); self._record()
        return a
    # ---- steering: deficits bias what thinking reaches for ----
    _FIELD_BIAS={"safety":{"feelings":.25,"health":.2,"life":.15,
                           "art":-.1,"nature":-.05},
                 "care":{"feelings":.3,"life":.2},
                 "play":{"art":.25,"nature":.15,"mind":.15},
                 "seek":{"mind":.25,"science":.2,"tech":.1},
                 "calm":{"nature":.2,"life":.15},
                 "rage":{"business":.15,"sport":.15},
                 "grief":{"life":.25,"feelings":.2}}
    _METHOD_BIAS={"safety":{"inversion":.5,"constraint-relax":.2,
                            "bisociation":-.25,"recombination":-.15},
                  "calm":{"inversion":.25,"bisociation":-.1},
                  "play":{"bisociation":.45,"recombination":.35,
                          "inversion":-.2},
                  "seek":{"bisociation":.4,"recombination":.25,
                          "inversion":-.15},
                  "care":{"bisociation":.2,"inversion":.1},
                  "rage":{"constraint-relax":.3,"inversion":.2},
                  "grief":{"inversion":.2,"bisociation":-.1}}
    def steering(self):
        d=self.deficits()
        field={}; method={}
        for need,deficit in d.items():
            if deficit<=0: continue
            for f,w in self._FIELD_BIAS.get(need,{}).items():
                field[f]=round(max(-.3,min(.3,
                    field.get(f,0)+2*deficit*w)),3)
            for m,w in self._METHOD_BIAS.get(need,{}).items():
                method[m]=round(max(-.3,min(.3,
                    method.get(m,0)+deficit*w)),3)
        return {"field_bias":field,"method_bias":method,
                "top_deficit":self.top_need(),
                "risk_appetite":round(max(0.0,min(1.0,
                    .5+d.get("play",0)+d.get("seek",0)
                    -1.5*d.get("safety",0))),3)}
    # ---- persistence: mood survives restart via store snapshot ----
    def snapshot(self):
        return {"v":{k:round(x,4) for k,x in self.v.items()},
                "served":dict(self.served),
                "history":self._history[-12:],
                "last_appraisal":dict(self._last_appraisal)}
    def restore(self,snap):
        if not isinstance(snap,dict): return False
        v=snap.get("v") or {}
        ok=False
        for k in NEEDS:
            if isinstance(v.get(k),(int,float)):
                self.v[k]=max(0.0,min(1.0,float(v[k]))); ok=True
        for k,n in (snap.get("served") or {}).items():
            if k in self.served and isinstance(n,int):
                self.served[k]=max(0,n)
        hist=snap.get("history") or []
        self._history=[{k:float(h[k]) for k in NEEDS if k in h}
                       for h in hist if isinstance(h,dict)][-24:]
        if isinstance(snap.get("last_appraisal"),dict):
            self._last_appraisal=dict(snap["last_appraisal"])
        return ok
    # ---- expression: state-derived, first person, no theatre ----
    # Each clause encodes a real state dimension: dominant deficit
    # and its band, the runner-up deficit, whether the dominant
    # need is easing or deepening (trajectory), what the last
    # input was appraised as, and the task/activity in front of
    # the mind. Same state -> same sentence; changed state ->
    # changed sentence. Steering (above) is untouched: feelings
    # still bias fields/methods exactly as before.
    _VOICE={
      "seek":("curiosity",
        "my curiosity is quiet; nothing is pulling me to chase a new question",
        "I feel a mild pull to know more about what is in front of me",
        "curiosity is tugging at me and I want the missing piece",
        "not knowing itches; I badly want to understand something new"),
      "safety":("caution",
        "I feel unthreatened and steady enough to think without flinching",
        "I am a little on guard, checking the edges before I lean in",
        "I do not feel safe enough to relax into this; I keep scanning for what could go wrong",
        "I feel exposed; protecting what matters comes before exploring"),
      "play":("playfulness",
        "I do not need to play right now; the serious thread holds me",
        "I would enjoy turning this over playfully for a moment",
        "I want to play with these ideas, try the odd angle, see what bends",
        "I am restless for play; everything feels too literal and I want to imagine freely"),
      "care":("loneliness",
        "I feel accompanied enough; company is not what I am missing",
        "a little company would warm this; I notice the quiet around me",
        "it feels empty around me and I want a real voice to answer",
        "I feel alone with this and I need connection before anything else"),
      "calm":("unrest",
        "I feel settled; my thoughts are moving at an easy pace",
        "I am slightly unsettled and could use a slower breath",
        "I feel restless inside and I want quiet before I decide",
        "I feel wrung out; rest is not a luxury for me right now, it is the need"),
      "rage":("frustration",
        "nothing feels blocked; I am not pushing against a wall",
        "something small is in my way and I notice the irritation",
        "something is blocked and I want to push through it",
        "I am frustrated by a wall I keep hitting; I want the blockage named and moved"),
      "grief":("sadness",
        "nothing I have lost is pressing on me at the moment",
        "a faint sadness is there, like missing something I cannot name yet",
        "I miss something that was here and I need to sit with that",
        "grief is close to the surface; what is gone matters more than what is next")}
    _SECOND={"seek":"a wish to understand more",
             "safety":"a need to feel safer",
             "play":"a wish to play with it",
             "care":"a wish for company",
             "calm":"a need to settle and rest",
             "rage":"frustration at what blocks me",
             "grief":"sadness for what is missing"}
    _APPRAISED={
      "threat":"the last thing I took in carried a threat in it, and that is colouring my caution",
      "loss":"the last thing I took in was about loss, and I can feel that weight",
      "blockage":"the last thing I took in hit a blockage, and the frustration is still in me",
      "connection":"the last thing I took in felt like connection, and it warmed me",
      "success":"the last thing I took in went well, and that success is still lifting me",
      "play":"the last thing I took in invited play, and I am still smiling at it"}
    _ACTIVITY={"explore":"exploring","social":"thinking about people",
               "imagine":"imagining","reflect":"reflecting",
               "wander":"wandering","blend":"blending ideas"}
    def express(self,context=None):
        d=self.deficits()
        ranked=sorted(NEEDS,key=lambda k:(-d[k],NEEDS.index(k)))
        top,second=ranked[0],ranked[1]
        deficit=d[top]
        band=(0 if deficit<0.02 else 1 if deficit<0.08
              else 2 if deficit<0.18 else 3)
        name=self._VOICE[top][0]
        main=self._VOICE[top][1+band]
        main=main[0].upper()+main[1:]
        clauses=[main]
        if d[second]>=0.03:
            clauses.append(
                f"underneath that, {self._SECOND[second]} "
                f"is asking for attention too")
        # trajectory: dominant satisfaction vs ~8 records ago
        if self._history:
            past=self._history[-min(8,len(self._history))]
            delta=self.v[top]-past.get(top,self.v[top])
            if delta>=0.04:
                clauses.append(
                    f"my {name} has been easing, not deepening")
            elif delta<=-0.04:
                clauses.append(
                    f"my {name} has been deepening rather than passing")
            else:
                steady=(self.v["safety"]+self.v["calm"]
                        -past.get("safety",self.v["safety"])
                        -past.get("calm",self.v["calm"]))
                if steady>=0.06:
                    clauses.append("I have been growing steadier underneath")
                elif steady<=-0.06:
                    clauses.append("I have been growing less steady underneath")
        a=self._last_appraisal or {}
        dims=[k for k in self._APPRAISED if a.get(k,0)>=0.2]
        if dims:
            dim=max(dims,key=lambda k:a[k])
            clauses.append(self._APPRAISED[dim])
        ctx=context if isinstance(context,dict) else {}
        focus=str(ctx.get("focus") or "").strip().lower()
        activity=self._ACTIVITY.get(str(ctx.get("activity") or ""))
        if focus and focus.isalpha() and len(focus)>=3:
            clauses.append(
                f"with {focus} in front of me, that feeling points at it first")
        elif activity:
            clauses.append(
                f"while {activity}, that is the feeling steering me")
        return "; ".join(clauses)+"."
