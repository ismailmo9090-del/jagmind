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
        # ticks since the stored appraisal was felt: an old
        # input's words are memory, not a current feeling
        self._appraisal_age=999
        # causal attribution of the current mood: which input
        # words moved which need, and how much of that need's
        # deficit they account for. Affect-as-information
        # (Schwarz & Clore 1983): a feeling steers judgment of
        # a target only while it seems to be ABOUT that
        # target; naming an irrelevant source discounts its
        # informational value without erasing the feeling.
        # steering(context_words) reads this; without a
        # context nothing is discounted (old behaviour).
        self._mood_source={}
        # Motivation (loop99 round 9): competence is EARNED
        # from outcomes per need (SDT: competence satisfaction
        # carries intrinsic motivation; it was only an alias
        # of seek, so success history changed nothing),
        # cue-triggered wanting sensitises separately from
        # liking (Berridge & Robinson incentive salience:
        # wanting can grow while liking does not), and
        # steering prices effort (Shenhav et al. expected
        # value of control: payoff minus effort cost).
        # Prior competence 0.5 makes the engagement factor
        # exactly 1.0, so an outcome-free mind steers as
        # before; only lived outcomes move it.
        self._comp_succ={k:0.0 for k in NEEDS}
        self._comp_fail={k:0.0 for k in NEEDS}
        self._wanting={k:0.0 for k in NEEDS}
        self._liking={k:0.5 for k in NEEDS}
        self._cue_words={k:[] for k in NEEDS}
    def _record(self):
        self._history=(self._history
                       +[{k:round(x,4) for k,x in self.v.items()}])[-24:]
    def tick(self,dt=1.0):
        self._appraisal_age=min(999,self._appraisal_age+1)
        for k in NEEDS:
            # sensitised wanting fades far slower than mood:
            # cue urge outlives the satisfaction that made it
            self._wanting[k]*=0.998**dt
        for _src in self._mood_source.values():
            _src["age"]=min(999,_src.get("age",0)+1)
            _src["share"]=round(_src.get("share",0)*0.94,4)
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
        alias={"novelty":"seek","connection":"care","energy":"calm"}
        for k,d in kw.items():
            if k=="competence":
                # competence is outcome evidence, not a need
                # level: a nudge records fractional evidence
                if d>0: self._comp_succ["seek"]+=float(d)*4
                elif d<0: self._comp_fail["seek"]+=float(-d)*4
                continue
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
        # activity by expected value of control, not raw
        # deficit: earned competence and cue wanting raise a
        # need's drive, effort under load prices it down.
        # At prior competence and low load this is exactly
        # the largest deficit, as before.
        mot=self.motivation()
        best=max(NEEDS,key=lambda k:mot[k]["net_value"])
        return ACTIVITY[best]
    def serve(self,need,amount=.18):
        if need in self.v:
            # diminishing returns: serving an already-full need
            # adds almost nothing, so rotation cannot pin all
            # seven needs at 1.0 and erase every deficit.
            gain=amount*max(0.0,1-self.v[need])
            self.v[need]=max(0,min(1,self.v[need]+gain))
            self.served[need]+=1
    # ---- motivation: competence, wanting/liking, effort ----
    _EFFORT={"recall":0.2,"walk":0.3,"social":0.5,
             "imagine":0.5,"blend":0.55,"inversion":0.6,
             "constraint-relax":0.65,"recombination":0.7,
             "bisociation":0.7,"explore":0.55,"reflect":0.25,
             "wander":0.3}
    def competence(self,need=None):
        def one(k):
            s=self._comp_succ.get(k,0.0)
            f=self._comp_fail.get(k,0.0)
            return (s+2.0)/(s+f+4.0)  # prior 0.5, evidence wins
        if need in NEEDS: return round(one(need),4)
        return round(sum(one(k) for k in NEEDS)/len(NEEDS),4)
    def record_outcome(self,need,score,cue_words=None):
        """An outcome actually lived: competence evidence for
        the need it served, liking moves toward the pleasure
        of the outcome itself, and cues present at a reward
        sensitise wanting for that need (cue urge later,
        even if liking never rose). A cue met with failure
        extinguishes wanting a little. Returns the record."""
        if need not in NEEDS: need=self.top_need()
        score=max(0.0,min(1.0,float(score or 0)))
        self._comp_succ[need]+=score
        self._comp_fail[need]+=1.0-score
        self._liking[need]+=0.25*(score-self._liking[need])
        cues=[]
        for w in cue_words or []:
            t=str(w).lower().strip(".,!?;:'\"()")
            if t.isalpha() and len(t)>=3 and t not in cues:
                cues.append(t)
        if score>=0.6 and cues:
            self._wanting[need]+=0.22*score*(1-self._wanting[need])
            merged=list(dict.fromkeys(
                cues+self._cue_words[need]))[:12]
            self._cue_words[need]=merged
        elif score<0.4 and cues:
            self._wanting[need]*=0.92
        return {"need":need,"score":round(score,3),
                "competence":self.competence(need),
                "wanting":round(self._wanting[need],4),
                "liking":round(self._liking[need],4)}
    def motivation(self,context_words=None):
        """Per-need motivational state in front of a target:
        deficit drive scaled by earned competence (engagement)
        and by cue-triggered wanting when the target carries
        cues that were present at past rewards for that need.
        Net value subtracts the effort cost of the activity
        that serves the need, priced by current load (EVC)."""
        d=self.deficits()
        ctx={str(w).lower().strip(".,!?;:'\"()")
             for w in context_words or []}
        load=self.cognitive_load()["load"]
        load_excess=max(0.0,load-0.18)
        out={}
        for k in NEEDS:
            comp=self.competence(k)
            cues=set(self._cue_words[k])
            cue_match=(len(ctx & cues)/len(cues)
                       if cues and ctx else 0.0)
            # cue urge adds even at zero deficit: sensitised
            # wanting is not hunger and not liking, so a
            # satiated need can still be pulled by its cues
            drive=(d[k]*(0.7+0.6*comp)*(
                1.0+0.8*self._wanting[k]*cue_match)
                +0.06*self._wanting[k]*cue_match)
            effort=self._EFFORT.get(ACTIVITY[k],0.4)
            out[k]={"competence":comp,
                    "wanting":round(self._wanting[k],4),
                    "liking":round(self._liking[k],4),
                    "cue_match":round(cue_match,3),
                    "cue_words":list(self._cue_words[k][:6]),
                    "drive":round(drive,4),
                    "effort_cost":effort,
                    "net_value":round(
                        drive-0.08*effort*load_excess,4)}
        return out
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
                "competence":self.competence()}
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
                "steer":self.steer(),"served":dict(self.served),
                # additive: the appraisal checks behind the
                # last felt input and where the current mood
                # is attributed, so callers can see WHY a
                # feeling steers (or is discounted) instead
                # of trusting a bare deficit number
                # compact in state(): full motivation()
                # (cue words, drive, net value) is available
                # on demand; repeating it in every payload
                # bloated task responses past their guard
                "motivation":{k:{"competence":v["competence"],
                                 "wanting":v["wanting"],
                                 "liking":v["liking"]}
                              for k,v in
                              self.motivation().items()},
                "appraisal_checks":dict(
                    (self._last_appraisal or {}).get(
                        "checks") or {}),
                "mood_source":{k:{"words":list(v.get(
                                       "words") or []),
                                   "share":v.get("share",0),
                                   "age":v.get("age",0)}
                               for k,v in
                               self._mood_source.items()}}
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
    def _hit_words(self,words):
        """The actual words that appraised, per dimension: the
        evidence atoms expression may name, so two inputs that
        move the needs by the same amount still read differently
        when different words moved them."""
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
        return hit_words
    def feel(self,words,surprise=0.0,person=False):
        """Appraise input and move the needs it touches.

        Scherer's Component Process Model: the same words do
        not move every mind the same way, because appraisal
        runs checks before emotion -- novelty, goal relevance
        (is this about a need that is actually pressing?),
        goal conduciveness (does it help or obstruct that
        need?), coping potential (are held resources enough
        to handle it?) and causal attribution (which words
        caused this?). Lexicon counting alone skipped all of
        that: threat words lowered safety by the same amount
        whether safety was already deep in deficit or fully
        settled, and whether calm resources were high or
        exhausted. Now relevance amplifies, coping buffers
        the negative side, and a second pass can REAPPRAISE
        (Gross 2002): when coping is high and the same input
        carries success/connection evidence, threat/blockage
        is re-construed as challenge -- the felt move itself
        shrinks and seek rises, instead of suppressing the
        expression while the feeling runs on underneath.
        With no counter-evidence or low coping there is no
        reappraisal: genuine threat still lands."""
        a=self.appraise(words)
        hit_words=self._hit_words(words)
        d=self.deficits()
        # goal relevance: appraisal dimensions weighted by how
        # pressing the need each dimension is about already is
        _dim_need={"threat":"safety","loss":"grief",
                   "blockage":"rage","connection":"care",
                   "success":"seek","play":"play"}
        _w=sum(a[k] for k in _dim_need)
        relevance=(sum(a[k]*min(1.0,d[_dim_need[k]]/0.25)
                       for k in _dim_need)/_w) if _w else 0.0
        # coping potential from resources actually held now
        coping=max(0.0,min(1.0,0.5*(self.v["safety"]
                                    +self.v["calm"])))
        neg=a["threat"]+a["loss"]+a["blockage"]
        counter=a["success"]+a["connection"]
        # reappraisal second pass (antecedent-focused: it
        # changes the construal before the move is applied)
        reappraise=0.0
        if neg>0 and coping>=0.6 and counter>=0.25:
            reappraise=min(0.45,0.6*coping*counter)
        neg_scale=(0.9+0.5*relevance)*(1.3-0.5*coping)
        pos_scale=0.9+0.5*relevance
        threat=a["threat"]*(1-reappraise)
        blockage=a["blockage"]*(1-reappraise)
        before=dict(self.v)
        self.adjust(
            seek=.12*surprise+.05*a["success"]*pos_scale
                 -.04*threat*neg_scale
                 +.05*reappraise*neg,
            safety=(.01 if a["threat"]==0
                    else -.10*threat*neg_scale),
            calm=-.08*threat*neg_scale
                 -.04*blockage*neg_scale
                 +.03*a["success"]*pos_scale,
            grief=-.10*a["loss"]*neg_scale,
            rage=-.08*blockage*neg_scale,
            care=.08*a["connection"]*pos_scale
                 -.05*a["loss"]*neg_scale
                 +(.05 if person else 0),
            play=.06*a["play"]*pos_scale+.03*surprise)
        # causal attribution: record which words moved which
        # need down, and what share of the resulting deficit
        # they account for, so steering() can discount this
        # mood when the next target is not what caused it
        flat=[w for ws in hit_words.values() for w in ws][:8]
        if flat:
            after_d=self.deficits()
            for k in NEEDS:
                drop=before[k]-self.v[k]
                if drop>0.005 and after_d[k]>0:
                    share=min(0.85,drop/max(after_d[k],0.01))
                    old=self._mood_source.get(k) or {}
                    merged=list(dict.fromkeys(
                        (old.get("words") or [])+flat))[:8]
                    self._mood_source[k]={
                        "words":merged,
                        "share":round(max(
                            share,old.get("share",0)
                            if old.get("age",99)<=2 else 0),4),
                        "age":0}
        checks={"novelty":round(float(surprise or 0),3),
                "goal_relevance":round(relevance,3),
                "goal_conduciveness":a["valence"],
                "coping_potential":round(coping,3),
                "attribution_words":flat,
                "reappraisal":{"applied":reappraise>0,
                               "factor":round(reappraise,3)}}
        a=dict(a); a["checks"]=checks
        self._last_appraisal=dict(a); self._appraisal_age=0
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
    def steering(self,context_words=None):
        """Deficit steering, with affect-as-information
        discounting when the target is known: a deficit
        whose mood is attributed to words that share nothing
        with the task in front is incidental affect, and its
        steering weight is discounted by the attributed
        share (the feeling itself is untouched -- Schwarz &
        Clore's discounting removes informational value, not
        mood). A task that shares the source words keeps the
        full weight: that feeling is integral to it. No
        context given = no discount, the old behaviour."""
        d=self.deficits()
        discount={}
        if context_words:
            ctx={str(w).lower().strip(".,!?;:'\"()").rstrip("s")
                 for w in context_words}
            for k,src in self._mood_source.items():
                if d.get(k,0)<=0 or src.get("age",99)>6:
                    continue
                src_words={w.rstrip("s") for w in
                           src.get("words") or []}
                if src_words and not (ctx & src_words):
                    discount[k]=round(0.65*src.get("share",0)
                                      *(0.94**src.get("age",0)),4)
            if discount:
                d={k:round(v*(1-discount.get(k,0)),4)
                   for k,v in d.items()}
        # motivation scales the drive behind each deficit:
        # earned competence engages harder, cue-triggered
        # wanting pulls toward targets carrying reward cues,
        # and effort is priced by load (EVC) so a costly
        # method loses net value exactly when control is
        # already spent. Prior competence + no cues + low
        # load reproduces the old steering numbers.
        mot=self.motivation(context_words)
        drives={}
        raw=self.deficits()
        for need,deficit in d.items():
            # attribution discount scales the deficit part;
            # the cue-urge part of drive is motivational,
            # not mood, and is not discounted away
            urge=0.06*mot[need]["wanting"]*mot[need]["cue_match"]
            if deficit<=0:
                drives[need]=round(urge,4); continue
            ratio=((mot[need]["drive"]-urge)/raw[need]
                   if raw[need]>0 else 1.0)
            drives[need]=round(deficit*ratio+urge,4)
        field={}; method={}
        for need,drive in drives.items():
            if drive<=0: continue
            for f,w in self._FIELD_BIAS.get(need,{}).items():
                field[f]=round(max(-.3,min(.3,
                    field.get(f,0)+2*drive*w)),3)
            for m,w in self._METHOD_BIAS.get(need,{}).items():
                method[m]=round(max(-.3,min(.3,
                    method.get(m,0)+drive*w)),3)
        load_excess=max(0.0,self.cognitive_load()["load"]-0.18)
        effort_penalty={}
        if load_excess>0:
            for m in list(method):
                pen=round(0.08*self._EFFORT.get(m,0.4)
                          *load_excess,4)
                if pen:
                    effort_penalty[m]=pen
                    method[m]=round(method[m]-pen,3)
        return {"field_bias":field,"method_bias":method,
                "attribution_discount":discount,
                "effective_deficits":d,
                "drives":drives,
                "effort_penalty":effort_penalty,
                "top_deficit":self.top_need(),
                "risk_appetite":round(max(0.0,min(1.0,
                    .5+d.get("play",0)+d.get("seek",0)
                    -1.5*d.get("safety",0)
                    +0.3*(self.competence()-0.5))),3)}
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
                    +0.15*(float((self._last_appraisal or {})
                                .get("arousal",0.0) or 0.0)
                               if self._appraisal_age<=2 else 0.0))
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
                "last_appraisal":dict(self._last_appraisal),
                "appraisal_age":self._appraisal_age,
                "mood_source":{k:dict(v) for k,v in
                               self._mood_source.items()},
                "motivation":{
                    "comp_succ":dict(self._comp_succ),
                    "comp_fail":dict(self._comp_fail),
                    "wanting":dict(self._wanting),
                    "liking":dict(self._liking),
                    "cue_words":{k:list(v) for k,v in
                                 self._cue_words.items()}}}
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
            # a snapshot without an age is an old input: its
            # words must not headline feelings after restart
            age=snap.get("appraisal_age")
            self._appraisal_age=(min(999,max(0,int(age)))
                                 if isinstance(age,(int,float))
                                 else 999)
        ms=snap.get("mood_source")
        if isinstance(ms,dict):
            self._mood_source={
                k:{"words":[str(w) for w in
                            (v.get("words") or [])][:8],
                   "share":max(0.0,min(0.85,float(
                       v.get("share",0) or 0))),
                   "age":min(999,max(0,int(
                       v.get("age",0) or 0)))}
                for k,v in ms.items()
                if k in NEEDS and isinstance(v,dict)}
        mot=snap.get("motivation")
        if isinstance(mot,dict):
            for src,dst,lo,hi in (
                    ("comp_succ",self._comp_succ,0.0,1e6),
                    ("comp_fail",self._comp_fail,0.0,1e6),
                    ("wanting",self._wanting,0.0,1.0),
                    ("liking",self._liking,0.0,1.0)):
                vals=mot.get(src) or {}
                for k in NEEDS:
                    if isinstance(vals.get(k),(int,float)):
                        dst[k]=max(lo,min(hi,float(vals[k])))
            cw=mot.get("cue_words") or {}
            for k in NEEDS:
                if isinstance(cw.get(k),list):
                    self._cue_words[k]=[str(w) for w in
                                        cw[k]][:12]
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
        # Deficit trajectory, the only trajectory expression
        # may call deepening/easing/swinging: satisfaction
        # sliding above its baseline is a surplus being spent,
        # not an emotion deepening, and a deficit of a few
        # hundredths is weather however steadily it arrived.
        # (The mover/trend clauses used to read raw
        # satisfaction steps, so an all-zero-deficit state
        # still announced that loneliness had deepened.)
        def dseries(key):
            w=self.weights.get(key,1)
            return [round(max(0.0,(self.BASE[key]-x)*w),4)
                    for x in series(key)]
        dvals=dseries(top); dvals2=dseries(second)
        dsteps=[b-a for a,b in zip(dvals,dvals[1:])]
        dsigns=[1 if x>=0.004 else -1 if x<=-0.004 else 0
                for x in dsteps]
        dnz=[x for x in dsigns if x]
        dreversals=sum(1 for a,b in zip(dnz,dnz[1:]) if a!=b)
        dswing=(max(dvals)-min(dvals)) if dvals else 0.0
        ddelta=dvals[-1]-dvals[0] if len(dvals)>1 else 0.0
        ddelta2=dvals2[-1]-dvals2[0] if len(dvals2)>1 else 0.0
        drecent=sum(dsteps[-3:]) if dsteps else 0.0
        dheld=(len(dsigns)>=3
               and all(x==0 for x in dsigns[-3:])
               and dswing>=0.04 and d1>=0.08)
        clauses=[]  # (salience, kind, text, flags)
        main_closing=False
        def add(salience,kind,text,**flags):
            clauses.append((salience,kind,text,flags))
        # surplus geometry: which needs sit above their usual
        # level, by how much, and in what order. A settled
        # state is described by that measured shape, so two
        # settled states with different shapes do not read as
        # one frame with the fullest noun swapped (live
        # 2026-12-26: the same settled sentence headlined
        # tea-stall, library, nonsense and Hinglish asks).
        surplus_ranked=sorted(
            NEEDS,key=lambda k:(-(self.v[k]-self.BASE[k]),
                                NEEDS.index(k)))
        def surplus_band(x):
            return ("well above" if x>=0.18 else
                    "clearly above" if x>=0.1 else
                    "a little above" if x>=0.05 else
                    "just above")
        def surplus_phrase():
            parts=[]
            for k in surplus_ranked:
                s=self.v[k]-self.BASE[k]
                if s<0.02 or len(parts)>=2:
                    break
                parts.append(f"{self._PLAIN[k]} "
                             f"{surplus_band(s)} its usual level")
            return parts
        # ---- main clause: the relation between the needs ----
        if d1<0.03:
            parts=surplus_phrase()
            if d1<0.005:
                # every deficit is zero: naming a tie-broken
                # "nearest want" would invent a feeling
                if len(parts)==2:
                    main=(f"{parts[0]} and {parts[1]}, and "
                          f"no want is asking for attention")
                elif len(parts)==1:
                    main=(f"{parts[0]}, and no want is "
                          f"asking for attention")
                else:
                    main=("nothing sits above its usual "
                          "level and no want is asking for "
                          "attention")
            elif len(parts)==2:
                main=(f"{parts[0]} and {parts[1]}, and the "
                      f"nearest want, {e1}, is only "
                      f"{depth_word(d1)}")
            elif len(parts)==1:
                main=(f"{parts[0]}, and the nearest want, "
                      f"{e1}, is only {depth_word(d1)}")
            elif d2>=0.015:
                main=(f"no need sits above its usual level; "
                      f"{e1} and {e2} are the nearest wants, "
                      f"both only {depth_word(d1)}")
            else:
                main=(f"nothing sits above its usual level "
                      f"and nothing pulls hard; {e1} is the "
                      f"nearest want, {depth_word(d1)}")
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
            elif d1<0.09 and ddelta>=0.04:
                main=(f"a mild {e1} and a mild {e2} share "
                      f"the front, neither amounting to "
                      f"much yet")
            elif d1<0.09:
                main=(f"{e1} and {e2} are level with each "
                      f"other, both still mild")
            elif ddelta>=0.04:
                # the leader's deficit rose into parity: it
                # climbed to meet the runner-up, not sank
                main=(f"{e1} has risen to meet {e2}, and now "
                      f"the two of them share the front")
            elif ddelta<=-0.04:
                main=(f"{e1} has eased back level with "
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
                parts=surplus_phrase()
                if parts:
                    main=(f"a {depth_word(d1)} {e1} is the "
                          f"only want worth naming, against "
                          f"{' and '.join(parts)}")
                else:
                    main=(f"a {depth_word(d1)} {e1} is the "
                          f"only want worth naming, and "
                          f"nothing sits above its usual "
                          f"level to answer it")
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
            elif conc>=0.75 and ddelta<=-0.04:
                main=(f"{e1} is nearly the whole story "
                      f"in here, though it is loosening; "
                      f"{e2} barely registers behind it")
            elif conc>=0.75 and ddelta>=0.04:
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
            # closing/pulling-away are deficit movements: the
            # runner-up closes when ITS deficit grows faster,
            # the leader pulls away when its own does. (This
            # read satisfaction deltas and said the opposite:
            # a static leader with a rising runner-up was
            # announced as pulling away.)
            if ddelta2-ddelta>=0.05 and ddelta2>=0.03:
                main_closing=True
                main=(f"{e1} still leads {e2}, but {e2} is "
                      f"closing in and may take the front "
                      f"soon")
            elif ddelta-ddelta2>=0.05 and ddelta>=0.03:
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
        # Only deficit movement counts, and only once it is
        # material: a swing between no deficit and a mild one
        # is weather the main clause already named, not a
        # second dramatic sentence, and satisfaction sliding
        # above baseline is not the emotion deepening. The
        # wording is composed from where the deficit sits in
        # its own recent range, which way the latest steps
        # took it, and how deep it runs now versus at its
        # recent worst -- different geometry, different words.
        if len(dvals)>=3 and dswing>=0.03:
            dmax,dmin=max(dvals),min(dvals)
            if dreversals>=3 and dswing>=0.06 and dmax>=0.09:
                if d1>=dmax-0.25*dswing:
                    opening=(f"the {e1} keeps swinging back "
                             f"to its {depth_word(dmax)} end")
                elif d1<=dmin+0.25*dswing:
                    opening=(f"the {e1} has swung up to "
                             f"{depth_word(dmax)} and back "
                             f"toward quiet")
                else:
                    opening=(f"the {e1} swings between "
                             f"{depth_word(dmin)} spells and "
                             f"{depth_word(dmax)} ones and is "
                             f"between the two just now")
                if drecent>=0.015:
                    tail=("the latest turn is taking it "
                          "deeper again")
                elif drecent<=-0.015:
                    tail=("the latest turn has eased it, "
                          "though the swing has not settled")
                else:
                    tail=("it is pausing there rather than "
                          "settling")
                add(0.05+dswing,"trend",
                    f"{opening}; {tail}",easing=None)
            elif dheld:
                add(0.05,"trend",
                    f"the {e1} has held {depth_word(d1)} "
                    f"for a while now, neither easing nor "
                    f"deepening",easing=None)
            elif abs(ddelta)>=0.05 and abs(drecent)>=0.03 \
                    and (drecent>0)!=(ddelta>0) \
                    and max(d1,dvals[0])>=0.08:
                was="deepening" if ddelta>0 else "easing"
                now=("deepening again" if drecent>0
                     else "easing at last")
                add(0.05+abs(ddelta),"trend",
                    f"the {e1} was {was} for a stretch and "
                    f"has lately turned, {now}",
                    easing=drecent<0)
            elif ddelta<=-0.05 and dvals[0]>=0.08:
                if d1>=0.18:
                    text=(f"the {e1} has been easing, "
                          f"though it is still "
                          f"{depth_word(d1)} enough to "
                          f"steer by")
                elif d1<0.05:
                    text=(f"the {e1} that was "
                          f"{depth_word(dvals[0])} has "
                          f"eased back toward quiet")
                else:
                    text=(f"the {e1} has been easing "
                          f"lately, and the pull is "
                          f"loosening")
                add(0.05+abs(ddelta),"trend",text,
                    easing=True)
            elif ddelta>=0.05 and d1>=0.08:
                if ddelta2>=0.04:
                    text=(f"the {e1} keeps deepening, and "
                          f"the {e2} is sinking with it "
                          f"rather than offering relief")
                elif ddelta2<=-0.04:
                    text=(f"the {e1} keeps deepening even "
                          f"as the {e2} eases, which leaves "
                          f"it alone at the front")
                elif d1>=self.PRESSING:
                    text=(f"the {e1} has been deepening "
                          f"and now presses, wanting "
                          f"{self._WANT[top]}")
                else:
                    text=(f"the {e1} has been deepening "
                          f"rather than easing, though it "
                          f"is still only {depth_word(d1)}")
                add(0.05+ddelta,"trend",text,easing=False)
            elif abs(ddelta)>=0.03 and (
                    d1>=0.08 if ddelta>0
                    else dvals[0]>=0.08):
                easing=ddelta<0
                add(0.04+abs(ddelta),"trend",
                    f"the {e1} is "
                    f"{'easing' if easing else 'deepening'} "
                    f"a little, not enough yet to change "
                    f"the picture",easing=easing)
        # ---- appraisal clause: what the last input stirred -
        # A caller answering a task passes that task's own
        # appraisal and words: appraise() alone never stored
        # them, so task feelings cited the PREVIOUS input
        # ('help' from the library ask served on shop, bakery
        # and clinic alike) and read verbatim across tasks.
        if isinstance(ctx.get("appraisal"),dict):
            a=dict(ctx["appraisal"])
            _hits=self._hit_words(ctx.get("words"))
            if _hits: a["words"]=_hits
        else:
            a=(self._last_appraisal
               if self._appraisal_age<=2 else {}) or {}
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
        # Cumulative served counts are bookkeeping, not a
        # current feeling: live, a lifetime count kept
        # announcing "repeated attention has nearly settled
        # the frustration" on every ask, whatever had just
        # happened. Feeding is only claimed when the recent
        # trajectory shows it -- the leader's satisfaction
        # actually rose lately, or its deficit actually eased
        # from a felt level to a trace.
        top_series=series(top)
        top_rose=(top_series[-1]-top_series[0]
                  if len(top_series)>1 else 0.0)
        trend_easing=any(c[1]=="trend" and c[3].get("easing")
                         for c in clauses)
        if top_rose>=0.05 and d1>=0.1 and not trend_easing:
            add(0.07,"served",
                f"{self._PLAIN[top]} has been fed lately "
                f"and still the {e1} runs "
                f"{depth_word(d1)}")
        elif d1>=0.12 and top_rose<=0.01:
            fed_others=[k for k in NEEDS if k!=top
                        and len(series(k))>1
                        and series(k)[-1]-series(k)[0]>=0.05]
            if fed_others:
                k=max(fed_others,
                      key=lambda k:series(k)[-1]-series(k)[0])
                add(0.07,"served",
                    f"{self._PLAIN[k]} has been fed lately "
                    f"while {self._PLAIN[top]} has had "
                    f"nothing, which is part of why the "
                    f"{e1} leads")
        elif (d1<0.04 and len(dvals)>1 and dvals[0]>=0.06
              and ddelta<=-0.03
              and not any(c[1]=="trend" for c in clauses)):
            add(0.05,"served",
                f"the {e1} that was {depth_word(dvals[0])} "
                f"has eased to {depth_word(d1)}")
        # ---- mover clause: the need that has been moving --
        # in a run, when it is not the leader (the trend
        # clause owns the leader). The run is measured on the
        # DEFICIT and must be material at both ends of the
        # claim: deepening is only said of a deficit that has
        # actually reached a felt level, easing only of one
        # that started there. Routine drift of a few
        # thousandths, or satisfaction spending a surplus
        # above baseline, is not an emotion deepening behind
        # the leader -- saying so made a settled mind
        # announce deepening loneliness at deficit zero, and
        # made the same sentence headline every state. What
        # is said follows the mover's level, its distance
        # behind the leader, and how long the run has held.
        if len(self._history)>=2:
            best=None
            for k in NEEDS:
                if k==top:
                    continue
                if main_closing and k==second:
                    continue  # main already says it is closing
                kd=dseries(k)
                ks=[b-a for a,b in zip(kd,kd[1:])]
                run=0; direction=0
                for x in reversed(ks):
                    sgn=1 if x>=0.004 else -1 if x<=-0.004 else 0
                    if sgn and (not direction or sgn==direction):
                        direction=sgn; run+=1
                    else:
                        break
                if not run:
                    continue
                moved=abs(sum(ks[-run:]))
                start=kd[-1-run]; cur=d[k]
                # materiality: the level the claim is about
                # must be felt, and the movement itself must
                # exceed ordinary drift
                if moved<0.025:
                    continue
                if direction>0 and cur<0.06:
                    continue
                if direction<0 and start<0.06:
                    continue
                if best is None or (moved,run)>(best[2],best[1]):
                    best=(k,run,moved,direction,start,cur)
            if best:
                k,run,moved,direction,start,cur=best
                ek=self._EMOTION[k]
                close=d1-cur<=0.05
                again=("deepening again" if run==2 else
                       "still deepening" if run>=3 else
                       "deepening")
                if direction>0 and close and run>=2:
                    text=(f"the {ek} is closing on the {e1} "
                          f"from behind, {depth_word(cur)} "
                          f"now and {again}")
                elif direction>0 and cur>=0.18:
                    text=(f"behind the {e1}, the {ek} is "
                          f"{depth_word(cur)} in its own "
                          f"right and is {again}")
                elif direction>0 and run==1:
                    text=(f"behind the {e1}, a "
                          f"{depth_word(cur)} {ek} has "
                          f"begun to deepen")
                elif direction>0:
                    text=(f"a {depth_word(cur)} {ek} keeps "
                          f"deepening behind the {e1}, "
                          f"wanting {self._WANT[k]}")
                elif cur<0.04:
                    text=(f"the {ek} that was "
                          f"{depth_word(start)} has eased "
                          f"back toward quiet behind the "
                          f"{e1}")
                elif run==1:
                    text=(f"the {ek} has begun easing, "
                          f"though it is still "
                          f"{depth_word(cur)} behind the "
                          f"{e1}")
                else:
                    text=(f"the {ek} is "
                          f"{'easing again' if run==2 else 'still easing'} "
                          f"behind the {e1}, "
                          f"{'still ' if cur>=0.18 else 'down to '}"
                          f"{depth_word(cur)} but not yet "
                          f"quiet")
                add(0.04+min(moved,0.12)+0.01*min(run,4),
                    "mover",text)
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
        elif focus and d1<0.04:
            # settled state, something specific in front: the
            # expression still belongs to this moment, not to
            # whichever task happened to be answered before.
            # The relation named is this state's shape around
            # the focus -- which surplus is carrying the
            # settledness, or how near the nearest want is --
            # not one frame with the focus noun swapped.
            parts=surplus_phrase()
            if activity and not fits:
                add(0.06,"context",
                    f"{focus} is in front while {activity} "
                    f"runs, and the {e1} behind it is only "
                    f"{depth_word(d1)}")
            elif len(parts)>=2:
                third=[k for k in surplus_ranked[2:]
                       if self.v[k]-self.BASE[k]>=0.02]
                if third:
                    k=third[0]
                    add(0.06,"context",
                        f"{focus} is in front, with "
                        f"{self._PLAIN[k]} "
                        f"{surplus_band(self.v[k]-self.BASE[k])} "
                        f"its usual level behind it")
                else:
                    add(0.06,"context",
                        f"{focus} is in front and no want "
                        f"behind it is more than "
                        f"{depth_word(d1)}")
            elif len(parts)==1:
                add(0.06,"context",
                    f"{focus} is in front, and behind it "
                    f"the nearest want is a "
                    f"{depth_word(d1)} {e1}")
            elif d2>=0.015:
                add(0.06,"context",
                    f"{focus} is in front, with {e1} and "
                    f"{e2} the nearest wants beside it")
            else:
                add(0.06,"context",
                    f"{focus} is in front, the nearest want "
                    f"beside it a {depth_word(d1)} {e1}")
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
