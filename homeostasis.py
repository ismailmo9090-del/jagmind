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
    def play_pressure(self):
        """How strongly play/seek deficits jointly press for
        low-stakes exploration (not for an emitted thought)."""
        d=self.deficits()
        return round(min(1.0,d.get("play",0)*2.2
                         +d.get("seek",0)*1.1),4)
    def exploration_reward(self,novel_share,uncertainty=0.5):
        """Intrinsic reward for play: novelty actually met,
        scaled by how unresolved the material was. No external
        payoff and no emit is required -- the reward is the
        information met (Loewenstein's gap closing, Ryan &
        Deci's intrinsic motivation). A walk over already-known
        nodes earns ~nothing, so reward cannot be farmed by
        revisiting the familiar. Returns before/after so the
        effect is auditable, never a bare claim."""
        novel=max(0.0,min(1.0,float(novel_share or 0)))
        unc=max(0.0,min(1.0,float(uncertainty or 0)))
        intrinsic=round(novel*(0.45+0.55*unc),4)
        before={k:round(self.v[k],4)
                for k in ("play","seek","calm")}
        self.adjust(play=0.16*intrinsic,calm=0.03*intrinsic)
        # seek is deliberately NOT paid here: a discovery
        # opens a gap (mind._open_question lowers seek), and
        # closing that gap is what later restores it.
        after={k:round(self.v[k],4)
               for k in ("play","seek","calm")}
        return {"intrinsic_reward":intrinsic,
                "novel_share":round(novel,4),
                "uncertainty":round(unc,4),
                "before":before,"after":after,
                "play_pressure":self.play_pressure()}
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
                "top_deficit":_d[_top],
                "pressing":_d[_top]>=self.PRESSING,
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
                  "play":{"imagine":.7,"social":.15,"bisociation":.45,
                          "recombination":.35,"inversion":-.2},
                  "seek":{"blend":.5,"imagine":.3,"bisociation":.4,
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
    # ---- cognitive load: feelings set the control budget ----
    def cognitive_load(self):
        """Load on working memory / metacognitive control, in
        [0,1], derived only from the lived need state (which
        persists, so load survives restart with the mood).

        Cognitive-load theory separates the load intrinsic to
        the material (elements that must be held together)
        from extraneous load that spends the same limited
        workspace without advancing the task. Here the
        intrinsic part is how many needs press at once --
        each pressing need is an element the next thought is
        being steered by simultaneously -- and the extraneous
        part is threat/unrest: a deep safety or calm deficit
        and a strongly arousing last appraisal occupy control
        that would otherwise search, compare and chunk.
        The mind reads this to size its working-memory slate
        (Cowan's three-to-five chunks) and to price further
        search in its metacognitive control decision: under
        high load, searching more is dearer, so the monitor
        asks or abstains sooner instead of grinding."""
        d=self.deficits()
        pressing=[k for k in NEEDS if d[k]>=0.08]
        intrinsic=len(pressing)/len(NEEDS)
        # deficit depth as a fraction of the settling level,
        # so needs with different baselines compare honestly
        depth=lambda k:min(1.0,d[k]/max(self.BASE[k],0.01))
        extraneous=(0.55*depth("safety")+0.30*depth("calm")
                    +0.15*float((self._last_appraisal or {})
                                .get("arousal",0.0) or 0.0))
        load=max(0.0,min(1.0,0.45*intrinsic+0.55*extraneous))
        # focus-of-attention capacity in chunks: the measured
        # human range is three to five, about four; load moves
        # this mind inside that range, never outside it
        capacity=3 if load>=0.55 else 5 if load<=0.18 else 4
        return {"load":round(load,3),
                "intrinsic":round(intrinsic,3),
                "extraneous":round(extraneous,3),
                "pressing":pressing,
                "capacity_chunks":capacity}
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
    # ---- expression: a mind noticing its own state ----
    # Plain words only. The numeric state stays in state()'s
    # JSON; the expression never recites it -- no points, no
    # percentages, no move or turn counts, no band jargon.
    # What is said is composed at call time from the measured
    # relations: which need leads and by how much against the
    # runner-up (parity / solitary / dominance / crowd / clear
    # lead are different grammatical shapes, not one frame),
    # how deep the leading shortfall runs, which way it has
    # been moving and in what shape (easing, deepening,
    # swinging, held), whether feeding has quieted it or
    # never reached it, what words in the last input appraised
    # and whether they speak to the leader or elsewhere, and
    # whether what is in front of the mind fits the pull.
    # The only fixed vocabulary is semantic, one entry per
    # need: its emotion noun, how it feels from inside, and
    # what it wants. Same state, same words; a changed state
    # changes the relations and therefore the sentence.
    _EMOTION={"seek":"curiosity","safety":"caution",
              "play":"playfulness","care":"loneliness",
              "calm":"unrest","rage":"frustration",
              "grief":"sadness"}
    _FELT={"seek":"restless to know more",
           "safety":"wary, listening for trouble",
           "play":"itchy for something pointless and fun",
           "care":"missing company it trusts",
           "calm":"on edge without a clear reason",
           "rage":"sore about being blocked",
           "grief":"heavy with something lost"}
    _PLAIN={"seek":"the urge to explore",
            "safety":"the sense of safety",
            "play":"the playful side",
            "care":"the need for company",
            "calm":"calm","rage":"the sore spot",
            "grief":"the grief"}
    _WANT={"seek":"something new to chew on",
           "safety":"firmer ground under it",
           "play":"room to mess about",
           "care":"someone close, not just anyone",
           "calm":"the noise inside to settle",
           "rage":"the blockage moved or named",
           "grief":"what was lost acknowledged"}
    # which need each appraisal dimension is about: an input
    # heavy with threat speaks to safety, loss to grief, and
    # so on -- congruence between the last appraisal and the
    # leading deficit is itself a measured relation.
    _DIM_NEED={"threat":"safety","loss":"grief",
               "blockage":"rage","connection":"care",
               "success":"seek","play":"play"}
    # a deficit only counts as pressing once it is large
    # enough to steer by; a few hundredths is weather, not
    # pressure, and saying otherwise made every mild state
    # read as urgent
    PRESSING=0.12
    def express(self,context=None):
        d=self.deficits()
        ranked=sorted(NEEDS,key=lambda k:(-d[k],NEEDS.index(k)))
        top,second,third=ranked[0],ranked[1],ranked[2]
        d1,d2,d3=d[top],d[second],d[third]
        e1,e2,e3=(self._EMOTION[k] for k in (top,second,third))
        ctx=context if isinstance(context,dict) else {}
        focus=str(ctx.get("focus") or "").strip().lower()
        if not (focus.isalpha() and len(focus)>=3):
            focus=""
        activity=str(ctx.get("activity") or "").strip().lower()
        if activity not in ACTIVITY.values():
            activity=""
        total=sum(d.values())
        conc=d1/total if total>0 else 0.0
        gap=d1-d2
        ratio=d1/max(d2,0.005)
        unsettled=[k for k in ranked if d[k]>=0.05]
        fullest=max(NEEDS,key=lambda k:self.v[k]-self.BASE[k])
        surplus=self.v[fullest]-self.BASE[fullest]
        n_above=sum(1 for k in NEEDS
                    if self.v[k]-self.BASE[k]>=0.03)
        # depth in felt words, from the measured shortfall
        def depth_word(x):
            return ("barely there" if x<0.05 else
                    "mild" if x<0.12 else
                    "strong" if x<0.26 else "deep")
        # trajectory of the leader (and runner-up) over the
        # recorded history: direction, shape, coupling. Only
        # the shape reaches the wording, never the counts.
        def series(key):
            vals=[h.get(key,self.v[key])
                  for h in self._history[-11:]]
            vals.append(self.v[key])
            if len(vals)>=2 and abs(vals[-1]-vals[-2])<0.0005:
                vals.pop(-2)
            return vals
        vals=series(top); vals2=series(second)
        steps=[b-a for a,b in zip(vals,vals[1:])]
        signs=[1 if x>=0.004 else -1 if x<=-0.004 else 0
               for x in steps]
        nz=[x for x in signs if x]
        reversals=sum(1 for a,b in zip(nz,nz[1:]) if a!=b)
        swing=(max(vals)-min(vals)) if vals else 0.0
        delta=vals[-1]-vals[0] if len(vals)>1 else 0.0
        delta2=vals2[-1]-vals2[0] if len(vals2)>1 else 0.0
        recent=sum(steps[-3:]) if steps else 0.0
        held=(len(signs)>=3 and all(x==0 for x in signs[-3:])
              and swing>=0.02)
        clauses=[]  # (salience, kind, text, flags)
        def add(salience,kind,text,**flags):
            clauses.append((salience,kind,text,flags))
        # ---- main clause: the relation between the needs ----
        if d1<0.03:
            if surplus>=0.1 and n_above>=2:
                main=(f"things feel settled, even generous: "
                      f"{self._PLAIN[fullest]} is fuller than usual and "
                      f"nothing is asking for attention")
            elif surplus>=0.06:
                main=(f"mostly settled, with {self._PLAIN[fullest]} "
                      f"comfortable and only a trace of "
                      f"{e1} at the edge")
            elif n_above>=3:
                main=("several needs sit comfortably above "
                      "their usual level and none of them is "
                      "pulling at attention")
            else:
                main=("nothing much is pulling right now; "
                      f"the nearest thing to a want is a "
                      f"trace of {e1}")
        elif gap<=0.02 and d2>=0.04:
            if d3>=0.04 and d1-d3<=0.03:
                _n=[self._EMOTION[k] for k in ranked[:3]]
                names=", ".join(_n[:-1])+" and "+_n[-1]
                main=(f"{names} are tangled together at the "
                      f"front, none of them willing to give "
                      f"way to the others")
            elif d1>=0.26:
                main=(f"{e1} and {e2} are both deep and "
                      f"neither will yield; the mind feels "
                      f"{self._FELT[top]} and pulled toward "
                      f"{self._WANT[second]} at the same time")
            elif d1<0.09 and delta<=-0.04:
                main=(f"a mild {e1} and a mild {e2} share "
                      f"the front, neither amounting to "
                      f"much yet")
            elif d1<0.09:
                main=(f"{e1} and {e2} are level with each "
                      f"other, both still mild")
            elif delta<=-0.04:
                main=(f"{e1} has sunk to meet {e2}, and now "
                      f"the two of them share the front")
            elif delta>=0.04:
                main=(f"{e1} has climbed back level with "
                      f"{e2}, so the pull comes from two "
                      f"sides at once")
            else:
                main=(f"the pull is split between {e1} and "
                      f"{e2}, {depth_word(d1)} on both sides "
                      f"and neither one ahead")
        elif d2<0.04:
            if d1>=0.26:
                main=(f"only {e1} is really speaking, and "
                      f"it is deep: the mind feels "
                      f"{self._FELT[top]} and wants "
                      f"{self._WANT[top]}")
            elif d1<0.07:
                main=(f"the only want worth naming is a "
                      f"faint {e1}; everything else feels "
                      f"settled enough")
            elif conc>=0.6:
                main=(f"{e1} stands alone at the front; "
                      f"most of what is unsettled in here "
                      f"is this one want")
            else:
                main=(f"{e1} is the one clear pull, "
                      f"{depth_word(d1)} and unaccompanied, "
                      f"wanting {self._WANT[top]}")
        elif ratio>=2.2:
            if d1>=0.3:
                main=(f"{e1} has nearly emptied the room: "
                      f"the mind feels {self._FELT[top]}, "
                      f"and {e2} is barely audible beside it")
            elif conc>=0.75 and delta>=0.04:
                main=(f"{e1} is nearly the whole story "
                      f"in here, though it is loosening; "
                      f"{e2} barely registers behind it")
            elif conc>=0.75 and delta<=-0.04:
                main=(f"almost everything unsettled in here "
                      f"is {e1} and it is still gathering; "
                      f"{e2} is only a murmur behind it")
            elif conc>=0.75:
                main=(f"almost everything unsettled in here "
                      f"is {e1}; {e2} is only a murmur "
                      f"behind it")
            elif d1<0.1:
                main=(f"{e1} leads by a wide margin, though "
                      f"the want itself is still mild -- "
                      f"{self._WANT[top]} would answer it")
            else:
                main=(f"{e1} stands well clear of {e2}, "
                      f"{depth_word(d1)} and wanting "
                      f"{self._WANT[top]}")
        elif len(unsettled)>=4 and conc<=0.35:
            front=[k for k in ranked if d1-d[k]<=0.04]
            if len(front)>=3:
                names=", ".join(self._EMOTION[k]
                                for k in front[:-1])
                main=(f"{names} and "
                      f"{self._EMOTION[front[-1]]} crowd the "
                      f"front together, with more unsettled "
                      f"needs behind them and no single pull "
                      f"winning")
            elif d[unsettled[-1]]>=0.6*d1:
                main=(f"{e1} is only just in front of a "
                      f"crowd that stays {depth_word(d1)} "
                      f"all the way back to "
                      f"{self._EMOTION[unsettled[-1]]}")
            else:
                main=(f"many needs are unsettled at once; "
                      f"{e1} happens to lead {e2}, but the "
                      f"feeling is of a crowded room rather "
                      f"than one clear want")
        elif gap<=0.04:
            if delta2-delta>=0.05:
                main=(f"{e1} still leads {e2}, but {e2} is "
                      f"closing in and may take the front "
                      f"soon")
            elif delta-delta2>=0.05:
                main=(f"{e1} is pulling away from {e2}, "
                      f"more {self._FELT[top]} than it was")
            elif d1>=0.18:
                main=(f"{e1} is ahead of {e2} by very "
                      f"little, and both run "
                      f"{depth_word(d1)}")
            else:
                main=(f"{e1} is only just ahead of {e2}; "
                      f"either could be the story, though "
                      f"the want for {self._WANT[top]} is "
                      f"the louder of the two")
        elif d1>=0.26:
            main=(f"{e1} runs deep and leads {e2} clearly; "
                  f"the mind feels {self._FELT[top]}")
        elif d1<0.09:
            main=(f"a mild {e1} leads {e2} without much "
                  f"force behind it yet")
        else:
            main=(f"{e1} leads {e2}, {depth_word(d1)} and "
                  f"wanting {self._WANT[top]}")
        add(0.1+d1+0.4*gap,"main",main)
        # ---- trend clause: which way the leader is moving --
        if len(vals)>=3 and swing>=0.02:
            easing=delta>0
            if reversals>=3 and swing>=0.06:
                where=("near the top of its swing"
                       if self.v[top]>=max(vals)-0.25*swing
                       else "near the bottom of its swing"
                       if self.v[top]<=min(vals)+0.25*swing
                       else "somewhere in the middle of "
                            "its swing")
                add(0.05+swing,"trend",
                    f"it keeps swinging back and forth "
                    f"without settling, {where} just now",
                    easing=None)
            elif held:
                add(0.05,"trend",
                    f"it has held at this pitch for a while "
                    f"now, neither easing nor deepening",
                    easing=None)
            elif abs(delta)>=0.05 and abs(recent)>=0.03 \
                    and (recent>0)!=(delta>0):
                add(0.05+abs(delta),"trend",
                    f"it was {'easing' if easing else 'deepening'} "
                    f"for a stretch and has lately turned "
                    f"{'back down' if easing else 'back up'}",
                    easing=recent>0)
            elif delta>=0.05 and d1>=0.18:
                add(0.05+delta,"trend",
                    f"it has been easing, though it is still "
                    f"{depth_word(d1)} enough to steer by",
                    easing=True)
            elif delta>=0.05:
                add(0.05+delta,"trend",
                    f"it has been easing lately, and the "
                    f"pull is loosening",
                    easing=True)
            elif delta<=-0.05 and abs(delta2)>=0.04 \
                    and delta2<0:
                add(0.05+abs(delta),"trend",
                    f"it keeps deepening, and {e2} is "
                    f"sinking with it rather than offering "
                    f"relief",
                    easing=False)
            elif delta<=-0.05 and delta2>=0.04:
                add(0.05+abs(delta),"trend",
                    f"it keeps deepening even as {e2} "
                    f"eases, which makes it feel lonelier "
                    f"at the front",
                    easing=False)
            elif delta<=-0.05:
                add(0.05+abs(delta),"trend",
                    f"it has been deepening rather than "
                    f"easing",
                    easing=False)
            elif abs(delta)>=0.025:
                add(0.04+abs(delta),"trend",
                    f"it is {'easing a little' if easing else 'deepening a little'}, "
                    f"not enough yet to change the picture",
                    easing=easing)
        # ---- appraisal clause: what the last input stirred -
        a=self._last_appraisal or {}
        dims=sorted((k for k in self._DIM_NEED
                     if a.get(k,0)>=0.2),key=lambda k:-a[k])
        if dims:
            dim=dims[0]; strength=a[dim]
            valence=a.get("valence",0)
            congruent=self._DIM_NEED[dim]==top
            speaks_second=self._DIM_NEED[dim]==second
            hit=(a.get("words") or {}).get(dim) or []
            if len(hit)>=3:
                named=(", ".join(f"'{w}'" for w in hit[:-1])
                       +f" and '{hit[-1]}'")
            elif len(hit)==2:
                named=f"'{hit[0]}' and '{hit[1]}'"
            elif hit:
                named=f"'{hit[0]}'"
            else:
                named=""
            _is="are" if len(hit)>1 else "is"
            _verb="speak" if len(hit)>1 else "speaks"
            salience=0.09+0.16*strength+(0.03 if congruent
                                          else 0.0)
            if len(dims)>1 and a[dims[1]]>=0.8*strength:
                text=(f"{dim} and {dims[1]} arrived together "
                      f"in the last input, and the mixture "
                      f"is still colouring things")
            elif congruent and named and strength>=0.5:
                text=(f"{named} in what just arrived {_is} "
                      f"exactly what the {e1} is answering")
            elif congruent and named:
                text=(f"{dim} came in as {named}, and it is "
                      f"feeding the {e1}")
            elif congruent:
                text=(f"the {dim} in the last input is "
                      f"feeding the {e1} directly")
            elif speaks_second and named:
                text=(f"{named} {_verb} to the {e2} rather "
                      f"than to the {e1} in front")
            elif valence>=0.3 and d1>=0.15 and named:
                text=(f"{named} warmed the last input, but "
                      f"the warmth has not reached the {e1}")
            elif valence>=0.3 and d1>=0.15:
                text=(f"what arrived last was warm, yet the "
                      f"{e1} has not felt it")
            elif valence<=-0.3 and named and \
                    a.get("arousal",0)>=0.45:
                text=(f"{named} came in cold and stirring, "
                      f"and the {dim} in it is still "
                      f"working on things")
            elif valence<=-0.3 and named:
                text=(f"{named} left a cold edge on the "
                      f"last input, mostly {dim}")
            elif valence>=0.3 and named:
                text=(f"the last input carried some warmth "
                      f"in {named}")
            elif named:
                text=(f"the last input carried {dim} in "
                      f"{named}")
            elif strength>=0.6:
                text=f"the last input was heavy with {dim}"
            else:
                text=f"there was some {dim} in the last input"
            add(salience,"appraisal",text,
                congruent=congruent,warm=valence>=0.3)
        # ---- served clause: feeding against the shortfall --
        served_top=self.served.get(top,0)
        others_fed=sum(n for k,n in self.served.items()
                       if k!=top)
        if served_top>=3 and d1>=0.1:
            if served_top>=max(self.served.values()):
                add(0.07,"served",
                    f"attention keeps going to "
                    f"{self._PLAIN[top]} more than to any "
                    f"other need, and still the {e1} has "
                    f"not quieted")
            else:
                add(0.06,"served",
                    f"it keeps being fed and the {e1} "
                    f"still has not quieted")
        elif served_top==0 and others_fed>=4 and d1>=0.12:
            add(0.07,"served",
                f"other needs have been fed while this one "
                f"has had nothing, which is part of why it "
                f"leads")
        elif served_top>=3 and d1<0.04:
            add(0.05,"served",
                f"repeated attention has nearly settled "
                f"the {e1}")
        # ---- mover clause: the need that has been moving --
        # in a run, when it is not the leader (the trend
        # clause owns the leader). Run stage is felt time --
        # just begun, again, keeps, several running -- so a
        # state that only nudged one quiet need still reads
        # differently from the state before it.
        if len(self._history)>=2:
            best=None
            for k in NEEDS:
                if k==top:
                    continue
                kv=series(k)
                ks=[b-a for a,b in zip(kv,kv[1:])]
                run=0; direction=0
                for x in reversed(ks):
                    sgn=1 if x>=0.004 else -1 if x<=-0.004 else 0
                    if sgn and (not direction or sgn==direction):
                        direction=sgn; run+=1
                    else:
                        break
                moved=abs(sum(ks[-run:])) if run else 0.0
                if run and moved>=0.008 and (best is None
                        or (run,moved)>(best[1],best[2])):
                    best=(k,run,moved,direction)
            if best:
                k,run,moved,direction=best
                ek=self._EMOTION[k]
                stage=("has just begun" if run==1 else
                       "is doing so again" if run==2 else
                       "keeps" if run==3 else
                       "has done so several times running")
                verb="easing" if direction>0 else "deepening"
                if run==1 and direction>0:
                    text=f"the {ek} {stage} {verb}"
                elif run==1:
                    text=(f"behind the {e1}, the {ek} has "
                          f"begun {verb}")
                elif run==2 and direction>0:
                    text=(f"the {ek} is {verb} again, "
                          f"quietly, behind the {e1}")
                elif run==2:
                    text=(f"behind the {e1} the {ek} has "
                          f"deepened again")
                elif run==3 and direction>0:
                    text=(f"the {ek} {stage} {verb} while "
                          f"the {e1} holds the front")
                elif run==3:
                    text=(f"while the {e1} holds the front, "
                          f"the {ek} keeps {verb} behind it")
                elif direction>0:
                    text=(f"the {ek} has been {verb} several "
                          f"times running now, the one steady "
                          f"movement in here")
                else:
                    text=(f"several times running now the "
                          f"{ek} has deepened, the one steady "
                          f"movement in here")
                add(0.045+0.01*min(run,4)+moved,"mover",text)
        # ---- composition clause: who else is unsettled, and
        # who is quiet, in a crowded state -----------------
        if len(unsettled)>=4:
            quiet=[k for k in ranked if k not in unsettled]
            tail=self._EMOTION[unsettled[-1]]
            if quiet:
                add(0.05,"composition",
                    f"behind {e1} and {e2} the unsettled "
                    f"run back to {tail}, and only "
                    f"{self._EMOTION[quiet[0]]} feels quiet")
            else:
                add(0.05,"composition",
                    f"every need is unsettled to some "
                    f"degree, {tail} least of all")
        # ---- context clause: fit with what is in front -----
        fits=bool(activity) and ACTIVITY[top]==activity
        if focus and d1>=0.04:
            if top in ("seek","play") and d1>=0.18:
                add(0.15,"context",
                    f"{focus} is where the {e1} keeps "
                    f"pointing")
            elif activity and fits:
                add(0.13,"context",
                    f"with {activity} under way, the {e1} "
                    f"is turned toward {focus} and the "
                    f"direction fits")
            elif activity:
                add(0.16,"context",
                    f"{activity} is running, but the {e1} "
                    f"keeps turning back toward {focus}")
            elif d1>=0.18:
                add(0.14,"context",
                    f"for now the {e1} comes before {focus}")
            else:
                add(0.12,"context",
                    f"the {e1} shares the front with {focus}")
        elif activity and d1>=0.04:
            if fits:
                add(0.13,"context",
                    f"{activity} fits the {e1} in front")
            else:
                add(0.16,"context",
                    f"the {e1} would steer toward "
                    f"{ACTIVITY[top]} rather than {activity}")
        # ---- selection and joining --------------------------
        # main, plus the most salient other relations; a
        # further one joins only when strong in its own
        # right, so clause count follows the state
        others=sorted((c for c in clauses if c[1]!="main"),
                      key=lambda c:-c[0])
        strongest=max(c[0] for c in clauses)
        chosen=[c for c in clauses if c[1]=="main"]
        for c in others:
            if len(chosen)>=3:
                break
            if c[0]>=0.04 and c[0]>=0.08*strongest:
                chosen.append(c)
        if len(chosen)==3 and len(others)>2:
            fourth=others[2]
            if fourth[0]>=0.05 and fourth[0]>=0.7*chosen[-1][0]:
                chosen.append(fourth)
        chosen.sort(key=lambda c:-c[0])
        def contrast(prev,nxt):
            kinds={prev[1],nxt[1]}
            if "trend" in kinds and "main" in kinds:
                tr=prev if prev[1]=="trend" else nxt
                return bool(tr[3].get("easing")) and d1>=0.2
            if "appraisal" in kinds and "main" in kinds:
                ap=prev if prev[1]=="appraisal" else nxt
                return bool(ap[3].get("warm")) and d1>=0.2
            return False
        text=""
        for i,c in enumerate(chosen):
            clause=c[2]
            if i==0:
                text=clause[0].upper()+clause[1:]
                continue
            prev=chosen[i-1]
            if i==3 or prev[0]>=2.4*c[0]:
                joiner=". "
                clause=clause[0].upper()+clause[1:]
            elif (prev[1]=="appraisal" and c[1]=="main"
                    and prev[3].get("congruent")):
                joiner=", so "
            elif contrast(prev,c) and " yet " in text:
                joiner="; still, "
            elif contrast(prev,c):
                joiner=", yet "
            elif prev[1]=="main" and c[1]=="context":
                joiner=", while "
            else:
                joiner="; "
            text+=joiner+clause
        return text+"."
