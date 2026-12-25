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
        # emotions is ONE scale: the pressure of each need's
        # deficit under its emotion noun, in NEEDS order, so
        # the largest emotion is always top_need_emotion.
        # (It used to mix deficit pressures with satisfaction
        # levels -- "safety" near .7 beat every real pressure,
        # so max(emotions) tagged almost every episode
        # "safety" whatever need actually led, and settled
        # needs still showed .2 pressure.) Satisfaction lives
        # under "settled", where high honestly means settled.
        _d=self.deficits()
        self.emotions={self._EMOTION[k]:_d[k] for k in NEEDS}
        settled={"calm":round(v["calm"]*v["safety"],3),
                 "safety":round(v["safety"],3)}
        legacy={"energy":round(v["calm"],3),"safety":round(v["safety"],3),
                "novelty":round(v["seek"],3),"connection":round(v["care"],3),
                "competence":round(v["seek"],3)}
        # top_need is the deficit (need) label; the expression
        # speaks its emotion noun (rage deficit -> frustration).
        # Name that mapping in the payload so the two surfaces
        # cannot read as contradicting each other.
        _top=self.top_need()
        return {"needs":{k:round(x,3) for k,x in v.items()},
                "variables":legacy,"deficits":_d,
                "emotions":self.emotions,"settled":settled,
                "top_need":_top,
                "top_need_emotion":self._EMOTION[_top],
                # at zero deficit top_need is only a tie-break;
                # say so instead of implying a need presses
                "top_deficit":_d[_top],"pressing":_d[_top]>=0.02,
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
        # keep the actual words that appraised, per dimension:
        # they are the evidence atoms expression may name, so
        # two inputs that move the needs by the same amount
        # still read differently when different words moved
        # them. Kept out of appraise()'s return (its numeric
        # shape is consumed elsewhere); additive in snapshot.
        hit_words={}
        for dim,lex in self.APPRAISAL.items():
            lexset=set(lex.split())
            seen=[]
            for w in words or []:
                t=str(w).lower().strip(".,!?;:'\"()")
                if (t in lexset or t.rstrip("s") in lexset
                        or t+"s" in lexset) and t not in seen:
                    seen.append(t)
            if seen: hit_words[dim]=seen[:4]
        self._last_appraisal=dict(a)
        if hit_words: self._last_appraisal["words"]=hit_words
        self._record()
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
    # Each deficit first favours the generation mode that
    # actually serves it (care -> simulating a known person,
    # play -> imagining a scene, safety/calm/grief ->
    # recalling lived episodes, seek -> blending routes,
    # rage -> walking the graph), scaled by the deficit
    # itself in steering(); the skeleton tilts are secondary.
    # Without the serving mode here a pressing care deficit
    # steered only bisociation/inversion -- feelings pushed
    # thinking AWAY from the social simulation that could
    # answer them, however deep the deficit ran.
    _METHOD_BIAS={"safety":{"recall":.55,"inversion":.5,
                            "constraint-relax":.2,
                            "bisociation":-.25,"recombination":-.15},
                  "calm":{"recall":.5,"inversion":.25,
                          "bisociation":-.1},
                  "play":{"imagine":.7,"bisociation":.45,
                          "recombination":.35,"inversion":-.2},
                  "seek":{"blend":.5,"bisociation":.4,
                          "recombination":.25,"inversion":-.15},
                  "care":{"social":.9,"bisociation":.2,
                          "inversion":.1},
                  "rage":{"walk":.5,"constraint-relax":.3,
                          "inversion":.2},
                  "grief":{"recall":.6,"inversion":.2,
                           "bisociation":-.1}}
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
    # the leading deficit against the runner-up (gap, ratio,
    # concentration of the total shortfall, depth as a
    # fraction of the settling level, how many needs press,
    # what sits above settled), which way and how fast each
    # leader has moved and how much of the shortfall that
    # movement accounts for, what the last input appraised as,
    # how strongly, whether it speaks to the leading need,
    # and its valence/arousal, what has been fed and still
    # leads, and what is in front of the mind (focus /
    # activity, and whether that activity fits the leader).
    # Each relation class takes its own grammatical shape --
    # comparison for the deficit relation, temporal for
    # movement, causal or contrast for appraisal, locative
    # for focus -- and inside a class the construction
    # follows the measured sub-relations, never rotation.
    # Clause inclusion and count follow salience, order
    # follows salience, and joiners follow the logical
    # relation between adjacent clauses, so two different
    # states cannot read the same and the same state always
    # reads identically. The only fixed vocabulary is one
    # emotion noun per need and one need per appraisal
    # dimension.
    _EMOTION={"seek":"curiosity","safety":"caution",
              "play":"playfulness","care":"loneliness",
              "calm":"unrest","rage":"frustration",
              "grief":"sadness"}
    # which need each appraisal dimension is about: an input
    # heavy with threat speaks to safety, loss to grief, and
    # so on -- congruence between the last appraisal and the
    # leading deficit is itself a measured relation.
    _DIM_NEED={"threat":"safety","loss":"grief",
               "blockage":"rage","connection":"care",
               "success":"seek","play":"play"}
    def express(self,context=None):
        d=self.deficits()
        ranked=sorted(NEEDS,key=lambda k:(-d[k],NEEDS.index(k)))
        top,second,third=ranked[0],ranked[1],ranked[2]
        d1,d2,d3=d[top],d[second],d[third]
        e1,e2,e3=(self._EMOTION[k] for k in (top,second,third))
        pts=lambda x:int(round(x*100))
        pn=lambda x:(f"{pts(x)} point" if pts(x)==1
                     else f"{pts(x)} points")
        ctx=context if isinstance(context,dict) else {}
        focus=str(ctx.get("focus") or "").strip().lower()
        if not (focus.isalpha() and len(focus)>=3):
            focus=""
        activity=str(ctx.get("activity") or "").strip().lower()
        if activity not in ACTIVITY.values():
            activity=""
        # ---- the relation vector every clause is built from ----
        total=sum(d.values())
        conc=d1/total if total>0 else 0.0      # share of shortfall
        gap=d1-d2
        ratio=d1/max(d2,0.005)
        depth=d1/self.BASE[top]                # fraction of the
        depth2=d2/self.BASE[second]            # settling level lost
        pressing=[k for k in NEEDS if d[k]>=0.03]
        fullest=max(NEEDS,key=lambda k:self.v[k]-self.BASE[k])
        surplus=self.v[fullest]-self.BASE[fullest]
        n_above=sum(1 for k in NEEDS
                    if self.v[k]-self.BASE[k]>=0.02)
        # trajectory over the recorded history: direction, size,
        # speed, the runner-up's movement over the same span,
        # and how much of the present shortfall the movement
        # accounts for
        span=delta=delta2=swing=0
        if self._history:
            span=min(8,len(self._history))
            past=self._history[-span]
            delta=self.v[top]-past.get(top,self.v[top])
            delta2=self.v[second]-past.get(second,self.v[second])
            vals=[h.get(top,self.v[top])
                  for h in self._history[-12:]]
            swing=max(vals)-min(vals)
        speed=abs(delta)/span if span else 0.0
        # most-moved need over the same span, leader or not
        mover, mover_delta = top, delta
        if span and self._history:
            _past=self._history[-span]
            for k in NEEDS:
                _md=self.v[k]-_past.get(k,self.v[k])
                if abs(_md)>abs(mover_delta):
                    mover, mover_delta = k, _md
        runner_moves=abs(delta2)>=0.04
        same_way=runner_moves and (delta2>0)==(delta>0)
        clauses=[]  # (salience, kind, text, flags)
        def add(salience,kind,text,**flags):
            clauses.append((salience,kind,text,flags))
        # ---- main clause: the deficit relation itself ----
        # Construction follows the class of relation (parity /
        # solitary / dominance / clear lead), then, inside the
        # class, depth, concentration, gap size, how many
        # needs press, and which way the leader is moving.
        main_salience=0.06+d1+0.4*gap
        if d1<0.02:
            if surplus>=0.08:
                main=(f"{fullest} is the fullest thing here, "
                      f"{pn(surplus)} over its settling "
                      f"level, with {e1} the nearest shortfall "
                      f"at {pts(d1)}")
            elif n_above>=3:
                main=(f"{n_above} needs sit above settled and "
                      f"none presses; {e1} is closest to short "
                      f"at {pn(d1)}")
            elif surplus>=0.03:
                main=(f"nothing presses hard, and {fullest} "
                      f"sits {pn(surplus)} above where "
                      f"it settles")
            else:
                main=(f"nothing is far from where it settles; "
                      f"the nearest shortfall is {e1} at "
                      f"{pn(d1)}")
        elif gap<=0.015:
            if d1-d3<=0.03 and d3>=0.03:
                main=(f"{e1}, {e2} and {e3} are bunched within "
                      f"{pn(d1-d3)} of each other at "
                      f"the front")
            elif delta>=0.04 and self.v[top]<0.35:
                main=(f"{e1} has come back level with {e2}, "
                      f"though both sit low at {pts(d1)} "
                      f"points short")
            elif delta>=0.04:
                main=(f"{e1} has come back level with {e2}, "
                      f"both near {pn(d1)} short")
            elif delta<=-0.04 and self.v[top]<0.35:
                main=(f"{e1} has dropped level with {e2}, "
                      f"both low at {pn(d1)} short")
            elif delta<=-0.04:
                main=(f"{e1} has dropped level with {e2} at "
                      f"{pn(d1)} short")
            elif self.v[top]<0.35:
                main=(f"{e1} and {e2} sit low together, "
                      f"{pts(d1)} and {pn(d2)} short")
            elif conc<=0.4:
                main=(f"the front is shared between {e1} and "
                      f"{e2}, neither ahead by more than "
                      f"{pn(gap)}")
            else:
                main=(f"{e1} and {e2} are nearly level, "
                      f"{pn(d1)} short against "
                      f"{pts(d2)}")
        elif d2<0.03:
            if depth>=0.5:
                main=(f"only {e1} is pressing, and it is deep: "
                      f"{pn(d1)} under where {top} "
                      f"settles")
            elif d1<0.08:
                main=(f"the only shortfall worth naming is "
                      f"{e1}, {pn(d1)} under settled")
            elif delta<=-0.04:
                main=(f"{e1} is out in front alone and still "
                      f"sinking, {pn(d1)} short with "
                      f"nothing else pressing")
            else:
                main=(f"{e1} stands by itself at {pts(d1)} "
                      f"points short while every other need is "
                      f"within {pn(d2)} of settled")
        elif ratio>=2.2:
            if depth>=0.6:
                main=(f"{top} has lost {pts(depth)}% of "
                      f"its settling level, far beyond {e2} "
                      f"at {pn(d2)} short")
            elif conc>=0.82:
                main=(f"{e1} carries {pts(conc)}% of all "
                      f"the shortfall there is, {pts(d1)} "
                      f"points against {e2} at {pts(d2)}")
            elif gap>=0.2:
                main=(f"between {e1} and {e2} there is a gap "
                      f"of {pn(gap)}, with {e1} "
                      f"{pts(d1)} short")
            elif depth>=0.3:
                main=(f"{e1} is more than twice as short as "
                      f"{e2}, {pn(d1)} to {pts(d2)}")
            elif depth<0.25:
                main=(f"{e2} is only {pn(d2)} short "
                      f"beside {e1} at {pts(d1)}")
            else:
                main=(f"against {e2} at {pn(d2)}, "
                      f"{e1} stands {pts(d1)} short")
        else:
            if d2-d3<=0.03 and d3>=0.03:
                main=(f"{e1} leads {e2} by {pn(gap)}, "
                      f"though {e3} is close behind {e2} at "
                      f"{pts(d3)} short")
            elif len(pressing)>=4 and conc<=0.3:
                # front cluster + tail shape, not a count line:
                # how many crowd within a few points of the
                # leader and how far the last pressing need
                # trails decide the construction
                front=[k for k in ranked if d1-d[k]<=0.03]
                tail=pressing[-1]
                if len(front)>=3:
                    main=(f"{', '.join(self._EMOTION[k] for k in front[:-1])} "
                          f"and {self._EMOTION[front[-1]]} crowd "
                          f"the front within {pn(d1-d[front[-1]])}, "
                          f"{pn(d1)} short at most, over "
                          f"{len(pressing)} pressing needs down to "
                          f"{self._EMOTION[tail]} at {pts(d[tail])}")
                elif d[tail]>=0.6*d1:
                    main=(f"{e1} at {pn(d1)} barely leads a "
                          f"field that stays deep to its end: "
                          f"{self._EMOTION[tail]}, last of "
                          f"{len(pressing)} pressing, is still "
                          f"{pn(d[tail])} short")
                else:
                    main=(f"{e1} leads {e2} by {pn(gap)} "
                          f"at {pn(d1)} short, with "
                          f"{len(pressing)-2} more pressing "
                          f"behind them down to "
                          f"{self._EMOTION[tail]} at "
                          f"{pts(d[tail])}")
            elif len(pressing)>=4:
                front=[k for k in ranked if d1-d[k]<=0.03]
                tail=pressing[-1]
                if len(front)>=3:
                    main=(f"the front is {len(front)} deep -- "
                          f"{', '.join(self._EMOTION[k] for k in front)} "
                          f"within {pn(d1-d[front[-1]])} -- "
                          f"and {len(pressing)} needs press in all")
                elif d2-d[tail]<=0.04:
                    main=(f"{e1} is deepest at {pn(d1)} "
                          f"while the other {len(pressing)-1} "
                          f"pressing needs bunch between "
                          f"{pts(d[tail])} and {pts(d2)} short")
                else:
                    main=(f"{e1} at {pn(d1)} heads "
                          f"{len(pressing)} pressing needs "
                          f"that thin out to "
                          f"{self._EMOTION[tail]} at "
                          f"{pts(d[tail])}, {e2} next at "
                          f"{pts(d2)}")
            elif depth>=0.45:
                main=(f"{e1} sits {pn(d1)} under "
                      f"settled, with {e2} {pn(gap)} "
                      f"behind it")
            elif gap<=0.05 and delta-delta2>=0.06:
                main=(f"{e1} still leads {e2}, but the gap "
                      f"is closing: {pn(gap)}, "
                      f"{pts(d1)} short to {pts(d2)}")
            elif gap<=0.05 and delta2-delta>=0.06:
                main=(f"{e1} is pulling away from {e2}, "
                      f"{pn(gap)} ahead at "
                      f"{pts(d1)} short")
            elif gap<=0.05 and depth>=0.3:
                main=(f"{e1} is ahead of {e2} by only "
                      f"{pn(gap)}, {pts(d1)} short "
                      f"to {pts(d2)}")
            elif gap<=0.05 and depth<0.25:
                main=(f"only {pn(gap)} separate {e1} "
                      f"from {e2} at the front, {pts(d1)} "
                      f"short against {pts(d2)}")
            elif gap<=0.05:
                main=(f"between {e1} and {e2} there are "
                      f"only {pn(gap)}, with {e1} "
                      f"deeper at {pts(d1)} short")
            elif depth<0.3:
                main=(f"{e1} leads {e2} without much depth "
                      f"behind it, {pn(d1)} short "
                      f"against {pts(d2)}")
            else:
                main=(f"{e1} leads {e2}, {pn(d1)} "
                      f"short against {pts(d2)}")
        add(main_salience,"main",main)
        # ---- trajectory clause: temporal relation ----
        if span and abs(delta)>=0.04:
            salience=abs(delta)*(0.75+0.25*min(
                1.0,abs(delta2)/max(abs(delta),0.01)))
            ago=("the last moment" if span==1
                 else f"{span} moments ago")
            if delta>0:  # easing
                recovered=delta/(d1+delta) if d1+delta>0 else 1.0
                if runner_moves and not same_way:
                    if abs(delta2)>=0.8*abs(delta):
                        text=(f"over the last {span} moments "
                              f"{e1} has eased by "
                              f"{pn(delta)}, against "
                              f"{e2} slipping the other way")
                    else:
                        text=(f"{e1} has eased {pts(delta)} "
                              f"points since {ago} while {e2} "
                              f"moved the other way")
                elif same_way and abs(delta2)>abs(delta):
                    text=(f"{e2} is easing faster than {e1}, "
                          f"though {e1} has recovered "
                          f"{pn(delta)}")
                elif same_way:
                    text=(f"{e1} and {e2} have both eased, "
                          f"{e1} by {pn(delta)} and "
                          f"{e2} by {pts(abs(delta2))}")
                elif recovered>=0.6:
                    text=(f"most of the {e1} shortfall has "
                          f"closed over {span} moments, "
                          f"{pn(delta)} of it")
                elif speed>=0.09:
                    text=(f"{e1} is {pn(delta)} better "
                          f"than {ago}, quickly, with {e2} "
                          f"much as it was")
                else:
                    text=(f"{e1} is {pn(delta)} better "
                          f"than {ago}, with {e2} much as "
                          f"it was")
            else:  # deepening
                if runner_moves and not same_way:
                    text=(f"even as {e2} eased, {e1} deepened "
                          f"{pn(abs(delta))} over "
                          f"{span} moments")
                elif same_way and abs(delta2)>abs(delta):
                    text=(f"{e1} and {e2} are both sinking, "
                          f"{e2} faster, {e1} down "
                          f"{pn(abs(delta))}")
                elif same_way:
                    text=(f"{e1} has sunk {pts(abs(delta))} "
                          f"points since {ago}, {e2} trailing "
                          f"behind it")
                elif abs(delta)>d1 and d1>=0.02:
                    text=(f"more than the whole present "
                          f"{e1} shortfall arrived within "
                          f"the last {span} moments, "
                          f"{pn(abs(delta))} of it")
                elif speed>=0.09:
                    text=(f"{e1} has slipped "
                          f"{pn(abs(delta))} quickly "
                          f"over {span} moments without {e2} "
                          f"following")
                else:
                    text=(f"{e1} has slipped "
                          f"{pn(abs(delta))} over "
                          f"{span} moments without {e2} "
                          f"following")
            add(salience,"trajectory",text,easing=delta>0)
        elif span and swing>=0.12:
            add(swing/2,"trajectory",
                f"{e1} has swung {pn(swing)} across "
                f"the last {len(self._history[-12:])} moments",
                easing=None)
        elif (len(self._history)>=6 and swing<=0.02
              and abs(mover_delta)<0.008):
            add(0.03,"trajectory",
                f"{e1} has barely moved, {pn(swing)} "
                f"across {len(self._history[-12:])} moments",
                easing=None)
        elif span and abs(delta)>=0.008:
            # micro-movement: the last input nudged the
            # leader by less than the trajectory threshold;
            # the nudge's size, direction and the runner-up's
            # answering movement are still this moment's
            # evidence, worded to a tenth of a point so a
            # changed state cannot read as the previous one
            _tenth=lambda x:f"{abs(x)*100:.1f} points"
            _when=("the last moment" if span==1
                   else f"{span} moments ago")
            if delta>0 and runner_moves and not same_way:
                text=(f"{e1} eased {_tenth(delta)} since "
                      f"{_when} while {e2} slipped "
                      f"{_tenth(delta2)} the other way")
            elif delta>0 and same_way:
                text=(f"{e1} and {e2} both eased a little, "
                      f"{_tenth(delta)} and {_tenth(delta2)}")
            elif delta>0:
                text=(f"{e1} eased {_tenth(delta)} since "
                      f"{_when}, {e2} unmoved beside it")
            elif runner_moves and not same_way:
                text=(f"{e1} deepened {_tenth(delta)} since "
                      f"{_when} even as {e2} eased "
                      f"{_tenth(delta2)}")
            elif same_way:
                text=(f"{e1} and {e2} both deepened a "
                      f"little, {_tenth(delta)} and "
                      f"{_tenth(delta2)}")
            else:
                text=(f"{e1} deepened {_tenth(delta)} since "
                      f"{_when}, {e2} unmoved beside "
                      f"it")
            add(0.04+2*abs(delta)+0.1*d1,"trajectory",text,
                easing=delta>0)
        elif span and self._history:
            # leader still, but another need moved: that
            # movement is the difference between this moment
            # and the last, so it is what expression names
            _mover, _md = mover, mover_delta
            if abs(_md)>=0.008 and _mover!=top:
                _when=("the last moment" if span==1
                       else f"{span} moments ago")
                _em=self._EMOTION[_mover]
                if _md>0:
                    text=(f"{_em} eased {abs(_md)*100:.1f} "
                          f"points since {_when} to "
                          f"{pts(d[_mover])} short, under an "
                          f"unmoved {e1}")
                else:
                    text=(f"{_em} deepened {abs(_md)*100:.1f} "
                          f"points since {_when} to "
                          f"{pts(d[_mover])} short, under an "
                          f"unmoved {e1}")
                add(0.04+2*abs(_md)+0.1*d1,"trajectory",text,
                    easing=_md>0)
        # ---- appraisal clause: causal / contrast relation ----
        a=self._last_appraisal or {}
        dims=sorted((k for k in self._DIM_NEED
                     if a.get(k,0)>=0.2),
                    key=lambda k:-a[k])
        if dims:
            dim=dims[0]
            strength=a[dim]
            valence=a.get("valence",0)
            arousal=a.get("arousal",0)
            congruent=self._DIM_NEED[dim]==top
            salience=(0.16*strength+0.08*abs(valence)
                      +(0.03 if congruent else 0.0))
            speaks_second=self._DIM_NEED[dim]==second
            # the actual words that appraised as this
            # dimension, when feel() recorded them: naming
            # them is what makes the expression about THIS
            # input rather than any input with the same score
            _hit=(a.get("words") or {}).get(dim) or []
            if len(_hit)>=3:
                named=(", ".join(f"'{w}'" for w in _hit[:-1])
                       +f" and '{_hit[-1]}'")
            elif len(_hit)==2:
                named=f"'{_hit[0]}' and '{_hit[1]}'"
            elif _hit:
                named=f"'{_hit[0]}'"
            else:
                named=""
            if len(dims)>1 and a[dims[1]]>=0.8*strength:
                if congruent or self._DIM_NEED[dims[1]]==top:
                    text=(f"{dim} and {dims[1]} arrived "
                          f"together, and one of them speaks "
                          f"to {e1}")
                else:
                    text=(f"{dim} and {dims[1]} arrived "
                          f"together at {pts(strength)}% and "
                          f"{pts(a[dims[1]])}%")
            elif congruent and strength>=0.55 and named:
                text=(f"{named} in the last input is what "
                      f"{e1} is answering, {dim} at "
                      f"{pts(strength)}%")
            elif congruent and strength>=0.55:
                text=(f"the {dim} in the last input is what "
                      f"{e1} is answering, at "
                      f"{pts(strength)}%")
            elif congruent and named:
                text=(f"{dim} arrived as {named}, at "
                      f"{pts(strength)}%, and is feeding {e1}")
            elif congruent:
                text=(f"{dim} in the last input, at "
                      f"{pts(strength)}%, is feeding {e1}")
            elif arousal>=0.55 and valence>=0.3:
                text=(f"the last input stirred things up to "
                      f"{pts(arousal)}%, mostly {dim}")
            elif arousal>=0.55:
                text=(f"things are stirred up to "
                      f"{pts(arousal)}% after an input heavy "
                      f"with {dim}")
            elif valence<=-0.3 and speaks_second and named:
                text=(f"{named} speaks to {e2} rather than "
                      f"{e1}, {dim} at {pts(strength)}%")
            elif valence<=-0.3 and speaks_second:
                text=(f"the cold in the last input speaks to "
                      f"{e2} rather than {e1}, {dim} at "
                      f"{pts(strength)}%")
            elif valence<=-0.55:
                text=(f"the balance leans cold by "
                      f"{pts(abs(valence))}% after "
                      f"{dim} at {pts(strength)}% in the "
                      f"last input")
            elif valence<=-0.3:
                text=(f"the last input left the balance "
                      f"leaning cold by {pts(abs(valence))}%, "
                      f"mostly "
                      f"{dim} at {pts(strength)}%")
            elif valence>=0.3 and speaks_second and named:
                text=(f"what arrived last was warm -- {named} "
                      f"-- which speaks to {e2} rather "
                      f"than {e1}")
            elif valence>=0.3 and speaks_second:
                text=(f"what arrived last was warm with "
                      f"{dim}, which speaks to {e2} rather "
                      f"than {e1}")
            elif valence>=0.3 and strength>=0.65 and d1>=0.12:
                text=(f"the warmth in the last input has not "
                      f"reached {e1}: {dim} at "
                      f"{pts(strength)}%")
            elif valence>=0.3 and d1>=0.12 and named:
                text=(f"{named} warmed the last input, {dim} "
                      f"at {pts(strength)}%, yet {e1} still "
                      f"leads")
            elif valence>=0.3 and d1>=0.12:
                text=(f"what arrived last was warm with {dim} "
                      f"at {pts(strength)}%, yet {e1} still "
                      f"leads")
            elif valence>=0.3:
                text=(f"the balance leans warm by "
                      f"{pts(valence)}% from {dim} in "
                      f"the last input")
            elif named:
                text=(f"the last input carried {dim} in "
                      f"{named}, at {pts(strength)}%")
            elif strength>=0.6:
                text=(f"the last input carried {dim} strongly "
                      f"at {pts(strength)}%")
            else:
                text=(f"the last input carried {dim} at "
                      f"{pts(strength)}%")
            add(salience,"appraisal",text,congruent=congruent,
                warm=valence>=0.3)
        # ---- context clause: locative relation to focus /
        # activity, and whether the activity fits the leader --
        fits=bool(activity) and ACTIVITY[top]==activity
        if focus and top in ("seek","play") and d1>=0.02:
            if depth>=0.4:
                text=f"{e1} pulls hard toward {focus}"
            elif activity and fits:
                text=(f"with {activity} under way, {e1} is "
                      f"turned toward {focus}")
            elif activity:
                text=(f"{activity} is running, but {e1} "
                      f"keeps turning toward {focus}")
            else:
                text=f"{e1} is turned toward {focus} without urgency"
            add(0.045+0.1*depth+(0.0 if fits else 0.045),
                "context",text)
        elif focus:
            if depth>=0.5 and activity and not fits:
                text=(f"{e1} stands between the mind and "
                      f"{focus}, against the {activity} "
                      f"under way")
            elif depth>=0.5 and activity:
                text=(f"{e1} stands between the mind and "
                      f"{focus}, even with {activity} "
                      f"under way")
            elif depth>=0.5:
                text=f"{e1} stands between the mind and {focus}"
            elif activity and not fits:
                text=(f"{activity} runs against {e1}, with "
                      f"{focus} behind both")
            elif activity and fits:
                text=(f"{activity} fits {e1} for now, with "
                      f"{focus} still in view")
            elif d1>=0.18:
                text=f"for now {e1} comes before {focus}"
            else:
                text=f"{e1} shares the front with {focus}"
            add(0.045+0.1*depth+(0.05 if activity and not fits
                                  else 0.0),
                "context",text)
        elif activity:
            if fits:
                text=f"{activity} fits the {e1} in front"
            else:
                text=(f"{e1} would steer toward "
                      f"{ACTIVITY[top]} rather than {activity}")
            add(0.05 if fits else 0.085,"context",text)
        # ---- structure clause: the deficit geometry itself --
        # Composed from the ranked vector, never a spread/
        # gathered label: pressing needs are grouped into
        # clusters split at measured cliffs (a gap large
        # against the leader), each cluster named with its
        # members' exact points, cluster joins worded by the
        # cliff size, and the tail (barely-pressing or
        # above-settled needs) named when it is part of the
        # shape. Dominant, spread, near-tie and cliffed
        # geometries therefore build different sentences,
        # and a state whose points moved reads differently
        # from the state before it.
        def _cluster_text(members):
            named=[f"{self._EMOTION[k]} {pts(d[k])}"
                   for k in members]
            if len(named)==1:
                return named[0]
            if len(named)==2:
                return f"{named[0]} and {named[1]}"
            return ", ".join(named[:-1])+f" and {named[-1]}"
        ranked_pressing=[k for k in ranked if k in pressing]
        clusters=[]; cliffs=[]
        for k in ranked_pressing:
            if clusters and (d[clusters[-1][-1]]-d[k]
                             >=max(0.045,0.3*d1)):
                cliffs.append(d[clusters[-1][-1]]-d[k])
                clusters.append([k])
            elif clusters:
                clusters[-1].append(k)
            else:
                clusters.append([k])
        above=[k for k in NEEDS
               if self.v[k]-self.BASE[k]>=0.02]
        if surplus>=0.06 and d1>=0.06:
            if len(above)>=2:
                _ab=sorted(above,key=lambda k:
                           -(self.v[k]-self.BASE[k]))
                add(0.04+0.1*surplus,"structure",
                    f"{' and '.join(_ab[:2])} sit over settled "
                    f"({pn(surplus)} at most) while {e1} "
                    f"sits {pts(d1)} under, {e2} next at "
                    f"{pts(d2)}")
            else:
                add(0.04+0.1*surplus,"structure",
                    f"{fullest} sits {pn(surplus)} over "
                    f"settled while {e1} sits {pts(d1)} under "
                    f"and {e2} {pts(d2)}")
        elif len(pressing)>=4:
            parts=[_cluster_text(c) for c in clusters]
            text=parts[0]
            for cliff,part in zip(cliffs,parts[1:]):
                joiner=(f", then a drop of {pn(cliff)} to "
                        if cliff>=0.09 else
                        f", easing down {pn(cliff)} to ")
                text+=joiner+part
            quiet=[k for k in ranked if k not in pressing]
            if quiet and d[quiet[0]]>=0.015:
                text+=(f"; {self._EMOTION[quiet[0]]} "
                       f"{pts(d[quiet[0]])} barely presses "
                       f"behind them")
            elif above:
                text+=(f"; {above[0]} alone sits over "
                       f"settled")
            # salience from how even the spread is and how
            # cliffed the ranking is, not a fixed weight
            evenness=1.0-(d1-d[ranked_pressing[-1]]) \
                /max(d1,0.01)
            # salience scales with the leader's depth: in a
            # deep state the ranked geometry is a large fact,
            # and a fixed small weight would let the main
            # clause (whose salience grows with depth) crowd
            # it out exactly when the state is most spread
            add(0.05+0.35*d1*max(0.0,evenness)
                +0.2*max(cliffs or [0.0]),"structure",text)
        elif conc>=0.75 and len(pressing)<=2 and d1>=0.1:
            tail=[k for k in ranked[1:] if d[k]>=0.015]
            if len(tail)>=2:
                text=(f"behind {e1} at {pts(d1)} the rest "
                      f"trail at "
                      f"{', '.join(f'{self._EMOTION[k]} {pts(d[k])}' for k in tail[:3])}")
            elif tail:
                text=(f"{e1} at {pts(d1)} stands over a "
                      f"quiet field; only "
                      f"{self._EMOTION[tail[0]]} at "
                      f"{pts(d[tail[0]])} trails it")
            else:
                text=(f"{e1} at {pts(d1)} is the whole "
                      f"shortfall; every other need sits at "
                      f"or over settled")
            add(0.03+0.1*(conc-0.75)+0.02*len(tail),
                "structure",text)
        elif n_above>=3 and d1>=0.06:
            _ab=sorted(above,key=lambda k:
                       -(self.v[k]-self.BASE[k]))
            add(0.05,"structure",
                f"{', '.join(_ab[:-1])} and {_ab[-1]} sit "
                f"over settled against {e1} {pts(d1)} and "
                f"{e2} {pts(d2)} under")
        elif len(pressing)>=2 and cliffs and d1>=0.06:
            # a cliff inside a smaller pressing set: name
            # where the ranking breaks and what falls below
            at=len(clusters[0])
            below=clusters[1]
            add(0.04+0.25*cliffs[0],"structure",
                f"below {_cluster_text(clusters[0])} the "
                f"ranking drops {pn(cliffs[0])} to "
                f"{_cluster_text(below)}")
        # ---- served clause: feeding history against deficit -
        # Share of all feeding that went to the leading need,
        # not the raw internal counter: the count itself is
        # bookkeeping jargon ("107 servings") in an expression.
        served_top=self.served.get(top,0)
        served_share=(served_top/max(1,sum(self.served.values())))
        if served_top>=3 and d1>=0.08:
            if served_top>=max(self.served.values()):
                text=(f"feeding has gone to {top} more than "
                      f"to any other need, yet {e1} is still "
                      f"{pn(d1)} short")
            elif served_top>=6:
                text=(f"{top} keeps being fed and {e1} is "
                      f"still {pn(d1)} short")
            else:
                text=(f"{top} has been fed and still leads "
                      f"by {pn(gap)}")
            add(0.03+0.12*served_share,"served",text)
        elif served_top>=3 and d1<0.03:
            add(0.04,"served",
                f"repeated feeding has nearly settled {e1}, "
                f"{pn(d1)} from where {top} settles")
        # ---- selection: main plus the most salient other
        # relations; a third joins only when it is strong in
        # its own right, so clause count follows the state ---
        others=sorted((c for c in clauses if c[1]!="main"),
                      key=lambda c:-c[0])
        strongest=max(c[0] for c in clauses)
        chosen=[c for c in clauses if c[1]=="main"]
        for c in others:
            if len(chosen)>=3:
                break
            if c[0]>=0.04 and c[0]>=0.14*strongest:
                chosen.append(c)
        # a fourth relation joins as its own sentence only
        # when it nearly matches the weakest chosen clause
        if len(chosen)==3 and len(others)>2:
            fourth=others[2]
            if (fourth[0]>=0.06
                    and fourth[0]>=0.8*chosen[-1][0]):
                chosen.append(fourth)
        chosen.sort(key=lambda c:-c[0])
        # ---- joiners: the logical relation between adjacent
        # clauses -- causal when a congruent appraisal feeds
        # the leader, contrast when movement or warmth runs
        # against a deep deficit, a colon when structure
        # quantifies the main clause, a sentence break when
        # salience falls away sharply ----
        def contrast(prev,nxt):
            kinds={prev[1],nxt[1]}
            if "trajectory" in kinds and "main" in kinds:
                traj=prev if prev[1]=="trajectory" else nxt
                return bool(traj[3].get("easing")) and d1>=0.2
            if "appraisal" in kinds and "main" in kinds:
                app=prev if prev[1]=="appraisal" else nxt
                return bool(app[3].get("warm")) and d1>=0.2
            return False
        text=""
        for i,c in enumerate(chosen):
            clause=c[2]
            if i==0:
                text=clause[0].upper()+clause[1:]
                continue
            prev=chosen[i-1]
            if i==3:
                joiner=". "
                clause=clause[0].upper()+clause[1:]
            elif (prev[1]=="appraisal" and c[1]=="main"
                    and prev[3].get("congruent")):
                joiner=", so "
            elif c[1]=="structure" and prev[1]=="main":
                joiner=": "
            elif contrast(prev,c) and " yet " in text:
                joiner="; still, "
            elif contrast(prev,c):
                joiner=", yet "
            elif prev[0]>=2.4*c[0]:
                joiner=". "
                clause=clause[0].upper()+clause[1:]
            elif prev[1]=="appraisal" and c[1]=="main":
                joiner="; "
            elif prev[1]=="main" and c[1] in ("trajectory",
                                              "appraisal"):
                joiner="; "
            elif c[1]=="context" and prev[1]=="main":
                joiner=", while "
            elif prev[1]!="main" and c[1]!="main":
                joiner="; "
            else:
                joiner=", "
            text+=joiner+clause
        return text+"."
