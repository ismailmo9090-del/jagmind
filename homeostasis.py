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
        "I am not curious right now",
        "I want to know a little more",
        "Curiosity is tugging at me",
        "I keep reaching for what I do not know",
        "Not knowing itches badly"),
      "safety":("caution",
        "I feel steady and safe",
        "I am a little on guard",
        "I do not feel safe enough",
        "I feel unsafe",
        "I feel exposed and unsafe"),
      "play":("playfulness",
        "Play can wait for now",
        "I would enjoy playing a little",
        "I want to play with ideas",
        "Play keeps pulling at my attention",
        "I am restless to play freely"),
      "care":("loneliness",
        "I feel accompanied",
        "Company would warm this",
        "It feels empty around me",
        "I feel alone without connection",
        "I feel alone and need connection"),
      "calm":("unrest",
        "I feel settled",
        "I am slightly unsettled",
        "I feel restless inside",
        "Rest will not come easily",
        "I am wrung out and need rest"),
      "rage":("frustration",
        "Nothing feels blocked",
        "Something small blocks me",
        "Something is blocked and I want to push through",
        "A blockage frustrates me",
        "This wall frustrates me deeply"),
      "grief":("sadness",
        "No loss presses on me",
        "A faint sadness lingers",
        "I miss what was here",
        "The missing thing keeps returning",
        "Grief is close to the surface")}
    _SECOND={"seek":"curiosity","safety":"caution",
             "play":"playfulness","care":"loneliness",
             "calm":"unrest","rage":"frustration",
             "grief":"sadness"}
    _APPRAISED={
      "threat":"the last input felt threatening",
      "loss":"the last input was about loss",
      "blockage":"the last input hit a blockage",
      "connection":"the last input felt like connection",
      "success":"the last input went well",
      "play":"the last input invited play"}
    _ACTIVITY={"explore":"exploring","social":"thinking about people",
               "imagine":"imagining","reflect":"reflecting",
               "wander":"wandering","blend":"blending ideas"}
    def express(self,context=None):
        # Composed from the state of this moment, not a fixed
        # frame: clauses are built from each live signal
        # (dominant deficit + its exact intensity, runner-up,
        # trajectory direction/rate, last appraisal + strength,
        # task focus/activity) and ordered by salience, so a
        # state led by appraisal reads differently from one led
        # by trajectory or by the task in front of the mind.
        # Compact: the expression rides in task payloads twice.
        d=self.deficits()
        ranked=sorted(NEEDS,key=lambda k:(-d[k],NEEDS.index(k)))
        top,second=ranked[0],ranked[1]
        deficit=d[top]
        name=self._VOICE[top][0]
        ctx=context if isinstance(context,dict) else {}
        focus=str(ctx.get("focus") or "").strip().lower()
        if not (focus.isalpha() and len(focus)>=3):
            focus=""
        activity=self._ACTIVITY.get(str(ctx.get("activity") or ""))
        # main clause: the voice phrase for this exact deficit
        # band. Magnitude used to ride on an intensity adverb
        # that was stripped whenever a modifier clause was
        # present, so deficit 0.62 and 0.32 read identically;
        # the band phrase itself now carries the magnitude.
        band=(0 if deficit<0.02 else 1 if deficit<0.08 else
              2 if deficit<0.18 else 3 if deficit<0.35 else 4)
        phrase=self._VOICE[top][1+band]
        if focus and top in ("seek","play") and deficit>=0.02:
            main=(f"I want to understand {focus}"
                  if top=="seek" else
                  f"I want to play with {focus}")
        else:
            main=(phrase if phrase.startswith("I ")
                  else phrase[0].lower()+phrase[1:])
        signals=[(deficit+0.06,"main",main)]
        if d[second]>=0.03:
            signals.append((d[second],"second",
                            f"{self._SECOND[second]} beneath"))
            if deficit-d[second]<=0.04:
                signals.append((d[second]+0.02,"mixed",
                                f"{name} and "
                                f"{self._SECOND[second]} "
                                f"pull together"))
        if len(self._history)>=6:
            vals=[h.get(top,self.v[top])
                  for h in self._history[-12:]]
            swing=max(vals)-min(vals)
            if swing>=0.12:
                signals.append((swing/2,"volatility",
                                f"{name} has been swinging"))
            elif swing<=0.02:
                signals.append((0.03,"volatility",
                                f"{name} has held steady"))
        if self._history:
            past=self._history[-min(8,len(self._history))]
            delta=self.v[top]-past.get(top,self.v[top])
            rate=("fast" if abs(delta)>=0.15 else
                  "steadily" if abs(delta)>=0.07 else "slowly")
            if delta>=0.04:
                signals.append((delta,"trajectory",
                                f"my {name} easing {rate}"))
            elif delta<=-0.04:
                signals.append((-delta,"trajectory",
                                f"my {name} deepening {rate}"))
            else:
                steady=(self.v["safety"]+self.v["calm"]
                        -past.get("safety",self.v["safety"])
                        -past.get("calm",self.v["calm"]))
                if steady>=0.06:
                    signals.append((steady/2,"trajectory",
                                    "growing steadier"))
                elif steady<=-0.06:
                    signals.append((-steady/2,"trajectory",
                                    "growing less steady"))
        a=self._last_appraisal or {}
        dims=[k for k in self._APPRAISED if a.get(k,0)>=0.2]
        if dims:
            dim=max(dims,key=lambda k:a[k])
            strength="strongly" if a[dim]>=0.5 else "faintly"
            _dim_noun={"threat":"a threat","loss":"loss",
                       "blockage":"a blockage",
                       "connection":"connection",
                       "success":"success","play":"play"}[dim]
            valence=a.get("valence",0)
            left=(" and it left me warmer" if valence>=0.3 else
                  " and it left me colder" if valence<=-0.3
                  else "")
            signals.append((0.14*a[dim],"appraisal",
                            f"last input felt {strength} "
                            f"like {_dim_noun}{left}"))
        if activity and not focus:
            signals.append((0.04,"context",f"while {activity}"))
        elif focus and top not in ("seek","play"):
            signals.append((0.045,"context",
                            f"my attention is on {focus}"))
        signals.sort(key=lambda x:-x[0])
        chosen=signals[:2]
        # main clause keeps its verb; a leading modifier clause
        # is capitalised and the main follows after a comma
        first=chosen[0][2]
        text=first[0].upper()+first[1:]
        if len(chosen)>1:
            joiner=", " if chosen[0][1]!="main" else "; "
            text+=joiner+chosen[1][2]
        return text+"."
