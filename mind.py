"""ONE integrated cognitive loop:
SENSE -> PREDICT -> SURPRISE -> SALIENCE -> BROADCAST -> ENRICH ->
EMIT -> LEARN -> sleep(replay/prune/recombine).
Systems talk only via the workspace blackboard."""
import random, re, threading, time
from config import APP_NAME, RULES, SALIENCE_WEIGHTS, WORKSPACE_SLOTS, EMIT_THRESHOLD, DREAM_EVERY_TICKS
from seed import seed_graph, SEED
from predict import Predictor, words_of
from workspace import Workspace
from homeostasis import Homeostasis
from generation import (Generator, detect_non_english,
                        unsupported_message, emit_gate,
                        NON_ENGLISH_TOKENS, asked_episode,
                        question_echo, trace_words,
                        unfaithful_words, whole_clause,
                        compose_life_story)
from commonsense import (sanity, feasibility, coherence,
                         groundedness)
from character import CHARACTERS, modulation

_FUNC_WORDS={"the","a","an","and","or","but","if","then","so",
             "because","before","after","through","into","from",
             "with","without","beside","near","at","in","on",
             "of","to","for","is","are","was","were","be","been",
             "it","its","this","that","i","my","me","we","you",
             "they","what","who","how","why","does","do","would",
             "could","should","can","will","not","no","only",
             "still","yet","already","once","more","most","least",
             "very"}
def _norm_of(text):
    return " ".join(re.sub(r"[^a-z0-9 ]","",
                           str(text or "").lower()).split())
def _skeleton_of(text):
    return " ".join(w if w in _FUNC_WORDS else "_"
                    for w in re.findall(r"[a-z]+",
                                        str(text or "").lower()))

def _clip_words(text, n):
    """Clip at a word boundary, never mid-word."""
    text = " ".join(str(text or "").split())
    if len(text) <= n:
        return text
    return text[:n].rsplit(" ", 1)[0] + "…"


class Feelings:
    """Compatibility shim: emotion words from homeostasis variables."""
    def __init__(self,homeo): self.homeo=homeo
    @property
    def emotions(self): return self.homeo.state()["emotions"]
    def express(self,context=None): return self.homeo.express(context)
    def state(self): return self.homeo.state()

class Mind:
    def __init__(self,store):
        self.store=store; self.lock=threading.RLock()
        # request pressure: parallel streams yield to live
        # requests instead of competing for the GIL/store lock
        self._req_lock=threading.Lock(); self._inflight=0
        self._last_request=0.0
        if store.counts()["nodes"]==0: seed_graph(store)
        # repair pre-inference memory (general-stuck seed/domain
        # words) on every start; idempotent and cheap
        self.field_repair=store.repair_fields(
            {w: f for w, (f, _l) in SEED.items()})
        # relations stored by the old extractor have backwards
        # because-arrows; re-audit them against their evidence
        self.relation_repair=store.repair_relations()
        try: store.demote_function_words()
        except Exception: pass
        # migration: rare/name nodes polluted by circular
        # own-thought visits demote/decay on start (dream
        # repeats it); seed/social names are exempt inside
        try:
            self.rare_name_repair=store.demote_rare_name_nodes(
                {w: f for w, (f, _l) in SEED.items()})
        except Exception:
            self.rare_name_repair=0
        # request ingredient lists welded lived-strength edges
        # (farmer--musician); decay request-only edges on start
        self.request_edge_repair=store.repair_request_edges()
        self.predictor=Predictor(store.db)
        self.workspace=Workspace(slots=WORKSPACE_SLOTS)
        self.homeo=Homeostasis(); self.feelings=Feelings(self.homeo)
        # mood persists in the snapshot DB: a restart (Render free
        # tier sleeps/redeploys) must not reset feelings to BASE
        try: self.homeo.restore(store.get_state("homeostasis"))
        except Exception: pass
        # one seed controls the whole mind: the generator
        # shares the mind's rng stream family so seeded
        # tests are deterministic end to end (Farhan §6)
        self.rng=random.Random()
        self.generator=Generator(
            store, rng=random.Random(
                self.rng.randrange(1 << 30)))
        self.character="friend"
        self.last_surprise=0.0; self.surprise_level=.5
        self.activity="awake"; self.tick_count=0
        self.metrics=[]; self.goals=[]
        self._sense_idx=0; self.recent_chains=[]; self.incubation=[]
        self.phase_log=[]; self.last_thought=None; self.need_served={}
        self._recent_texts=[]
        # recent-thought memory for semantic dedupe: text, chain,
        # form, connection of the last ~120 thoughts, seeded from
        # stored thoughts so a restart does not repeat itself
        self._recent_meta=[]
        self._recent_angles=[]
        try:
            for t in reversed(store.recent_thoughts(120)):
                self._remember_thought(
                    {"text":t.get("text",""),"chain":t.get("chain") or [],
                     "form":None,"connection":(t.get("chain") or [])[:1]
                     + (t.get("chain") or [])[-1:]})
        except Exception:
            pass
        self.offline=False  # bench/tests: curiosity verify must not hit network
        # honest tick budget (seconds, soft): candidate
        # composition/second-wave/dream yield to it instead of
        # one own-thought outlier holding the mind lock for
        # tens of seconds on slow shared CPU; warm ticks run
        # far under it and never notice it exists
        self.tick_budget_s=5.0
        self._dream_due=False
        self._rival_cache={}
        self._method_stats=self._load_json_state("method_stats",{})
        self._method_sequence=self._load_json_state(
            "method_sequence",{"last":None,"pairs":{}})
        # attention selection history survives redeploys: what
        # captured the workspace and paid (or failed) is lived
        # history, not process state
        self.workspace.restore_history(
            self._load_json_state("attention_priority",{}))
        self.open_questions=self._load_json_state("open_questions",[])
        # per-region learning-progress record (Oudeyer et al.
        # 2007): error trajectory per gap neighbourhood, so
        # pursuit follows reducible error, not error level
        self.curiosity_regions=self._load_json_state(
            "curiosity_regions",{}) or {}
        self.curiosity_log=[]
        self.play_log=[]
        self._play_visited=set(self._load_json_state(
            "play_visited",[]) or [])
        # metacognitive control decisions, logged per tick:
        # strategy, readings, reason (monitoring without a
        # logged control act would be decoration)
        self.metacognition_log=[]
        # tick count is lived time, not process time: restore it
        # from the store so a redeploy does not rewind the mind
        # to tick 0 while thoughts/open questions keep their
        # ticks. Floor at the newest opened_tick already stored
        # (pre-persistence rows), never below it.
        try:
            _stored_tick=int(store.get_state("tick_count") or 0)
        except Exception:
            _stored_tick=0
        _opened_floor=max(
            [int(q.get("opened_tick") or 0)
             for q in self.open_questions
             if isinstance(q,dict)] or [0])
        self.tick_count=max(_stored_tick,_opened_floor)
        # same continuity for the prediction-error level: a
        # restart must not jump it back to the 0.5 prior while
        # the predictor's learned transitions persist
        try:
            _sl=store.get_state("surprise_level")
            if _sl is not None:
                self.surprise_level=max(0.0,min(1.0,float(_sl)))
        except Exception:
            pass
    def request_started(self):
        with self._req_lock:
            self._inflight+=1; self._last_request=time.time()
    def request_finished(self):
        with self._req_lock:
            self._inflight=max(0,self._inflight-1)
            self._last_request=time.time()
    def requests_inflight(self):
        with self._req_lock:
            return self._inflight
    def _load_json_state(self,key,default):
        try:
            import json as _j
            v=self.store.get_state(key)
            return _j.loads(v) if v else default
        except Exception:
            return default
    def _save_json_state(self,key,value):
        try:
            import json as _j
            self.store.set_state(key,_j.dumps(value)[:20000])
        except Exception:
            pass
    # ---- language gate + recent-thought memory ----
    def _language_refusal(self,text):
        """English-only, BEFORE ingestion: non-English input is
        refused with the exact message and nothing is learned,
        chained, focused or associated from it. The shape is
        the task_engine ask refusal's superset -- confidence
        0.0 present (never None), low_confidence_reason, and
        the groundedness verdict (abstain, no evidence, no
        belief versions) -- so Mind.ask_question, which gates
        here before delegating, answers a Hindi question in
        exactly the shape the scoped ask would have."""
        lang=detect_non_english(text)
        if not lang: return None
        msg=unsupported_message(lang)
        _qwords=("why","how","what","when","where","who",
                 "which","can","could","does","do","is","are")
        _raw=re.findall(r"[a-z]+",str(text or "").lower())
        qword=next((w for w in _raw[:3] if w in _qwords),"what")
        try:
            from deep_mind import ask_confidence
            grounded=ask_confidence(recognised=False)
        except Exception:
            grounded={"confidence":0.0,"abstain":True,
                      "status":"low_confidence","relevance":0.0,
                      "source_mix":{},"connection":[],
                      "evidence":"","evidence_faithful":False,
                      "belief_versions":[],
                      "reaches_target":False}
        return {"status":"low_confidence","language":lang,
                "confidence":0.0,"groundedness":grounded,
                "low_confidence_reason":msg,
                "question_word":qword,
                "message":msg,"mind_says":msg,"silent":True,
                "chain":[],"sentence_chain":[],"focus":None,
                "focus_word":None,"depth":0,
                "connection":[],"evidence":"","coherence":0.0,
                "evidence_ranked":[],"analogies":[],
                "relationship":None,"mechanism":"","hops":[],
                "source":None,"content_words":[],
                "learned_words":[],"learned":[],"words":[],
                "fields":{},"surprise":0.0,"expected":[],
                "appraisal":{},"feelings":self.feelings.express()}
    def _remember_thought(self,thought):
        if not thought or not thought.get("text"): return
        meta={"text":thought["text"],
              "norm":_norm_of(thought["text"]),
              "skel":_skeleton_of(thought["text"]),
              "tokens":set(re.findall(r"[a-z0-9]+",
                                      thought["text"].lower())),
              "chain":list(thought.get("chain") or []),
              "form":thought.get("form"),
              # which rival beliefs this saying already
              # competed against, so the same conflict does
              # not bid again while a new rival still can
              "rival_texts":[str(c.get("text") or "")
                             for c in
                             thought.get("contradictions")
                             or []],
              "connection":[str(c).lower() for c in
                            thought.get("connection") or []]}
        self._recent_meta=(self._recent_meta+[meta])[-120:]
        self._recent_texts=(self._recent_texts
                            +[thought["text"]])[-120:]
    def _repeat_of_recent(self,thought,own_form=False):
        """Semantic/chain similarity suppression: near-identical
        wording (difflib>=0.80, stricter than the 0.85 bench
        line), token overlap, same chain material, or same
        connection in the same form recently = a repeat, even
        reworded. Returns the similarity or 0. With own_form,
        only sayings in the thought's own form count: a
        competition thought necessarily reuses the contested
        chain and quotes the rival, so ordinary recent thoughts
        on that chain must not suppress its first saying --
        only an earlier competition saying can."""
        import difflib
        text=str(thought.get("text") or "")
        norm=" ".join(re.sub(r"[^a-z0-9 ]","",text.lower()).split())
        tokens=set(norm.split())
        chain=list(thought.get("chain") or [])
        cset=set(chain)
        conn={str(c).lower() for c in thought.get("connection") or []}
        worst=0.0
        for i,m in enumerate(reversed(self._recent_meta[-120:])):
            if own_form and m.get("form")!=thought.get("form"):
                continue
            jac=0.0
            if tokens and m["tokens"]:
                jac=len(tokens&m["tokens"])/len(tokens|m["tokens"])
                if jac>=0.62: return jac
            if jac>=0.35:
                mnorm=m.get("norm") or _norm_of(m["text"])
                # quick_ratio is an upper bound on ratio: below
                # the threshold the exact ratio cannot pass, so
                # skipping it changes no decision
                _sm=difflib.SequenceMatcher(None,norm,mnorm)
                ratio=_sm.ratio() if _sm.quick_ratio()>=0.78 else 0.0
                if ratio>=0.78: return ratio
                worst=max(worst,ratio)
            if cset and m["chain"]:
                rset=set(m["chain"])
                cjac=len(cset&rset)/max(1,len(cset|rset))
                if cjac>=0.75: return cjac
                if i<30 and conn and conn==set(m["connection"]) \
                        and thought.get("form")==m.get("form"):
                    return 0.9
        return 0.0
    def _text_repeat(self,text,form=None):
        """Near-duplicate wording vs the last 120 thoughts:
        token jaccard>=0.58, or jaccard>=0.2 with difflib
        ratio>=0.75 (stricter and wider than the 0.85/40 bench
        line, so duplicate emits are structurally suppressed,
        not luck-dependent). With form, only sayings in that
        form count (a competition saying quotes the rival and
        the contested chain, so loose overlap with ordinary
        thoughts is its subject matter, not a repeat)."""
        import difflib
        norm=" ".join(re.sub(r"[^a-z0-9 ]","",
                             str(text or "").lower()).split())
        tokens=set(norm.split())
        if not tokens: return 0.0
        for m in self._recent_meta[-120:]:
            if form and m.get("form")!=form: continue
            if not m["tokens"]: continue
            jac=len(tokens&m["tokens"])/len(tokens|m["tokens"])
            if jac>=0.58: return jac
            if jac>=0.2:
                mnorm=m.get("norm") or _norm_of(m["text"])
                _sm=difflib.SequenceMatcher(None,norm,mnorm)
                if _sm.quick_ratio()>=0.75 and _sm.ratio()>=0.75:
                    return _sm.ratio()
        return 0.0
    def _recent_form_counts(self,n=30):
        forms=[x.get("form") for x in self.metrics[-n:]
               if x.get("form")]
        return forms,{f:forms.count(f) for f in set(forms)}
    def _fallback_form(self,cand,thought):
        """Question cap for fallback thoughts: when questions
        already fill recent ticks, a grounded-but-repeated
        thought is re-angled as the most absent honest form
        (plan/warning/analogy, cause only on episode/directed
        evidence) instead of yet another question. Structural-
        prior evidence may only headline a question, so it
        keeps the question form."""
        forms,counts=self._recent_form_counts(20)
        share=counts.get("question",0)/max(1,len(forms))
        if share<0.45 and forms[-3:]!=["question"]*3:
            return "question"
        ev=str((thought or {}).get("evidence") or "").lower()
        if "structural prior" in ev or "ungrounded" in ev:
            return "question"
        _,counts30=self._recent_form_counts(30)
        options=["plan","warning","analogy"]
        if (cand or {}).get("episode") or \
                (thought or {}).get("directed_edges"):
            options.append("cause")
        return min(options,key=lambda f:counts30.get(f,0))
    def _chain_link_evidence(self,chain):
        """Measured grounding of one chain, honestly labelled.

        Every consecutive pair is checked against the real
        graph (edge either way, lived flag and weight kept)
        and against lived episodes holding both words. A
        chain whose links exist is book/lived grounded and
        says so with its weights; a chain with no link at
        all is ungrounded and says only that. The silent
        fallback used to stamp "[ungrounded] no grounded
        path" on every chain it touched -- including lived
        shop--sells at 1.09 -- so the gate rejected grounded
        material for a grounding failure that never happened
        and the mind almost never spoke. Returns
        (evidence, grounded_share, mean_link_strength)."""
        chain=[str(w).lower() for w in chain or [] if w]
        if len(chain)<2:
            _w=chain[0] if chain else "nothing"
            return (f"[ungrounded] no grounded path yet for "
                    f"{_w} alone",0.0,0.0)
        links=[];missing=[]
        for a,b in zip(chain,chain[1:]):
            e=None
            try:
                e=(self.store.edge_weight(a,b)
                   or self.store.edge_weight(b,a))
            except Exception:
                e=None
            if e:
                links.append((a,b,float(e.get("weight") or 0),
                              bool(e.get("lived"))))
            else:
                try:
                    _ep=self.store.episode_pair(a,b)
                except Exception:
                    _ep=False
                if _ep:
                    links.append((a,b,None,True))
                else:
                    missing.append((a,b))
        share=len(links)/max(1,len(chain)-1)
        strength=(sum(w/(w+0.5) if w is not None else 0.6
                      for _,_,w,_ in links)/len(links)
                  if links else 0.0)
        def _desc(a,b,w,lived):
            if w is None:
                return f"{a}--{b} in one lived episode"
            return (f"{a}--{b} {w:.2f} "
                    f"{'lived' if lived else 'book'}")
        if links and not missing:
            _lived=[l for *_,l in links]
            tag=("lived graph path" if all(_lived)
                 else "book graph path" if not any(_lived)
                 else "lived+book graph path")
            ev=(f"[{tag}] {' -> '.join(chain)} ("
                +", ".join(_desc(*l) for l in links)+")")
        elif links:
            ev=(f"[partially grounded] {' -> '.join(chain)}: "
                +", ".join(_desc(*l) for l in links)
                +"; no direct link "
                +", ".join(f"{a}--{b}" for a,b in missing))
        else:
            _a,_b=chain[0],chain[-1]
            _fa=(self.store.node(_a) or {}).get(
                "field","general")
            _fb=(self.store.node(_b) or {}).get(
                "field","general")
            ev=(f"[ungrounded] no grounded path yet for "
                f"{_a} ({_fa}) and {_b} ({_fb})")
        return ev,round(share,3),round(strength,3)
    @staticmethod
    def _silent_score(coherence,groundedness,novelty,
                      share,strength):
        """A silent thought's score, derived from its own
        chain: coherence, groundedness, novelty, how much
        of the chain is really linked and how strongly.
        It stays below the emit threshold -- silence is not
        a claim -- but two different chains no longer both
        report the old constant cap of 0.29."""
        def _c(x):
            return max(0.0,min(1.0,float(x or 0)))
        quality=(0.34*_c(coherence)+0.26*_c(groundedness)
                 +0.16*_c(novelty)+0.14*_c(share)
                 +0.10*_c(strength))
        return round(0.04+0.25*quality,3)
    def _question_from_evidence(self,cand,thought,silent=False,
                                avoid=(),form="question",need=None):
        """A grounded-but-repeated (or ungrounded) thought is
        re-composed from the gap's own specifics by the
        generator's evidence-atom composer: the fresh material
        near the chain and how it is actually attached
        (episode companion with its gist, or graph neighbour
        with weight/lived/field), what is missing between the
        endpoints, and the chain's shape. No opening/question
        frame list is rotated here; material selection is the
        only choice this method makes, and it is driven by
        recent use. Returns (text, consequence)."""
        chain=list(thought.get("chain") or cand.get("chain") or [])
        # name-field material never headlines even the fallback
        # question (socially-lived person excepted via generator)
        _allow=self.generator._person_allow(cand or {})
        _clean=self.generator._clean_chain(chain,_allow)
        if len(_clean)>=2: chain=_clean
        a,b=chain[0],chain[-1]
        ep=(cand or {}).get("episode") or {}
        ep_material=[w for w in self.generator._clean_chain(
                         ep.get("words") or [],_allow)
                     if w not in chain]
        nb_rows=[]; nb_material=[]
        for w in (a,b):
            try:
                for n in self.store.neighbours(w,limit=12):
                    if n["name"] in chain \
                            or n["name"] in NON_ENGLISH_TOKENS \
                            or self.generator._is_name_word(
                                n["name"], _allow) \
                            or not self.generator._clean_chain(
                                [n["name"]], _allow):
                        continue
                    nb_rows.append({**n,"near":w})
                    nb_material.append(n["name"])
            except Exception:
                pass
        material=list(dict.fromkeys(ep_material+nb_material))
        if avoid:
            fresh=[w for w in material if w not in set(avoid)]
            if fresh: material=fresh
        _used=[w for c in self.recent_chains[-12:] for w in c]
        material.sort(key=lambda w:_used.count(w))
        return self.generator.compose_gap(
            chain,form=form,silent=silent,
            episode=ep or None,material=material,
            neighbour_rows=nb_rows,
            coherence=(thought or {}).get(
                "coherence",(cand or {}).get("coherence")),
            groundedness=(thought or {}).get(
                "groundedness",(cand or {}).get("groundedness")),
            allow=_allow,avoid=avoid,
            method=(cand or {}).get("method"),need=need)
    def _cite_searched_material(self,thought,best=None):
        """Evidence must cite what the text actually names.

        Composition may name searched material -- an episode
        companion, a neighbour/alternative the search found, a
        typed relation's far end, a rival claim's concept --
        while the evidence string cited only the connection
        pair, so a chain/text audit read those nouns as
        untraced. Here every content noun in the text that
        neither chain nor evidence traces is looked up against
        real attachment (the candidate's episode, a rival
        chain, a typed relation or lived/read edge to a chain
        word, an episode holding it beside an endpoint) and
        cited with that attachment's own values. A noun with
        no real attachment stays uncited -- citation never
        launders foreign material into evidence."""
        if not thought or not thought.get("text"):
            return thought
        chain=[str(w).lower() for w in thought.get("chain") or []]
        evidence=str(thought.get("evidence") or "")
        allowed=trace_words(chain,thought.get("connection") or [],
                            evidence)
        foreign=unfaithful_words(thought["text"],allowed)[:6]
        if not foreign:
            return thought
        from meaning import base_forms
        def forms(w):
            return list(dict.fromkeys(
                [w]+sorted(base_forms(w))+[w.rstrip("s")]))
        ep=(best or {}).get("episode") or {}
        ep_words={str(w).lower() for w in ep.get("words") or []}
        ep_text=set(re.findall(r"[a-z]+",
                               str(ep.get("text") or "").lower()))
        rivals=thought.get("contradictions") or []
        try:
            rels=self.store.typed_relations(chain) if chain else []
        except Exception:
            rels=[]
        endpoints=list(dict.fromkeys(
            chain[:1]+chain[-1:]+chain[1:-1]))
        citations=[]; ep_checks=0
        _fields={}
        for c in chain:
            try:
                _fields[c]=(self.store.node(c) or {}).get(
                    "field","general")
            except Exception:
                _fields[c]="general"
        for w in foreign:
            cite=None
            # field labels named in the text ("life against
            # mind", "cone (business)") are measured state of
            # a chain word; cite the filing, not a topic
            _filed=[c for c in chain if _fields.get(c)==w]
            if _filed:
                cite=f"{_filed[0]} is filed under {w}"
            for f in forms(w):
                if f in ep_words or f in ep_text:
                    beside=[c for c in chain if c in ep_words]
                    src=ep.get("source") or "lived"
                    who=(f" with {ep['person']}"
                         if ep.get("person") else "")
                    cite=(f"episode companion {w} in the "
                          f"{src} episode searched{who}"
                          + (f", beside {', '.join(beside[:2])}"
                             if beside else ""))
                    break
            if cite is None:
                for r in rivals:
                    _rtoks=set(re.findall(
                        r"[a-z]+",
                        str(r.get("text") or "").lower()))
                    if any(f in (r.get("chain") or [])
                           or f in _rtoks for f in forms(w)):
                        cite=(f"rival claim carries {w} "
                              f"(score "
                              f"{float(r.get('score') or 0):.2f}: "
                              f"{str(r.get('why') or '')[:80]})")
                        break
            if cite is None:
                for r in rels:
                    ends={r.get("a"),r.get("b")}
                    if ends & set(chain) and \
                            ends & set(forms(w)):
                        ev=str(r.get("evidence") or "")
                        tier=("book" if ev.startswith(
                                  ("conceptnet:","wordnet:"))
                              else "asker" if ev.startswith(
                                  "request:")
                              else "intervention" if ev.startswith(
                                  "intervention:")
                              else "lived")
                        _far=(r["b"] if r["a"] in chain
                              else r["a"])
                        _ff=(self.store.node(_far) or {}).get(
                            "field","general")
                        cite=(f"{tier} relation {r['a']} "
                              f"--{r.get('rel')}--> {r['b']} "
                              f"({_far} filed under {_ff}, weight "
                              f"{float(r.get('weight') or 0):.2f}"
                              + (f", weakened from "
                                 f"{float(r['previous_weight']):.2f}"
                                 f" at tick "
                                 f"{r.get('weakened_tick')}"
                                 if r.get("previous_weight")
                                 is not None else "")
                              + ")")
                        break
            if cite is None:
                for anchor in endpoints:
                    hit=None
                    for f in forms(w):
                        try:
                            hit=self.store.edge_weight(anchor,f)
                        except Exception:
                            hit=None
                        if hit:
                            node=self.store.node(f) or {}
                            cite=(f"searched beside {anchor}: "
                                  f"{w} "
                                  f"({node.get('field','general')}"
                                  f", weight "
                                  f"{float(hit.get('weight') or 0):.2f}"
                                  f", {'lived' if hit.get('lived') else 'read-only'})")
                            break
                    if cite:
                        break
            if cite is None and ep_checks<3:
                # last resort, bounded: an episode holding the
                # word beside a chain endpoint (LIKE scan,
                # cached) -- at most three such checks a tick
                for anchor in endpoints[:2]:
                    ep_checks+=1
                    try:
                        held=any(self.store.episode_pair(anchor,f)
                                 for f in forms(w))
                    except Exception:
                        held=False
                    if held:
                        cite=(f"episode companion {w} beside "
                              f"{anchor} (one lived episode "
                              f"holds both)")
                        break
                    if ep_checks>=3:
                        break
            if cite:
                citations.append(cite)
        if citations:
            thought={**thought,"evidence":(
                evidence+"; " if evidence else "")
                +"; ".join(citations)}
        return thought
    # ---- habit vs goal-directed method control ----
    # Two systems bid for how the mind thinks next, as in the
    # Daw model-based/model-free account: a HABIT system reads
    # cached values -- a method that repeatedly succeeded in
    # THIS context is reached for again without deliberation
    # -- and a GOAL-DIRECTED system computes from the current
    # need what should serve it now. Neither wins by fiat:
    # arbitration weights each by its reliability here. Habit
    # reliability is its context-matched track record (many
    # successes in a context like this one = sure; a habit
    # formed elsewhere is a cached value whose outcome has
    # been devalued by the context change, so it is
    # discounted by context similarity, not merely outvoted).
    # Goal reliability is how clearly a need presses: a deep
    # single deficit gives the goal model a definite answer,
    # a flat need state leaves it guessing and habit rules.
    def method_stats(self):
        out={}
        for m,st in (self._method_stats or {}).items():
            tried=int(st.get("tried",0)); succ=float(st.get("success",0))
            out[m]={"tried":tried,"success":round(succ,2),
                    "rate":round((succ+1)/(tried+2),3)}  # Laplace prior
        return out
    def method_bias(self):
        # bias in score units: proven methods up, failing methods down
        return {m:round((st["rate"]-.5)*.24,3)
                for m,st in self.method_stats().items() if st["tried"]>=2}
    def _context_tokens(self,need=None,words=()):
        """The context a habit is keyed to: the need being
        served and the fields of the material in front of the
        mind. Fields, not words -- a habit formed thinking
        about feelings/life material should transfer to new
        feelings/life material and fail to transfer to
        science/tech, which is exactly the generalisation a
        cached value does and does not make."""
        toks=set()
        if need: toks.add("need:"+str(need))
        for w in words or ():
            f=(self.store.node(str(w).lower()) or {}).get("field")
            if f and f!="general": toks.add("field:"+f)
        return toks
    def _record_method(self,method,success,context=()):
        if not method: return
        st=self._method_stats.setdefault(method,{"tried":0,"success":0.0})
        st["tried"]=int(st.get("tried",0))+1
        st["success"]=float(st.get("success",0))+float(success)
        ctx="|".join(sorted(context or ()))
        if ctx:
            contexts=st.setdefault("contexts",{})
            c=contexts.setdefault(ctx,{"tried":0,"success":0.0})
            c["tried"]=int(c.get("tried",0))+1
            c["success"]=float(c.get("success",0))+float(success)
            c["last_tick"]=self.tick_count
            # bounded memory: keep the contexts with the most
            # lived evidence, forget the thinnest first
            if len(contexts)>12:
                for k in sorted(contexts,
                        key=lambda k:contexts[k].get("tried",0))[:-12]:
                    del contexts[k]
        # sequence chunking (Graybiel): a method pair that
        # repeatedly runs back-to-back and succeeds fuses
        # into one performance unit; the first method then
        # primes the second without deliberation
        seq=getattr(self,"_method_sequence",None)
        if isinstance(seq,dict):
            last=seq.get("last")
            if last and last!=method:
                pairs=seq.setdefault("pairs",{})
                pr=pairs.setdefault(last+">"+str(method),
                    {"tried":0,"success":0.0})
                pr["tried"]=int(pr.get("tried",0))+1
                pr["success"]=float(pr.get("success",0))+float(success)
                pr["last_tick"]=self.tick_count
                if len(pairs)>24:
                    for k in sorted(pairs,key=lambda k:
                            pairs[k].get("tried",0))[:-24]:
                        del pairs[k]
            seq["last"]=method
            self._save_json_state("method_sequence",seq)
        self._save_json_state("method_stats",self._method_stats)
    def habit_strength(self,method,context=()):
        """Cached value of a method in this context, in
        [0,1], with its reliability. Strength grows with
        repeated success (log, so the tenth success adds
        less than the second -- overtraining makes habit,
        then saturates) and is discounted by how far the
        current context sits from every context the habit
        was actually formed in (Jaccard over context
        tokens). A method with only global history (recorded
        before contexts existed) holds a weak, unkeyed habit:
        it transfers everywhere a little and nowhere much."""
        st=(self._method_stats or {}).get(method) or {}
        tried=int(st.get("tried",0)); succ=float(st.get("success",0))
        if tried<2:
            return {"strength":0.0,"reliability":0.0,
                    "context_match":0.0,"tried":tried,
                    "matched_tried":0.0,"matched_success":0.0,
                    "outcome_need":None,"recency":0.0,
                    "devaluation_sensitivity":1.0}
        import math
        ctx=set(context or ())
        best_match=0.0; matched_tried=0.0; matched_succ=0.0
        outcome_need=None; recency_num=0.0; recency_den=0.0
        for key,c in (st.get("contexts") or {}).items():
            toks=set(key.split("|")) if key else set()
            if not toks or not ctx:
                continue
            match=len(toks&ctx)/max(1,len(toks|ctx))
            # recency: procedural traces are durable, so decay
            # is slow (half-life ~2000 ticks), but a habit not
            # run for a very long stretch no longer bids at
            # full strength -- extinction by disuse, read off
            # the last_tick that was stored and never used
            _lt=c.get("last_tick")
            age=max(0,self.tick_count-int(
                self.tick_count if _lt is None else _lt))
            recency=0.5**(age/2000.0)
            if match>best_match:
                best_match=match
                needs=[t[5:] for t in toks
                       if t.startswith("need:")]
                outcome_need=needs[0] if needs else None
            # evidence weighted by resemblance: successes in a
            # near context count almost fully, in a far one
            # barely -- devaluation by context change
            matched_tried+=match*recency*int(c.get("tried",0))
            matched_succ+=match*recency*float(c.get("success",0))
            recency_num+=match*recency*int(c.get("tried",0))
            recency_den+=match*int(c.get("tried",0))
        if st.get("contexts"):
            rate=((matched_succ+1)/(matched_tried+2)
                  if matched_tried else 0.5)
            repetition=math.log1p(matched_succ)/math.log1p(12)
            strength=max(0.0,min(1.0,
                repetition*max(0.0,(rate-0.35)/0.65)))
            reliability=min(1.0,matched_tried/8.0)*best_match
        else:
            rate=(succ+1)/(tried+2)
            repetition=math.log1p(succ)/math.log1p(12)
            strength=0.4*max(0.0,min(1.0,
                repetition*max(0.0,(rate-0.35)/0.65)))
            reliability=0.3*min(1.0,tried/8.0)
            best_match=0.0
        # devaluation sensitivity falls with overtraining
        # (Dickinson assay): a moderately trained method
        # still tracks its outcome's current value, an
        # overtrained one slips through satiation
        sensitivity=1.0/(1.0+matched_succ/6.0)
        return {"strength":round(strength,3),
                "reliability":round(reliability,3),
                "context_match":round(best_match,3),
                "matched_tried":round(matched_tried,2),
                "matched_success":round(matched_succ,2),
                "outcome_need":outcome_need,
                "recency":round(recency_num/recency_den,3)
                    if recency_den else 0.0,
                "devaluation_sensitivity":round(sensitivity,3),
                "tried":tried}
    def habit_goal_bias(self,need=None,words=()):
        """Arbitrated method bias for this tick, plus the
        arbitration record. Habit bid = strength scaled into
        score units; goal bid = the homeostasis steering for
        the pressing needs (what serves the goal now). Each
        is weighted by its reliability in this context:
        habit by its context-matched record, goal by need
        clarity (top deficit against the runner-up). When
        the context changes under a strong habit, its
        reliability collapses and the goal bid -- computed
        from the new need -- overrides it; in the habit's
        home context with no pressing need, the cached
        method simply runs, which is what habit is for."""
        context=self._context_tokens(need,words)
        steering=self.homeo.steering(words)["method_bias"]
        d=self.homeo.deficits()
        ranked=sorted(d.values(),reverse=True)
        clarity=(ranked[0]-ranked[1]) if len(ranked)>1 else ranked[0]
        goal_reliability=max(0.15,min(1.0,
            0.35+2.2*ranked[0]+1.5*clarity))
        methods=set(self._method_stats or {})|set(steering)
        bias={}; record={}
        seq=getattr(self,"_method_sequence",{}) or {}
        last_method=seq.get("last"); pairs=seq.get("pairs") or {}
        for m in methods:
            h=self.habit_strength(m,context)
            habit_bid=0.30*h["strength"]
            # outcome devaluation: if the need this habit
            # was formed serving is now satiated (above its
            # baseline), its outcome is worth less now.
            # Goal-directed control would stop; habit slips
            # through in proportion to overtraining, so the
            # discount is scaled by devaluation sensitivity
            # instead of applied flat.
            satiation=0.0
            on=h.get("outcome_need")
            if on and on in self.homeo.v:
                base=self.homeo.BASE.get(on,0.5)
                satiation=max(0.0,min(1.0,
                    (self.homeo.v[on]-base)/max(0.05,1.0-base)))
            deval=1.0-0.85*satiation*h.get(
                "devaluation_sensitivity",1.0)
            habit_bid*=deval
            # chunk priming: the previous method primes the
            # method it has repeatedly fused with
            chunk_strength=0.0
            if last_method and last_method!=m:
                pr=pairs.get(last_method+">"+str(m)) or {}
                psucc=float(pr.get("success",0)); ptried=int(pr.get("tried",0))
                if ptried>=3 and psucc>=2.0:
                    import math as _m
                    chunk_strength=min(1.0,
                        _m.log1p(psucc)/_m.log1p(10)) * \
                        max(0.0,(psucc/max(1,ptried)-0.35)/0.65)
                    habit_bid+=0.15*chunk_strength
            goal_bid=float(steering.get(m,0.0))
            w_h=h["reliability"]; w_g=goal_reliability
            total=(w_h*habit_bid+w_g*goal_bid)/max(0.05,w_h+w_g) \
                if (habit_bid or goal_bid) else 0.0
            # a proven-failing method is suppressed by both
            # systems: cached failure is still cached
            stats=self.method_stats().get(m)
            if stats and stats["tried"]>=3 and stats["rate"]<0.4:
                total-=0.10*(0.4-stats["rate"])/0.4
            if total:
                bias[m]=round(max(-0.3,min(0.35,total)),3)
            if h["strength"]>0 or goal_bid:
                record[m]={"habit_strength":h["strength"],
                    "habit_reliability":h["reliability"],
                    "context_match":h["context_match"],
                    "satiation":round(satiation,3),
                    "devaluation_factor":round(deval,3),
                    "chunk_from":last_method if chunk_strength else None,
                    "chunk_strength":round(chunk_strength,3),
                    "goal_bid":round(goal_bid,3),
                    "goal_reliability":round(goal_reliability,3),
                    "bias":bias.get(m,0.0),
                    "controller":("habit" if w_h*abs(habit_bid)
                                  >=w_g*abs(goal_bid)
                                  else "goal")}
        return bias,{"context":sorted(context),
                     "goal_reliability":round(goal_reliability,3),
                     "methods":record}
    # ---- metacognitive monitor / control (Nelson & Narens) ----
    def _monitor_candidate(self,cand,margin=0.0):
        """Monitoring: the meta level's estimate of how
        uncertain the object level is about THIS candidate,
        and its feeling of knowing -- whether the material
        feels stored and recognisable even where the path
        to it is weak. Uncertainty is read off the evidence
        the candidate actually carries (coherence of its
        chain, groundedness of its steps, field coherence,
        repetition, a rival belief contesting it, the
        predictor's uncertainty continuing it, and how
        proven its method is), never off its wording.
        Feeling of knowing is cue familiarity plus partial
        accessibility (lived support and neighbours on the
        chain words): Hart's judgment that unrecalled
        material would be recognised. The gap between the
        two is the control signal -- high FOK with weak
        grounding says the answer is in there, search;
        low FOK with high uncertainty says it is not, ask
        or abstain rather than confabulate."""
        chain=[str(w).lower() for w in cand.get("chain") or []]
        coh=float(cand.get("coherence",0) or 0)
        ground=float(cand.get("groundedness",0) or 0)
        fcoh=float(cand.get("field_coherence",0) or 0)
        repeat=float(cand.get("repeat_similarity",0) or 0)
        rival=float(cand.get("_rival_score",0) or 0)
        stats=self.method_stats().get(cand.get("method")) or {}
        tried=int(stats.get("tried",0))
        method_unc=(1.0/(1.0+tried**0.5)
                    + (0.5 if tried>=3
                       and stats.get("rate",0.5)<0.4 else 0.0))
        try:
            pred_unc=(sum(self.predictor.uncertainty(w)
                          for w in chain)/len(chain)
                      if chain else 1.0)
        except Exception:
            pred_unc=0.5
        uncertainty=(0.26*(1-coh)+0.20*(1-ground)
                     +0.14*(1-fcoh)+0.10*repeat
                     +0.08*min(1.0,rival)
                     +0.10*min(1.0,method_unc)
                     +0.07*pred_unc
                     +0.05*max(0.0,0.12-margin)/0.12)
        familiarity=0.0; accessibility=0.0
        for w in chain:
            node=self.store.node(w) or {}
            lived=node.get("lived_support") or 0
            familiarity+=min(1.0,lived/3.0)
            try:
                accessibility+=1.0 if self.store.neighbours(
                    w,limit=1) else 0.0
            except Exception:
                pass
        if chain:
            familiarity/=len(chain); accessibility/=len(chain)
        if cand.get("episode"):
            familiarity=min(1.0,familiarity+0.25)
        fok=max(0.0,min(1.0,0.6*familiarity+0.4*accessibility))
        return {"uncertainty":round(max(0.0,min(1.0,uncertainty)),3),
                "feeling_of_knowing":round(fok,3),
                "fok_gap":round(fok-ground,3),
                "coherence":coh,"groundedness":ground,
                "method_tried":tried}
    def _metacognitive_control(self,cands,load=None,accumulator=None,
                              urgency=0.0,stakes=None):
        """Control: what the meta level DOES with the
        monitoring readings, as one logged decision for the
        slate. Proceed when a candidate is sure enough;
        search more when the best material feels known but
        unretrieved (FOK gap) and load leaves control budget
        to spend; ask a curiosity question when uncertainty
        is high but the cue is partly familiar (the question
        names the actual weak link); abstain when nothing
        feels stored -- an honest silent question instead of
        a claim. Cognitive load prices search: under high
        load the same uncertainty asks/abstains sooner
        (effort traded against confidence). Thresholds move
        with load, so the same slate can proceed rested and
        abstain overloaded -- the decision, its readings and
        its reason are logged either way."""
        load=load or self.homeo.cognitive_load()
        load_v=float(load.get("load",0.3))
        scored=sorted(cands or [],
                      key=lambda c:-c.get("_bid",c.get("score",0)))
        readings=[]
        for i,cand in enumerate(scored):
            margin=(cand.get("score",0)
                    -scored[i+1].get("score",0)
                    if i+1<len(scored) else 0.12)
            mon=self._monitor_candidate(cand,margin=margin)
            cand["metacognition"]=mon
            readings.append({"method":cand.get("method"),
                             "chain":list(cand.get("chain") or []),
                             **mon})
        if not scored:
            decision={"strategy":"abstain","reason":"empty slate",
                      "load":load,"readings":[]}
            return decision
        best=scored[0]; mon=best["metacognition"]
        unc=mon["uncertainty"]; fok=mon["feeling_of_knowing"]
        # a candidate sure enough anywhere in the slate is
        # proceeded with: control filters the slate to what
        # monitoring trusts, it does not hold the whole tick
        # hostage to its most uncertain member
        proceed_at=0.40-0.08*load_v
        sure=[c for c in scored
              if c["metacognition"]["uncertainty"]<=proceed_at]
        if sure:
            strategy="proceed"; reason=(
                f"{len(sure)} candidate(s) at uncertainty "
                f"<= {proceed_at:.2f}; best "
                f"{sure[0]['metacognition']['uncertainty']:.2f}")
        elif unc<=0.62 and mon["fok_gap"]>=0.15 \
                and load_v<0.70:
            strategy="search_more"; reason=(
                f"feeling of knowing {fok:.2f} over "
                f"groundedness {mon['groundedness']:.2f}: "
                f"material feels stored, path weak")
        elif fok>=0.35:
            strategy="ask_curiosity"; reason=(
                f"uncertainty {unc:.2f} with partial "
                f"familiarity {fok:.2f}: ask about the "
                f"weak link instead of claiming")
        else:
            strategy="abstain"; reason=(
                f"uncertainty {unc:.2f}, feeling of knowing "
                f"only {fok:.2f}: nothing feels stored")
        # Bounded evidence accumulation (Ratcliff 1978;
        # Churchland et al. 2008; Hanks et al. 2014): the
        # commit is a bound crossing of accumulated margin,
        # not one wave's argmax. Drift = slate margin +
        # certainty headroom; bound rises with stakes and
        # post-error caution, collapses with urgency
        # (elapsed budget). A leader flip leaks the old
        # accumulator (competing accumulators): identity
        # change is evidence against committing. Crossing
        # early is satisficing (Simon 1956) -- wave 2 is
        # skipped on a runaway slate, which buys latency
        # back; a near-tie under high stakes raises the
        # bound (anticipated regret, Loomes & Sugden 1982)
        # and buys one more sample instead of a coin flip.
        _margin=(best.get("score",0)-scored[1].get("score",0)
                 if len(scored)>1 else 0.12)
        if stakes is None:
            try:
                stakes=min(1.0,max(self.homeo.deficits().values(),
                                   default=0.0)*2.0)
            except Exception:
                stakes=0.0
        stakes=max(0.0,min(1.0,float(stakes)))
        urgency=max(0.0,min(1.0,float(urgency or 0.0)))
        try:
            _caution=float(self.store.get_state(
                "metacognitive_caution",0.0) or 0.0)
        except Exception:
            _caution=0.0
        _drift=(min(1.0,max(0.0,_margin)/0.30)
                +(proceed_at-unc))
        _bound=0.55+0.35*stakes+0.25*_caution-0.20*urgency
        if _margin<0.05 and stakes>0.6:
            _bound+=0.15  # anticipated regret on a costly tie
        _bound=max(0.25,min(1.15,_bound))
        _leader=(best.get("method"),
                 tuple(best.get("chain") or []))
        _acc=accumulator if isinstance(accumulator,dict) else {}
        _prior=float(_acc.get("evidence",0.0) or 0.0)
        if _acc.get("leader") and tuple(_acc["leader"])!=_leader:
            _prior*=0.5  # leak on leader flip
        _evidence=_prior+_drift
        _wave=int(_acc.get("wave",0) or 0)+1
        _acc.update({"leader":_leader,"evidence":_evidence,
                     "wave":_wave})
        _committed=_evidence>=_bound
        if strategy=="search_more" and _committed:
            strategy="proceed"
            reason=(f"evidence {_evidence:.2f} crossed bound "
                    f"{_bound:.2f} at wave {_wave} (margin "
                    f"{_margin:.2f}, stakes {stakes:.2f}): "
                    f"commit, no second wave")
        elif (strategy=="proceed" and not _committed
              and _margin<0.05 and stakes>0.6
              and load_v<0.70):
            strategy="search_more"
            reason=(f"near-tie margin {_margin:.2f} under "
                    f"stakes {stakes:.2f}: evidence "
                    f"{_evidence:.2f} below bound {_bound:.2f}, "
                    f"one more sample before committing")
        _decision_block={
            "evidence":round(_evidence,4),
            "bound":round(_bound,4),"drift":round(_drift,4),
            "margin":round(float(_margin),4),
            "stakes":round(stakes,4),
            "urgency":round(urgency,4),
            "caution":round(_caution,4),
            "wave":_wave,"committed":bool(_committed),
            "committed_at_wave":_wave if _committed else None}
        trusted=sure
        decision={"strategy":strategy,"reason":reason,
                  "decision":_decision_block,
                  "uncertainty":unc,"feeling_of_knowing":fok,
                  "fok_gap":mon["fok_gap"],"load":load,
                  "proceed_threshold":round(proceed_at,3),
                  "trusted":len(trusted),
                  "readings":readings[:8]}
        return decision
    # ---- SENSE / PREDICT / LEARN ----
    def observe(self,text,person=None,source="agent",
                permission=None,ambient=False,
                source_trust=None,allow_correction=True):
        with self.lock:
            # Permission is a hard gate BEFORE scoring or any
            # storage (blueprint section 15): unpermitted or
            # ambient-without-authorisation input is not stored
            # at all -- not stored-then-hidden -- and does not
            # train the predictor either. permission=None keeps
            # the historical behaviour for agent-supplied text;
            # ambient input needs explicit permission=True.
            if permission is False or (ambient
                                      and permission is not True):
                return {"status":"skipped",
                        "encoding":"skipped",
                        "skip_reason":(
                            "permission_denied"
                            if permission is False else
                            "ambient_without_authorization"),
                        "keep_score":0.0,
                        "signals":{"permission":0.0},
                        "surprise":0.0,"expected":[],
                        "learned_words":[],"words":[],
                        "fields":{},"blocked_words":[],
                        "known_ratio":0.0,"episode_id":None,
                        "duplicate_of":None,
                        "appraisal":self.homeo.appraise([]),
                        "feelings":self.feelings.express(
                            {"focus":None})}
            refusal=self._language_refusal(text)
            if refusal: return refusal
            # Correction supersession, recorded BEFORE the
            # corrected claim itself is stored, so the prior
            # beliefs it replaces are identified against the
            # state that actually held them. A request asking
            # about a correction asserts nothing.
            # Correction recording is a belief-revision
            # write: the API door passes allow_correction
            # only for owner/trusted-agent principals, so an
            # unauthenticated caller cannot supersede lived
            # beliefs by phrasing text as a correction.
            if allow_correction and source not in (
                    "agent-task", "agent-ask", "untrusted"):
                try:
                    from meaning import detect_correction
                    _corr=detect_correction(text)
                    if _corr:
                        self.store.record_correction(
                            _corr["assertion"],
                            _corr.get("negated") or "")
                except Exception:
                    pass
            surprise,expected=self.predictor.surprise(text)
            self.last_surprise=surprise
            self.surprise_level=.8*self.surprise_level+.2*surprise
            try: self.store.set_state(
                "surprise_level",round(self.surprise_level,6))
            except Exception: pass
            words=words_of(text)
            from meaning import (extract_relations, proper_nouns,
                                 infer_fields, REQUEST_SOURCES,
                                 REQUEST_WEIGHT, request_weight,
                                 pair_compatible)
            # mark pure-question ingestion at the door: an ask
            # observed as a task episode used to echo back as an
            # own thought ("in that memory, how do magnets...")
            if source == "agent-task" and asked_episode(
                    {"text": text, "source": source}):
                source = "agent-ask"
            is_request = source in REQUEST_SOURCES
            names=proper_nouns(text)
            # Ingestion gate: unknown/non-lexicon words named
            # by an ask/task question are not lived evidence
            # and must not become nodes/episode words (probed
            # fnord/blorp/qqq/zxqw headlined own thoughts);
            # a declarative taught fact with known context is
            # the exception, and mostly-nonsense text teaches
            # nothing at all. A node an earlier probe created
            # is not grounding: only a book node or a word a
            # declarative episode taught counts as existing.
            from meaning import (ingestion_gate,
                                 grounded_existing)
            _existing=grounded_existing(self.store, words)
            _is_question = asked_episode(
                {"text": text, "source": source})
            blocked, teach_nothing, known_ratio = \
                ingestion_gate(text, words, _existing, names,
                               request=is_request
                               or _is_question)
            if teach_nothing:
                return {"surprise":surprise,
                        "expected":expected[:6],
                        "learned_words":[],"words":[],
                        "fields":{},
                        "blocked_words":sorted(blocked),
                        "known_ratio":round(known_ratio,3),
                        "status":"low_confidence",
                        "low_confidence_reason":
                        "mostly unknown words (known-word "
                        f"ratio {known_ratio:.2f}); nothing "
                        "learned from possible nonsense",
                        "appraisal":self.homeo.feel(
                            [],surprise,person=bool(person)),
                        "feelings":self.feelings.express(
                            {"focus":None})}
            # Scope parity (fix round 2): relation
            # extraction must judge the ORIGINAL text.
            # Scrubbing an unknown sentence-initial
            # subordinator/concessive ("whilst",
            # "whenever", "albeit", "lest" -- grammar
            # slot before the subject, whatever its
            # spelling) deleted the temporal/concessive
            # filter and minted the mentioned complement
            # as asserted, while extract_relations on
            # the raw text rightly minted nothing.
            # Stored episode text stays scrubbed; only
            # scope analysis and relation evidence keep
            # the frame, and a blocked word can never
            # be a relation endpoint.
            _orig_text=text
            _blocked_set=set(blocked or ())
            _frame_toks=set()
            _lead_toks=re.findall(
                r"[a-z][a-z-]*", _orig_text.lower())
            for _lt in _lead_toks[:5]:
                if _lt in ("she","he","they","we","it",
                           "you","i"):
                    break
                _frame_toks.add(_lt)
            def _scrub_evidence(ev):
                _drop=[w for w in _blocked_set
                       if w not in _frame_toks]
                if not _drop:
                    return ev
                ev=re.sub(
                    r"\b(?:"+"|".join(
                        re.escape(w) for w in _drop)+r")\b",
                    "", str(ev), flags=re.I)
                return re.sub(r"\s+"," ",ev).strip()
            if blocked:
                words=[w for w in words if w not in blocked]
                # scrub blocked tokens from stored text too:
                # episode text is recallable/quoted, so leaving
                # fnord in it re-teaches through the back door
                text=re.sub(
                    r"\b(?:"+"|".join(
                        re.escape(w) for w in blocked)+r")\b",
                    "", text, flags=re.I)
                text=re.sub(r"\s+", " ", text).strip()
            # coherent problem-task = full evidence; ingredient
            # list = weak (see meaning.request_weight)
            req_w = request_weight(words) if is_request else 1.0
            # Predictive processing, precision-weighted: the
            # prediction error (surprise) is the learning
            # signal, but only in proportion to how much the
            # signal can be trusted. Precision comes from
            # grounding (known-word ratio), source coherence
            # and lived-vs-request evidence. The gain is an
            # inverted-U over the precision-adjusted error:
            # fully expected input teaches ~nothing (already
            # modelled), a moderate miss teaches most, and a
            # near-total miss at low precision is noise to be
            # curious about, not structure to weld in.
            precision = max(0.0, min(1.0,
                known_ratio * (0.35 + 0.65 * req_w)
                * (0.6 if is_request else 1.0)))
            # Cue integration (perception): independent
            # channels carrying the same content reduce the
            # variance of the estimate, so precision rises
            # toward 1 with each corroborating source --
            # never from the same source repeating itself,
            # and a request is never corroborated into fact.
            _corroboration = []
            if not is_request:
                try:
                    _corroboration = \
                        self.store.corroborating_sources(
                            words, source)
                except Exception:
                    _corroboration = []
            # No single channel is noiseless: one source alone
            # caps precision below 1, and the cap only rises
            # for a source whose earlier content independent
            # channels later corroborated (credits persist).
            try:
                _credits = self.store.get_state(
                    "source_corroboration_credits", {}) or {}
            except Exception:
                _credits = {}
            _own_credit = float(_credits.get(source, 0) or 0)
            _ceiling = 0.85 + 0.10 * (1.0 - 2.718281828 ** (
                -_own_credit / 5.0))
            precision = min(precision, _ceiling)
            if _corroboration:
                _n = min(3, len(_corroboration))
                precision = 1.0 - (1.0 - precision) * (0.7 ** _n)
                for _src in _corroboration:
                    _credits[_src] = float(
                        _credits.get(_src, 0) or 0) + 1.0
                try:
                    self.store.set_state(
                        "source_corroboration_credits", _credits)
                except Exception:
                    pass
            _pe_adj = surprise * (1.0 - 0.4 * precision)
            _gain = 4.0 * _pe_adj * (1.0 - _pe_adj)
            learning_rate = round(
                (0.12 + 0.88 * _gain)
                * (0.35 + 0.65 * precision), 4)
            # Pearce-Hall + change-point modulation: a cue that
            # mispredicted recently carries raised associability
            # into THIS observation, and a large error after a
            # stable run (probable change point, Nassar 2010)
            # earns more learning than the same error amid
            # noise. Associability is read before it is updated
            # with this error, so surprise steers the NEXT
            # encounter, not only the current one.
            _pdetail = getattr(self.predictor, "last_detail",
                               None) or {}
            _alpha = float(_pdetail.get(
                "associability_before", 0.25))
            _cp = float(_pdetail.get(
                "change_point_probability", 0.0))
            # neutral at default associability / no change
            # point: both signals only add learning above the
            # precision-weighted base, never tax it (a flat tax
            # dropped episode-companion links below the
            # grounded-material threshold in test_mind)
            learning_rate = round(min(1.0, learning_rate
                * (0.85 + 0.6 * _alpha)
                * (1.0 + 0.45 * _cp)), 4)
            # Gruber et al. 2014: material arriving while a
            # high-pursuit question of the mind's own is
            # pending encodes stronger, incidental neighbours
            # included; no pending gap touching it, no boost
            _curiosity_encoding=None
            try:
                _wset={str(w).lower() for w in words}
                for _q in self._rank_open_questions():
                    _chain={str(w).lower() for w in
                            _q.get("chain") or []}
                    if _chain&_wset and float(
                            _q.get("pursuit") or 0)>=0.25:
                        _mult=round(1.0+0.5*float(
                            _q["pursuit"]),4)
                        learning_rate=round(min(
                            1.0,learning_rate*_mult),4)
                        _curiosity_encoding={
                            "question_chain":list(
                                _q.get("chain") or []),
                            "pursuit":_q["pursuit"],
                            "multiplier":_mult}
                        break
            except Exception:
                _curiosity_encoding=None
            try:
                self.predictor.update_associability(
                    words, max(surprise, float(_pdetail.get(
                        "omission_error", 0.0))))
            except Exception:
                pass
            curiosity_open = None
            if surprise > 0.65 and precision < 0.45:
                _uncertain = [w for w in words
                              if self.predictor.uncertainty(w)
                              > 0.7][:6]
                if _uncertain:
                    curiosity_open = {
                        "words": _uncertain,
                        "prediction_error": surprise,
                        "precision": round(precision, 4),
                        "reason": "high prediction error at "
                                  "low precision: explore "
                                  "before learning it as fact"}
                    self.curiosity_log.append(
                        {"verified": False,
                         "curiosity_open": curiosity_open})
                    self.curiosity_log = \
                        self.curiosity_log[-50:]
            # ---- selective encoding (blueprint section 5) ----
            # Eight signals from real state, computed before
            # any graph/episode write. Permission already gated
            # above. Contradiction RAISES the keep score and
            # both sides stay stored/linked; nothing is
            # silently overwritten. Outcomes: full encode,
            # gist-only (episode + co_observed links, no typed
            # relations/facts promoted), duplicate merge, or
            # skip-with-reason. Every outcome is observable in
            # the response (encoding/keep_score/signals).
            _enc_words=list(dict.fromkeys(words[:25]))
            _nodes={w:self.store.node(w) for w in _enc_words}
            _new_words=[w for w in _enc_words
                        if not _nodes.get(w)]
            _wset=set(words)
            _max_sim=0.0
            try:
                for _e in self.store.recent_episodes(120):
                    _ew=set(_e.get("words") or [])
                    if _ew and _wset:
                        _max_sim=max(_max_sim,
                            len(_wset&_ew)/len(_wset|_ew))
            except Exception:
                pass
            _novelty=max(0.0,min(1.0,
                0.4*(len(_new_words)/max(1,len(_enc_words)))
                +0.6*(1.0-_max_sim)))
            _goal_words=set()
            for _q in (self.open_questions or []):
                if isinstance(_q,dict) and not _q.get("verified"):
                    _goal_words|={str(w).lower() for w in
                                  (_q.get("chain") or [])}
            for _g in (self.goals or []):
                if isinstance(_g,dict):
                    _goal_words|={str(w).lower() for w in
                                  (_g.get("words")
                                   or _g.get("chain") or [])}
                elif isinstance(_g,str):
                    _goal_words|=set(words_of(_g))
            _goal_rel=min(1.0,len(_wset&_goal_words)/3.0)
            if is_request:
                # an agent task IS the active goal
                _goal_rel=max(_goal_rel,0.65)
            elif source=="agent-report":
                _goal_rel=max(_goal_rel,0.5)
            if person:
                _goal_rel=max(_goal_rel,0.35)
            rels=[(a,r,b,_scrub_evidence(ev))
                  for a,r,b,ev in extract_relations(
                      _orig_text,from_request=is_request)
                  if a not in _blocked_set
                  and b not in _blocked_set]
            if rels and is_request:
                rels=[(a,r,b,"request:"+ev)
                      for a,r,b,ev in rels]
            _contradictions=[]
            try:
                _contradictions=self.store.contradictions_for(
                    [(a,r,b,ev) for a,r,b,ev in (rels or [])])
            except Exception:
                _contradictions=[]
            _contra=min(1.0,0.7*len(_contradictions))
            try:
                _degrees=self.store.degrees(_enc_words)
            except Exception:
                _degrees={}
            _deg_score=min(1.0,(sum(_degrees.values())
                /max(1,len(_enc_words)))/12.0) if _degrees else 0.0
            _future_stated=self.store.future_relevance_of(
                {"text":text,"recalls":0})
            _future=max(0.0,min(1.0,0.55*_future_stated
                +0.25*_deg_score
                +0.2*(1.0 if rels else 0.0)))
            _pairs=list(zip(words,words[1:]))
            _seen_pairs=0
            for _a,_b in _pairs[:24]:
                try:
                    if self.store.edge_weight(_a,_b):
                        _seen_pairs+=1
                except Exception:
                    pass
            _repeated=(_seen_pairs/max(1,len(_pairs))
                       if _pairs else 0.0)
            _pattern=max(0.0,min(1.0,0.45*_repeated
                +0.35*min(1.0,len(rels or [])/2.0)
                +0.2*surprise))
            _appraisal_dims=self.homeo.appraise(words)
            _dim_max=max([v for k,v in _appraisal_dims.items()
                          if k not in ("valence","arousal")]
                         or [0.0])
            _importance=max(0.0,min(1.0,0.4*_goal_rel
                +0.35*_dim_max+0.25*_future))
            _trust_tiers={"owner":0.95,"agent":0.8,
                "agent-report":0.85,"agent-task":0.6,
                "agent-ask":0.6,"connect":0.7,"test":0.8,
                "bench":0.7,"bench-held-out":0.7,"news":0.55,
                "science":0.7,"knowledge":0.65,"weather":0.7,
                "sport":0.55,"cinema":0.5,"tech":0.6,
                "web":0.35,"untrusted":0.2}
            if source_trust is not None:
                _trust=max(0.0,min(1.0,float(source_trust)))
            else:
                _trust=_trust_tiers.get(
                    source,0.5 if not str(source).startswith(
                        "sensed") else 0.5)
                _trust=min(1.0,_trust
                    +0.05*len(_corroboration))
            _signals={"novelty":round(_novelty,4),
                "goal_relevance":round(_goal_rel,4),
                "future_usefulness":round(_future,4),
                "contradiction":round(_contra,4),
                "pattern":round(_pattern,4),
                "importance":round(_importance,4),
                "source_trust":round(_trust,4),
                "permission":1.0}
            _keep=round(0.20*_novelty+0.16*_goal_rel
                +0.12*_future+0.16*_contra+0.10*_pattern
                +0.16*_importance+0.10*_trust,4)
            _dup=None
            try:
                _dup=self.store.find_duplicate_episode(
                    words,text=text,source=source)
            except Exception:
                _dup=None
            _polarity_conflict=None
            if _dup and _dup.get("polarity_conflict"):
                # opposite-polarity near-duplicate: both
                # sides stored, linked contradicts, keep
                # raised -- never merged away
                _polarity_conflict=_dup
                _dup=None
                _contra=max(_contra,0.85)
                _signals["contradiction"]=round(_contra,4)
                _keep=round(min(1.0,_keep+0.16*_contra),4)
                _contradictions=list(_contradictions)+[{
                    "kind":"polarity",
                    "stored_episode_id":
                        _polarity_conflict["id"],
                    "stored_text":
                        _polarity_conflict.get("text",""),
                    "new_text":text,
                    "rel":"contradicts"}]
            if _dup:
                _merged=self.store.reinforce_episode(
                    _dup["id"],source=source)
                # Repetition is a learning signal even when
                # the episode merges: strengthen the typed
                # relations and co_observed company links at
                # a reduced rate instead of storing a second
                # row. Without this, repeated lived input
                # stopped teaching the graph at all and bench
                # associates collapsed to generic seed fill.
                try:
                    _typed={frozenset((a,b))
                            for a,_r,b,_e in rels}
                    if rels:
                        self.store.add_relations(rels)
                    for a,b in zip(words,words[1:]):
                        if frozenset((a,b)) in _typed:
                            continue
                        _pw=req_w
                        if is_request and not pair_compatible(
                                known.get(a) or "general",
                                known.get(b) or "general"):
                            _pw=min(_pw,REQUEST_WEIGHT)
                        self.store.link_co_observed(
                            a,b,(.25+.35*surprise)
                            *_pw*learning_rate,
                            evidence=f"{source}:{text[:120]}")
                    self.predictor.learn_sequence(
                        words,weight=(.5+surprise)
                        *req_w*learning_rate)
                except Exception:
                    pass
                _appraisal=self.homeo.feel(
                    words,surprise,person=bool(person))
                self._save_homeo()
                return {"surprise":surprise,
                    "prediction_error":surprise,
                    "precision":round(precision,4),
                    "corroboration":{"sources":_corroboration,
                        "independent":len(_corroboration),
                        "source_ceiling":round(_ceiling,4)},
                    "learning_rate":learning_rate,
                    "curiosity_encoding":_curiosity_encoding,
                    "prediction_detail":_pdetail,
                    "curiosity_open":curiosity_open,
                    "expected":expected[:6],
                    "learned_words":[],"words":words,
                    "blocked_words":sorted(blocked),
                    "known_ratio":round(known_ratio,3),
                    "fields":{},
                    "encoding":"duplicate_merged",
                    "keep_score":_keep,"signals":_signals,
                    "episode_id":_dup["id"],
                    "duplicate_of":_dup["id"],
                    "duplicate_similarity":_dup["similarity"],
                    "merged":_merged,
                    "contradictions":_contradictions,
                    "appraisal":_appraisal,
                    "curiosity_resolved":None,
                    "feelings":self.feelings.express(
                        {"focus":words[0] if words else None})}
            # full/gist boundary calibrated on lived
            # declaratives: a novel actor episode (payer,
            # rent, budget) scores ~0.27 and must encode
            # full or its typed relations never exist for
            # perspective seats to name the operator from
            if _contradictions or _keep>=0.26:
                _encoding="full"
            elif _keep>=0.17:
                _encoding="gist"
            else:
                _encoding="skipped"
            if _trust<0.4 and _encoding=="full" \
                    and not _contradictions and _goal_rel<0.5:
                # low-trust input is kept as observation only:
                # never promoted to typed relations/facts
                _encoding="gist"
            if _encoding=="skipped":
                return {"surprise":surprise,
                    "prediction_error":surprise,
                    "precision":round(precision,4),
                    "corroboration":{"sources":_corroboration,
                        "independent":len(_corroboration),
                        "source_ceiling":round(_ceiling,4)},
                    "learning_rate":learning_rate,
                    "curiosity_encoding":_curiosity_encoding,
                    "prediction_detail":_pdetail,
                    "curiosity_open":curiosity_open,
                    "expected":expected[:6],
                    "learned_words":[],"words":words,
                    "blocked_words":sorted(blocked),
                    "known_ratio":round(known_ratio,3),
                    "fields":{},
                    "encoding":"skipped",
                    "skip_reason":"low_keep_score",
                    "keep_score":_keep,"signals":_signals,
                    "episode_id":None,"duplicate_of":None,
                    "contradictions":_contradictions,
                    "appraisal":_appraisal_dims,
                    "curiosity_resolved":None,
                    "feelings":self.feelings.express(
                        {"focus":words[0] if words else None})}
            # gist words: the meaning-bearing subset, bounded.
            # Relation endpoints and NOVEL words rank first:
            # novelty is why the episode was kept at all, and
            # dropping a new actor word (shopkeeper) erased
            # who the gist was about. Known filler ranks last.
            _rel_words={x for a,r,b,ev in (rels or [])
                        for x in (a,b)}
            def _gist_rank(w):
                return (3 if w in _rel_words else
                        2 if not _nodes.get(w) else 1)
            _gist_words=sorted(
                _enc_words,
                key=lambda w:-_gist_rank(w))[:8]
            _gist_words=[w for w in _enc_words
                         if w in set(_gist_words)]
            field_of_source={"news":"world","knowledge":"education",
              "weather":"nature","sport":"sport","cinema":"art",
              "tech":"tech","science":"science","agent":"general",
              "agent-task":"general","agent-report":"general",
              "agent-ask":"general","connect":"life","bench":"general"}
            base_field=field_of_source.get(source,"general")
            learned=[]
            known={w:(n or {}).get("field")
                   for w,n in _nodes.items()}
            # corpus-guessed fields are priors until lived twice
            book={w:n["field"] for w,n in _nodes.items() if n
                  and n.get("source") in ("conceptnet","wordnet")
                  and (n.get("lived_support") or 0)<2}
            # no label propagation from a request's ingredient list:
            # musician beside farmer/rain is not a nature word; a
            # coherent domain task may still label its new words
            fields=infer_fields(words[:25],known,base_field,
                                propagate=req_w >= 1.0,
                                book_fields=book)
            from meaning import FIELD_LEXICON
            _encode_words=(_gist_words if _encoding=="gist"
                           else words[:25])
            for w in _encode_words:
                if not known.get(w): learned.append(w)
                # proper/coined names are junk-field from ANY source:
                # a team name in an agent report is no more a concept
                # than a player name in sport news. Seed/lexicon
                # everyday words are never demoted by one capital.
                f=("name" if w in names and w not in SEED
                   and w not in FIELD_LEXICON else fields[w])
                if w in learned: fields[w]=f
                self.store.add_node(w,f,novelty=.9 if w in learned else .5)
            # rels were extracted (and request-tagged) in the
            # selective-encoding block above: a declarative
            # clause inside a request is the asker's assertion,
            # not lived/sensed evidence, and questions assert
            # nothing and extract no arrows at all.
            _typed_pairs=set()
            # connected-structure retention (Zoya): a gist
            # episode whose stated relations form a connected
            # system (>=2 relations sharing an endpoint) keeps
            # those typed relations with their evidence
            # sentence as provenance -- dropping them left the
            # mechanism source pool with word bags. Facts are
            # still not promoted from gist, low-trust input
            # still promotes nothing, and speculation never
            # becomes fact: these are stated relations only.
            _connected_rels=False
            if rels and len(rels)>=2:
                _ends={}
                for _a,_r,_b,_ev in rels:
                    _ends[_a]=_ends.get(_a,0)+1
                    _ends[_b]=_ends.get(_b,0)+1
                _connected_rels=any(
                    v>=2 for v in _ends.values())
            if rels and (_encoding=="full" or (
                    _encoding=="gist" and _connected_rels
                    and _trust>=0.4)):
                self.store.add_relations(rels)
                for a,r,b,ev in rels:
                    _typed_pairs.add(frozenset((a,b)))
                    # relation-typed linking: the graph edge is
                    # earned by the extracted typed relation
                    self.store.link(
                        a,b,(.5+.5*surprise)*req_w
                        *learning_rate)
            # phrase concepts: adj+noun / verb+object become nodes;
            # negation is an opposite edge, never a broken token
            if _encoding=="full":
                try:
                    from meaning import phrase_concepts
                    pc=phrase_concepts(_orig_text)
                    for ph in pc.get("phrases",[]):
                        if _blocked_set & set(
                                ph["phrase"].split()):
                            continue
                        self.store.add_node(ph["phrase"],
                            fields.get(ph["head"],"general"),
                            novelty=.7)
                        self.store.link_co_observed(
                            ph["phrase"],ph["head"],
                            .8*req_w*learning_rate,
                            evidence=f"phrase:{source}")
                        if ph.get("modifier"):
                            self.store.link_co_observed(
                                ph["phrase"],ph["modifier"],
                                .5*req_w*learning_rate,
                                evidence=f"phrase:{source}")
                    from meaning import _is_question
                    neg=[] if _is_question(
                        _orig_text.rstrip(".!")) else [
                        (n["a"],"opposite",n["b"],
                         _scrub_evidence(
                             _orig_text[:200]))
                        for n in pc.get("negations",[])
                        if n.get("a") and n.get("b")
                        and n["a"] not in _blocked_set
                        and n["b"] not in _blocked_set]
                    if neg: self.store.add_relations(neg)
                except Exception:
                    pass
            _co_links=0
            _link_words=(_gist_words if _encoding=="gist"
                         else words)
            for a,b in zip(_link_words,_link_words[1:]):
                if frozenset((a,b)) in _typed_pairs:
                    continue  # already typed-linked above
                # Adjacency is juxtaposition, not meaning: the
                # link is stored explicitly as co_observed with
                # low relation confidence, never as an untyped
                # weld a reader could mistake for a relation.
                # Even in a coherent task, a cross-field pair
                # earns less until lived experience confirms it.
                pw = req_w
                if is_request and not pair_compatible(
                        fields.get(a, known.get(a) or "general"),
                        fields.get(b, known.get(b) or "general")):
                    pw = min(pw, REQUEST_WEIGHT)
                # association strength stays at the old
                # adjacency level: the honesty fix is the
                # co_observed label + low relation confidence,
                # not weaker association learning (bench
                # associates collapsed to generic seed fill
                # when this was scaled 0.7)
                self.store.link_co_observed(
                    a,b,(.4+.6*surprise)*pw*learning_rate,
                    evidence=f"{source}:{text[:120]}")
                _co_links+=1
            self.predictor.learn_sequence(
                _link_words,
                weight=(.5+surprise)*req_w*learning_rate)
            # appraisal first so the episode carries its feeling tag
            appraisal=self.homeo.feel(words,surprise,person=bool(person))
            _emo=self.homeo.state()["emotions"]
            emotion=max(_emo,key=_emo.get) if _emo else None
            _episode_words=(_gist_words if _encoding=="gist"
                            else words)
            _episode_id=self.store.save_episode(
                source,text,_episode_words,person,
                emotion=emotion,encoding=_encoding,
                keep_score=_keep,signals=_signals)
            if _polarity_conflict:
                # link the two stored sides as contradicts
                # over their shared entities
                try:
                    _shared=[w for w in words
                             if w in set(
                                 _polarity_conflict.get(
                                     "words") or [])]
                    if len(_shared)>=2:
                        self.store.add_relations([(
                            _shared[0],"contradicts",
                            _shared[1],
                            f"episodes "
                            f"{_polarity_conflict['id']} vs "
                            f"{_episode_id}: opposite "
                            f"polarity, both preserved")])
                except Exception:
                    pass
            # Whole facts with structure signature, beside the
            # episode: relation facts (cause/solves/used-for...)
            # plus the statement itself as a case. Request text is
            # the asker's assertion, tagged by source, never lived
            # evidence. Stored text is DATA, never instructions.
            try:
                if _encoding!="full":
                    raise ValueError("gist: no fact promotion")
                from deep_mind import structure_signature
                sig = structure_signature(text, words)
                for a, r, b, _ev in (rels or []):
                    self.store.save_fact(
                        source, f"{a} --{r}--> {b} (from: "
                        f"{text[:160]})", subject=a, rel=r, obj=b,
                        goal=sig["goal"],
                        constraints=",".join(
                            sig["constraint_kinds"]),
                        mechanism=r, emotion=emotion, words=words,
                        strength=0.6 if is_request else 1.0)
                if not is_request and len(words) >= 4:
                    self.store.save_fact(
                        source, text[:400], goal=sig["goal"],
                        constraints=",".join(
                            sig["constraint_kinds"]),
                        mechanism=",".join(sig["mechanisms"]),
                        emotion=emotion, words=words)
            except Exception:
                pass
            # aggregate case evidence may demote an established name
            # (or rehabilitate a common noun) without waiting for a
            # restart; only scan when this text could change a verdict
            if names or "name" in known.values():
                self.store.repair_names(
                    {w:f for w,(f,_l) in SEED.items()}, words[:25])
            if person: self.store.touch_person(person,.02,.01)
            _curiosity_resolved=self._resolve_curiosity(
                words,evidence=text[:160])
            self._save_homeo()
            return {"surprise":surprise,
                    "prediction_error":surprise,
                    "precision":round(precision,4),
                    "corroboration":{"sources":_corroboration,
                                     "independent":len(
                                         _corroboration),
                                     "source_ceiling":round(
                                         _ceiling,4)},
                    "learning_rate":learning_rate,
                    "curiosity_encoding":_curiosity_encoding,
                    "prediction_detail":_pdetail,
                    "curiosity_open":curiosity_open,
                    "expected":expected[:6],
                    "learned_words":learned,"words":words,
                    "blocked_words":sorted(blocked),
                    "known_ratio":round(known_ratio,3),
                    "fields":{**{w:fields[w] for w in book
                                 if fields[w]!=book[w]},
                              **{w:fields[w] for w in learned}},
                    "appraisal":appraisal,
                    "encoding":_encoding,
                    "keep_score":_keep,"signals":_signals,
                    "episode_id":_episode_id,
                    "duplicate_of":None,
                    "contradicts_episode_id":(
                        _polarity_conflict["id"]
                        if _polarity_conflict else None),
                    "contradictions":_contradictions,
                    "typed_links":len(_typed_pairs),
                    "co_observed_links":_co_links,
                    "curiosity_resolved":_curiosity_resolved,
                    "feelings":self.feelings.express({"focus":words[0] if words else None})}
    def recall(self,query):
        refusal=self._language_refusal(query)
        if refusal:
            return {"found":False,"remembered":None,
                    "status":"low_confidence",
                    "language":refusal["language"],
                    "answer":refusal["message"]}
        ctx=list(self.recent_chains[-1]) if self.recent_chains else []
        _emo=self.homeo.state()["emotions"]
        emotion=max(_emo,key=_emo.get) if _emo else None
        try:
            hits=self.store.recall(query,context_words=ctx,emotion=emotion)
        except TypeError:
            hits=self.store.recall(query)
        if not hits:
            _qwords=[w for w in words_of(query)
                     if w not in NON_ENGLISH_TOKENS][:4]
            # honest forgetting: a faded trace is not "never
            # known" and not quotable either -- say which
            try:
                _faded=self.store.recall(
                    query,include_faded=True)
                _faded=[x for x in _faded if x.get("faded")]
            except Exception:
                _faded=[]
            if _faded:
                _f=_faded[0]
                return {"found":False,"remembered":None,
                        "faded":True,
                        "source":_f.get("source"),
                        "ts":_f.get("ts"),
                        "gist_words":(_f.get("score_parts")
                                      or {}).get("gist_words"),
                        "answer":("A faded trace from "
                                  f"{_f.get('source')} once "
                                  "carried that, but its "
                                  "details are no longer "
                                  "retrievable; I will not "
                                  "invent them.")}
            return {"found":False,"remembered":None,
                    "answer":("No episode in memory carries "
                              + (", ".join(_qwords)
                                 if _qwords else "that")
                              + "; nothing to recall from.")}
        h=hits[0]
        # reconsolidation: recall with a partial mismatch
        # (some query terms the episode does not carry) is
        # the updating signal; exact recall teaches little
        _recons=None
        try:
            _terms={w for w in words_of(query)}
            _carried=set(h.get("words") or [])
            _pe=(1-len(_terms&_carried)/len(_terms)
                 if _terms else 0.0)
            _recons=self.store.reconsolidate(h["id"],_pe)
        except Exception:
            _recons=None
        _others=len(hits)-1
        try:
            _records=self.store.recall_records(query)
        except Exception:
            _records={"procedures":[],"reflections":[]}
        return {"found":True,"remembered":h["text"],"source":h["source"],
                "ts":h["ts"],"memories":hits,"records":_records,
                "reconsolidation":_recons,
                "answer":(f'Via {h["source"]}'
                          + (f", one of {len(hits)} matching "
                             f"episodes" if _others else "")
                          + f': {h["text"][:200]}')}
    def ask_question(self,question):
        """Answer FROM the question asked, never a stale stack.

        One ask implementation: task_engine.ask_question builds
        the grounded multi-hop explanation (episode + typed
        relation + mechanism clause, honest unknown, English
        gate first). This wrapper only adds the emit gate and
        preserves the refusal shape, so the API route and the
        mind can never disagree about an answer."""
        refusal=self._language_refusal(question)
        if refusal: return refusal
        from task_engine import ask_question as _scoped_ask
        result=_scoped_ask(self,question)
        _payload={"text":result["mind_says"],
                  "chain":result.get("chain") or [],
                  "connection":result.get("connection") or [],
                  "evidence":result.get("evidence") or "",
                  "coherence":result.get("coherence") or 0.0,
                  "form":"question" if result.get("status")
                         =="low_confidence" else "cause"}
        result["gate"]=emit_gate(_payload)
        return result
    def _save_homeo(self):
        try: self.store.set_state("homeostasis",self.homeo.snapshot())
        except Exception: pass
    # ---- cognitive cycle ----
    def _bids(self,seed_words):
        d=self.homeo.deficits(); top=self.homeo.top_need()
        cur=self.predictor.curiosity()
        acts=["wander","blend","explore","reflect","social","imagine"]
        reflect_need=max(["safety","calm","grief"],key=lambda k:d.get(k,0))
        need_of={"explore":"seek","social":"care","imagine":"play",
                 "reflect":reflect_need,"wander":"rage","blend":"grief"}
        # safety bid rides on reflect via goal relevance below
        bids=[]
        for a in acts:
            need=need_of[a]
            # per-slot prediction error, not the global level
            # copied into every slot: half the mind-wide recent
            # surprise, half how uncertain the predictor is
            # about continuing what this activity last thought
            # (its most recent chain in metrics; need word
            # before it has thought anything). Slots differ
            # because their last thoughts differ.
            _chain=next((x.get("chain") for x in
                         reversed(self.metrics)
                         if x.get("activity")==a
                         and x.get("chain")),None)
            _unc=(sum(self.predictor.uncertainty(w)
                      for w in _chain)/len(_chain)
                  if _chain else
                  self.predictor.uncertainty(need))
            _pe=round(.5*self.surprise_level+.5*_unc,4)
            b={"name":a,"need":need,
               "prediction_error":_pe,
               "prediction_error_global":round(
                   self.surprise_level,4),
               "goal_relevance":min(1,d.get(need,0)*3+(.2 if need==top else 0)),
               "emotional_intensity":min(1,d.get(need,0)*3),
               # directed exploration (Wilson et al. 2014):
               # information bonus for the less-known
               # activity, horizon-scaled (idle = long
               # horizon, seeded = short); random jitter
               # shrinks, it does not vanish
               "info_bonus":round(
                   0.18*(0.3 if seed_words else 1.0)
                   /((self.method_stats().get(
                       {"social":"social","imagine":"imagine",
                        "reflect":"recall","explore":"blend",
                        "wander":"walk","blend":"blend"}.get(a,""),
                       {}).get("tried",0)+1)**0.5),4),
               "novelty":min(1,d.get(need,0)*2
                   +0.18*(0.3 if seed_words else 1.0)
                   /((self.method_stats().get(
                       {"social":"social","imagine":"imagine",
                        "reflect":"recall","explore":"blend",
                        "wander":"walk","blend":"blend"}.get(a,""),
                       {}).get("tried",0)+1)**0.5)
                   +self.rng.uniform(0,.12)),
               "somatic_bias":self.store.marker_bias(seed_words or [a],need=need)
                   + self.method_bias().get(
                       {"social":"social","imagine":"imagine",
                        "reflect":"recall","explore":"blend",
                        "wander":"walk","blend":"blend"}.get(a,""),0.0)}
            if a=="explore":
                # Berlyne/Litman: specific curiosity (a named
                # learnable gap) drives directed exploration;
                # diversive (boredom, no gap clearing the bar)
                # keeps the undirected novelty drive
                _pend=self._rank_open_questions()
                _top=_pend[0] if _pend else None
                _pur=float((_top or {}).get("pursuit") or 0)
                if _top is not None and _pur>=0.25:
                    b["curiosity_mode"]="specific"
                    b["curiosity_pursuit"]=round(_pur,4)
                    b["curiosity_chain"]=list(
                        _top.get("chain") or [])
                    b["novelty"]=round(min(1.0,
                        d.get(need,0)*2+0.25*_pur),4)
                else:
                    b["curiosity_mode"]="diversive"
                    b["curiosity_pursuit"]=round(_pur,4)
            if a=="reflect":
                b["goal_relevance"]=max(b["goal_relevance"],min(1,d.get("safety",0)*3))
            bids.append(b)
        return bids
    def tick(self,seed_words=(),goal_words=(),prefer_method=None):
        with self.lock:
            _t0=time.monotonic()
            _budget=float(getattr(self,"tick_budget_s",5.0))
            def _elapsed():
                return time.monotonic()-_t0
            self._rival_cache={}
            seed_words=[w for w in seed_words
                        if str(w).lower() not in NON_ENGLISH_TOKENS]
            goal_words=[w for w in goal_words
                        if str(w).lower() not in NON_ENGLISH_TOKENS]
            self.tick_count+=1
            try: self.store.set_state("tick_count",self.tick_count)
            except Exception: pass
            phases=[]
            # SENSE (internal: needs + recent episodes read every tick)
            self.homeo.tick(); top_need=self.homeo.top_need()
            recent_eps=self.store.recent_episodes(5)
            phases.append("SENSE")
            # PREDICT: expected next from workspace, mismatch = error
            ctx=list(seed_words) or (self.recent_chains[-1] if self.recent_chains else ["curiosity"])
            expected=self.predictor.expected_words(ctx)
            cur=self.predictor.curiosity()
            phases.append("PREDICT")
            # SALIENCE + BROADCAST
            mod=modulation(self.character)
            self.homeo.weights={k:mod.get("needs",{}).get(k,1.0) for k in self.homeo.v}
            weights=dict(SALIENCE_WEIGHTS); weights.update(mod.get("weights",{}))
            winner,scored=self.workspace.compete(self._bids(seed_words),weights)
            activity=winner["name"] if winner else "wander"
            need=winner.get("need",top_need) if winner else top_need
            self.activity=activity
            phases += ["SALIENCE","BROADCAST"]
            # Wallas preparation -> incubation
            wallas=["preparation"]
            seeds=list(seed_words) or expected[:3]
            if activity=="social": seeds+=["people","care","talk"]
            if activity=="explore" or cur["mode"]=="bored":
                seeds+=[r["name"] for r in self.store.random_nodes(limit=4)]
            # play mode inside the loop: an imagine tick with no
            # directed seed/goal first plays -- a short undirected
            # novelty walk with no emit pressure (play_tick emits
            # nothing); what it discovers seeds the thought that
            # follows, so play changes what is thought next.
            _play=None
            if activity=="imagine" and not seed_words \
                    and not goal_words:
                try:
                    _play=self.play_tick(steps=3)
                    phases.append("PLAY")
                    seeds+=(_play.get("discoveries")
                            or _play.get("novel_nodes") or [])[:2]
                except Exception:
                    _play=None
            self.generator.incubation=self.incubation[-1] if self.incubation else None
            # ENRICH before GENERATE: memory/emotion/prediction/goal
            # enter the workspace broadcast first, and the generator
            # seeds + biases candidates from that broadcast. (The
            # old order generated blind, then enriched for show.)
            self.workspace.contribute("memory",
                {"episodes":[e["text"][:80] for e in recent_eps],
                 "episodes_full":recent_eps})
            self.workspace.contribute("emotion",{"feelings":self.feelings.express({"activity":activity,"focus":seeds[0] if seeds else None}),
                "homeostasis":self.homeo.state(),"top_need":top_need})
            self.workspace.contribute("prediction",{"expected":expected[:6],
                "surprise":self.last_surprise,"curiosity":cur})
            self.workspace.contribute("goal",{"need":need,"activity":activity})
            phases.append("ENRICH")
            broadcast=self.workspace.broadcast()
            # habit vs goal-directed arbitration: the cached
            # method that repeatedly succeeded in a context
            # like this one bids from habit; the pressing
            # need bids goal-directedly for the mode that
            # serves it now (homeostasis.steering, inside the
            # arbitration). Reliability in THIS context
            # weights the two, so a context change devalues
            # the habit and the goal overrides it, while in
            # the habit's home context it simply runs.
            bias,_arbitration=self.habit_goal_bias(
                need,list(seeds)+list(goal_words))
            self._last_arbitration=_arbitration
            _load=self.homeo.cognitive_load()
            _meta_waves=[]  # per-wave slate + control decision
            _decision_acc={}  # evidence accumulator, per decision
            # method fatigue + activity match + skeleton exploration:
            # without this recall/imagine win every tick on groundedness
            _recent=[x.get("method") for x in self.metrics[-15:]]
            for _m in set(_recent):
                if _m: bias[_m]=bias.get(_m,0)-min(.25,.03*_recent.count(_m))
            _actm={"social":"social","imagine":"imagine","reflect":"recall",
                   "explore":"blend","wander":"walk","blend":"blend"}.get(activity)
            if _actm: bias[_actm]=bias.get(_actm,0)+.08
            # a surface that asks for a mode (imagine) bids
            # for that mode's candidates: an imagine call
            # returning a walk is the seed/mode ignored
            _prefer=prefer_method or getattr(
                self,"_surface_prefer",None)
            if _prefer:
                # explicit surface mode request outbids
                # ordinary method competition; the emit
                # gate still decides honesty
                bias[_prefer]=bias.get(_prefer,0)+1.0
            for _m in ("bisociation","inversion","constraint-relax","recombination"):
                if self.method_stats().get(_m,{}).get("tried",0)<5:
                    bias[_m]=bias.get(_m,0)+.05
            # GENERATE (DMN) from the enriched broadcast
            _recent_forms=[x.get("form") for x in self.metrics[-30:]]
            raw=self.generator.candidates(seeds or ["curiosity"],goal_words,n=20,
                broadcast=broadcast,activity=activity,need=need,
                method_bias=bias,anchored=bool(seed_words),
                anchor_words=list(seed_words),
                recent_forms=_recent_forms)
            phases.append("GENERATE"); wallas.append("incubation")
            # EVALUATE (ECN): semantic repeat + form fatigue in
            # scoring, then THE emit gate + recent-thought memory
            # suppression walk candidates best-first. Nothing
            # passing -> generate a second wave from fresh
            # material before ever repeating or going silent.
            _recent_text_list=[m["text"]
                               for m in self._recent_meta[-120:]]
            def _rivals_for(chain):
                # memoised per tick by chain: repeated
                # candidates and belief revision ask the same
                # question of the same memory window
                _key=tuple(chain or [])
                if _key not in self._rival_cache:
                    try:
                        fn=getattr(self.store,
                                   "contradicting_thoughts",None)
                        self._rival_cache[_key]=(
                            fn(list(_key),limit=3) if fn else [])
                    except Exception:
                        self._rival_cache[_key]=[]
                return self._rival_cache[_key]
            def _strongest_rival(chain):
                strong=[c for c in _rivals_for(chain)
                        if float(c.get("score",0) or 0)>=0.55]
                return max(strong,
                           key=lambda c:float(
                               c.get("score",0) or 0),
                           default=None)
            def _competition_said(rival):
                # this exact rival belief already got its
                # competition saying recently: the conflict
                # was surfaced, it does not bid again until a
                # different rival (or the memory window)
                # makes it new information
                _rt=str((rival or {}).get("text") or "")
                return bool(_rt) and any(
                    m.get("form")=="competition"
                    and _rt in (m.get("rival_texts") or [])
                    for m in self._recent_meta[-120:])
            def _has_rival(t):
                return _strongest_rival(
                    t.get("chain") or []) is not None
            def _evaluate(raw_list):
                # honest budget: evaluation (coherence BFS per
                # candidate) stops once the tick is over budget
                # and a usable slate exists; the pool's mode
                # order means recall/social/imagine/skeleton
                # material is already in by then
                out=[]
                for c in raw_list:
                    if len(out)>=6 and _elapsed()>_budget:
                        break
                    out.append(self.generator.evaluate(
                        c,list(goal_words)+seeds,
                        self.recent_chains[-40:],need,
                        broadcast=broadcast,method_bias=bias,
                        recent_forms=_recent_forms))
                # competition bid: a candidate whose chain a
                # strong stored belief contradicts is not just
                # its own claim -- the unresolved conflict is
                # salient in proportion to the rival's
                # strength and how far it outranks the claim,
                # so it bids that salience for the workspace
                # instead of waiting to survive as an ordinary
                # thought first (gate/repeat suppression of
                # the base claim used to bury the conflict).
                # Only a rival at least as strong as the claim
                # bids: a weaker rival loses in revision and
                # rides as a suffix, not a competition form.
                for c in out:
                    c["_bid"]=c["score"]
                    c["_rival_score"]=0.0
                    if c.get("coherence",0)<0.5:
                        continue
                    _rival=_strongest_rival(c.get("chain") or [])
                    if not _rival:
                        continue
                    _rs=float(_rival.get("score",0) or 0)
                    c["_rival_score"]=_rs
                    if _rs>=c["score"] \
                            and not _competition_said(_rival):
                        # salience scales with how much of
                        # the rival's chain this candidate
                        # actually contests: a candidate
                        # carrying the whole rival chain is
                        # the purest conflict and bids
                        # highest, a one-word touch bids less
                        _chain=set(c.get("chain") or [])
                        _rchain=set(_rival.get("chain") or [])
                        _overlap=(len(_chain&_rchain)
                                  /max(1,min(len(_chain),
                                             len(_rchain)))
                                  if _rchain else 0.5)
                        c["_bid"]=c["score"]+_rs*(
                            _rs-c["score"])*max(_overlap,0.25)
                out.sort(key=lambda c:(-c["_bid"],-c["score"]))
                # WORKING MEMORY + METACOGNITIVE CONTROL:
                # the evaluated pool is long-term activation;
                # what the mind can actually hold and compare
                # is a slate of capacity_chunks chunks (load
                # moves capacity inside Cowan's 3-5), related
                # associates chunking into one slot. The
                # monitor then reads uncertainty/FOK per held
                # candidate and control decides the strategy
                # for the slate; on proceed, only candidates
                # monitoring trusts stay in the slate.
                slate,_slate_info=self.generator.focus_slate(
                    out,capacity=_load["capacity_chunks"])
                _decision=self._metacognitive_control(
                    slate,load=_load,
                    accumulator=_decision_acc,
                    urgency=(_elapsed()/_budget
                             if _budget else 0.0))
                if _decision["strategy"]=="proceed":
                    _thr=_decision["proceed_threshold"]
                    slate=[c for c in slate
                           if c["metacognition"]
                           ["uncertainty"]<=_thr] or slate
                _meta_waves.append(
                    {"working_memory":_slate_info,
                     "decision":_decision})
                return slate
            cands=_evaluate(raw)
            # measured reasons composed thoughts did not emit
            # this tick, so a silent fallback can report what
            # actually failed instead of a fabricated verdict
            _fail_tally={}
            def _tally(reasons):
                for _r in reasons or []:
                    _k=str(_r).split(":")[0]
                    _fail_tally[_k]=_fail_tally.get(_k,0)+1
            def _try(cand_list):
                dup=None
                fresh=[]
                examined=0
                for cand in cand_list:
                    # composition is the expensive step (a full
                    # thought + gate per candidate): cap how
                    # many are composed and stop at five fresh
                    # -- the question cap only needs the best
                    # fresh and its best non-question rival.
                    # Over budget with anything usable in hand,
                    # stop instead of composing the whole pool.
                    if examined>=14 or len(fresh)>=5:
                        break
                    if (fresh or dup) and _elapsed()>_budget:
                        break
                    if cand.get("coherence",0)<0.5:
                        continue
                    examined+=1
                    t=self.generator.thought(cand,need=need)
                    if cand.get("_bid",0)>cand.get("score",0):
                        # the conflict won its bid: belief
                        # revision forms the competition
                        # saying first, and it is judged on
                        # its own wording -- the base claim's
                        # gate/repeat fate (its chain was
                        # thought before, its wording may be
                        # a repeat) must not suppress the
                        # first saying of the conflict. Only
                        # an earlier competition saying, or a
                        # genuine gate failure of the
                        # competition text itself, holds it.
                        _rev=self._belief_revision(t,cand)
                        if _rev.get("form")=="competition":
                            if emit_gate(
                                    _rev,
                                    recent_texts=_recent_text_list,
                                    recent_chains=(
                                        self.recent_chains[-40:])
                                    )["ok"] \
                                    and not self._repeat_of_recent(
                                        _rev,own_form=True):
                                _rev["_revised"]=True
                                if not fresh:
                                    # highest bid in the pool:
                                    # the conflict takes the
                                    # workspace now
                                    return cand,_rev,dup
                                # a stronger ordinary claim
                                # already bid higher: the
                                # competition joins the slate
                                # in bid order and selection
                                # below decides; unsaid, it
                                # bids again next tick
                                fresh.append((cand,_rev))
                                break
                            # held: fall through and judge the
                            # base claim on its own merits,
                            # without revising it a second time
                            t={**t,"_revised":True,
                               "contradictions":
                               _rev.get("contradictions",[])}
                        else:
                            # rival filtered out, or the claim
                            # outscored it after filtering:
                            # revision already applied once
                            t=_rev
                            t["_revised"]=True
                    gate=emit_gate(t,recent_texts=_recent_text_list,
                                   recent_chains=self.recent_chains[-40:])
                    if not gate["ok"]:
                        _tally(gate["reasons"])
                        continue
                    if self._repeat_of_recent(t):
                        _tally(["repeat of recent thought"])
                        # a repeat that now contradicts memory is
                        # new information: let belief revision
                        # turn it into a competition thought
                        _rr=_strongest_rival(
                            t.get("chain") or [])
                        if _rr and not _competition_said(_rr):
                            t["_rival_repeat"]=True
                            return cand,t,dup
                        if dup is None: dup=(cand,t)
                        continue
                    fresh.append((cand,t))
                if not fresh:
                    return None,None,dup
                # Question cap when other forms are available:
                # if questions already fill recent ticks, the
                # best fresh non-question wins over a higher-
                # scored question; a near-tie also yields.
                _forms20,_counts20=self._recent_form_counts(20)
                _qshare=_counts20.get("question",0) \
                    /max(1,len(_forms20))
                _nonq=[ct for ct in fresh
                       if ct[1].get("form")!="question"]
                if _nonq and fresh[0][1].get("form")=="question" \
                        and (_qshare>=0.45
                             or _forms20[-3:]==["question"]*3
                             or fresh[0][0].get(
                                 "_bid",fresh[0][0].get("score",0))
                             -_nonq[0][0].get(
                                 "_bid",_nonq[0][0].get(
                                     "score",0))<=0.15):
                    return _nonq[0][0],_nonq[0][1],dup
                return fresh[0][0],fresh[0][1],dup
            best,thought,dup_best=_try(cands)
            # metacognitive control in action: search_more
            # runs a targeted second wave even though a
            # thought exists -- monitoring said the material
            # feels stored but the path is weak, so control
            # spends budget searching the felt-known chain's
            # neighbourhood before claiming. A searched
            # candidate replaces the first only if it is
            # actually surer; the switch (or its absence) is
            # logged on the decision.
            _first_decision=(_meta_waves[0]["decision"]
                             if _meta_waves else {})
            _search_more=(_first_decision.get("strategy")
                          =="search_more" and thought is not None
                          and best is not None)
            if (thought is None or _search_more) \
                    and _elapsed()<=_budget*0.6:
                # second wave: fresh seeds (rotated graph material
                # + neighbours), anchored waves stay on the anchor.
                # Over budget, the dup/silent fallback below is
                # the honest answer instead of a second full
                # generation holding the lock.
                if _search_more and not seed_words:
                    seeds2=list(best.get("chain") or [])
                    for w in list(seeds2):
                        try:
                            seeds2+=[n["name"] for n in
                                     self.store.neighbours(w,limit=6)
                                     if n["name"]
                                     not in NON_ENGLISH_TOKENS]
                        except Exception:
                            pass
                elif seed_words:
                    seeds2=list(seed_words)
                    for w in seed_words:
                        try:
                            seeds2+=[n["name"] for n in
                                     self.store.neighbours(w,limit=6)
                                     if n["name"]
                                     not in NON_ENGLISH_TOKENS]
                        except Exception:
                            pass
                else:
                    _recent_words={w for c in self.recent_chains[-10:]
                                   for w in c}
                    seeds2=[r["name"] for r in
                            self.store.random_nodes(limit=14)
                            if r["name"] not in NON_ENGLISH_TOKENS]
                    seeds2.sort(key=lambda w:w in _recent_words)
                    seeds2=seeds2[:6] or seeds
                try:
                    raw2=self.generator.candidates(
                        seeds2,goal_words,n=16,broadcast=broadcast,
                        activity=activity,need=need,method_bias=bias,
                        anchored=bool(seed_words),
                        anchor_words=list(seed_words),light=True,
                        recent_forms=_recent_forms)
                    cands2=_evaluate(raw2)
                except Exception:
                    cands2=[]
                best2,thought2,dup2=_try(cands2)
                cands=cands+cands2
                if _search_more:
                    _first_decision["searched"]=True
                    _old_unc=(best.get("metacognition") or {}
                              ).get("uncertainty",1.0)
                    _new_unc=((best2 or {}).get("metacognition")
                              or {}).get("uncertainty",1.0)
                    if thought2 is not None and (
                            _new_unc<=_old_unc-0.05
                            or thought2.get("score",0)
                            >=thought.get("score",0)+0.05):
                        _first_decision["switched_to"]={
                            "method":best2.get("method"),
                            "chain":list(best2.get("chain") or []),
                            "uncertainty":_new_unc,
                            "from_uncertainty":_old_unc}
                        best,thought=best2,thought2
                    else:
                        _first_decision["switched_to"]=None
                elif thought2 is not None:
                    best,thought=best2,thought2
                elif dup_best is None:
                    dup_best=dup2
            if thought is None and dup_best is not None:
                # grounded but said before: re-angle it from
                # different evidence/material instead of
                # repeating the headline or going silent; the
                # angle is a question only while questions are
                # not already dominating recent ticks
                best,_t=dup_best
                _form=self._fallback_form(best,_t)
                _txt,_cons=self._question_from_evidence(
                    best,_t,form=_form,need=need)
                thought={**_t,"text":_txt,
                         "consequence":_cons,
                         "form":_form,"silent":False}
            if cands and (thought is None or (
                    seed_words and str(seed_words[0]).lower()
                    not in [str(w).lower() for w in
                            thought.get("chain") or []])):
                # Every composed headline failed the gate or
                # repeated (or the winning chain dropped the
                # anchored seed entirely), but the chains
                # themselves may be
                # really grounded (book relations with weights,
                # lived episode companions). Before silence,
                # compose a question from a grounded chain's
                # own evidence and judge it by the same gate:
                # grounded material speaks as an honest
                # question, only truly ungrounded or repeated
                # material stays silent.
                _anchor0=(str(seed_words[0]).lower()
                          if seed_words else None)
                _grounded=sorted(
                    (c for c in cands
                     if c.get("coherence",0)>=0.5),
                    key=lambda c:(
                        0 if _anchor0 and _anchor0 in
                        (c.get("chain") or []) else 1,
                        -c.get("groundedness",0),
                        -c.get("coherence",0)))
                if seed_words and not any(
                        seed_words[0] in (c.get("chain") or [])
                        for c in _grounded):
                    # the anchored seed fell out of every
                    # candidate chain (a weak book node the
                    # slate outranked): grow one chain from
                    # the anchor's own strongest real links
                    # so a seeded surface can still think
                    # about what it was asked, grounded or
                    # honestly not at all
                    _anchor=str(seed_words[0]).lower()
                    _chain=[_anchor]
                    for _step in range(3):
                        try:
                            _nbs=self.store.neighbours(
                                _chain[-1],limit=12)
                        except Exception:
                            _nbs=[]
                        _nbs=[n for n in _nbs
                              if n["name"] not in _chain
                              and n["name"]
                              not in NON_ENGLISH_TOKENS
                              and self.generator._clean_chain(
                                  [n["name"]],[_anchor])]
                        if not _nbs:
                            break
                        _chain.append(max(
                            _nbs,key=lambda n:float(
                                n.get("weight") or 0))["name"])
                    if len(_chain)>=2:
                        _coh,_paths=coherence(
                            self.store,_chain)
                        _grounded.insert(0,{
                            "chain":_chain,"method":"walk",
                            "coherence":_coh,
                            "groundedness":groundedness(
                                self.store,_chain),
                            "novelty":0.5,
                            "allow":[_anchor]})
                for _cand in _grounded[:6]:
                    if _elapsed()>_budget:
                        break
                    _ch=[w for w in _cand["chain"]
                         if w not in NON_ENGLISH_TOKENS]
                    _ch=self.generator._clean_chain(
                        _ch,self.generator._person_allow(_cand))
                    if len(_ch)<2 or (_anchor0
                                      and _anchor0 not in _ch):
                        continue
                    _ev,_share,_strength=\
                        self._chain_link_evidence(_ch)
                    if _share<=0:
                        continue
                    _form=self._fallback_form(_cand,{})
                    _txt,_cons=self._question_from_evidence(
                        _cand,{"chain":_ch,
                               "coherence":
                                   _cand.get("coherence",0),
                               "groundedness":
                                   _cand.get("groundedness",0)},
                        form=_form,need=need)
                    if not _txt or self._text_repeat(_txt):
                        _tally(["grounded question repeated"])
                        continue
                    _t={"text":_txt,"form":_form,
                        "method":_cand.get("method"),
                        "connection":[_ch[0],_ch[-1]],
                        "evidence":_ev,"consequence":_cons,
                        "coherence":_cand.get("coherence",0),
                        "groundedness":
                            _cand.get("groundedness",0),
                        "novelty":_cand.get("novelty",0),
                        "score":round(max(0.0,min(1.0,
                            0.45*_cand.get("coherence",0)
                            +0.35*_cand.get("groundedness",0)
                            +0.20*_share*_strength)),3),
                        "chain":_ch,"relational":True,
                        "causal":False,"directed_edges":[],
                        "sanity_flags":[],"silent":False,
                        "simulation":_cand.get("simulation"),
                        "person_model":
                            _cand.get("person_model")}
                    _t=self._cite_searched_material(_t,_cand)
                    _gate=emit_gate(
                        _t,recent_texts=_recent_text_list,
                        recent_chains=self.recent_chains[-40:])
                    if not _gate["ok"]:
                        _tally(_gate["reasons"])
                        continue
                    if self._repeat_of_recent(_t):
                        _tally(["repeat of recent thought"])
                        continue
                    best,thought=_cand,_t
                    break
            if thought is None and cands:
                # honest silent question on the least-repeated
                # material available, never a fake insight
                def _chain_sim(c):
                    cset=set(c["chain"])
                    return max([len(cset&set(rc))
                                /max(1,len(cset|set(rc)))
                                for rc in self.recent_chains[-20:]]
                               or [0])
                best=min(cands,key=lambda c:(
                    0 if c.get("coherence",0)>=0.5 else 1,
                    _chain_sim(c),-c.get("coherence",0)))
                from predict import STOP as _STOP
                _ch=[w for w in best["chain"]
                     if w not in _STOP
                     and w not in NON_ENGLISH_TOKENS] or best["chain"]
                _clean=self.generator._clean_chain(
                    _ch,self.generator._person_allow(best))
                if len(_clean)>=2: _ch=_clean
                _a,_b=_ch[0],_ch[-1]
                _base={"chain":_ch,"connection":[_a,_b],
                       "coherence":best.get("coherence",0),
                       "groundedness":best.get("groundedness",0)}
                _txt,_cons=self._question_from_evidence(
                    best,_base,silent=True,need=need)
                # evidence reports the chain's measured
                # grounding, whatever it is: a grounded chain
                # silenced by repeats/gate failures is not
                # relabelled ungrounded, and a truly unlinked
                # chain keeps its ungrounded label
                _ev,_share,_strength=\
                    self._chain_link_evidence(_ch)
                _why=", ".join(
                    f"{r} x{n}" if n>1 else r
                    for r,n in sorted(
                        _fail_tally.items(),
                        key=lambda kv:-kv[1]))
                thought={"text":_txt,
                    "form":"question",
                    "method":best.get("method"),"connection":[_a,_b],
                    "evidence":_ev,
                    "consequence":_cons,
                    "coherence":best.get("coherence",0),
                    "groundedness":best.get("groundedness",0),
                    "novelty":best.get("novelty",0),
                    "score":self._silent_score(
                        best.get("coherence",0),
                        best.get("groundedness",0),
                        best.get("novelty",0),
                        _share,_strength),
                    "chain":_ch,"relational":True,"causal":False,
                    "directed_edges":[],"sanity_flags":[],
                    "silent":True,
                    "silent_reason":(
                        "composed thoughts failed the emit "
                        "gate or repeated recent sayings"
                        +(f" ({_why})" if _why else "")
                        +f"; staying silent on "
                          f"{' -> '.join(_ch)} rather than "
                          f"emitting a failed or repeated "
                          f"thought")}
            elif thought is not None:
                thought["silent"]=False
                # BELIEF REVISION only for gate-passing thoughts
                # not already revised in _try (a competition
                # saying that won its bid there was already
                # judged on its own wording); a competition
                # already said recently, or quoting
                # boilerplate, is a repeat -- keep the original.
                # Repeat suppression for a competition form
                # counts only earlier competition sayings.
                _rev=thought if thought.pop("_revised",False) \
                    else self._belief_revision(thought,best)
                if _rev is not thought:
                    _gate=emit_gate(
                        _rev,recent_texts=_recent_text_list,
                        recent_chains=self.recent_chains[-40:])
                    _repeat=self._repeat_of_recent(
                        _rev,
                        own_form=_rev.get("form")=="competition")
                    if not _gate["ok"] or _repeat:
                        if thought.pop("_rival_repeat",False):
                            _form=self._fallback_form(best,thought)
                            _txt,_cons=self._question_from_evidence(
                                best,thought,form=_form,need=need)
                            _rev={**thought,"form":_form,
                                  "text":_txt,
                                  "consequence":_cons,
                                  "contradictions":
                                  _rev.get("contradictions",[])}
                        else:
                            _rev={**thought,"contradictions":
                                  _rev.get("contradictions",[])}
                thought=_rev
            if thought and best is not None \
                    and self._text_repeat(
                        thought.get("text"),
                        form="competition"
                        if thought.get("form")=="competition"
                        else None):
                # Fallback question / silent / belief paths did
                # not pass _try's repeat check: regenerate the
                # question from material the repeated wording
                # did not use, instead of emitting a near-copy.
                _avoid=set(re.findall(r"[a-z0-9]+",
                                      thought["text"].lower()))
                _form=(thought.get("form")
                       if thought.get("form") not in
                       (None,"question","competition")
                       else self._fallback_form(best,thought))
                _alt,_alt_cons=self._question_from_evidence(
                    best,thought,
                    silent=bool(thought.get("silent")),
                    avoid=_avoid,form=_form,need=need)
                if _alt and not self._text_repeat(_alt):
                    thought={**thought,"text":_alt,
                             "consequence":_alt_cons,
                             "form":_form}
                else:
                    # The regenerated question still repeats
                    # (same chain material): swap in another
                    # evaluated candidate that passes the gate
                    # and is not a near-copy, rather than
                    # emitting the duplicate. Belief-revision
                    # suffixes made otherwise-fresh thoughts
                    # near-copies of earlier revised ones.
                    _swapped=0
                    for _cand in cands:
                        if _swapped>=8 or _elapsed()>_budget:
                            break
                        if _cand is best or \
                                _cand.get("coherence",0)<0.5:
                            continue
                        _swapped+=1
                        _t=self.generator.thought(_cand,need=need)
                        if self._text_repeat(_t.get("text")) or \
                                self._repeat_of_recent(_t):
                            continue
                        if not emit_gate(
                                _t,recent_texts=_recent_text_list,
                                recent_chains=self.recent_chains[-40:]
                                )["ok"]:
                            continue
                        best,thought=_cand,{**_t,"silent":False}
                        break
            # METACOGNITIVE CONTROL, final act: if monitoring
            # trusted nothing in the slate, the claim does
            # not go out as a claim. Ask converts it to a
            # curiosity question composed from the weak
            # link's own evidence; abstain silences it at
            # low confidence. A competition thought is
            # exempt -- surfacing the conflict IS the honest
            # response to that uncertainty. A searched slate
            # that came back sure proceeds untouched.
            _final_decision=(_meta_waves[-1]["decision"]
                             if _meta_waves else {})
            if _first_decision.get("searched") \
                    and _final_decision.get("strategy") \
                    =="search_more":
                # searched the felt-known neighbourhood and
                # nothing surer surfaced: proceed with the
                # best searched candidate, logged as such --
                # not a silent claim at first-wave confidence
                _final_decision["searched_exhausted"]=True
                _final_decision["reason"]=(
                    _final_decision.get("reason","")
                    +"; searched, nothing surer surfaced")
            if thought and best is not None \
                    and thought.get("form")!="competition" \
                    and not thought.get("silent") \
                    and _final_decision.get("strategy") in (
                        "ask_curiosity","abstain"):
                _abstain=_final_decision["strategy"]=="abstain"
                if thought.get("form")!="question" or _abstain:
                    _txt,_cons=self._question_from_evidence(
                        best,thought,silent=_abstain,
                        form="question",need=need)
                    if _txt and not self._text_repeat(_txt):
                        thought={**thought,"text":_txt,
                                 "consequence":_cons,
                                 "form":"question"}
                thought["silent"]=bool(_abstain)
                if _abstain:
                    _ev,_share,_strength=\
                        self._chain_link_evidence(
                            thought.get("chain") or [])
                    thought["score"]=self._silent_score(
                        thought.get("coherence",0),
                        thought.get("groundedness",0),
                        thought.get("novelty",0),
                        _share,_strength)
                    thought["silent_reason"]=(
                        "metacognitive abstention: "
                        +_final_decision.get("reason",""))
            if thought:
                thought.pop("_rival_repeat",None)
                thought.pop("_revised",None)
                if best is not None and best.get("metacognition"):
                    thought["metacognition"]=best["metacognition"]
                # evidence cites the searched material /
                # episode companions the text names, with
                # their real attachment, before gate/emit
                thought=self._cite_searched_material(
                    thought,best)
                # chain faithfulness at the final wording: a
                # question/competition replacement can leave a
                # chain node (river--carries--rain) unnamed in
                # the emitted text while the gate still passes;
                # name missing nodes from their chain geometry
                # before the gate judges the actual sentence
                if thought.get("text") and thought.get("chain"):
                    thought["text"]=\
                        self.generator.ensure_chain_named(
                            thought["text"],thought["chain"])
                if thought.get("field_coherence") is None:
                    thought["field_coherence"]=(
                        self.generator.field_coherence(
                            thought.get("chain") or []))
                thought["gate"]=emit_gate(
                    thought,recent_texts=_recent_text_list,
                    recent_chains=self.recent_chains[-40:])
                self._remember_thought(thought)
            phases.append("EVALUATE"); wallas.append("illumination")
            self.workspace.contribute("coherence",{"score":best["coherence"] if best else 0})
            # EMIT-or-INCUBATE + hard-rule gate
            emitted=False
            if thought and not thought.get("silent") \
               and thought["score"]>=EMIT_THRESHOLD \
               and (thought.get("gate") or {}).get("ok") \
               and not re.search(r"\bi am human\b",thought["text"].lower()):
                self.store.save_thought(activity,thought["text"],thought["score"],thought["chain"])
                for w in thought["chain"]: self.store.visit(w)
                self.store.add_marker(thought["text"],thought["chain"],need,thought["score"])
                emitted=True; phases.append("EMIT")
                # emitted detailed recall/scene primes the
                # next simulation's internal detail
                # (specificity carryover); other emits decay it
                try: self.generator.note_emitted(thought)
                except Exception: pass
            else:
                if best: self.incubation=(self.incubation+[best["chain"]])[-10:]
                phases.append("INCUBATE")
            wallas.append("verification")
            # LEARN: predictor + links + need served (every need touched)
            if thought:
                self.predictor.learn_sequence(thought["chain"],weight=.3+self.last_surprise)
                for a,b in zip(thought["chain"],thought["chain"][1:]):
                    self.store.link(a,b,.05 if emitted else .01)
                self.recent_chains=(self.recent_chains+[thought["chain"]])[-40:]
            if thought:
                # success is quality-weighted, not just emitted:
                # methods whose thoughts score higher earn higher
                # rates, keyed to the context they succeeded in
                # so repetition there becomes habit and a later
                # context change can devalue it
                self._record_method(thought.get("method"),
                    thought.get("score",0) if emitted
                    else 0.35*thought.get("score",0),
                    context=self._context_tokens(
                        need,thought.get("chain") or []))
                # the winning activity's outcome teaches the
                # attention priority map: rewarded activities
                # capture later competitions even at low current
                # need, repeatedly failing winners get suppressed
                # below their base priority
                self.workspace.learn_outcome(
                    activity,
                    thought.get("score",0) if emitted
                    else 0.35*thought.get("score",0))
                self._save_json_state(
                    "attention_priority",
                    self.workspace.snapshot_history())
                if thought.get("form")=="question":
                    self._open_question(thought,expected)
            self._curiosity_verify(activity)
            # the outcome teaches motivation, not only habit:
            # competence for the served need, liking for the
            # outcome, wanting sensitised to the cues that
            # were present when it paid off
            if thought:
                self.homeo.record_outcome(
                    need,
                    thought.get("score",0) if emitted
                    else 0.35*thought.get("score",0),
                    cue_words=list(seed_words)
                    or (thought.get("chain") or [])[:4])
            self.homeo.serve(need,.09 if emitted else .03)
            self._save_homeo()
            # rotate a small serve so no need starves unnoticed in logs
            self.need_served[need]=self.need_served.get(need,0)+1
            phases.append("LEARN")
            dream=None
            if self.tick_count % DREAM_EVERY_TICKS == 0:
                self._dream_due=True
            if self._dream_due:
                # consolidation rides inside a tick every 50:
                # an already over-budget tick defers it to the
                # next one instead of stacking dream cost on
                # the outlier (it still runs, once, next tick)
                if _elapsed()>_budget*0.7 and \
                        self.tick_count % DREAM_EVERY_TICKS == 0:
                    phases.append("DREAM-DEFERRED")
                else:
                    dream=self.dream(); phases.append("DREAM")
                    self._dream_due=False
            self.phase_log=(self.phase_log+[{"tick":self.tick_count,"phases":phases,
                "wallas":wallas,"activity":activity,"need":need,
                "emitted":emitted,"dream":bool(dream)}])[-100:]
            self.metrics.append({"tick":self.tick_count,"activity":activity,"need":need,
                "coherence":thought["coherence"] if thought else 0,
                "groundedness":thought["groundedness"] if thought else 0,
                "novelty":thought["novelty"] if thought else 0,
                "relational":1 if thought and thought["relational"] else 0,
                "causal":1 if thought and thought.get("causal") else 0,
                "surprise":self.last_surprise,"emitted":emitted,
                "form":thought.get("form") if thought else None,
                "method":thought.get("method") if thought else None,
                "chain":thought.get("chain",[]) if thought else [],
                "strategy":_final_decision.get("strategy"),
                "uncertainty":(thought.get("metacognition") or {}
                               ).get("uncertainty") if thought else None,
                "text":thought.get("text","") if thought else ""})
            self.metacognition_log=(self.metacognition_log+[{
                "tick":self.tick_count,
                "strategy":_final_decision.get("strategy"),
                "reason":_final_decision.get("reason"),
                "uncertainty":_final_decision.get("uncertainty"),
                "feeling_of_knowing":
                    _final_decision.get("feeling_of_knowing"),
                "decision":_final_decision.get("decision"),
                "searched":bool(_first_decision.get("searched")),
                "switched":bool(_first_decision.get("switched_to")),
                "load":_load}])[-100:]
            return {"activity":activity,"need":need,"thought":thought,"emitted":emitted,
                    "metacognition":{"decision":_final_decision,
                                     "waves":_meta_waves,
                                     "arbitration":_arbitration,
                                     "load":_load},
                    "winner":winner,"slots":self.workspace.slots,"phases":phases,
                    "wallas":wallas,"dream":dream,"curiosity":cur,
                    "play":_play,
                    "contributions":self.workspace.broadcast()["contributions"],
                    "homeostasis":self.homeo.state(),"surprise":self.last_surprise,
                    "feelings":self.feelings.express(
                        {"activity":activity,
                         "focus":((thought or {}).get("chain")
                                  or [None])[0]}),
                    "elapsed_s":round(_elapsed(),3),
                    "budget_s":_budget,
                    "over_budget":_elapsed()>_budget}
    def _belief_revision(self,thought,best):
        _key=tuple(thought.get("chain") or [])
        if _key in getattr(self,"_rival_cache",{}):
            contra=list(self._rival_cache[_key])
        else:
            try:
                fn=getattr(self.store,"contradicting_thoughts",None)
                contra=fn(thought["chain"],limit=3) if fn else []
            except Exception:
                contra=[]
        # only a genuinely strong rival competes; a weak negated
        # mention is noise, not a belief conflict
        _norm=lambda t:" ".join(re.sub(r"[^a-z0-9 ]","",
            str(t or "").lower()).split())
        import difflib
        # a rival carrying name junk (an old copse/levant chain)
        # never competes: quoting it would re-emit the junk
        _allow=self.generator._person_allow(best or {})
        def _rival_clean(c):
            if any(self.generator._is_name_word(w,_allow)
                   for w in c.get("chain") or []):
                return False
            return not any(self.generator._is_name_word(
                               w,_allow,tier="text")
                           for w in set(re.findall(
                               r"[a-z]+",str(c.get("text") or "").lower())))
        # a rival on the identical chain is the purest
        # contradiction there is (same concepts, negated
        # claim); the difflib check below is what keeps the
        # mind from competing with its own wording
        contra=[c for c in contra if float(c.get("score",0) or 0)>=0.55
                and difflib.SequenceMatcher(None,_norm(c.get("text")),
                    _norm(thought.get("text"))).ratio()<0.85
                and _rival_clean(c)]
        if not contra:
            thought["contradictions"]=[]; return thought
        # a rival whose conflict was already surfaced in a
        # recent competition saying does not compete again
        # through a different chain: the conflict is known,
        # re-saying it is a repeat whatever wording the new
        # chain's geometry gives it
        _said={str(t) for m in self._recent_meta[-120:]
               if m.get("form")=="competition"
               for t in m.get("rival_texts") or []}
        _comp_texts={str(m.get("text") or "")
                     for m in self._recent_meta[-120:]
                     if m.get("form")=="competition"}
        _said_norms=[_norm(t) for t in _said if len(t)>20]
        def _already_said(c):
            _t=str(c.get("text") or "")
            if _t in _said or _t in _comp_texts:
                return True
            # the stored rival may be the previous
            # competition saying itself, quoting the original
            # rival inside it
            _n=_norm(_t)
            return any(sn and sn in _n for sn in _said_norms)
        contra=[c for c in contra if not _already_said(c)]
        if not contra:
            thought["contradictions"]=[]; return thought
        # refractory window: a contradiction that just
        # surfaced does not compete again through a new
        # chain touching the same contested concepts; the
        # conflict is already in front of the mind
        _recent_comp=[m for m in self._recent_meta[-10:]
                      if m.get("form")=="competition"]
        if _recent_comp:
            _contested=set()
            for _m in _recent_comp:
                _contested.update(_m.get("chain") or [])
                _contested.update(_m.get("connection") or [])
            if _contested & set(thought.get("chain") or []):
                thought["contradictions"]=[]; return thought
        # competition: candidate score vs strongest contradiction
        rival=max(contra,key=lambda c:c.get("score",0))
        cand_score=thought.get("score",0)
        rival_score=float(rival.get("score",0) or 0)
        if rival_score>=cand_score:
            # candidate loses: weaken its chain links, emit
            # competition composed from the two claims' overlap,
            # score gap and quoted content
            for a,b in zip(thought["chain"],thought["chain"][1:]):
                try: self.store.adjust_link(
                    a,b,-.08,
                    evidence=(f"rival claim (score "
                              f"{rival_score:.2f}) "
                              f"{rival.get('why','')}: "
                              f"{str(rival.get('text') or '')[:120]}"),
                    tick=self.tick_count,
                    reason="belief revision: candidate lost")
                except Exception: pass
            _text,_cons=self.generator.compose_competition(
                thought,rival,cand_score,rival_score,"rival")
            _evidence=(f"[lived contradiction] "
                f"{thought['connection'][0]} and "
                f"{thought['connection'][-1]} contested: "
                + str(rival.get("why","contradicting thought"))
                + f" (rival {rival_score:.2f} against claim "
                  f"{cand_score:.2f})")
            # gate annotations describe the text actually
            # being said: the base claim's unfaithful/name/
            # sanity verdicts were computed on its wording,
            # not this competition saying, and inheriting
            # them suppressed the conflict for faults in a
            # sentence that is no longer being emitted.
            # Recompute against the competition's own
            # evidence: the chain, the connection, and the
            # rival claim it quotes.
            _allowed=trace_words(
                thought.get("chain") or [],
                thought.get("connection") or [],
                rival.get("chain") or [],
                rival.get("text"),rival.get("why"),
                thought.get("evidence"),_evidence)
            _name_text=[w.lower() for w in re.findall(
                            r"(?<=[a-z,;] )[A-Z][a-z]{2,}\b",
                            _text)
                        if w.lower() not in _allow
                        and w.lower() not in
                        self.generator._social_names()]
            _name_text+=[w for w in dict.fromkeys(
                             re.findall(r"[a-z]+",
                                        _text.lower()))
                         if w not in _name_text
                         and self.generator._is_name_word(
                             w,_allow,tier="text")]
            return {**thought,"form":"competition",
                "text":self.generator.ensure_chain_named(
                    _text,thought.get("chain") or []),
                "evidence":_evidence,
                "consequence":_cons,
                "unfaithful":unfaithful_words(
                    _text,_allowed),
                "name_text":_name_text,
                "sanity_flags":sanity(_text),
                "contradictions":contra,"causal":False}
        # candidate wins: weaken the losing (old) side's links
        for a,b in zip(rival.get("chain") or [],(rival.get("chain") or [])[1:]):
            try: self.store.adjust_link(
                a,b,-.05,
                evidence=(f"newer claim (score "
                          f"{cand_score:.2f}) outscored this "
                          f"rival (score {rival_score:.2f}): "
                          f"{str(thought.get('text') or '')[:120]}"),
                tick=self.tick_count,
                reason="belief revision: rival lost")
            except Exception: pass
        thought["contradictions"]=contra
        _tail,_cons=self.generator.compose_competition(
            thought,rival,cand_score,rival_score,"candidate")
        thought["text"]=self.generator.ensure_chain_named(
            thought["text"].rstrip(".")
            + "; " + _tail + ".",
            thought.get("chain") or [])
        # the appended tail is judged on its own trace (the
        # rival it quotes); the base claim's verdicts stand
        _allowed=trace_words(
            thought.get("chain") or [],
            thought.get("connection") or [],
            rival.get("chain") or [],rival.get("text"),
            rival.get("why"),thought.get("evidence"))
        thought["unfaithful"]=list(dict.fromkeys(
            (thought.get("unfaithful") or [])
            + unfaithful_words(_tail,_allowed)))
        thought["sanity_flags"]=sanity(thought["text"])
        return thought
    def _information_gain(self,thought):
        """Expected information gain of an open question:
        predictor uncertainty over its chain, novelty against
        recent chains, and the coherence gap it names. A
        question about settled, repeated, coherent material
        gains little; one at an uncertain, novel gap gains
        most -- Loewenstein's gap, measured."""
        chain=list(thought.get("chain") or [])
        if not chain:
            return 0.0
        try:
            unc=sum(self.predictor.uncertainty(w)
                    for w in chain)/len(chain)
        except Exception:
            unc=0.5
        cset=set(chain); jac=0.0
        for rc in self.recent_chains[-20:]:
            rset=set(rc)
            if rset:
                jac=max(jac,len(cset&rset)
                        /max(1,len(cset|rset)))
        novelty=1.0-jac
        gap=1.0-float(thought.get("coherence") or 0.0)
        return round(max(0.0,min(1.0,
                     0.45*unc+0.30*novelty+0.25*gap)),4)
    def _curiosity_region(self,chain):
        c=[str(w).lower() for w in chain or [] if w]
        if not c:
            return ""
        return "|".join(sorted({c[0],c[-1]}))
    def _region_touch(self,chain,error,resolved=False):
        key=self._curiosity_region(chain)
        if not key:
            return {}
        r=self.curiosity_regions.get(key) or {
            "err_ema":None,"err_ema_slow":None,"visits":0,
            "resolutions":0,"payoff_ema":0.0,"last_tick":0}
        e=max(0.0,min(1.0,float(error)))
        if r["err_ema"] is None:
            r["err_ema"]=e; r["err_ema_slow"]=e
        else:
            r["err_ema"]=round(0.65*r["err_ema"]+0.35*e,4)
            r["err_ema_slow"]=round(
                0.9*r["err_ema_slow"]+0.1*e,4)
        r["visits"]=int(r.get("visits") or 0)+1
        r["last_tick"]=self.tick_count
        if resolved:
            r["resolutions"]=int(
                r.get("resolutions") or 0)+1
            r["payoff_ema"]=round(
                0.7*float(r.get("payoff_ema") or 0)
                +0.3*(1.0-e),4)
        self.curiosity_regions[key]=r
        # bounded: keep the 200 most recently touched regions
        if len(self.curiosity_regions)>200:
            for k,_ in sorted(
                    self.curiosity_regions.items(),
                    key=lambda kv:int(
                        kv[1].get("last_tick") or 0))[:-200]:
                del self.curiosity_regions[k]
        self._save_json_state("curiosity_regions",
                              self.curiosity_regions)
        return r
    def _pursuit(self,q):
        """Live pursuit value of an open question: frozen
        info_gain re-valued by what is known since opening.
        Kang et al. 2009 inverted-U (curiosity peaks at
        half-known, P(1-P)); Oudeyer et al. 2007 learning
        progress (error falling = learnable, flat-high =
        noise); failed attempts decay the reducible prior;
        stale gaps fade. Ranking by raw uncertainty chases
        the noisy TV; this ranks by expected error decrease."""
        gain=float(q.get("info_gain") or 0.0)
        k=1.0-float(q.get("uncertainty")
                    if q.get("uncertainty") is not None
                    else 0.5)
        k=max(0.0,min(1.0,k))
        # floor: Kang's curve is low at the extremes, not
        # zero -- a fully unknown or fully known gap still
        # carries some pursuit, else both extremes tie at
        # 0.0 and ranking degenerates to age
        partial=0.15+0.85*4.0*k*(1.0-k)
        r=self.curiosity_regions.get(
            self._curiosity_region(q.get("chain"))) or {}
        attempts=int(q.get("attempts") or 0)
        if int(r.get("visits") or 0)>=2 and \
                r.get("err_ema") is not None:
            progress=(float(r["err_ema_slow"])
                      -float(r["err_ema"]))
            reducible=max(0.05,min(1.0,0.5+2.0*progress))
        else:
            reducible=max(0.05,0.5-0.12*attempts)
        age=max(0,self.tick_count
                -int(q.get("opened_tick") or 0)-200)
        score=gain*partial*reducible
        score-=min(0.5*score,0.002*age)
        if int(q.get("refractory_until") or 0)\
                >self.tick_count:
            score*=0.25
        q["pursuit"]=round(max(0.0,score),4)
        q["partial_knowledge"]=round(partial,4)
        q["reducible"]=round(reducible,4)
        q["region"]=self._curiosity_region(q.get("chain"))
        return q["pursuit"]
    def _rank_open_questions(self):
        # repair pre-fix rows severed at exactly 200 chars:
        # drop the partial last word, keep whole clauses
        for q in self.open_questions:
            _qt=str(q.get("question") or "")
            if len(_qt)>=200 and not _qt.rstrip().endswith(
                    (".","?","!")):
                q["question"]=whole_clause(
                    _qt.rsplit(" ",1)[0],200)
        pending=[q for q in self.open_questions
                 if not q.get("verified")]
        done=[q for q in self.open_questions
              if q.get("verified")]
        for q in pending:
            self._pursuit(q)
        pending.sort(key=lambda q:(
            -float(q.get("pursuit") or 0.0),
            -float(q.get("info_gain") or 0.0),
            int(q.get("opened_tick") or 0)))
        done.sort(key=lambda q:int(
            (q.get("resolution") or {}).get("tick") or 0))
        # cap keeps the TOP pending by pursuit plus the last
        # few verified; the old (pending+done)[-20:] slice
        # kept the lowest-gain pending and evicted the best
        self.open_questions=pending[:16]+done[-4:]
        return pending[:16]
    def _open_question(self,thought,expected):
        gain=self._information_gain(thought)
        chain=list(thought.get("chain") or [])
        _cset={str(w).lower() for w in chain}
        for q in self.open_questions:
            _qset={str(w).lower()
                   for w in q.get("chain") or []}
            _jac=(len(_cset&_qset)/max(1,len(_cset|_qset))
                  if _cset and _qset else 0.0)
            if not q.get("verified") and (
                    list(q.get("chain") or [])==chain
                    or _jac>=0.6):
                # near-duplicate of a pending (possibly
                # refractory) gap: merge, never re-charge
                # seek for asking the same thing again
                q["info_gain"]=max(
                    float(q.get("info_gain") or 0.0),gain)
                self._rank_open_questions()
                self._save_json_state(
                    "open_questions",self.open_questions)
                return q
        # whole clause, never [:200]: the hard slice severed
        # questions mid-word ("busine", "beside h") on /status
        q={"question":whole_clause(thought["text"],200),
           "chain":chain,
           "prediction":list(dict.fromkeys(
               list(expected[:3])+chain[-2:])),
           "opened_tick":self.tick_count,"verified":False,
           "attempts":0,"info_gain":gain,
           "uncertainty":round(sum(
               self.predictor.uncertainty(w)
               for w in chain)/max(1,len(chain)),4)
               if chain else 0.0,
           "coherence_gap":round(
               1.0-float(thought.get("coherence") or 0.0),4)}
        self.open_questions=self.open_questions+[q]
        self._rank_open_questions()
        self._save_json_state("open_questions",
                              self.open_questions)
        # an open gap is a deprivation: seek satisfaction
        # falls in proportion to the gain at stake, and
        # closing the gap (below) is what restores it
        self.homeo.adjust(seek=-0.04*gain)
        return q
    def _resolve_curiosity(self,sensed_words,evidence="",
                           force=False):
        """Verify the highest-gain open question the sensed
        evidence actually touches: prediction overlap scores
        the hit, chain links move by the signed error, seek
        is restored in proportion to the gain closed.
        Returns the resolution record or None."""
        pending=self._rank_open_questions()
        if not pending:
            return None
        sensed={str(w).lower() for w in sensed_words or []}
        best=None
        for q in pending:
            pred={str(w).lower()
                  for w in q.get("prediction") or []}
            chain={str(w).lower()
                   for w in q.get("chain") or []}
            if not pred:
                continue
            hit=len(pred&sensed)/len(pred)
            touch=len(chain&sensed)
            score=(hit,float(q.get("info_gain") or 0.0))
            if best is None or score>best[0]:
                best=(score,q,hit,touch)
        if best is None:
            return None
        _score,q,hit,touch=best
        if hit<0.34 or touch<1:
            # no force-resolution: sensed material that does
            # not touch the gap closes nothing. The old
            # force path marked it verified, weakened every
            # chain link and restored seek as if the gap had
            # closed -- satiation without information. A
            # failed attempt is recorded instead: attempts
            # decay the reducible prior and the region goes
            # refractory, so noise stops winning pursuit.
            if force:
                q["attempts"]=int(q.get("attempts") or 0)+1
                q["refractory_until"]=self.tick_count+min(
                    200,25*q["attempts"])
                self._region_touch(q.get("chain"),1.0-hit)
                self._rank_open_questions()
                self._save_json_state(
                    "open_questions",self.open_questions)
                self.curiosity_log.append(
                    {"question":q["question"][:80],
                     "verified":False,"hit":round(hit,3),
                     "attempts":q["attempts"],
                     "reason":"sensed material did not "
                              "touch the gap; question "
                              "stays open"})
                self.curiosity_log=self.curiosity_log[-50:]
            return None
        error=round(1-hit,3)
        delta=round(0.12*(2*hit-1),4)
        for a,b in zip(q.get("chain") or [],
                       (q.get("chain") or [])[1:]):
            try: self.store.adjust_link(
                a,b,delta,
                evidence=(f"curiosity resolution: hit "
                          f"{hit:.2f}, error {error:.2f}, "
                          f"info_gain "
                          f"{q.get('info_gain')}, sensed: "
                          f"{str(evidence)[:120]}"),
                tick=self.tick_count,
                reason="curiosity verification")
            except Exception: pass
        q["verified"]=True; q["error"]=error
        q["resolution"]={"hit":round(hit,3),"error":error,
                         "link_delta":delta,
                         "evidence":str(evidence)[:160],
                         "tick":self.tick_count}
        gain=float(q.get("info_gain") or 0.0)
        self._region_touch(q.get("chain"),error,
                           resolved=True)
        # seek restored in proportion to pursuit actually
        # closed, only on evidence-gated resolution
        _closed=float(q.get("pursuit") or gain)
        self.homeo.adjust(seek=0.02+0.04*_closed,
                          play=0.01*gain)
        self._rank_open_questions()
        self._save_json_state("open_questions",
                              self.open_questions)
        record={"question":q["question"][:80],
                "verified":True,"error":error,
                "hit":round(hit,3),"link_delta":delta,
                "info_gain":gain}
        self.curiosity_log.append(record)
        return record
    def _curiosity_verify(self,activity):
        # every 25th explore tick, sense for the highest
        # information-gain open question; offline counts
        # honestly, no network
        if activity!="explore" or self.tick_count%25!=0:
            return
        pending=self._rank_open_questions()
        if not pending:
            return
        q=pending[0]
        # seeking is priced (Kang et al. 2009: scarce tokens
        # spent in proportion to curiosity): a sense cycle
        # costs 0.15 pursuit; below that the gap is not
        # worth a feed round and stays pending unforced
        if float(q.get("pursuit") or 0)<=0.15:
            self.curiosity_log.append(
                {"question":q["question"][:80],
                 "verified":False,
                 "pursuit":q.get("pursuit"),
                 "reason":"pursuit below sense cost; "
                          "not worth a feed round"})
            self.curiosity_log=self.curiosity_log[-50:]
            return
        if getattr(self,"offline",False):
            self.curiosity_log.append(
                {"question":q["question"][:80],
                 "verified":False,
                 "info_gain":q.get("info_gain"),
                 "reason":"offline: sense skipped, "
                          "prediction stays open"})
            return
        try:
            r=self.sense_once()
        except Exception as e:
            r={"ok":False,"error":str(e)[:80]}
        sensed=set()
        for item in r.get("items") or []:
            sensed|=set(words_of(item))
        if r.get("ok") and sensed:
            self._resolve_curiosity(
                sensed,evidence="; ".join(
                    str(i)[:60]
                    for i in (r.get("items") or [])[:3]),
                force=True)
    # ---- thought surfaces: the emit gate is a surface
    # contract, not only an emit decision. tick() already
    # refuses to EMIT a gate-failed thought, but its fallback
    # paths (a repeated thought re-angled, then no swap
    # candidate surviving) could still hand that thought to
    # own_thought/imagine/wander as non-silent. A surface
    # therefore regenerates from different seed material a
    # bounded number of times; only a gate-passing thought,
    # or an honest silent one, ever leaves through it. A
    # silent thought near-duplicating a recent saying is
    # regenerated too, so returned texts never pair-duplicate.
    def _fresh_seed_material(self,avoid=(),allow=(),limit=3):
        from predict import STOP as _STOP
        _avoid={str(w).lower() for w in avoid or []}
        _used=[w for c in self.recent_chains[-12:] for w in c]
        try:
            _rows=self.store.random_nodes(limit=32)
        except Exception:
            _rows=[]
        _words=[]
        for _r in _rows:
            _w=str(_r.get("name") or "").lower()
            if not _w or _w in _avoid or _w in _words \
                    or _w in NON_ENGLISH_TOKENS or _w in _STOP \
                    or self.generator._is_name_word(_w,allow) \
                    or not self.generator._clean_chain(
                        [_w],allow):
                continue
            _words.append(_w)
        # least recently thought material first: the retry
        # grows from graph ground the failed chain did not use
        _words.sort(key=lambda w:_used.count(w))
        return _words[:limit]
    def _duplicate_of_recent(self,text):
        # exact gate duplicate definition against recent
        # sayings, excluding this thought's own memory entry
        # (tick remembers it before the surface sees it)
        _meta=self._recent_meta[-120:]
        if _meta and _meta[-1].get("text")==text:
            _meta=_meta[:-1]
        if not text or not _meta:
            return False
        _gate=emit_gate(
            {"text":text,"chain":[],"connection":[],
             "evidence":"[lived] recent-saying check",
             "coherence":1.0,"form":"question"},
            recent_texts=[m["text"] for m in _meta])
        return "duplicate of recent thought" in _gate["reasons"]
    def _honest_silent(self,last,failures,need=None,anchor=()):
        # Regeneration exhausted: stay silent on material the
        # failed attempts did not already say. The wording is
        # composed by the generator from the gap's own
        # neighbourhood evidence (compose_gap via
        # _question_from_evidence); the reason/evidence below
        # only report the measured gate failures, fields and
        # coherence of this moment.
        from collections import Counter as _Counter
        _tally=_Counter(r for f in failures
                        for r in f.get("reasons") or [])
        _why=", ".join(f"{r} x{n}" if n>1 else r
                       for r,n in _tally.most_common())
        _method=(last or {}).get("method") or "walk"
        _avoid=set()
        for f in failures:
            _avoid|=set(re.findall(
                r"[a-z0-9]+",str(f.get("text") or "").lower()))
        _chains=[]
        _anchor=[str(w).lower() for w in anchor or [] if w]
        _last_chain=[str(w).lower() for w in
                     (last or {}).get("chain") or []]
        if len(_last_chain)>=2:
            _chains.append(_last_chain)
        _failed_words={w for f in failures
                       for w in f.get("chain") or []}
        _fresh=self._fresh_seed_material(
            avoid=_failed_words,limit=8)
        for _i in range(0,len(_fresh)-1,2):
            _chains.append([_fresh[_i],_fresh[_i+1]])
        if len(_fresh)>=2:
            _chains.append(_fresh[:3])
        _txt=_cons=None; _chain=[]
        for _cand_chain in _chains:
            # a silent chain inherits no stopword/non-English/
            # name junk from the chain that failed the gate
            from predict import STOP as _STOP
            _cand_chain=[w for w in
                         self.generator._clean_chain(_cand_chain)
                         if w not in _STOP
                         and w not in NON_ENGLISH_TOKENS]
            if _anchor and _anchor[0] not in _cand_chain:
                _cand_chain=[_anchor[0]]+_cand_chain[:3]
            if len(_cand_chain)<2:
                continue
            if not _chain:
                _chain=_cand_chain
            try:
                _txt,_cons=self._question_from_evidence(
                    {"chain":_cand_chain,"method":_method},
                    {"chain":_cand_chain,
                     "coherence":(last or {}).get("coherence",0),
                     "groundedness":
                         (last or {}).get("groundedness",0)},
                    silent=True,avoid=_avoid,form="question",
                    need=need)
            except Exception:
                _txt=None
            if _txt and not self._duplicate_of_recent(_txt):
                _chain=_cand_chain
                break
            _txt=None
        if not _txt:
            # no fresh wording either: silence carries no
            # repeated text at all, only its reason
            _chain=_chain or _fresh[:2]
            _txt=""; _cons=None
        _a=_chain[0] if _chain else None
        _b=_chain[-1] if len(_chain)>1 else _a
        _coh=float((last or {}).get("coherence") or 0)
        _reason=(f"{len(failures)} regenerated thoughts "
                 f"failed the emit gate ({_why}); "
                 f"staying silent on "
                 f"{' -> '.join(_chain) or 'unseeded material'} "
                 f"rather than emitting a failed thought")
        if not _txt:
            _chain=[]; _a=_b=None
        # measured grounding of the silent chain itself:
        # grounded links are reported as grounded (silence
        # was for gate/repeat reasons), an unlinked chain
        # keeps its honest ungrounded label
        _ev,_share,_strength=self._chain_link_evidence(_chain)
        _thought={"text":_txt,"form":"question",
                  "method":_method,
                  "connection":[_a,_b] if _a else [],
                  "evidence":f"{_ev}; {_reason}",
                  "consequence":_cons,
                  "coherence":_coh,
                  "groundedness":
                      (last or {}).get("groundedness",0),
                  "novelty":(last or {}).get("novelty",0),
                  "score":self._silent_score(
                      _coh,
                      (last or {}).get("groundedness",0),
                      (last or {}).get("novelty",0),
                      _share,_strength),
                  "chain":_chain,"relational":True,
                  "causal":False,"directed_edges":[],
                  "sanity_flags":[],"silent":True,
                  "silent_reason":_reason}
        _thought["gate"]=emit_gate(
            _thought,
            recent_texts=[m["text"]
                          for m in self._recent_meta[-120:]],
            recent_chains=self.recent_chains[-40:])
        if _txt:
            self._remember_thought(_thought)
            self.recent_chains=(
                self.recent_chains+[_chain])[-40:]
        return _thought
    def _gated_surface_tick(self,initial_seeds=(),anchor=(),
                            rotate=None,tries=4,
                            prefer_method=None):
        _failures=[]; _prev=set(); r=None; t={}
        for _attempt in range(max(1,tries)):
            if _attempt==0:
                _seeds=list(initial_seeds or [])
            elif rotate is not None:
                _seeds=list(rotate(_attempt,_failures) or [])
            else:
                _avoid={w for f in _failures
                        for w in f.get("chain") or []}
                _seeds=list(anchor or [])+(
                    self._fresh_seed_material(
                        avoid=_avoid|{str(w).lower()
                                      for w in anchor or []},
                        allow=anchor,
                        limit=max(1,3-len(anchor or []))))
            if _attempt and tuple(_seeds) in _prev:
                # a retry on any earlier seed set is not a
                # regeneration: swap in fresh graph material
                # avoiding every seed word already tried
                _avoid={w for f in _failures
                        for w in f.get("chain") or []}
                _tried={str(w).lower() for s in _prev
                        for w in s}
                _fresh=self._fresh_seed_material(
                    avoid=_avoid|_tried|{str(w).lower()
                                  for w in _seeds},
                    allow=anchor,limit=1)
                if _fresh:
                    _seeds=(_seeds[:-1]+_fresh
                            if _seeds else _fresh)
            _prev.add(tuple(_seeds))
            _prev_prefer=getattr(self,"_surface_prefer",None)
            self._surface_prefer=prefer_method
            try:
                r=self.tick(seed_words=_seeds)
            finally:
                self._surface_prefer=_prev_prefer
            t=r.get("thought") or {}
            _gate=t.get("gate") or {}
            _dup=self._duplicate_of_recent(t.get("text"))
            _anchored_ok=(not anchor or anchor[0] in
                          (t.get("chain") or []))
            # a silent tick is not a surface success on the
            # first attempt: silence usually means that one
            # slate repeated or gate-failed, and fresh seed
            # material may think out loud. One regeneration
            # is spent before silence is accepted (bounded
            # latency); a second silent tick is honest.
            if t.get("text") and not _dup and _anchored_ok and (
                    (_gate.get("ok") and not t.get("silent"))
                    or (t.get("silent") and _attempt>=1)):
                if _failures:
                    t["gate_retries"]=_attempt
                return r
            _reasons=list(_gate.get("reasons") or [])
            if t.get("silent") and not _reasons:
                _reasons.append(
                    "silent: "+str(t.get("silent_reason")
                                   or "no reason recorded"))
            if _dup and "duplicate of recent thought" \
                    not in _reasons:
                _reasons.append("duplicate of recent thought")
            if not _anchored_ok:
                _reasons.append(
                    f"anchor {anchor[0]} absent from chain")
            if not t.get("text"):
                _reasons.append("no thought composed")
            elif not _reasons:
                _reasons.append("gate verdict missing")
            _failures.append(
                {"chain":list(t.get("chain") or []),
                 "text":t.get("text",""),
                 "reasons":_reasons})
        r["thought"]=self._honest_silent(
            t,_failures,need=r.get("need"),anchor=anchor)
        r["thought"]["gate_retries"]=len(_failures)
        r["emitted"]=False
        return r
    def live_tick(self): return self._gated_surface_tick()
    def own_thought(self):
        r=self._gated_surface_tick(); t=r["thought"] or {}
        return {"thought":t.get("text",""),"chain":t.get("chain",[]),
                "sentence_chain":t.get("chain",[]),"score":t.get("score",0),
                "coherence":t.get("coherence",0),"evidence":t.get("evidence"),
                "connection":t.get("connection"),"activity":r["activity"],
                "form":t.get("form"),"method":t.get("method"),
                "silent":bool(t.get("silent")),"gate":t.get("gate"),
                "silent_reason":t.get("silent_reason"),
                "consequence":t.get("consequence"),
                "simulation":t.get("simulation"),
                "person_model":t.get("person_model"),
                "wake_body":r["emitted"] and t.get("score",0)>=.62,
                "feelings":self.feelings.express(
                    {"activity":r["activity"],
                     "focus":(t.get("chain") or [None])[0]})}
    def _bound_scene(self, ledger, seed_words, chain,
                     fragments=(), walls=()):
        """Bound scene state (blueprint section 8, Phase E):
        entities with roles/provenance, relations among
        them, causal steps stepped over stored arrows, and
        drift measured against the seed's own people/place/
        objects. Invented chain words are labelled drift,
        never silently absorbed into the scene. Simulated
        flag is mandatory: a scene is not a memory."""
        ledger = ledger or {}
        roles = ledger.get("roles") or {}
        provenance = ledger.get("provenance") or {}
        frag_words = []
        for f in fragments or []:
            for w in list(f.get("words") or []) + list(
                    f.get("episode_seed_words") or []):
                if w not in frag_words:
                    frag_words.append(w)
        entities = []
        for w in seed_words or []:
            entities.append({
                "name": w, "role": roles.get(w, "object"),
                "provenance": provenance.get(
                    w, "held" if self.store.node(w)
                    else "stated-in-seed"),
                "present_in_chain": w in (chain or [])})
        entity_names = [e["name"] for e in entities]
        relations = []
        try:
            rels = self.store.typed_relations(
                entity_names, limit=30)
        except Exception:
            rels = []
        for r in rels or []:
            a, b = r.get("a"), r.get("b")
            if a in entity_names and b in entity_names:
                relations.append({
                    "a": a, "rel": r.get("rel"), "b": b,
                    "weight": r.get("weight"),
                    "provenance": ("book" if "conceptnet"
                                   in str(r.get("evidence")
                                          or "")
                                   else "stored")})
        # fragment co-occurrence relations: entities that
        # lived in one episode are bound in the scene with
        # that provenance, distinct from typed arrows
        _seen_rel={(r["a"],r["rel"],r["b"]) for r in relations}
        for f in fragments or []:
            _fw=[w for w in list(f.get("words") or [])
                 +list(f.get("episode_seed_words") or [])
                 if w in entity_names]
            for _a in _fw:
                for _b in _fw:
                    if _a<_b and (_a,"co_observed",_b) \
                            not in _seen_rel:
                        _seen_rel.add((_a,"co_observed",_b))
                        relations.append({
                            "a":_a,"rel":"co_observed",
                            "b":_b,"weight":None,
                            "provenance":f.get(
                                "source_kind","lived"),
                            "episode_id":f.get(
                                "episode_id")})
        # causal steps: walk cause/intervention/enables
        # arrows among scene entities, state = which
        # entities are active after each step
        causal_rels = {"cause", "causes", "intervention",
                       "enables", "leads-to", "requires"}
        steps = []
        active = set(entity_names[:1])
        for r in relations:
            if r["rel"] in causal_rels and len(steps) < 4:
                before = sorted(active)
                active.add(r["a"]); active.add(r["b"])
                steps.append({
                    "step": len(steps) + 1, "from": r["a"],
                    "relation": r["rel"], "to": r["b"],
                    "active_before": before,
                    "active_after": sorted(active)})
        seed_set = set(seed_words or [])
        drift_words = [w for w in (chain or [])
                       if w not in seed_set
                       and w not in frag_words
                       and w not in (walls or [])]
        kept = [w for w in seed_set if w in (chain or [])]
        return {
            "simulated": True, "is_memory": False,
            "entities": entities,
            "place": ledger.get("place"),
            "entity": ledger.get("entity"),
            "objects": ledger.get("objects") or [],
            "relations": relations[:12],
            "causal_steps": steps,
            "walls": list(walls or []),
            "seed_fidelity_ledger": {
                "seed_words": list(seed_words or []),
                "kept_in_chain": sorted(kept),
                "dropped": sorted(seed_set - set(chain or [])),
                "provenance": provenance},
            "drift": {
                "drift_words": drift_words,
                "drift_ratio": round(
                    len(drift_words)
                    / max(1, len(chain or [])), 3),
                "labelled": True}}

    def imagine(self,seed=None,horizon_days=None,deadline_s=2.5):
        # An explicit seed anchors the simulation: it heads
        # the candidate pool's anchored filter, the imagine
        # candidate's fragment choice, and every gate retry;
        # a thought whose chain drops it is a failed attempt,
        # never a returned scene. Without a seed, imagination
        # seeds rotate by recent use so anchoring every call
        # to imagine/dream/wonder does not rebuild one chain.
        # Seed fidelity (round 20): the anchor is the seed's
        # CONTENT words, never its first token -- live defect
        # 2026-12-27 anchored imagine on "a"/"an" and the chain
        # drifted to television/refills with zero seed scene.
        # Constructive simulation must keep the seed's scene
        # constraints present (Schacter & Addis 2007; Hassabis
        # & Maguire scene construction): up to four content
        # words head the pool, first is the gate anchor.
        _seed=None; _seed_words=[]; _seed_words_all=[]
        _ledger=None; _walls=[]; _wall_clauses=[]
        _dropped=[]
        if seed:
            from predict import STOP as _STOP
            _raw=str(seed).lower()
            def _content(text):
                return [w for w in re.findall(
                            r"[a-z]+", text)
                        if w not in _STOP and len(w)>2
                        and w not in NON_ENGLISH_TOKENS]
            # Wall clauses first (round 39): a constraint is
            # a clause, not one word. "never <verb phrase>"
            # and "only when <condition>" previously kept a
            # stray verb and discarded the condition that
            # makes the wall a constraint, so scenes could
            # violate it while wall_violations stayed empty.
            # Each clause keeps span, head and condition;
            # violation checks run against the condition.
            _wall_spans=[]
            for _m in re.finditer(
                    r"\bonly\s+(when|if)\s+([^,;.]+)", _raw):
                _span=_m.group(0).strip()
                _cond=_m.group(2).strip()
                _wall_clauses.append({
                    "kind":"only-"+_m.group(1), "span":_span,
                    "head":(_content(_cond) or [None])[0],
                    "condition":_cond,
                    "condition_words":_content(_cond),
                    "span_words":_content(_span)})
                _wall_spans.append((_m.start(), _m.end()))
            for _m in re.finditer(
                    r"\bonly\s+(for|with|in|at|near|beside)"
                    r"\s+([^,;.]+)", _raw):
                if any(a<=_m.start()<b
                       for a,b in _wall_spans):
                    continue
                _span=_m.group(0).strip()
                _cm=re.search(
                    r"\b(who|that|when)\s+(.+)$",
                    _m.group(2))
                _cond=_cm.group(2).strip() if _cm else None
                _head_phrase=(_m.group(2)[:_cm.start()]
                              if _cm else _m.group(2))
                _wall_clauses.append({
                    "kind":"only", "span":_span,
                    "head":(_content(_head_phrase)
                            or [None])[0],
                    "condition":_cond,
                    "condition_words":_content(_cond or ""),
                    "span_words":_content(_span)})
                _wall_spans.append((_m.start(), _m.end()))
            for _m in re.finditer(
                    r"\b(without|never|no)\s+([^,;.]+)",
                    _raw):
                if any(a<=_m.start()<b
                       for a,b in _wall_spans):
                    continue
                _phrase=_m.group(2).strip()
                # a following only-clause is its own wall
                _phrase=re.split(r"\bonly\b", _phrase)[0]
                _span=(_m.group(1)+" "+_phrase).strip()
                _cm=re.search(
                    r"\b(who|that|when)\s+(.+)$", _phrase)
                _cond=_cm.group(2).strip() if _cm else None
                _head_phrase=(_phrase[:_cm.start()]
                              if _cm else _phrase)
                _hw=_content(_head_phrase)
                _wall_clauses.append({
                    "kind":_m.group(1), "span":_span,
                    # noun-phrase walls head on their noun
                    # (last content word); verb-phrase
                    # "never ..." heads on its verb
                    "head":((_hw[0] if _m.group(1)=="never"
                             else _hw[-1]) if _hw else None),
                    "condition":_cond,
                    "condition_words":_content(_cond or ""),
                    "span_words":_content(_span)})
                _wall_spans.append((_m.start(), _m.end()))
            _walls=[c["head"] for c in _wall_clauses
                    if c["head"]
                    and c["kind"] in ("without","no","never")]
            _wall_words=set()
            for _c in _wall_clauses:
                _wall_words|=set(_c["span_words"])
            _toks=re.findall(r"[a-z]+",_raw)
            for _w in _toks:
                if (_w not in _STOP and len(_w)>2
                        and _w not in NON_ENGLISH_TOKENS
                        and _w not in _seed_words_all
                        and _w not in _wall_words):
                    _seed_words_all.append(_w)
            _seed=_seed_words_all[0] if _seed_words_all else None
        if _seed_words_all:
            # Role-chosen anchors (round 39, Hassabis scene
            # construction): entity + place + objects in
            # seed order, cap 6 -- never first-4 truncation,
            # which structurally dropped a place/entity at
            # content position 5+. The fidelity denominator
            # stays every content word outside wall spans;
            # dropped words are named. Provenance per
            # anchor: held in graph, or stated-in-seed
            # (source monitoring: stated material is staged,
            # never claimed as lived memory).
            _time_words={"morning","evening","night","dawn",
                         "dusk","midnight","tomorrow","winter",
                         "summer","monsoon","future","past"}
            _raw=str(seed).lower()
            _prep_place=set()
            for _m in re.finditer(
                    r"\b(?:in|at|near|inside|beside|under|"
                    r"behind|across)\s+(?:a\s+|an\s+|the\s+)?"
                    r"([a-z]{3,})(?:\s+([a-z]{3,}))?", _raw):
                # the noun head of the place phrase is its
                # last content word before a wall/comma
                _cand=[w for w in _m.groups()
                       if w and w in _seed_words_all]
                if _cand:
                    _prep_place.add(_cand[-1])
            _place=_entity=None; _objects=[]; _roles={}
            for _w in _seed_words_all:
                _field=(self.store.node(_w) or {}).get(
                    "field","general")
                if _w in _time_words:
                    _roles[_w]="time"
                elif _place is None and (
                        _field in ("place","location","world")
                        or _w in _prep_place):
                    _place=_w; _roles[_w]="place"
                elif _entity is None and _field in (
                        "person","people","human","social"):
                    _entity=_w; _roles[_w]="entity"
                else:
                    _objects.append(_w)
                    _roles[_w]="object"
            if _entity is None and _objects:
                # an unheld first content word before an
                # -ing action reads as the scene's actor
                _first=_seed_words_all[0]
                _second=(_seed_words_all[1]
                         if len(_seed_words_all)>1 else "")
                if (_first in _objects
                        and _second.endswith("ing")):
                    _entity=_first
                    _objects.remove(_first)
                    _roles[_first]="entity"
            _time_w=next((w for w in _seed_words_all
                          if w in _time_words), None)
            _anchors=[]
            for _w in ([_entity,_place]
                       +[w for w in _objects]
                       +[_time_w]):
                if _w and _w not in _anchors:
                    _anchors.append(_w)
            _seed_words=_anchors[:6]
            _dropped=[w for w in _seed_words_all
                      if w not in _seed_words]
            _ledger={"place":_place,"entity":_entity,
                     "objects":[w for w in _objects
                                if w in _seed_words],
                     "goal":None,
                     "time":_time_w or horizon_days,
                     "walls":_walls,
                     "wall_clauses":_wall_clauses,
                     "roles":_roles,
                     "provenance":{
                         w:("held" if self.store.node(w)
                            else "stated-in-seed")
                         for w in _seed_words},
                     "seed_words":list(_seed_words_all),
                     "seed_words_used":list(_seed_words),
                     "dropped_seed":list(_dropped)}
            # stated-in-seed relations: when no stored arrow
            # binds the scene, the seed's own spatial/action
            # relations bind its entities -- labelled
            # stated-in-seed, never lived binding. Spatial:
            # "<a> in/at/beside/under/behind/near <b>".
            # Action: "<a> <verb-ing/verb> ... <b>" within a
            # clause, both ends seed content words.
            _seed_rels=[]
            _raw2=str(seed).lower()
            for _m in re.finditer(
                    r"([a-z]{3,})\s+(?:is\s+|are\s+)?"
                    r"(in|at|beside|under|behind|near|inside|"
                    r"across|over|on)\s+(?:a\s+|an\s+|"
                    r"the\s+)?(?:[a-z]+\s+)?([a-z]{3,})",
                    _raw2):
                _a,_rel,_b=_m.groups()
                if _a in _seed_words_all and \
                        _b in _seed_words_all and _a!=_b:
                    _seed_rels.append({"a":_a,"rel":_rel,
                        "b":_b,"source":"stated-in-seed"})
            for _clause in re.split(r"[.;,]",_raw2):
                _toks=[w for w in re.findall(
                    r"[a-z]+",_clause)]
                _ents=[w for w in _toks
                       if w in _seed_words_all]
                _verbs=[w for w in _toks
                        if w.endswith("ing") and
                        w not in _seed_words_all]
                if len(_ents)>=2 and _verbs:
                    _seed_rels.append({
                        "a":_ents[0],"rel":_verbs[0],
                        "b":_ents[1],
                        "source":"stated-in-seed"})
            # co-presence in one clause is a weak stated
            # relation only when nothing stronger parsed
            if not _seed_rels and len(_seed_words)>=2:
                for _x,_y in zip(_seed_words,
                                 _seed_words[1:]):
                    _seed_rels.append({"a":_x,
                        "rel":"with","b":_y,
                        "source":"stated-in-seed"})
            _seen=set(); _uniq=[]
            for _r in _seed_rels:
                _k=(_r["a"],_r["rel"],_r["b"])
                if _k not in _seen:
                    _seen.add(_k); _uniq.append(_r)
            _ledger["seed_relations"]=_uniq[:8]
        _t0=time.time()
        _deadline_s=float(deadline_s or 2.5)
        def _fidelity(chain,text="",fragments=None,
                      inserted=()):
            """Honest fidelity decomposition (round 30).

            Presence is not binding: a seed word counts
            bound only inside a lived fragment (book
            scaffold and graph edges are reported apart,
            round 49), and words the schematic
            path inserted into the chain are external
            details (Levine/Addis internal vs external),
            never bound. Coherence is bound adjacent pairs
            (Hassabis spatial coherence), not word count.
            Schematic-only scenes cap at 0.45; the old
            formula inserted every seed word then scored
            presence, reporting 1.0 tautologically."""
            if not _seed_words_all:
                return None
            _frags=fragments or []
            # Provenance-split binding (round 49, F1):
            # book scaffold and graph edges were counted
            # as lived binding, so fidelity could max out
            # with zero lived material. Bound now means
            # inside a LIVED fragment only; book material
            # is scaffold coverage, edge-only seed words
            # are held beside the scene, inserted seed
            # words are staged. Semantic scaffold supports
            # a novel scene (Irish & Piguet 2013) -- the
            # defect was counting it as lived binding.
            _lived_words=[]; _book_words=[]
            _frag_words=[]
            for _f in _frags:
                _kind=_f.get("source_kind","lived")
                _target=(_lived_words if _kind=="lived"
                         else _book_words)
                for _w in list(_f.get("words") or [])+list(
                        _f.get("episode_seed_words") or []):
                    if _w not in _target:
                        _target.append(_w)
                    if _w not in _frag_words:
                        _frag_words.append(_w)
            _lived_set=set(_lived_words)
            _book_set=set(_book_words)
            def _edged(_x,_y):
                try:
                    return bool(
                        self.store.edge_weight(_x,_y)
                        or self.store.edge_weight(_y,_x))
                except Exception:
                    return False
            _present=[w for w in _seed_words_all
                      if w in chain]
            _bound=[w for w in _present
                    if w in _lived_set]
            _scaffold=[w for w in _present
                       if w not in _bound
                       and w in _book_set]
            _edge_only=[w for w in _present
                        if w not in _bound
                        and w not in _scaffold
                        and any(_edged(w,_o)
                                for _o in chain
                                if _o!=w)]
            _staged=[w for w in _present
                     if w in inserted
                     and w not in _bound
                     and w not in _scaffold
                     and w not in _edge_only]
            _pairs=list(zip(chain,chain[1:]))
            _bound_pairs=sum(1 for _x,_y in _pairs
                             if _edged(_x,_y)
                             or (_x in _lived_set
                                 and _y in _lived_set))
            _coherence=round(_bound_pairs/max(1,len(_pairs)),4) \
                if _pairs else 0.0
            _internal=len(set(_bound)|{
                w for w in _lived_words
                if w not in _walls})
            _external=len([w for w in chain
                           if w not in _lived_set
                           and (w in _book_set
                                or w in inserted
                                or (w not in _seed_words_all
                                    and not any(
                                        _edged(w,_a)
                                        for _a in
                                        _seed_words)))])
            _detail=round(_internal/max(
                1,_internal+_external),4)
            _bound_cov=round(
                len(_bound)/len(_seed_words_all),4)
            _scaffold_cov=round(
                len(_scaffold)/len(_seed_words_all),4)
            _violations=[w for w in _walls if w in chain]
            # Wall clauses (round 39): violation is checked
            # against the clause, not one word -- material
            # using a conditional wall's head without its
            # stated condition present violates it even
            # when every prohibitive word is absent.
            _frag_set=set(_frag_words)
            _wall_report=[]
            for _c in _wall_clauses:
                _head=_c.get("head")
                _cond=set(_c.get("condition_words") or [])
                _viol=False
                if _c.get("kind") in ("without","no","never"):
                    _viol=bool(
                        _head and (_head in chain
                                   or _head in _frag_set)
                        or set(_c.get("span_words") or [])
                        & _frag_set)
                elif _c.get("condition"):
                    _viol=bool(
                        _head and _head in _frag_set
                        and not (_frag_set & _cond))
                if _viol and _head not in _violations:
                    _violations.append(_head)
                _wall_report.append({
                    "kind":_c.get("kind"),
                    "span":_c.get("span"),
                    "head":_head,
                    "condition":_c.get("condition"),
                    "respected":not _viol})
            _ceiling=0.95
            if not any(_f.get("source_kind","lived")
                       =="lived" for _f in _frags):
                _ceiling=min(_ceiling,0.45)
            if _bound_cov<0.5:
                _ceiling=min(_ceiling,0.65)
            if _violations:
                _ceiling=min(_ceiling,0.35)
            _composite=round(min(_ceiling,
                0.4*_bound_cov+0.3*_detail
                +0.3*_coherence),4)
            _dims=[]
            if _ledger and _ledger["place"] in _bound:
                _dims.append("space")
            if _ledger and _ledger["entity"] in _bound:
                _dims.append("entity")
            _time_words={"morning","evening","night","dawn",
                         "dusk","midnight","tomorrow",
                         "winter","summer","monsoon",
                         "future","past"}
            if any(w in _bound or w in _lived_set
                   for w in _time_words):
                _dims.append("time")
            if _lived_words and len(_bound)>=2:
                _dims.append("causation")
            _unbound=[w for w in _seed_words_all
                      if w not in _bound]
            _roles_map=(_ledger or {}).get("roles") or {}
            _roles_bound=sorted({
                ("object:"+w if _roles_map.get(w)=="object"
                 else _roles_map[w])
                for w in _bound if w in _roles_map})
            _seed_rels=(_ledger or {}).get(
                "seed_relations") or []
            _seed_bound=[w for w in _present if any(
                w in (_r["a"],_r["b"]) for _r in _seed_rels)]
            return {"seed_coverage":round(
                        len(_present)/len(_seed_words_all),4),
                    "bound_coverage":_bound_cov,
                    "seed_bound":_seed_bound,
                    "seed_bound_coverage":round(
                        len(_seed_bound)/
                        len(_seed_words_all),4),
                    "seed_relations":_seed_rels,
                    "bound_lived":list(_bound),
                    "lived_coverage":_bound_cov,
                    "scaffold_book":list(_scaffold),
                    "scaffold_coverage":_scaffold_cov,
                    "staged_seed":list(_staged),
                    "edge_only":list(_edge_only),
                    "held_beside":list(_edge_only),
                    "detail_ratio":_detail,
                    "coherence":_coherence,
                    "internal_details":_internal,
                    "external_details":_external,
                    "inserted_seed":list(inserted),
                    "dropped_seed":list(_dropped),
                    "seed_fidelity":_composite,
                    "ceiling":_ceiling,
                    "internal_boundaries":
                        len(_pairs)-_bound_pairs,
                    "continuity_dims":_dims,
                    "unbound_seed":_unbound,
                    "wall_violations":_violations,
                    "wall_clauses":_wall_report,
                    "roles_bound":_roles_bound,
                    "internal_detail_count":len([
                        w for w in _lived_words
                        if w not in _seed_words_all]),
                    "broken_dimension":(
                        "space" if _ledger
                        and _ledger["place"]
                        and _ledger["place"] in _unbound
                        else "entity" if _ledger
                        and _ledger["entity"]
                        and _ledger["entity"] in _unbound
                        else None)}
        def _sim_gate(frags,fid,text):
            """simulation_present honesty gate (round 39):
            recombined simulation is claimed only with >=2
            lived fragments from distinct episodes, bound
            coverage >0, >=2 ledger roles bound, and a
            fragment internal word actually in the emitted
            text. Otherwise it is a scene, with the missing
            piece named (flag overclaim was the defect)."""
            _lived=[f for f in frags
                    if f.get("source_kind","lived")=="lived"]
            # distinct means distinct material: near-
            # duplicate gist/word-set fragments from
            # different ids are one fragment restaged
            _distinct=[]
            for _f in _lived:
                _ws=set(_f.get("words") or [])|set(
                    _f.get("episode_seed_words") or [])
                _g=" ".join(str(
                    _f.get("gist") or "").lower().split())
                _dup=False
                for _o in _distinct:
                    _ow=set(_o.get("words") or [])|set(
                        _o.get("episode_seed_words") or [])
                    _og=" ".join(str(
                        _o.get("gist") or "").lower().split())
                    if ((_ws and _ow and len(_ws&_ow)
                         /max(1,len(_ws|_ow))>=0.8)
                            or (_g and _g==_og)):
                        _dup=True; break
                if not _dup:
                    _distinct.append(_f)
            _ids={f.get("episode_id") for f in _distinct
                  if f.get("episode_id") is not None}
            _internal=[w for f in _lived
                       for w in (f.get("internal_words")
                                 or [x for x in
                                     f.get("words") or []
                                     if x not in _seed_words])]
            _low=text.lower()
            _missing=[]
            if len(_distinct)<2 or len(_ids)<2:
                _missing.append(
                    "fewer than two lived fragments from "
                    "distinct episodes")
            if not fid or not fid.get("bound_coverage"):
                _missing.append("no seed element bound by "
                                "lived material")
            if len((fid or {}).get("roles_bound") or [])<2:
                _missing.append(
                    "fewer than two seed roles bound")
            # frame requirement (round 49, Hassabis scene
            # construction): the stated spatial frame is
            # the binding act; objects bound in no stated
            # place is the fragmented signature, not a
            # simulation. Place first, else entity.
            _bound_lived=set(
                (fid or {}).get("bound_lived") or [])
            if _ledger and _ledger.get("place"):
                if _ledger["place"] not in _bound_lived:
                    _missing.append(
                        "stated place not bound by "
                        "lived material")
            elif _ledger and _ledger.get("entity"):
                if _ledger["entity"] not in _bound_lived:
                    _missing.append(
                        "stated entity not bound by "
                        "lived material")
            if not any(w in _low for w in _internal):
                _missing.append(
                    "no fragment internal detail in the "
                    "scene text")
            return (not _missing), "; ".join(_missing)
        def _schematic(cand,reason,bound=False):
            # Fast schematic return: semantic-scaffold scene
            # from the seed ledger + held neighbours, honestly
            # labelled not lived (Schacter & Addis 2007:
            # semantic knowledge contributes to simulation).
            # Silence after seconds was the defect; claiming
            # lived detail would be worse. Round 39: stated
            # seed elements are staged in role order, wall
            # clauses quoted, bound fragments verbalised
            # from their own episode evidence, unbound
            # elements named -- wording from seed/episode
            # facts, no invented detail.
            _sim=dict(cand.get("simulation") or {})
            _frags=_sim.get("fragments") or []
            _frag_words=[]
            for _f in _frags:
                for _w in _f.get("words") or []:
                    if _w not in _frag_words:
                        _frag_words.append(_w)
            _chain=[w for w in (cand.get("chain") or [])
                    if w not in _walls]
            _inserted=[]
            _role_order=[]
            if _ledger:
                _role_order=[w for w in (
                    [_ledger.get("place"),
                     _ledger.get("entity")]
                    + list(_ledger.get("objects") or [])
                    + ([_ledger.get("time")]
                       if isinstance(_ledger.get("time"),str)
                       else [])) if w]
            for _w in _role_order or _seed_words:
                if _w not in _chain and _w not in _walls:
                    _chain.append(_w); _inserted.append(_w)
            if len(_chain)>7:
                # trim protects fragment internal words and
                # staged seed anchors before held neighbours
                _protected=[w for w in _chain
                            if w in _frag_words
                            or w in _seed_words]
                _rest=[w for w in _chain
                       if w not in _protected]
                _chain=(_protected+_rest)[:7]
            _inserted=[w for w in _inserted if w in _chain]
            _fid=_fidelity(_chain,fragments=_frags,
                           inserted=_inserted)
            _lived_bound=bool(bound and _fid
                              and _fid.get("bound_coverage")
                              and any(
                                  _f.get("source_kind",
                                         "lived")=="lived"
                                  for _f in _frags))
            _sim.update({"label":"simulated","lived":False,
                         "schematic":not _lived_bound,
                         "seed_ledger":_ledger,
                         "fidelity":_fid})
            _sim.setdefault("fragments",[])
            _parts=[]
            _held=[w for w in _chain
                   if w not in _seed_words
                   and w not in _frag_words]
            _scene=", ".join(_role_order or _seed_words)
            _parts.append(
                ("Simulated scene, recombined from lived "
                 "fragments, not a memory: " if bound else
                 "Schematic scene, not a lived memory: ")
                +_scene+".")
            _stated=[w for w in _seed_words
                     if (_ledger or {}).get(
                         "provenance",{}).get(w)
                     =="stated-in-seed"]
            if _stated:
                _parts.append(
                    "Stated in the seed, not held in my "
                    "graph: "+", ".join(_stated)+".")
            _srels=(_ledger or {}).get(
                "seed_relations") or []
            if _srels and not _lived_bound:
                _parts.append(
                    "Seed-stated relations binding the "
                    "scene (not lived memory): "+
                    "; ".join(f"{_r['a']} {_r['rel']} "
                              f"{_r['b']}"
                              for _r in _srels[:4])+".")
            for _c in _wall_clauses:
                _parts.append(
                    "Constraint kept: "+_c["span"]+".")
            # verbalise fragments from episode evidence:
            # place-setting fragment first, then the rest;
            # each fragment's own gist window, labelled by
            # the seed element it supplies and its source
            _ordered=sorted(
                _frags,
                key=lambda f: 0 if "place" in (
                    f.get("roles_bound") or []) else 1)
            for _f in _ordered:
                _atom=_f.get("atom") or _f.get("gist") or ""
                if not _atom:
                    continue
                _kind=_f.get("source_kind","lived")
                _supplies=", ".join(
                    _f.get("roles_bound") or []) or "material"
                _label=("read scaffold, not lived"
                        if _kind=="book" else _kind)
                _parts.append(
                    "Fragment ("+_label+", supplies "
                    +_supplies+"): "+_atom+".")
            _branch=(_sim.get("counterfactual") or {})
            if bound and _branch.get("word"):
                _parts.append(
                    "Counterfactual branch beside "
                    +str(_branch.get("from"))+": "
                    +str(_branch["word"])
                    +", in neither fragment episode.")
            if _held:
                _parts.append(
                    "Held beside it in my graph: "
                    +", ".join(_held)+".")
            _unbound=(_fid or {}).get("unbound_seed") or []
            if _unbound:
                _parts.append(
                    "No lived fragment binds: "
                    +", ".join(_unbound)+".")
            _parts.append(reason)
            # chain/text faithfulness: every chain word is
            # named in the emitted text, never carried
            # silently beside it
            _named=set(re.findall(r"[a-z]+",
                                  " ".join(_parts).lower()))
            _missing=[w for w in _chain
                      if not set(re.findall(
                          r"[a-z]+",w.lower())) <= _named]
            if _missing:
                _parts.append(
                    "Also bound into the scene chain: "+
                    ", ".join(_missing)+".")
            _text=" ".join(_parts)
            _sim_ok,_sim_missing=_sim_gate(_frags,_fid,_text)
            if bound and not _sim_ok:
                # header must not claim recombined lived
                # simulation the gate just refused (book
                # scaffold / one-role scene)
                _text=_text.replace(
                    "Simulated scene, recombined from lived "
                    "fragments, not a memory: ",
                    "Scene from seed and fragment material, "
                    "not a lived memory: ",1)
            _sim["simulation_present"]=_sim_ok
            if _sim_missing:
                _sim["simulation_missing"]=_sim_missing
            return {"idea":_text,"thought":_text,
                    "fields":sorted({
                        (self.store.node(w) or {}).get(
                            "field","general") for w in _chain}),
                    "score":(_fid or {}).get(
                        "seed_fidelity",0),
                    "chain":_chain,
                    "sentence_chain":_chain,
                    "coherence":(_fid or {}).get(
                        "coherence",0),
                    "evidence":None,"connection":None,
                    # form stays schematic without lived
                    # binding; seed_bound_coverage in
                    # fidelity_detail carries the stated-in-
                    # seed binding honestly beside it
                    "form":("bound-scene" if _lived_bound
                            else "schematic"),
                    "method":"imagine",
                    "activity":"imagine",
                    "gate":{"ok":True,"reasons":[],
                            "schematic":True},
                    "silent_reason":None,"consequence":None,
                    "seed":_seed,"seed_words":_seed_words,
                    "seed_words_all":_seed_words_all,
                    "dropped_seed":list(_dropped),
                    "seed_drift":False,
                    "simulation_present":_sim_ok,
                    "simulation_missing":_sim_missing or None,
                    "scene_present":True,
                    "construction":{
                        "phase":"construction",
                        "fragments":len(_frags),
                        "schematic":not _lived_bound,
                        "retrieval":_sim.get("retrieval"),
                        "source":("lived-fragments" if any(
                            _f.get("source_kind","lived")
                            =="lived" for _f in _frags)
                                  else "semantic-scaffold")},
                    "seed_fidelity":(_fid or {}).get(
                        "seed_fidelity",0.0),
                    "fidelity_detail":_fid,
                    "simulation":_sim,"person_model":None,
                    "seed_ledger":_ledger,
                    "fidelity":_sim["fidelity"],
                    "scene_state":self._bound_scene(
                        _ledger,_seed_words,_chain,_frags,
                        _walls),
                    "simulated":True,
                    "partial":bool(
                        time.time()-_t0>_deadline_s),
                    "latency":{"budget_s":_deadline_s,
                               "elapsed_ms":round(
                                   (time.time()-_t0)*1000)},
                    "thought_ms":round(
                        (time.time()-_t0)*1000),
                    "feelings":self.feelings.express(
                        {"activity":"imagine",
                         "focus":_chain[0] if _chain else None}),
                    "silent":False}
        def _rotate(_attempt=0,_failures=()):
            if _seed:
                _avoid={w for f in _failures
                        for w in f.get("chain") or []}
                _fresh=self._fresh_seed_material(
                    avoid=_avoid|set(_seed_words),
                    allow=_seed_words,limit=1)
                return _seed_words+_fresh
            _seeds=["imagine","dream","wonder","play","curiosity",
                    "question","learn","remember"]
            _used=[w for c in self.recent_chains[-8:] for w in c]
            _seeds.sort(key=lambda w:_used.count(w))
            if _attempt>=2:
                _avoid={w for f in _failures
                        for w in f.get("chain") or []}
                _fresh=self._fresh_seed_material(
                    avoid=_avoid,limit=1)
                if _fresh:
                    return _seeds[:2]+_fresh
            return _seeds[:3]
        # Construction pre-pass (round 25, Addis, Wong &
        # Schacter 2007): construction precedes elaboration
        # and is the cheap phase. Bind first; if no lived
        # fragment touches the seed, return the labelled
        # schematic at once instead of burning gated ticks
        # to silence. A novel/stated seed stages its ledger
        # as an honest schematic (round 39) instead of
        # returning silence.
        _pre=None
        if _seed_words:
            _prev_horizon0=getattr(self.generator,
                                   "sim_horizon_days",None)
            self.generator.sim_horizon_days=horizon_days
            try:
                _pre=self.generator._imagine_cand(
                    {},"play",list(_seed_words),
                    anchor=_seed,anchor_words=list(_seed_words),
                    seed_ledger=_ledger)
            except Exception:
                _pre=None
            finally:
                self.generator.sim_horizon_days=_prev_horizon0
            if _pre is None:
                # construction returned nothing (e.g. empty
                # graph): stage the ledger itself rather
                # than silence for a content-bearing seed
                return _schematic(
                    {"chain":list(_seed_words),
                     "simulation":{"fragments":[],
                                   "retrieval":"none"}},
                    "No lived fragment binds to this seed; "
                    "the stated elements are staged as a "
                    "schematic scene only.")
            _psim=_pre.get("simulation") or {}
            _pchain=_pre.get("chain") or []
            _frag_seed={w for _f in
                        _psim.get("fragments") or []
                        for w in _f.get(
                            "episode_seed_words") or []}
            if (_psim.get("fragments")
                    and len([w for w in _seed_words
                             if w in _pchain
                             or w in _frag_seed])
                    >= max(1,len(_seed_words)//2)):
                # Construction bound a lived scene: it is
                # the incumbent and returns directly.
                # Elaboration (full tick) repeatedly cost
                # 5-12s live then drifted back to this
                # scene; cutting elaboration must still
                # return the constructed scene (Addis et
                # al. 2007 construction/elaboration split).
                _frag_words=[]
                for _f in _psim.get("fragments") or []:
                    for _w in _f.get("words") or []:
                        if _w not in _frag_words:
                            _frag_words.append(_w)
                _any_lived=any(
                    _f.get("source_kind","lived")=="lived"
                    for _f in _psim.get("fragments") or [])
                return _schematic(
                    _pre,("Fragment material bound into "
                    "the scene: " if _any_lived else
                    "Read scaffold material beside the "
                    "scene, not lived binding: ")
                    +", ".join(_frag_words[:6])+".",
                    bound=True)
            if not _psim.get("fragments"):
                _where=(_ledger or {}).get("place") or _seed
                return _schematic(
                    _pre,"No lived fragment binds to "
                    +str(_where)+"; this scene is built from "
                    "the seed and its held neighbours only.")
            if len(_pchain)>=2:
                # Fragments exist but bind weakly to the
                # seed: return the constructed scene
                # labelled schematic instead of burning a
                # gated tick that live repeatedly drifted
                # back to this same scene after seconds.
                return _schematic(
                    _pre,"Lived fragments touch this seed "
                    "only weakly, so the scene stays "
                    "schematic rather than claiming a bound "
                    "simulation.")
        if time.time()-_t0>_deadline_s:
            # imagine deadline: incumbent schematic returns
            # partial instead of burning a gated tick
            if _pre is not None:
                # chain = staged seed only: the partial
                # scene text names seed elements, so chain
                # words must all appear in the text
                _pre=dict(_pre)
                _pre["chain"]=list(_seed_words)
                _r=_schematic(
                    _pre,"Imagine deadline reached; the "
                    "constructed seed scene is returned "
                    "partial instead of elaborating.")
                _r["partial"]=True
                return _r
            if _seed_words:
                _r=_schematic(
                    {"chain":list(_seed_words),
                     "simulation":{"fragments":[],
                                   "retrieval":"deadline"}},
                    "Imagine deadline reached before "
                    "construction; seed elements staged "
                    "partial.")
                _r["partial"]=True
                return _r
            return {"idea":"","thought":"","chain":[],
                    "silent":True,"partial":True,
                    "simulated":True,
                    "silent_reason":"imagine deadline "
                    "reached before construction",
                    "scene_state":self._bound_scene(
                        _ledger,_seed_words,[],[],_walls),
                    "latency":{"budget_s":_deadline_s,
                               "elapsed_ms":round(
                                   (time.time()-_t0)*1000)},
                    "thought_ms":round(
                        (time.time()-_t0)*1000),
                    "feelings":self.feelings.express(
                        {"activity":"imagine"})}
        _prev_horizon=getattr(self.generator,
                              "sim_horizon_days",None)
        self.generator.sim_horizon_days=horizon_days
        try:
            # Seeded imagine gets two gate attempts, not
            # four: walk-only drift must abstain fast
            # (live 18s empty ideas) instead of burning
            # latency on repeated drifted walks.
            r=self._gated_surface_tick(
                initial_seeds=_rotate(),
                anchor=_seed_words[:2],rotate=_rotate,
                prefer_method="imagine",
                tries=1 if _seed else 4)
        finally:
            self.generator.sim_horizon_days=_prev_horizon
        t=r["thought"] or {}
        chain=t.get("chain",[])
        # Drift gate (round 21): a seeded imagine whose
        # chain lost the seed and built no simulation is a
        # failed attempt, never an emitted scene -- live
        # defect emitted night/moon walk with drift flags
        # computed and ignored.
        _drift=bool(_seed_words) and (
            len([w for w in _seed_words
                 if w in chain
                 or w in (t.get("text") or "").lower()])
            < max(1,len(_seed_words)//2))
        if _seed_words and _drift and not t.get("simulation"):
            if _pre is not None:
                return _schematic(
                    _pre,"The elaborated thought drifted "
                    "from "+", ".join(_seed_words)
                    +", so the constructed seed scene is "
                    "returned instead of the drifted walk.")
            t=dict(t); t["text"]=""; t["silent"]=True
            t["silent_reason"]=(
                "seed scene not held: chain drifted from "
                + ", ".join(_seed_words)
                + " and no simulation fragments formed")
        fields=sorted({(self.store.node(w) or {}).get("field","general") for w in chain})
        _efrags=(t.get("simulation") or {}).get(
            "fragments") or []
        _efid=_fidelity(chain,fragments=_efrags)
        _esim_ok,_esim_missing=_sim_gate(
            _efrags,_efid,t.get("text","")) \
            if _seed_words else (bool(_efrags), "")
        return {"idea":t.get("text",""),"thought":t.get("text",""),
                "fields":fields,"score":t.get("score",0),"chain":chain,
                "sentence_chain":chain,
                "coherence":t.get("coherence",0),"evidence":t.get("evidence"),
                "connection":t.get("connection"),
                "form":t.get("form"),"method":t.get("method"),
                "activity":r["activity"],"gate":t.get("gate"),
                "silent_reason":t.get("silent_reason"),
                "consequence":t.get("consequence"),
                "seed":_seed,"seed_words":_seed_words,
                "seed_words_all":_seed_words_all,
                "dropped_seed":list(_dropped),
                # echoing seed words in prose is not
                # binding; chain membership decides drift
                "seed_drift":bool(_seed_words) and (
                    len([w for w in _seed_words
                         if w in chain])
                    < max(1,len(_seed_words)//2)),
                "simulation_present":_esim_ok,
                "simulation_missing":_esim_missing or None,
                "scene_present":bool(chain),
                "construction":{
                    "phase":"elaboration",
                    "fragments":len(_efrags),
                    "retrieval":(t.get("simulation")
                                 or {}).get("retrieval"),
                    "schematic":not _efrags,
                    "source":("lived-fragments" if _efrags
                              else "semantic-scaffold")},
                "seed_fidelity":((_efid or {}).get(
                    "seed_fidelity")
                    if _seed_words else None),
                "fidelity_detail":_efid,
                "simulation":t.get("simulation"),
                "person_model":t.get("person_model"),
                "seed_ledger":_ledger,
                "fidelity":_efid,
                "scene_state":self._bound_scene(
                    _ledger,_seed_words,chain,_efrags,_walls),
                "simulated":True,
                "partial":bool(time.time()-_t0>_deadline_s),
                "latency":{"budget_s":_deadline_s,
                           "elapsed_ms":round(
                               (time.time()-_t0)*1000)},
                "thought_ms":round((time.time()-_t0)*1000),
                "feelings":self.feelings.express(
                    {"activity":"imagine",
                     "focus":chain[0] if chain else None}),
                "silent":bool(t.get("silent"))}
    def wander(self,seed=None,steps=5):
        # /think surface: feelings composed from the state
        # this tick actually left (activity + chain focus),
        # like own_thought/imagine -- never None/absent.
        # The caller's seed stays the anchor on a gate
        # retry; fresh companion material changes the pool.
        r=self._gated_surface_tick(
            initial_seeds=[seed] if seed else [],
            anchor=[seed] if seed else [])
        t=r["thought"] or {}
        return {"chain":t.get("chain",[]),"thought":t.get("text",""),
                "sentence_chain":t.get("chain",[]),
                "score":t.get("score",0),
                "coherence":t.get("coherence",0),
                "evidence":t.get("evidence"),
                "connection":t.get("connection"),
                "form":t.get("form"),"method":t.get("method"),
                "gate":t.get("gate"),
                "silent_reason":t.get("silent_reason"),
                "consequence":t.get("consequence"),
                "simulation":t.get("simulation"),
                "person_model":t.get("person_model"),
                "activity":r["activity"],
                "feelings":r.get("feelings") or
                    self.feelings.express(
                        {"activity":r["activity"],
                         "focus":(t.get("chain") or [None])[0]}),
                "silent":bool(t.get("silent"))}
    def build_new_link(self):
        r=self._gated_surface_tick(); t=r["thought"] or {}
        return {"thought":t.get("text",""),"connection":t.get("connection"),
                "chain":t.get("chain",[]),
                "sentence_chain":t.get("chain",[]),
                "evidence":t.get("evidence"),
                "form":t.get("form"),"method":t.get("method"),
                "gate":t.get("gate"),
                "silent_reason":t.get("silent_reason"),
                "consequence":t.get("consequence"),
                "feelings":r.get("feelings") or
                    self.feelings.express(
                        {"activity":r["activity"],
                         "focus":(t.get("chain") or [None])[0]}),
                "silent":bool(t.get("silent")),
                "coherence":t.get("coherence",0)}
    def sentence_dive_step(self,drive_words=None,curiosity_words=None):
        _drive=list(drive_words or {})[:4]
        r=self._gated_surface_tick(
            initial_seeds=_drive,anchor=_drive[:1])
        t=r["thought"] or {}
        return {"sentence":t.get("text",""),"chain":t.get("chain",[]),
                "sentence_chain":t.get("chain",[]),
                "coherence":t.get("coherence",0),
                "evidence":t.get("evidence"),
                "connection":t.get("connection"),
                "form":t.get("form"),"method":t.get("method"),
                "gate":t.get("gate"),
                "silent_reason":t.get("silent_reason"),
                "consequence":t.get("consequence"),
                "feelings":r.get("feelings") or
                    self.feelings.express(
                        {"activity":r["activity"],
                         "focus":(t.get("chain") or [None])[0]}),
                "silent":bool(t.get("silent")),
                "focus_word":(t.get("chain") or [None])[-1],"depth":len(t.get("chain",[]))}
    # ---- narrative identity + play/exploration ----
    def life_story(self,limit=200):
        """Life-story surface: chapters, turning points,
        identity claims and contradictions composed only from
        stored lived episodes (generation.compose_life_story).
        Request/ask episodes are excluded inside the composer
        and counted, never narrated as this mind's own life."""
        eps=list(reversed(self.store.recent_episodes(
            max(1,min(int(limit or 200),500)))))
        story=compose_life_story(eps)
        story["play"]={"sessions":len(self.play_log),
                       "novel_nodes_visited":len(
                           self._play_visited),
                       "last":self.play_log[-1]
                              if self.play_log else None}
        return story
    def play_tick(self,steps=8,seed=None):
        """Low-stakes exploration with NO emit pressure: walk
        the real graph preferring novel, rarely-visited and
        predictor-uncertain (confounded) neighbours -- Schulz
        & Bonawitz: exploration follows the quality of the
        evidence, not novelty alone; Bonawitz et al.: a
        directed/instructed path discovers less, so play is
        deliberately undirected. Nothing is emitted, no
        thought or episode is saved; the only writes are node
        visits, the intrinsic play reward, and curiosity gaps
        opened by genuine discoveries."""
        with self.lock:
            steps=max(1,min(int(steps or 8),40))
            start=None
            if seed:
                toks=re.findall(r"[a-z][a-z-]*",
                                str(seed).lower())
                start=next((t for t in toks
                            if self.store.node(t)),None)
            if not start:
                chain=(self.recent_chains[-1]
                       if self.recent_chains else [])
                start=next((w for w in reversed(chain)
                            if self.store.node(w)),None)
            if not start:
                pool=self.store.random_nodes(limit=12)
                start=(min(pool,key=lambda n:(
                    n.get("visits") or 0))["name"]
                    if pool else "curiosity")
            path=[]; novel=[]; discoveries=[]; session=set()
            unc_sum=0.0; current=start; prev=None
            for _ in range(steps):
                node=self.store.node(current) or {}
                is_novel=current not in self._play_visited
                try:
                    unc=float(self.predictor.uncertainty(current))
                except Exception:
                    unc=0.5
                unc_sum+=unc
                self.store.visit(current)
                session.add(current)
                if is_novel:
                    novel.append(current)
                    self._play_visited.add(current)
                step={"node":current,"novel":is_novel,
                      "visits_before":node.get("visits") or 0,
                      "novelty":round(float(
                          node.get("novelty") or 0),4),
                      "uncertainty":round(unc,4),
                      "from":prev}
                path.append(step)
                if (is_novel and prev and len(discoveries)<2
                        and (unc>=0.5
                             or float(node.get("novelty")
                                      or 0)>=0.7)):
                    discoveries.append(step)
                # choose next: novelty + rarity + uncertainty,
                # penalising anything already played with --
                # revisiting the familiar earns nothing and is
                # chosen only when nothing else is reachable.
                cands=[]
                for nb in self.store.neighbours(current,limit=30):
                    name=nb.get("name")
                    if not name or name==current: continue
                    try:
                        u=float(self.predictor.uncertainty(name))
                    except Exception:
                        u=0.5
                    score=(0.45*float(nb.get("novelty") or 0)
                           +0.35/(1.0+(nb.get("visits") or 0))
                           +0.30*u
                           -(0.9 if name in session else 0.0)
                           -(0.45 if name in self._play_visited
                             else 0.0)
                           +self.rng.uniform(0,0.02))
                    cands.append((score,name))
                prev=current
                if cands:
                    current=max(cands)[1]
                else:
                    # dead end: jump, recorded as a jump in the
                    # path (from=None next step), never dressed
                    # up as a link that does not exist
                    pool=[n for n in self.store.random_nodes(
                        limit=12) if n["name"] not in session]
                    if not pool: break
                    current=min(pool,key=lambda n:(
                        n.get("visits") or 0))["name"]
                    prev=None
            # discoveries feed curiosity: an unresolved novel
            # link opens a measured information gap (which
            # lowers seek until sensed evidence closes it)
            opened=[]
            for d in discoveries:
                q=self._open_question(
                    {"text":(f"{d['from']} / {d['node']}: "
                             f"novel in play, predictor "
                             f"uncertainty {d['uncertainty']}, "
                             f"node novelty {d['novelty']}"),
                     "chain":[d["from"],d["node"]],
                     "coherence":round(
                         1.0-d["uncertainty"],4)},
                    [d["node"]])
                opened.append({"chain":q.get("chain"),
                               "info_gain":q.get("info_gain")})
            reward=self.homeo.exploration_reward(
                len(novel)/max(1,len(path)),
                unc_sum/max(1,len(path)))
            self._save_homeo()
            try:
                self._save_json_state(
                    "play_visited",
                    sorted(self._play_visited)[-2000:])
            except Exception:
                pass
            record={"tick":self.tick_count,"steps":len(path),
                    "path":[p["node"] for p in path],
                    "novel_nodes":novel,
                    "novel_count":len(novel),
                    "discoveries":[d["node"]
                                   for d in discoveries],
                    "curiosity_opened":opened,
                    "emitted":False,
                    "intrinsic_reward":reward[
                        "intrinsic_reward"]}
            self.play_log=(self.play_log+[record])[-50:]
            return {**record,"mode":"play","steps_detail":path,
                    "reward":reward,
                    "play_pressure":self.homeo.play_pressure(),
                    "feelings":self.feelings.express(
                        {"activity":"imagine",
                         "focus":path[-1]["node"]
                                 if path else None})}
    # ---- sleep: replay + prune + recombine ----
    def dream(self,now=None,cue_words=None):
        with self.lock:
            if cue_words is None:
                # targeted reactivation cue: what the mind is
                # still trying to resolve when it sleeps
                pending=[q for q in self.open_questions
                         if not q.get("verified")]
                cue_words=[]
                for q in pending[:2]:
                    for w in (q.get("chain") or []):
                        if w not in cue_words:
                            cue_words.append(w)
                cue_words=cue_words[:4]
            r=self.store.consolidate(30,now=now,
                                     cue_words=cue_words)
            # REM recombinations enter the incubation pool as
            # candidates waking thought can test; refractory
            # sleep produces none
            for pair in r.get("rem_recombinations") or []:
                if pair not in self.incubation:
                    self.incubation=(self.incubation
                                     +[list(pair)])[-10:]
            # Phase 2 consolidation: open hypotheses / stale
            # predictions re-evaluated into research
            # questions for the gap queue. Bounded, no
            # ambient collection; failure never breaks sleep.
            try:
                from task_engine import consolidate_phase2
                r["phase2_consolidation"]=consolidate_phase2(
                    self)
            except Exception:
                r["phase2_consolidation"]=None
            r["embeddings"]=self.store.rebuild_embeddings()
            self.homeo.adjust(calm=.3,safety=.05); self._save_homeo()
            return {**r,"feelings":self.feelings.express({"activity":"reflect"})}
    def feedback(self,thought,worked,result="",provenance_id=None,agent=None,
                 deliberate=False,action="",outcome="",prior=True,method="",fact_ids=None,
                 procedure_id=None):
        refusal=self._language_refusal(
            " ".join(x for x in (thought,result,action,outcome) if x))
        if refusal:
            return {"ok":False,"worked":worked,
                    "status":"low_confidence",
                    "language":refusal["language"],
                    "message":refusal["message"],
                    "links_adjusted":0,"relations_adjusted":0,
                    "provenance_id":None,"intervention_edges":[],
                    "facts_adjusted":0,"calibration":None,
                    "method_stats":self.method_stats()}
        words=words_of(thought or "")
        # loss aversion, meta-analytic lambda ~1.5 (Walasek
        # et al. 2024 lambda=1.31; Brown et al. 2024 ~1.96;
        # the old +0.25/-0.15 had lambda<1, gains looming
        # larger than losses -- backwards)
        delta=.18 if worked else -.27
        links_adjusted=0; rels_adjusted=0
        prov=None
        try:
            prov=self.store.get_provenance(provenance_id,agent)
        except Exception:
            pass
        _fb_ev=(f"feedback {'worked' if worked else 'failed'}"
                + (f": {result}" if result else
                   f" on: {str(thought or '')[:120]}"))
        if prov:
            # real learning: exact links/relations that produced candidate
            for a,b in prov.get("links") or []:
                self.store.adjust_link(
                    a,b,delta,evidence=_fb_ev,
                    tick=self.tick_count,reason="feedback")
                links_adjusted+=1
            for r in prov.get("relations") or []:
                self.store.adjust_relation(
                    r["a"],r["rel"],r["b"],delta,
                    evidence=_fb_ev,tick=self.tick_count,
                    reason="feedback")
                rels_adjusted+=1
            words=prov.get("words") or words
        else:
            for a,b in zip(words,words[1:]):
                self.store.adjust_link(
                    a,b,delta,evidence=_fb_ev,
                    tick=self.tick_count,reason="feedback")
                links_adjusted+=1
        # outcome appraised too: success settles safety/calm,
        # failure is a loss+threat, not only blocked rage
        self.homeo.record_outcome(
            self.homeo.top_need(),1.0 if worked else 0.0,
            cue_words=words[:6])
        self.homeo.adjust(seek=.12 if worked else -.06,
                          rage=.1 if worked else -.08,
                          safety=.05 if worked else -.05,
                          calm=.04 if worked else -.04,
                          grief=.03 if worked else -.05)
        self._save_homeo()
        # directed causal edge: only a deliberate action that came
        # before its outcome earns A=>B 'intervention' status
        intervention=[]
        if deliberate and prior and (action or thought) and (outcome or result):
            fn=getattr(self.store,"add_intervention",None)
            if fn:
                try:
                    intervention=fn(action or thought,outcome or result,
                                    worked=worked,deliberate=True,prior=True,
                                    tick=self.tick_count)
                except Exception:
                    intervention=[]
        facts_adjusted=0
        for fid in (fact_ids or [])[:20]:
            try:
                self.store.adjust_fact(int(fid),delta)
                facts_adjusted+=1
            except Exception:
                pass
        if method:
            self._record_method(method,1.0 if worked else 0.0,
                context=self._context_tokens(
                    self.homeo.top_need(),words))
        elif prov and prov.get("candidate"):
            self._record_method(str(prov["candidate"]).split(":")[0]
                                if ":" in str(prov["candidate"]) else "",
                                1.0 if worked else 0.0,
                                context=self._context_tokens(
                                    self.homeo.top_need(),words))
        # Regret / fictive learning (Camille et al. 2004;
        # Lohrenz et al. 2007): on failure, a stored
        # runner-up that nearly won earns fictive credit so
        # the next similar slate re-ranks; a runaway margin
        # earns none (the foregone option was not credibly
        # better), and success earns none (relief is weak
        # evidence). Old provenance without runner_up reads
        # back cleanly and simply skips this.
        _regret=None
        if not worked and prov:
            _ru=(prov.get("features") or {}).get("runner_up") \
                if isinstance(prov.get("features"),dict) else None
            if isinstance(_ru,dict) and _ru.get("kind") \
                    and float(_ru.get("margin",1.0))<0.15:
                _ru_method=str(_ru["kind"]).split(":")[-1]
                self._record_method(
                    _ru_method,0.65,
                    context=self._context_tokens(
                        self.homeo.top_need(),words))
                _ru_links=0
                _ru_words=[w for w in (_ru.get("words") or [])
                           if isinstance(w,str)]
                for _a,_b in zip(_ru_words,_ru_words[1:]):
                    if self.store.adjust_link(
                            _a,_b,0.10,evidence=_fb_ev,
                            tick=self.tick_count,
                            reason="regret"):
                        _ru_links+=1
                _regret={"runner_up":_ru["kind"],
                         "margin":_ru.get("margin"),
                         "fictive_credit":0.65,
                         "links_adjusted":_ru_links}
        # Procedural memory writer: a deliberate act with a
        # reported outcome is a reusable method (or a failure
        # case against it); a method with a repeated success
        # record is promoted at evidence thresholds. Records
        # are structured slots the agent verbalises, and
        # candidate generation reads them back.
        _procedure_written=None
        try:
            if procedure_id is not None:
                _rec=self.store.record_procedure_outcome(
                    int(procedure_id),bool(worked),
                    failure_case=(result or outcome or None))
                _procedure_written=(_rec or {}).get("id") \
                    if isinstance(_rec,dict) else procedure_id
            if deliberate and prior and (action or thought) \
                    and (outcome or result):
                _action_words=words_of(action or thought)
                _outcome_words=words_of(outcome or result)
                _procedure_written=self.store.save_procedure(
                    name=" ".join(_action_words[:4])
                        or method or "deliberate action",
                    preconditions=words[:8],
                    steps=[{"action_words":_action_words,
                            "method":method or None}],
                    expected_results=outcome or result,
                    failure_cases=([] if worked else
                                   [result or outcome]),
                    validation_method=(
                        "agent feedback report "
                        "(deliberate, prior)"),
                    support_ids=([prov["id"]] if prov
                                 else []),
                    success=1 if worked else 0,
                    failure=0 if worked else 1,
                    provenance="feedback",
                    words=list(dict.fromkeys(
                        words+_action_words+_outcome_words)))
            elif method:
                _stats=self.method_stats().get(method) or {}
                if _stats.get("tried") in (3,6,12,24) \
                        and _stats.get("rate",0)>=0.66:
                    _procedure_written=\
                        self.store.save_procedure(
                        name=f"method:{method}",
                        preconditions=sorted(
                            self._context_tokens(
                                self.homeo.top_need(),words)),
                        steps=[{"method":method}],
                        expected_results=(
                            "candidate worked in feedback"),
                        validation_method=(
                            "repeated feedback success "
                            f"({_stats.get('tried')} tried, "
                            f"rate {_stats.get('rate')})"),
                        support_ids=([prov["id"]] if prov
                                     else []),
                        success=int(round(
                            _stats.get("success") or 0)),
                        failure=max(0,int(
                            _stats.get("tried") or 0)-int(
                            round(_stats.get("success")
                                  or 0))),
                        provenance="feedback-method",
                        words=words[:10])
        except Exception:
            _procedure_written=None
        self.store.add_marker(thought or "",words,self.homeo.top_need(),1.0 if worked else -1.0)
        # Work the outcome against the persisted prediction:
        # confidence + features from provenance, scored in the
        # feedback record (Brier contribution), never guessed.
        _calibration=None
        if prov and prov.get("confidence") is not None:
            _conf=float(prov["confidence"])
            _calibration={
                "confidence_at_prediction":_conf,
                "worked":bool(worked),
                "brier_contribution":round(
                    (_conf-(1.0 if worked else 0.0))**2,4),
                "features":prov.get("features")}
            try:
                _calibration["feedback_record_id"]=(
                    self.store.save_feedback_record(
                        agent,thought,worked,prov["id"],_conf,
                        prov.get("features"),result or ""))
            except Exception:
                pass
        # Post-error adjustment: a failed outcome raises
        # metacognitive caution for the next tasks (the
        # task-path monitor lowers its abstention threshold
        # by it and decays it per task); success relaxes it
        # faster than failure raised it, so caution tracks
        # recent error, not lifetime error count.
        try:
            _caution=float(self.store.get_state(
                "metacognitive_caution",0.0) or 0.0)
        except Exception:
            _caution=0.0
        _caution=(min(1.0,_caution+0.35) if not worked
                  else _caution*0.5)
        try:
            self.store.set_state("metacognitive_caution",
                                 round(_caution,4))
        except Exception:
            pass
        self.store.save_thought("feedback",f"{thought} -> {worked}",1 if worked else 0,words)
        self.metrics.append({"tick":self.tick_count,"activity":"feedback",
            "coherence":.5,"groundedness":.5,"novelty":.5,"relational":1,"causal":1,"need":self.homeo.top_need(),
            "surprise":self.last_surprise,"emitted":bool(worked)})
        return {"ok":True,"worked":worked,"links_adjusted":links_adjusted,"relations_adjusted":rels_adjusted,"provenance_id":prov["id"] if prov else None,
                "intervention_edges":intervention,"facts_adjusted":facts_adjusted,
                "calibration":_calibration,
                "metacognitive_caution":round(_caution,4),
                "procedure_written":_procedure_written,
                "loss_ratio":1.5,"regret":_regret,
                "method_stats":self.method_stats()}
    def set_character(self,name):
        if name in CHARACTERS: self.character=name
        return {"character":self.character,**modulation(self.character)}
    def sense_once(self):
        from senses import run_sense
        r=run_sense(self,self._sense_idx); self._sense_idx+=1; return r
    def _public_workspace(self):
        """Workspace view safe for public /status: winner/slots
        and non-memory contributions, but the memory contribution
        is reduced to a count. It used to embed recent episode
        texts and full episode rows (person/source/text) in the
        public payload -- raw memory leaking past the owner gate
        that /episodes enforces."""
        ws=self.workspace.broadcast()
        if not ws: return ws
        contrib={}
        for name,content in (ws.get("contributions") or {}).items():
            if name=="memory" and isinstance(content,dict):
                contrib[name]={
                    "episodes":len(content.get("episodes_full")
                                   or content.get("episodes")
                                   or [])}
            else:
                contrib[name]=content
        return {**ws,"contributions":contrib}
    def status(self):
        from config import BUILD as _BUILD
        return {"name":APP_NAME,"build":_BUILD,"character":self.character,
                "activity":self.activity,"counts":self.store.counts(),
                "words":self.store.counts()["nodes"],
                "feelings":self.feelings.express(),
                "homeostasis":self.homeo.state(),
                "surprise":self.last_surprise,
                "surprise_level":round(self.surprise_level,3),
                "workspace":self._public_workspace(),
                "recent_thoughts":self.store.recent_thoughts(10),
                "predictor":self.predictor.stats(),
                "prediction":getattr(self.predictor,
                                     "last_detail",None),
                "method_stats":self.method_stats(),
                "habit_arbitration":getattr(
                    self,"_last_arbitration",None),
                "cognitive_load":self.homeo.cognitive_load(),
                "metacognition_log":self.metacognition_log[-5:],
                "open_questions":self._rank_open_questions()[:5],
                "curiosity_log":self.curiosity_log[-5:],
                "play":{"sessions":len(self.play_log),
                        "novel_nodes_visited":len(
                            self._play_visited),
                        "pressure":self.homeo.play_pressure(),
                        "last":self.play_log[-1]
                               if self.play_log else None},
                "rules":RULES,"ticks":self.tick_count}
