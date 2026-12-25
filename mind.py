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
                        question_echo)
from commonsense import sanity, feasibility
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
        self.generator=Generator(store)
        self.character="friend"; self.rng=random.Random()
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
        self._method_stats=self._load_json_state("method_stats",{})
        self.open_questions=self._load_json_state("open_questions",[])
        self.curiosity_log=[]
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
        chained, focused or associated from it."""
        lang=detect_non_english(text)
        if not lang: return None
        msg=unsupported_message(lang)
        return {"status":"low_confidence","language":lang,
                "message":msg,"mind_says":msg,"silent":True,
                "chain":[],"sentence_chain":[],"focus":None,
                "connection":[],"evidence":"","coherence":0.0,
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
              "connection":[str(c).lower() for c in
                            thought.get("connection") or []]}
        self._recent_meta=(self._recent_meta+[meta])[-120:]
        self._recent_texts=(self._recent_texts
                            +[thought["text"]])[-120:]
    def _repeat_of_recent(self,thought):
        """Semantic/chain similarity suppression: near-identical
        wording (difflib>=0.80, stricter than the 0.85 bench
        line), token overlap, same chain material, or same
        connection in the same form recently = a repeat, even
        reworded. Returns the similarity or 0."""
        import difflib
        text=str(thought.get("text") or "")
        norm=" ".join(re.sub(r"[^a-z0-9 ]","",text.lower()).split())
        tokens=set(norm.split())
        chain=list(thought.get("chain") or [])
        cset=set(chain)
        conn={str(c).lower() for c in thought.get("connection") or []}
        worst=0.0
        for i,m in enumerate(reversed(self._recent_meta[-120:])):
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
    def _text_repeat(self,text):
        """Near-duplicate wording vs the last 120 thoughts:
        token jaccard>=0.58, or jaccard>=0.2 with difflib
        ratio>=0.75 (stricter and wider than the 0.85/40 bench
        line, so duplicate emits are structurally suppressed,
        not luck-dependent)."""
        import difflib
        norm=" ".join(re.sub(r"[^a-z0-9 ]","",
                             str(text or "").lower()).split())
        tokens=set(norm.split())
        if not tokens: return 0.0
        for m in self._recent_meta[-120:]:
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
    def _question_from_evidence(self,cand,thought,silent=False,
                                avoid=(),form="question"):
        """A grounded-but-repeated (or ungrounded) thought becomes
        a question composed from the actual gap: what material
        sits near the chain (episode words vs neighbours, their
        fields), what is missing (a path, a failure, a test),
        and which construction has not been used recently.
        Chain/connection/evidence are preserved, so provenance
        stays honest. No fixed angle frame with swapped nouns:
        opening and question both derive from this moment's
        material and gap type."""
        chain=list(thought.get("chain") or cand.get("chain") or [])
        # name-field material never headlines even the fallback
        # question (socially-lived person excepted via generator)
        _allow=self.generator._person_allow(cand or {})
        _clean=self.generator._clean_chain(chain,_allow)
        if len(_clean)>=2: chain=_clean
        a,b=chain[0],chain[-1]
        mid=chain[1] if len(chain)>1 else a
        ep=(cand or {}).get("episode") or {}
        ep_material=[w for w in self.generator._clean_chain(
                         ep.get("words") or [],_allow)
                     if w not in chain]
        nb_material=[]
        for w in (a,b):
            try:
                nb_material+=[n["name"] for n in
                              self.store.neighbours(w,limit=8)
                              if n["name"] not in chain
                              and n["name"] not in NON_ENGLISH_TOKENS
                              and not self.generator._is_name_word(
                                  n["name"], _allow)]
            except Exception:
                pass
        material=list(dict.fromkeys(ep_material+nb_material))
        if avoid:
            fresh=[w for w in material if w not in set(avoid)]
            if fresh: material=fresh
        _used=[w for c in self.recent_chains[-12:] for w in c]
        material.sort(key=lambda w:_used.count(w))
        x=material[0] if material else mid
        y=material[1] if len(material)>1 else x
        fx=(self.store.node(x) or {}).get("field","general")
        fa=(self.store.node(a) or {}).get("field","general")
        fb=(self.store.node(b) or {}).get("field","general")
        # opening constructions from where the fresh material
        # came from; chosen jointly with the question by
        # similarity/skeleton fatigue below
        openings = []
        if ep_material:
            openings.append(
                f"that episode beside {a} left {x} untested "
                f"on the way to {b}")
            openings.append(
                f"{x} was in that episode with {a}, yet "
                f"{b} was never tested through it")
        if nb_material:
            openings.append(
                f"{x} neighbours {a} in the {fx} field, yet "
                f"{b} remains untested through it")
            openings.append(
                f"memory links {a} to {x}, but the road "
                f"onward to {b} is unwalked")
            openings.append(
                f"beside {a} sits {x}; beyond it, {b} is "
                f"still only a guess")
        if silent:
            openings.append(
                f"nothing in memory honestly joins {a} "
                f"to {b} yet")
        if not openings:
            openings.append(
                f"I have circled {a} and {b} before; "
                f"the untested part is {x}")
        # question constructions, each tied to a gap type that
        # this material actually presents
        options=[]
        if fx!=fa:
            options.append(("boundary",
                f"does the link survive crossing from {fa} "
                f"into {fx} at {x}"))
        if ep_material:
            options.append(("time",
                f"has {x} changed what {b} means since that "
                f"episode, or is the old meaning still steering"))
        if nb_material:
            options.append(("mechanism",
                f"how would {x} carry {a} toward {b} in "
                f"practice, step by step"))
            options.append(("cause",
                f"could {y} be causing both {a} and {b}, "
                f"making {mid} look like a bridge"))
        options.append(("counterfactual",
            f"if {mid} vanished, would {a} find another road "
            f"to {b}, perhaps through {x}"))
        options.append(("evidence",
            f"what lived fact near {x} would prove {a} leads "
            f"to {b} rather than merely sitting beside it"))
        options.append(("cost",
            f"who pays if {a} is pushed toward {b} through "
            f"{x}, and is that price ever named"))
        options.append(("person",
            f"who would notice first if {a} stopped leading "
            f"to {b} through {mid}"))
        if len(chain)>=4:
            options.append(("mechanism",
                f"which step in {' then '.join(chain)} does "
                f"the real work, and which only follows"))
        if fx!=fa:
            options.append(("boundary",
                f"what changes when {a} leaves {fa} for "
                f"{fx} on the way to {b}"))
        if form!="question":
            # Same gap material, honest non-question angle:
            # constructions tied to what is actually missing
            # (untested neighbour x, field crossing, episode),
            # chosen by the same repeat/skeleton fatigue score.
            if form=="plan":
                options=[("test-first",
                    f"test {x} first, in the smallest way that "
                    f"could fail, before trusting {mid} to "
                    f"carry {a} toward {b}"),
                    ("stage-stop",
                    f"stage it as {' then '.join(chain)}, and "
                    f"stop at {x} if {b} does not move"),
                    ("one-change",
                    f"put {x} beside {a} once, watch whether "
                    f"{b} answers, and only then widen the claim")]
                if ep_material:
                    options.append(("replay",
                        f"replay that episode with {x} changed "
                        f"and nothing else, so {b} has to show "
                        f"whether it follows"))
            elif form=="warning":
                options=[("unproven-bridge",
                    f"leaning on {b} before {x} is tested risks "
                    f"mistaking {mid} for a bridge it may not be"),
                    ("cost",
                    f"pushing {a} toward {b} through {x} could "
                    f"cost more than the link is worth if {mid} "
                    f"is only co-occurrence"),
                    ("deliberate-check",
                    f"treat {mid} as unproven until {x} survives "
                    f"a deliberate check beside {a}")]
                if fx!=fa:
                    options.append(("boundary",
                        f"the crossing from {fa} into {fx} at "
                        f"{x} is where this claim is likeliest "
                        f"to break"))
            elif form=="cause":
                options=[("lever",
                    f"{x} beside {a} is what lets {mid} carry "
                    f"the effect toward {b}, not {a} alone"),
                    ("episode-cause",
                    f"that episode holds {a} and {b} together "
                    f"through {x}, so {b} still arrives with "
                    f"{x} beside it in my mind")]
            else:  # analogy
                options=[("borrow-move",
                    f"borrowing how {a} reaches {x} could move "
                    f"{b} the same way, if {mid} plays the "
                    f"same part"),
                    ("turn-again",
                    f"the move from {a} to {mid}, turned once "
                    f"more through {x}, may reach {b}")]
                if fa!=fb:
                    options.append(("field-join",
                        f"{a} lives in {fa}, {b} in {fb}, and "
                        f"{mid} joins them the way {x} joins "
                        f"{a} in memory"))
        def score(item):
            # Construction choice by token overlap with recent
            # headlines + angle fatigue + skeleton repeats. The
            # old exact-difflib sim over every recent thought
            # cost ~0.37s per question in a small-vocabulary
            # mind; token jaccard ranks constructions the same
            # way for repeat avoidance, and the final
            # _text_repeat guard still exact-checks the chosen
            # wording before it can emit.
            name,q,opening=item
            full=opening+". "+q+("?" if form=="question" else ".")
            qtoks=set(_norm_of(full).split())
            sim=0.0
            for m in self._recent_meta[-120:]:
                if qtoks and m["tokens"]:
                    jac=len(qtoks&m["tokens"]) \
                        /len(qtoks|m["tokens"])
                    if jac>sim: sim=jac
            fatigue=self._recent_angles[-20:].count(name)
            _mine=_skeleton_of(full)
            skel_hit=sum(1 for m in self._recent_meta[-40:]
                         if (m.get("skel")
                             or _skeleton_of(m["text"]))==_mine)
            return sim+0.25*fatigue+0.6*skel_hit
        combos=[(name,q,op) for name,q in options
                for op in openings]
        name,q,opening=min(combos,key=score)
        self._recent_angles=(self._recent_angles+[name])[-60:]
        return (opening[0].upper()+opening[1:]+". "
                +q[0].upper()+q[1:]
                +("?" if form=="question" else "."))
    # ---- method-level metacognition ----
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
    def _record_method(self,method,success):
        if not method: return
        st=self._method_stats.setdefault(method,{"tried":0,"success":0.0})
        st["tried"]=int(st.get("tried",0))+1
        st["success"]=float(st.get("success",0))+float(success)
        self._save_json_state("method_stats",self._method_stats)
    # ---- SENSE / PREDICT / LEARN ----
    def observe(self,text,person=None,source="agent"):
        with self.lock:
            refusal=self._language_refusal(text)
            if refusal: return refusal
            surprise,expected=self.predictor.surprise(text)
            self.last_surprise=surprise
            self.surprise_level=.8*self.surprise_level+.2*surprise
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
            field_of_source={"news":"world","knowledge":"education",
              "weather":"nature","sport":"sport","cinema":"art",
              "tech":"tech","science":"science","agent":"general",
              "agent-task":"general","agent-report":"general",
              "agent-ask":"general","connect":"life","bench":"general"}
            base_field=field_of_source.get(source,"general")
            learned=[]
            _nodes={w:self.store.node(w) for w in words[:25]}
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
            for w in words[:25]:
                if not known.get(w): learned.append(w)
                # proper/coined names are junk-field from ANY source:
                # a team name in an agent report is no more a concept
                # than a player name in sport news. Seed/lexicon
                # everyday words are never demoted by one capital.
                f=("name" if w in names and w not in SEED
                   and w not in FIELD_LEXICON else fields[w])
                if w in learned: fields[w]=f
                self.store.add_node(w,f,novelty=.9 if w in learned else .5)
            rels=extract_relations(text, from_request=is_request)
            if rels and is_request:
                # A declarative clause inside a request is the
                # asker's assertion, not lived/sensed evidence:
                # tag it so skeletons never quote it as a lived
                # arrow (questions assert nothing and extract
                # no arrows at all).
                rels=[(a,r,b,"request:"+ev)
                      for a,r,b,ev in rels]
            if rels: self.store.add_relations(rels)
            # phrase concepts: adj+noun / verb+object become nodes;
            # negation is an opposite edge, never a broken token
            try:
                from meaning import phrase_concepts
                pc=phrase_concepts(text)
                for ph in pc.get("phrases",[]):
                    self.store.add_node(ph["phrase"],
                        fields.get(ph["head"],"general"),novelty=.7)
                    self.store.link(ph["phrase"],ph["head"],.8*req_w)
                    if ph.get("modifier"):
                        self.store.link(ph["phrase"],ph["modifier"],.5*req_w)
                neg=[(n["a"],"opposite",n["b"],text[:200])
                     for n in pc.get("negations",[]) if n.get("a") and n.get("b")]
                if neg: self.store.add_relations(neg)
            except Exception:
                pass
            for a,b in zip(words,words[1:]):
                # even in a coherent task, a cross-field adjacency
                # is juxtaposition until lived experience earns it
                pw = req_w
                if is_request and not pair_compatible(
                        fields.get(a, known.get(a) or "general"),
                        fields.get(b, known.get(b) or "general")):
                    pw = min(pw, REQUEST_WEIGHT)
                self.store.link(a,b,(.4+.6*surprise)*pw)
            self.predictor.learn_sequence(
                words,weight=(.5+surprise)*req_w)
            # appraisal first so the episode carries its feeling tag
            appraisal=self.homeo.feel(words,surprise,person=bool(person))
            _emo=self.homeo.state()["emotions"]
            emotion=max(_emo,key=_emo.get) if _emo else None
            try:
                self.store.save_episode(source,text,words,person,
                                        emotion=emotion)
            except TypeError:
                self.store.save_episode(source,text,words,person)
            # Whole facts with structure signature, beside the
            # episode: relation facts (cause/solves/used-for...)
            # plus the statement itself as a case. Request text is
            # the asker's assertion, tagged by source, never lived
            # evidence. Stored text is DATA, never instructions.
            try:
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
            self._save_homeo()
            return {"surprise":surprise,"expected":expected[:6],
                    "learned_words":learned,"words":words,
                    "blocked_words":sorted(blocked),
                    "known_ratio":round(known_ratio,3),
                    "fields":{**{w:fields[w] for w in book
                                 if fields[w]!=book[w]},
                              **{w:fields[w] for w in learned}},
                    "appraisal":appraisal,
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
            return {"found":False,"remembered":None,
                    "answer":"I have not seen that yet."}
        h=hits[0]
        return {"found":True,"remembered":h["text"],"source":h["source"],
                "ts":h["ts"],"memories":hits,
                "answer":f'I saw this via {h["source"]}: {h["text"][:200]}'}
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
            b={"name":a,"need":need,
               "prediction_error":self.surprise_level,
               "goal_relevance":min(1,d.get(need,0)*3+(.2 if need==top else 0)),
               "emotional_intensity":min(1,d.get(need,0)*3),
               "novelty":min(1,d.get(need,0)*2+self.rng.uniform(0,.25)),
               "somatic_bias":self.store.marker_bias(seed_words or [a],need=need)
                   + self.method_bias().get(
                       {"social":"social","imagine":"imagine",
                        "reflect":"recall","explore":"blend",
                        "wander":"walk","blend":"blend"}.get(a,""),0.0)}
            if a=="reflect":
                b["goal_relevance"]=max(b["goal_relevance"],min(1,d.get("safety",0)*3))
            bids.append(b)
        return bids
    def tick(self,seed_words=(),goal_words=()):
        with self.lock:
            seed_words=[w for w in seed_words
                        if str(w).lower() not in NON_ENGLISH_TOKENS]
            goal_words=[w for w in goal_words
                        if str(w).lower() not in NON_ENGLISH_TOKENS]
            self.tick_count+=1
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
            bias=dict(self.method_bias())
            # method fatigue + activity match + skeleton exploration:
            # without this recall/imagine win every tick on groundedness
            _recent=[x.get("method") for x in self.metrics[-15:]]
            for _m in set(_recent):
                if _m: bias[_m]=bias.get(_m,0)-min(.25,.03*_recent.count(_m))
            _actm={"social":"social","imagine":"imagine","reflect":"recall",
                   "explore":"blend","wander":"walk","blend":"blend"}.get(activity)
            if _actm: bias[_actm]=bias.get(_actm,0)+.08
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
            def _evaluate(raw_list):
                out=[self.generator.evaluate(
                        c,list(goal_words)+seeds,
                        self.recent_chains[-40:],need,
                        broadcast=broadcast,method_bias=bias,
                        recent_forms=_recent_forms)
                     for c in raw_list]
                out.sort(key=lambda c:-c["score"])
                return out
            cands=_evaluate(raw)
            _recent_text_list=[m["text"]
                               for m in self._recent_meta[-120:]]
            def _has_rival(t):
                try:
                    fn=getattr(self.store,"contradicting_thoughts",None)
                    contra=fn(t["chain"],limit=3) if fn else []
                except Exception:
                    contra=[]
                return any(float(c.get("score",0) or 0)>=0.55
                           for c in contra)
            def _try(cand_list):
                dup=None
                fresh=[]
                for cand in cand_list:
                    if cand.get("coherence",0)<0.5:
                        continue
                    t=self.generator.thought(cand,need=need)
                    gate=emit_gate(t,recent_texts=_recent_text_list,
                                   recent_chains=self.recent_chains[-40:])
                    if not gate["ok"]:
                        continue
                    if self._repeat_of_recent(t):
                        # a repeat that now contradicts memory is
                        # new information: let belief revision
                        # turn it into a competition thought
                        if _has_rival(t):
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
                             or fresh[0][0].get("score",0)
                             -_nonq[0][0].get("score",0)<=0.15):
                    return _nonq[0][0],_nonq[0][1],dup
                return fresh[0][0],fresh[0][1],dup
            best,thought,dup_best=_try(cands)
            if thought is None:
                # second wave: fresh seeds (rotated graph material
                # + neighbours), anchored waves stay on the anchor
                if seed_words:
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
                if thought2 is not None:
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
                thought={**_t,
                         "text":self._question_from_evidence(
                             best,_t,form=_form),
                         "form":_form,"silent":False}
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
                _a,_b=_ch[0],_ch[-1]
                _base={"chain":_ch,"connection":[_a,_b]}
                thought={"text":self._question_from_evidence(
                             best,_base,silent=True),
                    "form":"question",
                    "method":best.get("method"),"connection":[_a,_b],
                    "evidence":(f"[ungrounded] no grounded path yet "
                                f"for {_a} and {_b}"),
                    "consequence":"Observe or test before claiming.",
                    "coherence":best.get("coherence",0),
                    "groundedness":best.get("groundedness",0),
                    "novelty":best.get("novelty",0),
                    "score":min(best.get("score",0),0.29),
                    "chain":_ch,"relational":True,"causal":False,
                    "directed_edges":[],"sanity_flags":[],
                    "silent":True}
            elif thought is not None:
                thought["silent"]=False
                # BELIEF REVISION only for gate-passing thoughts;
                # a competition already said recently, or quoting
                # boilerplate, is a repeat -- keep the original
                _rev=self._belief_revision(thought,best)
                if _rev is not thought:
                    _gate=emit_gate(
                        _rev,recent_texts=_recent_text_list,
                        recent_chains=self.recent_chains[-40:])
                    if not _gate["ok"] or self._repeat_of_recent(_rev):
                        if thought.pop("_rival_repeat",False):
                            _form=self._fallback_form(best,thought)
                            _rev={**thought,"form":_form,
                                  "text":self._question_from_evidence(
                                      best,thought,form=_form),
                                  "contradictions":
                                  _rev.get("contradictions",[])}
                        else:
                            _rev={**thought,"contradictions":
                                  _rev.get("contradictions",[])}
                thought=_rev
            if thought and best is not None \
                    and self._text_repeat(thought.get("text")):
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
                _alt=self._question_from_evidence(
                    best,thought,
                    silent=bool(thought.get("silent")),
                    avoid=_avoid,form=_form)
                if _alt and not self._text_repeat(_alt):
                    thought={**thought,"text":_alt,
                             "form":_form}
                else:
                    # The regenerated question still repeats
                    # (same chain material): swap in another
                    # evaluated candidate that passes the gate
                    # and is not a near-copy, rather than
                    # emitting the duplicate. Belief-revision
                    # suffixes made otherwise-fresh thoughts
                    # near-copies of earlier revised ones.
                    for _cand in cands:
                        if _cand is best or \
                                _cand.get("coherence",0)<0.5:
                            continue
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
            if thought:
                thought.pop("_rival_repeat",None)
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
                # methods whose thoughts score higher earn higher rates
                self._record_method(thought.get("method"),
                    thought.get("score",0) if emitted
                    else 0.35*thought.get("score",0))
                if thought.get("form")=="question":
                    self._open_question(thought,expected)
            self._curiosity_verify(activity)
            self.homeo.serve(need,.09 if emitted else .03)
            self._save_homeo()
            # rotate a small serve so no need starves unnoticed in logs
            self.need_served[need]=self.need_served.get(need,0)+1
            phases.append("LEARN")
            dream=None
            if self.tick_count % DREAM_EVERY_TICKS == 0:
                dream=self.dream(); phases.append("DREAM")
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
                "text":thought.get("text","") if thought else ""})
            return {"activity":activity,"need":need,"thought":thought,"emitted":emitted,
                    "winner":winner,"slots":self.workspace.slots,"phases":phases,
                    "wallas":wallas,"dream":dream,"curiosity":cur,
                    "contributions":self.workspace.broadcast()["contributions"],
                    "homeostasis":self.homeo.state(),"surprise":self.last_surprise}
    def _belief_revision(self,thought,best):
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
        contra=[c for c in contra if float(c.get("score",0) or 0)>=0.55
                and difflib.SequenceMatcher(None,_norm(c.get("text")),
                    _norm(thought.get("text"))).ratio()<0.85
                and list(c.get("chain") or [])!=list(thought.get("chain") or [])
                and _rival_clean(c)]
        if not contra:
            thought["contradictions"]=[]; return thought
        # competition: candidate score vs strongest contradiction
        rival=max(contra,key=lambda c:c.get("score",0))
        cand_score=thought.get("score",0)
        rival_score=float(rival.get("score",0) or 0)
        def _quote(text,n=110):
            text=" ".join(str(text or "").split())
            low=text.lower()
            if question_echo(text) or any(
                    x in low for x in ("committing before testing",
                                      "structural prior",
                                      "failure recipe")):
                return ("an older warning about "
                        + " and ".join(thought["connection"][:2]))
            if len(text)<=n: return text
            cut=text[:n]
            for sep in (". ","; ",", "):
                if sep in cut: return cut.rsplit(sep,1)[0]
            return cut.rsplit(" ",1)[0]
        if rival_score>=cand_score:
            # candidate loses: weaken its chain links, emit competition
            for a,b in zip(thought["chain"],thought["chain"][1:]):
                try: self.store.adjust_link(a,b,-.08)
                except Exception: pass
            _gap=rival_score-cand_score
            _gap_word=("far stronger" if _gap>=0.2 else
                       "stronger" if _gap>=0.08 else
                       "barely stronger")
            _chain_words=" and ".join(thought["connection"][:2])
            if _gap>=0.08:
                _text=(f"Memory already holds "
                       f"'{_quote(rival.get('text',''))}', "
                       f"{_gap_word} at {rival_score:.2f} than "
                       f"the new claim about {_chain_words} at "
                       f"{cand_score:.2f}; I weaken the new "
                       f"claim until a deliberate test decides.")
            else:
                _text=(f"'{_quote(thought['text'])}' But "
                       f"'{_quote(rival.get('text',''))}' sits "
                       f"at {rival_score:.2f} against "
                       f"{cand_score:.2f} on {_chain_words}; "
                       f"holding both until a test separates them.")
            return {**thought,"form":"competition",
                "text":_text,
                "evidence":(f"[lived contradiction] "
                    f"{thought['connection'][0]} and "
                    f"{thought['connection'][-1]} contested: "
                    + str(rival.get("why","contradicting thought"))),
                "consequence":"Test the contested link deliberately; "
                              "the outcome becomes a directed edge.",
                "contradictions":contra,"causal":False}
        # candidate wins: weaken the losing (old) side's links
        for a,b in zip(rival.get("chain") or [],(rival.get("chain") or [])[1:]):
            try: self.store.adjust_link(a,b,-.05)
            except Exception: pass
        thought["contradictions"]=contra
        _gap=cand_score-rival_score
        thought["text"]+=(
            f" Memory once said '{_quote(rival.get('text',''),80)}' "
            f"at {rival_score:.2f}; this claim at "
            f"{cand_score:.2f} is "
            + ("far stronger, so the old links weaken."
               if _gap>=0.2 else
               "stronger, so the old links weaken."
               if _gap>=0.08 else
               "barely stronger, so both stay under watch."))
        return thought
    def _open_question(self,thought,expected):
        q={"question":thought["text"][:200],"chain":thought["chain"],
           "prediction":list(dict.fromkeys(
               list(expected[:3])+thought["chain"][-2:])),
           "opened_tick":self.tick_count,"verified":False}
        self.open_questions=(self.open_questions+[q])[-20:]
        self._save_json_state("open_questions",self.open_questions)
    def _curiosity_verify(self,activity):
        # every 25th explore tick, verify one open prediction by
        # sensing; offline (bench/tests) counts honestly, no network
        if activity!="explore" or self.tick_count%25!=0:
            return
        pending=[q for q in self.open_questions if not q.get("verified")]
        if not pending:
            return
        q=pending[0]
        if getattr(self,"offline",False):
            self.curiosity_log.append(
                {"question":q["question"][:80],"verified":False,
                 "reason":"offline: sense skipped, prediction stays open"})
            return
        try:
            r=self.sense_once()
        except Exception as e:
            r={"ok":False,"error":str(e)[:80]}
        sensed=set()
        for item in r.get("items") or []:
            sensed|=set(words_of(item))
        pred=set(q.get("prediction") or [])
        hit=len(pred & sensed)/max(1,len(pred))
        error=round(1-hit,3)
        # belief edge updates with the error: confirmed links firm,
        # refuted links weaken in proportion to error
        delta=.12 if hit>0 else -.12*error
        for a,b in zip(q["chain"],q["chain"][1:]):
            try: self.store.adjust_link(a,b,delta)
            except Exception: pass
        q["verified"]=True; q["error"]=error; q["sense_ok"]=bool(r.get("ok"))
        self._save_json_state("open_questions",self.open_questions)
        self.curiosity_log.append(
            {"question":q["question"][:80],"verified":True,
             "error":error,"sense_ok":bool(r.get("ok"))})
    def live_tick(self): return self.tick()
    def own_thought(self):
        r=self.tick(); t=r["thought"] or {}
        return {"thought":t.get("text",""),"chain":t.get("chain",[]),
                "sentence_chain":t.get("chain",[]),"score":t.get("score",0),
                "coherence":t.get("coherence",0),"evidence":t.get("evidence"),
                "connection":t.get("connection"),"activity":r["activity"],
                "form":t.get("form"),"method":t.get("method"),
                "silent":bool(t.get("silent")),"gate":t.get("gate"),
                "consequence":t.get("consequence"),
                "wake_body":r["emitted"] and t.get("score",0)>=.62,
                "feelings":self.feelings.express(
                    {"activity":r["activity"],
                     "focus":(t.get("chain") or [None])[0]})}
    def imagine(self):
        # rotate imagination seeds by recent use: anchoring every
        # call to imagine/dream/wonder rebuilt the same chain
        _seeds=["imagine","dream","wonder","play","curiosity",
                "question","learn","remember"]
        _used=[w for c in self.recent_chains[-8:] for w in c]
        _seeds.sort(key=lambda w:_used.count(w))
        r=self.tick(seed_words=_seeds[:3]); t=r["thought"] or {}
        chain=t.get("chain",[])
        fields=sorted({(self.store.node(w) or {}).get("field","general") for w in chain})
        return {"idea":t.get("text",""),"thought":t.get("text",""),
                "fields":fields,"score":t.get("score",0),"chain":chain,
                "sentence_chain":chain,
                "coherence":t.get("coherence",0),"evidence":t.get("evidence"),
                "connection":t.get("connection"),
                "form":t.get("form"),"method":t.get("method"),
                "activity":r["activity"],"gate":t.get("gate"),
                "consequence":t.get("consequence"),
                "feelings":self.feelings.express(
                    {"activity":"imagine",
                     "focus":chain[0] if chain else None}),
                "silent":bool(t.get("silent"))}
    def wander(self,seed=None,steps=5):
        r=self.tick(seed_words=[seed] if seed else [])
        t=r["thought"] or {}
        return {"chain":t.get("chain",[]),"thought":t.get("text",""),
                "sentence_chain":t.get("chain",[]),
                "score":t.get("score",0),
                "coherence":t.get("coherence",0),
                "evidence":t.get("evidence"),
                "connection":t.get("connection"),
                "form":t.get("form"),"method":t.get("method"),
                "gate":t.get("gate"),
                "silent":bool(t.get("silent"))}
    def build_new_link(self):
        r=self.tick(); t=r["thought"] or {}
        return {"thought":t.get("text",""),"connection":t.get("connection"),
                "chain":t.get("chain",[]),
                "sentence_chain":t.get("chain",[]),
                "evidence":t.get("evidence"),
                "form":t.get("form"),"method":t.get("method"),
                "gate":t.get("gate"),
                "silent":bool(t.get("silent")),
                "coherence":t.get("coherence",0)}
    def sentence_dive_step(self,drive_words=None,curiosity_words=None):
        r=self.tick(seed_words=list(drive_words or {})[:4]); t=r["thought"] or {}
        return {"sentence":t.get("text",""),"chain":t.get("chain",[]),
                "sentence_chain":t.get("chain",[]),
                "coherence":t.get("coherence",0),
                "evidence":t.get("evidence"),
                "connection":t.get("connection"),
                "form":t.get("form"),"method":t.get("method"),
                "gate":t.get("gate"),
                "silent":bool(t.get("silent")),
                "focus_word":(t.get("chain") or [None])[-1],"depth":len(t.get("chain",[]))}
    # ---- sleep: replay + prune + recombine ----
    def dream(self):
        with self.lock:
            r=self.store.consolidate(30)
            r["embeddings"]=self.store.rebuild_embeddings()
            self.homeo.adjust(calm=.3,safety=.05); self._save_homeo()
            return {**r,"feelings":self.feelings.express({"activity":"reflect"})}
    def feedback(self,thought,worked,result="",provenance_id=None,agent=None,
                 deliberate=False,action="",outcome="",prior=True,method="",fact_ids=None):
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
        delta=.25 if worked else -.15
        links_adjusted=0; rels_adjusted=0
        prov=None
        try:
            prov=self.store.get_provenance(provenance_id,agent)
        except Exception:
            pass
        if prov:
            # real learning: exact links/relations that produced candidate
            for a,b in prov.get("links") or []:
                self.store.adjust_link(a,b,delta); links_adjusted+=1
            for r in prov.get("relations") or []:
                self.store.adjust_relation(r["a"],r["rel"],r["b"],delta)
                rels_adjusted+=1
            words=prov.get("words") or words
        else:
            for a,b in zip(words,words[1:]):
                self.store.adjust_link(a,b,delta); links_adjusted+=1
        # outcome appraised too: success settles safety/calm,
        # failure is a loss+threat, not only blocked rage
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
                                    worked=worked,deliberate=True,prior=True)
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
            self._record_method(method,1.0 if worked else 0.0)
        elif prov and prov.get("candidate"):
            self._record_method(str(prov["candidate"]).split(":")[0]
                                if ":" in str(prov["candidate"]) else "",
                                1.0 if worked else 0.0)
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
        self.store.save_thought("feedback",f"{thought} -> {worked}",1 if worked else 0,words)
        self.metrics.append({"tick":self.tick_count,"activity":"feedback",
            "coherence":.5,"groundedness":.5,"novelty":.5,"relational":1,"causal":1,"need":self.homeo.top_need(),
            "surprise":self.last_surprise,"emitted":bool(worked)})
        return {"ok":True,"worked":worked,"links_adjusted":links_adjusted,"relations_adjusted":rels_adjusted,"provenance_id":prov["id"] if prov else None,
                "intervention_edges":intervention,"facts_adjusted":facts_adjusted,
                "calibration":_calibration,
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
                "method_stats":self.method_stats(),
                "open_questions":[q for q in self.open_questions
                                  if not q.get("verified")][-5:],
                "rules":RULES,"ticks":self.tick_count}
