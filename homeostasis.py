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
    # ---- expression: composed from the state, no phrase lists ----
    # No pre-written feeling lines and no band phrases: every
    # clause is built at call time from measured relations --
    # how far the leading need sits below where it settles, how
    # close the runner-up is, which way and how fast each has
    # moved across the recorded history, what the last input
    # appraised as and how strongly, what has been fed and
    # still leads, and what is in front of the mind (focus /
    # activity, and whether that activity fits the leading
    # need). Clause choice, order, verbs and comparatives all
    # follow those values, so two different states cannot read
    # the same and the same state always reads identically.
    # The only fixed vocabulary is one emotion noun per need.
    _EMOTION={"seek":"curiosity","safety":"caution",
              "play":"playfulness","care":"loneliness",
              "calm":"unrest","rage":"frustration",
              "grief":"sadness"}
    def express(self,context=None):
        d=self.deficits()
        ranked=sorted(NEEDS,key=lambda k:(-d[k],NEEDS.index(k)))
        top,second=ranked[0],ranked[1]
        deficit,runner=d[top],d[second]
        e1,e2=self._EMOTION[top],self._EMOTION[second]
        pts=lambda x:int(round(x*100))
        ctx=context if isinstance(context,dict) else {}
        focus=str(ctx.get("focus") or "").strip().lower()
        if not (focus.isalpha() and len(focus)>=3):
            focus=""
        activity=str(ctx.get("activity") or "").strip().lower()
        if activity not in ACTIVITY.values():
            activity=""
        # main clause: shape follows the relation between the
        # leading deficit, the runner-up and the fullest need
        if deficit<0.02:
            fullest=max(NEEDS,key=lambda k:self.v[k]-self.BASE[k])
            surplus=self.v[fullest]-self.BASE[fullest]
            main=(f"nothing presses hard: the nearest "
                  f"shortfall is {e1}, {pts(deficit)} points "
                  f"under where {top} settles")
            if surplus>=0.03:
                main+=(f", and {fullest} sits {pts(surplus)} "
                       f"points above its settling level")
        elif runner>=0.03 and deficit-runner<=0.04:
            main=(f"{e1} and {e2} are nearly level, "
                  f"{pts(deficit)} points short against "
                  f"{pts(runner)}")
        elif runner<0.03:
            main=(f"{e1} stands by itself, {pts(deficit)} "
                  f"points short while every other need is "
                  f"within {pts(runner)} points of settled")
        else:
            verb=("dwarfs" if deficit>=2.5*runner else
                  "leads")
            main=(f"{e1} {verb} {e2}, {pts(deficit)} points "
                  f"short against {pts(runner)}")
        if focus and top in ("seek","play") and deficit>=0.02:
            main+=f", pointed at {focus}"
        signals=[(deficit+0.06,"main",main)]
        # trajectory: direction, size, span, and how the
        # runner-up moved over the same span
        if self._history:
            span=min(8,len(self._history))
            past=self._history[-span]
            delta=self.v[top]-past.get(top,self.v[top])
            delta2=self.v[second]-past.get(second,self.v[second])
            if abs(delta)>=0.04:
                move="eased" if delta>0 else "deepened"
                clause=(f"{e1} has {move} {pts(abs(delta))} "
                        f"points since "
                        f"{'the last moment' if span==1 else f'{span} moments ago'}")
                if abs(delta2)>=0.04:
                    if (delta2>0)!=(delta>0):
                        clause+=f" while {e2} moved the other way"
                    elif abs(delta2)>abs(delta):
                        clause+=f", {e2} moving faster still"
                    else:
                        clause+=f", {e2} trailing behind it"
                signals.append((abs(delta),"trajectory",clause))
            vals=[h.get(top,self.v[top])
                  for h in self._history[-12:]]
            swing=max(vals)-min(vals)
            if any(k=="trajectory" for _,k,_ in signals):
                swing=0.05  # movement already said; no echo
            if swing>=0.12:
                signals.append((swing/2,"volatility",
                    f"{e1} has swung {pts(swing)} points across "
                    f"the last {len(vals)} moments"))
            elif swing<=0.02 and len(self._history)>=6:
                signals.append((0.03,"volatility",
                    f"{e1} has barely moved, {pts(swing)} points "
                    f"across {len(vals)} moments"))
        # appraisal: strongest dimension, its strength, and
        # what it did to the balance / arousal
        a=self._last_appraisal or {}
        dims=[k for k in ("threat","loss","blockage",
                          "connection","success","play")
              if a.get(k,0)>=0.2]
        if dims:
            dim=max(dims,key=lambda k:a[k])
            clause=(f"the last input carried {dim} at "
                    f"{pts(a[dim])}%")
            valence=a.get("valence",0)
            if abs(valence)>=0.3:
                clause+=(f", leaving the balance "
                         f"{'warm' if valence>0 else 'cold'} "
                         f"by {pts(abs(valence))} points")
            elif a.get("arousal",0)>=0.5:
                clause+=(f" and stirred arousal to "
                         f"{pts(a['arousal'])}%")
            signals.append((0.14*a[dim],"appraisal",clause))
        # fed and still leading: serving history against deficit
        if self.served.get(top,0)>=3 and deficit>=0.08:
            signals.append((0.05,"served",
                f"{top} has been fed {self.served[top]} times "
                f"and still leads"))
        if focus and top not in ("seek","play"):
            signals.append((0.045,"context",
                f"{focus} has to wait behind {e1}"
                if deficit>=0.18 else
                f"{focus} shares the front with {e1}"))
        elif activity:
            fits=ACTIVITY[top]==activity
            signals.append((0.04,"context",
                f"{activity} {'fits' if fits else 'runs against'} "
                f"the {e1} in front"))
        signals.sort(key=lambda x:-x[0])
        chosen=signals[:2]
        first=chosen[0][2]
        text=first[0].upper()+first[1:]
        if len(chosen)>1:
            joiner=", " if chosen[0][1]!="main" else "; "
            text+=joiner+chosen[1][2]
        return text+"."
