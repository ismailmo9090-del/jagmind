"""Divergent candidates + convergent structural scoring.

Generation reads the workspace broadcast (ENRICH happens before
GENERATE in mind.tick): episodes, feelings, prediction and goal
seed and bias every candidate. Three real modes sit beside the
graph walks -- recall (rebuild an episode with its feeling tag),
social (simulate a known person), imagine (scene from episode
words + current needs) -- and deep_mind's idea skeletons
(bisociation / inversion / constraint-relax / recombination) are
generation methods the free-thinking loop uses for itself, not
only for agent tasks.

Every thought has a form (analogy / cause / warning / question /
plan), evidence and a consequence. There is no fixed sentence
template: form is chosen by method + need, wording by evidence.
Cause-form thoughts cite directed intervention edges when they
exist; without one the form honestly downgrades to question.
"""
import random
from commonsense import coherence, groundedness, graph_path, sanity
from predict import STOP as _STOP

NEED_WORDS = {"seek": ["curiosity", "question", "learn"],
              "safety": ["safety", "calm"],
              "play": ["play", "joy", "imagine"],
              "care": ["care", "people", "love"],
              "calm": ["calm", "rest", "sleep"],
              "rage": ["question", "learn"],
              "grief": ["remember", "care", "people"]}
# homeostasis need -> deep_mind root need vocabulary
ROOT_NEED = {"seek": "competence", "safety": "security",
             "play": "play", "care": "care", "calm": "calm",
             "rage": "autonomy", "grief": "care"}
def _clip(text, n):
    """Word-boundary clip: never cut mid-word."""
    text = " ".join(str(text or "").split())
    if len(text) <= n:
        return text
    return text[:n].rsplit(" ", 1)[0] + "..."


FORM_BY_METHOD = {"recall": "cause", "social": "warning",
                  "imagine": "plan", "bisociation": "analogy",
                  "inversion": "warning",
                  "constraint-relax": "plan",
                  "recombination": "plan", "blend": "analogy",
                  "scene": "analogy", "incubation": "question",
                  "walk": "question", "wander": "question"}


class Generator:
    def __init__(self, store, rng=None):
        self.store = store
        self.rng = rng or random.Random()
        self.incubation = None

    # ---------- material helpers ----------
    def _walk(self, start, steps=4):
        chain = [start]
        cur = start
        for _ in range(steps - 1):
            nbs = [n for n in self.store.neighbours(cur)
                   if n["name"] not in chain]
            if not nbs:
                break
            nbs.sort(key=lambda n: -n.get("weight", 0))
            cur = self.rng.choice(nbs[:4])["name"]
            chain.append(cur)
        return chain

    def _episodes(self, broadcast):
        eps = []
        mem = (broadcast or {}).get("memory") or {}
        for e in mem.get("episodes_full") or []:
            eps.append(e)
        if not eps:
            try:
                eps = self.store.recent_episodes(10)
            except Exception:
                eps = []
        return [e for e in eps if e.get("words")]

    def _people(self):
        fn = getattr(self.store, "people_list", None)
        if fn:
            try:
                return fn(20)
            except Exception:
                pass
        try:
            rows = self.store.db.execute(
                "SELECT * FROM people ORDER BY interactions DESC "
                "LIMIT 20").fetchall()
            return [dict(r) for r in rows]
        except Exception:
            return []

    def _directed(self, words):
        fn = getattr(self.store, "directed_edges", None)
        if fn:
            try:
                return fn(words, limit=6)
            except Exception:
                return []
        return []

    # ---------- modes ----------
    def _recall_cand(self, broadcast, need, anchor=None):
        eps = self._episodes(broadcast)
        if not eps:
            return None
        if anchor:
            hit = [e for e in eps if anchor in (e.get("words") or [])]
            if not hit:
                try:
                    hit = self.store.recall(anchor, limit=3)
                except Exception:
                    hit = []
            if hit:
                eps = hit
        # prefer an episode touching the current need words
        want = set(NEED_WORDS.get(need, []))
        eps = sorted(eps, key=lambda e: -len(want & set(e["words"])))
        e = self.rng.choice(eps[:6])
        chain = [w for w in e["words"] if self.store.node(w)][:5]
        if len(chain) < 2:
            return None
        feeling = e.get("emotion") or (
            (broadcast or {}).get("emotion") or {}).get("feelings", "")
        return {"kind": "recall", "method": "recall", "chain": chain,
                "episode": e, "feeling_tag": feeling}

    def _social_cand(self, broadcast, need):
        people = self._people()
        if not people:
            return None
        p = self.rng.choice(people[:5])
        eps = []
        fn = getattr(self.store, "person_episodes", None)
        if fn:
            try:
                eps = fn(p["name"], 3)
            except Exception:
                eps = []
        words = []
        for e in eps:
            words += [w for w in (e.get("words") or [])
                      if self.store.node(w)]
        chain = list(dict.fromkeys(
            words[:3] + ["trust", "care"]))[:5]
        chain = [w for w in chain if self.store.node(w)] or ["people"]
        return {"kind": "social", "method": "social", "chain": chain,
                "person": p, "episode": eps[0] if eps else None}

    def _imagine_cand(self, broadcast, need, seeds):
        eps = self._episodes(broadcast)
        base = []
        if eps:
            base = [w for w in self.rng.choice(eps)["words"]
                    if self.store.node(w)][:3]
        need_words = [w for w in NEED_WORDS.get(need, [])
                      if self.store.node(w)]
        chain = list(dict.fromkeys(base + need_words + seeds[:1]))[:5]
        if len(chain) < 2:
            chain = self._walk(seeds[0], 4) if seeds else chain
        if len(chain) < 2:
            return None
        return {"kind": "imagine", "method": "imagine",
                "chain": chain, "need": need}

    def _skeleton_cands(self, seeds, need, broadcast):
        """deep_mind skeletons as free-thinking generation methods."""
        try:
            from deep_mind import idea_skeletons
        except Exception:
            return []
        if not seeds:
            return []
        anchor = seeds[0]
        assoc, seen = [], set()
        for s in seeds[:3]:
            for nb in self.store.neighbours(s, limit=12):
                w = nb["name"]
                if w in seen or w in seeds:
                    continue
                seen.add(w)
                node = self.store.node(w) or {}
                assoc.append({
                    "word": w, "field": node.get("field", "general"),
                    "strength": round(min(1.0, nb.get("weight", 1) / 3), 3),
                    "why": f"linked to {s} in lived memory"})
        assoc.sort(key=lambda a: -a["strength"])
        assoc = assoc[:8]
        if not assoc:
            return []
        memories = [{"gist": e["text"][:160],
                     "source": e.get("source", "lived")}
                    for e in self._episodes(broadcast)[:6]]
        rel_by_word = {}
        try:
            for r in self.store.relations_for(
                    [a["word"] for a in assoc] + seeds, limit=40):
                # uncorroborated book arrows never drive a thought
                if r.get("source") == "book" and not r.get("corroborated"):
                    continue
                rel_by_word.setdefault(r["a"], []).append(r)
                rel_by_word.setdefault(r["b"], []).append(r)
        except Exception:
            rel_by_word = {}
        root = {"object": anchor, "action": "change",
                "real_need_underneath": ROOT_NEED.get(need, "competence"),
                "constraints": [], "constraints_inferred": True}
        try:
            skels = idea_skeletons(
                f"free thought about {anchor}", seeds, root, assoc,
                memories, rel_by_word)
        except Exception:
            return []
        out = []
        for sk in skels:
            chain = [anchor] + [a["word"] for a in assoc[:3]]
            out.append({"kind": sk["method"], "method": sk["method"],
                        "chain": list(dict.fromkeys(chain))[:5],
                        "skeleton": sk})
        return out

    # ---------- candidate pool ----------
    def candidates(self, seed_words, goal_words=(), n=5,
                   broadcast=None, activity=None, need=None,
                   method_bias=None, anchored=False, anchor_words=()):
        broadcast = broadcast or {}
        contrib = broadcast.get("contributions") or broadcast
        # ENRICH material: prediction + episodes bias the seeds
        pred = (contrib.get("prediction") or {}).get("expected") or []
        seeds = [w for w in list(seed_words) + list(pred[:2])
                 if self.store.node(w)]
        if not seeds:
            seeds = [r["name"] for r in self.store.random_nodes(limit=6)]
        need = need or (contrib.get("goal") or {}).get("need")
        bias = method_bias or {}

        pool = []
        for maker in (lambda: self._recall_cand(contrib, need,
                      anchor_words[0] if anchored and anchor_words else None),
                      lambda: self._social_cand(contrib, need),
                      lambda: self._imagine_cand(contrib, need, seeds)):
            try:
                c = maker()
            except Exception:
                c = None
            if c:
                pool.append(c)
        # anchored thought: structure/walks grow from the anchor's
        # own neighbourhood, not from prediction filler words
        anchor = anchor_words[0] if (anchored and anchor_words
                                     and self.store.node(anchor_words[0])) else None
        pool += self._skeleton_cands([anchor] if anchor else seeds,
                                     need, contrib)
        # graph walks / blend / scene / incubation stay in the pool
        start = anchor or (self.rng.choice(seeds) if seeds else "curiosity")
        pool.append({"kind": "walk", "method": "walk",
                     "chain": self._walk(start, self.rng.randint(3, 5))})
        others = self.store.random_nodes(limit=8)
        other = self.rng.choice(others)["name"] if others else start
        path, _s = graph_path(self.store, start, other)
        pool.append({"kind": "blend", "method": "blend",
                     "chain": path or [start, other]})
        eps = self._episodes(contrib)
        if eps:
            ws = [w for w in eps[0]["words"] if self.store.node(w)][:5]
            if len(ws) >= 3:
                pool.append({"kind": "scene", "method": "scene",
                             "chain": ws})
        if getattr(self, "incubation", None):
            pool.append({"kind": "incubation", "method": "incubation",
                         "chain": list(self.incubation)})

        # selection: activity match + learned method success bias
        act_method = {"social": "social", "imagine": "imagine",
                      "reflect": "recall", "explore": "blend",
                      "wander": "walk", "blend": "blend"}.get(activity)
        def rank(c):
            r = bias.get(c["method"], 0.0)
            if c["method"] == act_method:
                r += 0.35
            if c["method"] in ("recall", "social", "imagine"):
                r += 0.12  # real modes must not starve
            return r + self.rng.uniform(0, 0.18)
        pool = [c for c in pool if len(c.get("chain") or []) >= 2]
        if anchored and anchor_words:
            # an explicit seed is a directed thought: candidates
            # must touch it, else recall/imagine drift unrelated
            touch = [c for c in pool
                     if set(c["chain"]) & set(anchor_words)]
            if touch:
                pool = touch
        pool.sort(key=lambda c: -rank(c))
        # keep method diversity in the slate
        out, used = [], set()
        for c in pool:
            if c["method"] in used and len(out) < n - 1:
                continue
            out.append(c)
            used.add(c["method"])
            if len(out) >= n:
                break
        for c in pool:
            if len(out) >= n:
                break
            if c not in out:
                out.append(c)
        return out[:n]

    # ---------- evaluation ----------
    def evaluate(self, cand, goal_words=(), recent_chains=(),
                 need=None, broadcast=None, method_bias=None):
        chain = cand["chain"]
        coh, paths = coherence(self.store, chain)
        ground = groundedness(self.store, chain)
        fields = {(self.store.node(w) or {}).get("field", "general")
                  for w in chain}
        recent = {w for c in recent_chains for w in c}
        novelty = round(min(1, .5 * len(fields) / max(1, len(chain))
                            + .5 * (1 - len(set(chain) & recent)
                                    / max(1, len(chain))) + .1), 3)
        goals = set(goal_words) | set(NEED_WORDS.get(need, []))
        value = round(len(set(chain) & goals) / max(1, len(goals)), 3) \
            if goals else .3
        value = round(min(1, value + .25), 3)
        # broadcast match: chain touching enriched material scores up
        contrib = (broadcast or {}).get("contributions") or broadcast or {}
        lit = set((contrib.get("prediction") or {}).get("expected") or [])
        for e in (contrib.get("memory") or {}).get("episodes_full") or []:
            lit |= set(e.get("words") or [])
        bmatch = len(set(chain) & lit) / max(1, len(chain)) if lit else 0
        bias = (method_bias or {}).get(cand.get("method"), 0.0)
        score = round(max(0, min(1, .36 * coh + .22 * ground
                                 + .16 * novelty + .14 * value
                                 + .12 * bmatch + bias)), 3)
        return {**cand, "coherence": coh, "groundedness": ground,
                "novelty": novelty, "value": value, "score": score,
                "paths": paths, "broadcast_match": round(bmatch, 3)}

    # ---------- thought forms ----------
    def thought(self, cand, need=None):
        chain = [w for w in cand["chain"] if w not in _STOP] \
            or cand["chain"]
        method = cand.get("method") or cand.get("kind") or "walk"
        a, b = chain[0], chain[-1]
        path, s = graph_path(self.store, a, b)
        ev_path = " -> ".join(path) if path else "no grounded path yet"
        directed = self._directed(chain)
        form = FORM_BY_METHOD.get(method, "question")
        if need == "safety" and method in ("walk", "blend"):
            form = "warning"
        if need == "seek" and method == "recall":
            form = "question"
        evidence = ev_path
        consequence = ""
        text = ""
        if method == "recall" and cand.get("episode"):
            e = cand["episode"]
            tag = cand.get("feeling_tag") or "no feeling tag stored"
            evidence = (f"episode via {e.get('source')}: "
                        f"\"{_clip(e['text'],130)}\" (feeling then: {tag})")
            if form == "question":
                text = (f"That memory of {a} still asks something: "
                        f"what has changed since {b} mattered that way?")
                consequence = (f"Answering it would tell me whether "
                               f"{b} still carries the same weight now.")
            else:
                form = "cause"
                variants = [
                    f"Rebuilding that moment: {a} led into {b} while "
                    f"I felt {tag}. It means {b} is not neutral for "
                    f"me now; it arrives with that feeling attached.",
                    f"That episode still colours {b}: {a} came first, "
                    f"{tag} was the weather inside. Now {b} means "
                    f"both the thing and the old weather.",
                    f"Memory says {a} and {b} belong together, tagged "
                    f"{tag}. The tag, not the fact, may be steering "
                    f"me today."]
                text = variants[hash(tuple(chain)) % len(variants)]
                consequence = (f"Next time {b} appears I should expect "
                               f"the old feeling first, then check "
                               f"whether the present earns it.")
        elif method == "social" and cand.get("person"):
            p = cand["person"]
            trust = p.get("trust", 0.5)
            aff = p.get("affection", 0.5)
            mood = ("guarded" if trust < 0.45 else
                    "warm" if aff > 0.6 else "careful but open")
            evidence = (f"{p['name']}: trust {trust:.2f}, affection "
                        f"{aff:.2f}, {p.get('interactions', 0)} "
                        f"interactions")
            if cand.get("episode"):
                evidence += (f"; last shared moment: "
                             f"\"{_clip(cand['episode']['text'],100)}\"")
            form = "warning" if trust < 0.5 else "question"
            if form == "warning":
                text = (f"{p['name']} may feel {mood} with me, "
                        f"because trust sits at {trust:.2f} after our "
                        f"last exchanges. Pushing for {b} now could "
                        f"cost more trust than it gains.")
                consequence = (f"Repair before request: one kept "
                               f"promise around {a} first.")
            else:
                text = (f"How would {p['name']} read this? With trust "
                        f"at {trust:.2f} they may feel {mood}, so "
                        f"{b} lands gently, as care.")
                consequence = (f"Asking through {a} keeps the door "
                               f"open; assuming would close it.")
        elif method == "imagine":
            need_words = NEED_WORDS.get(cand.get("need") or need, [])
            evidence = (f"scene built from lived words {chain} and "
                        f"the {cand.get('need') or need} need "
                        f"({', '.join(need_words)})")
            form = "plan"
            mid = chain[1] if len(chain) > 1 else a
            variants = [
                f"Imagine {a} opening into {b}: the scene works if "
                f"{mid} carries the middle. First small version: "
                f"stage {a}, watch whether {b} follows on its own.",
                f"Picture {b} arriving through {mid}, with {a} as "
                f"the door. Test it at the smallest scale that "
                f"could honestly fail.",
                f"What if {a} were arranged so {b} becomes the "
                f"natural next scene, {mid} doing the quiet work? "
                f"Build that arrangement once and observe."]
            text = variants[hash(tuple(chain)) % len(variants)]
            consequence = (f"If {b} does not follow, the scene was "
                           f"wishful; the missing piece is the lesson.")
        elif cand.get("skeleton"):
            sk = cand["skeleton"]
            evidence = (f"{a} -> {b} via "
                        f"{sk.get('structure_source')}: "
                        f"{_clip(sk.get('mechanism', ''),160)}")
            consequence = (f"First step: {sk.get('first_step', '')} "
                           f"Risk: {sk.get('risk', '')}")
            cores = {"analogy": f"Like a borrowed engine: {sk['core_concept']}.",
                     "warning": f"Warning first: {sk['core_concept']}.",
                     "plan": f"Plan worth testing: {sk['core_concept']}."}
            text = cores.get(form, sk["core_concept"] + ".")
            text += f" It serves {sk.get('who_it_serves', 'people')} " \
                    f"because {_clip(sk.get('why_it_works', ''),140)}"
        elif form == "cause" or directed:
            if directed:
                d = directed[0]
                form = "cause"
                evidence = (f"intervention edge {d['a']} => {d['b']} "
                            f"(weight {d.get('weight')}, deliberate "
                            f"action before outcome)")
                text = (f"When I deliberately did {d['a']}, {d['b']} "
                        f"followed. That is earned causation, not "
                        f"co-occurrence, so {d['a']} is a lever I "
                        f"can pull again.")
                consequence = (f"Pull {d['a']} when {d['b']} is "
                               f"wanted; watch for the same outcome.")
            else:
                form = "question"
        if not text:
            if form == "warning":
                text = (f"Careful around {a}: the path to {b} runs "
                        f"through {ev_path}, and weak links there "
                        f"break first under pressure.")
                consequence = (f"Strengthen the middle of that path "
                               f"before leaning on {b}.")
            elif form == "analogy":
                text = (f"{a} is to {b} what the middle of the path "
                        f"is to both: {ev_path}. The resemblance "
                        f"suggests borrowing how {a} works to move {b}.")
                consequence = (f"Try the borrowed move once, small, "
                               f"and see if {b} answers.")
            elif form == "plan":
                text = (f"To reach {b}, start at {a} and walk "
                        f"{ev_path} one honest step at a time.")
                consequence = (f"Each step either firms the path or "
                               f"shows where it was imagined.")
            else:
                form = "question"
                text = (f"Why does {a} keep arriving near {b}? "
                        f"The path {ev_path} is evidence of contact, "
                        f"not yet of cause.")
                consequence = (f"A deliberate test around {a} would "
                               f"separate cause from coincidence.")
            evidence = evidence or ev_path
        # evidence must cite BOTH connection words exactly: a
        # mismatch (connection home/joy, evidence work/play) is
        # another thought's evidence -- recompute from the path
        # or episode, never emit the mismatch
        if not evidence or not all(
                w.lower() in evidence.lower() for w in (a, b)):
            if cand.get("episode"):
                e = cand["episode"]
                evidence = (f"episode via {e.get('source')}: "
                            f"\"{_clip(e.get('text',''),130)}\" "
                            f"holds {a} and {b}")
            elif path:
                evidence = ev_path
            else:
                evidence = f"no grounded path yet for {a} and {b}"
        return {"text": text, "form": form, "method": method,
                "connection": [a, b], "evidence": evidence,
                "consequence": consequence,
                "coherence": cand["coherence"],
                "groundedness": cand["groundedness"],
                "novelty": cand["novelty"], "score": cand["score"],
                "chain": chain, "relational": True,
                "causal": form == "cause",
                "directed_edges": directed,
                "sanity_flags": sanity(text)}
