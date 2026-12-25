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
import difflib, random, re
from commonsense import coherence, groundedness, graph_path, sanity
from predict import STOP as _STOP

# ---- English-only gate (shared by every surface) ----
# The mind thinks in English only. Non-English input is refused
# BEFORE ingestion with the exact unsupported-language message;
# no non-English token may reach a chain/focus/association.
# Strong markers are Roman-Hindi words with no ordinary English
# use; weak markers (chai is strong by owner ruling; lag/main/
# log are ordinary English) only count in company.
_NON_ENGLISH_STRONG = set(
    "aaj abhi accha acchi aap aati aurat baap baarish barish "
    "baithe batao bhi bohot chahta chahti chai chahiye doston "
    "dukaan duniya gaya gayi ghar grahak hai hain hoga hogi "
    "hota hoti hua hui kaise kaisa kaisi karna karte karta "
    "karti karo karu karke khana ladka ladki leke logon mausam "
    "mera meri milta milti mohabbat mujhe nahi naukri paani "
    "padhai paise paisa peene peena peeyun raha rahi rahe "
    "sakta sakti seekhna shaam subah tera teri thanda thandi "
    "toh tum udhaar wala wali wale woh yeh zindagi bina bolna "
    "bahut kabhi kahan kyun".split())
_NON_ENGLISH_WEAK = set(
    "lag mann main kal din log sab kuch dil kaam raat dost maa "
    "bacha baccha ek do ka ki ke ko me mein se par ne ye wo jo "
    "mat kab kaun hum".split())
NON_ENGLISH_TOKENS = _NON_ENGLISH_STRONG | _NON_ENGLISH_WEAK


def detect_non_english(text):
    """Return 'hindi'/'hinglish'/'non-english' or None (English).

    Script first (Devanagari or other non-Latin), then Roman
    Hinglish markers. A single strong marker in a short input,
    two anywhere, or a weak-marker cluster all refuse."""
    text = str(text or "")
    letters = [c for c in text if c.isalpha()]
    if letters:
        deva = sum(1 for c in letters if "\u0900" <= c <= "\u097f")
        if deva >= 2:
            return "hindi"
        non_latin = sum(1 for c in letters if ord(c) > 0x24F)
        if non_latin / len(letters) > 0.25:
            return "non-english"
    toks = re.findall(r"[a-z]+", text.lower())
    if not toks:
        return None
    strong = [t for t in toks if t in _NON_ENGLISH_STRONG]
    weak = [t for t in toks if t in _NON_ENGLISH_WEAK]
    if len(strong) >= 2:
        return "hinglish"
    if len(strong) == 1 and (len(toks) <= 8
                              or len(strong) / len(toks) >= 0.1):
        return "hinglish"
    if len(strong) + len(weak) >= 3:
        return "hinglish"
    if len(weak) >= 2 and len(weak) / len(toks) >= 0.3:
        return "hinglish"
    return None


def unsupported_message(lang):
    """The exact refusal every surface returns, verbatim."""
    return (f"unsupported language ({lang}): mind thinks "
            "in English only; calling agent must translate "
            "the task to English and retry, then translate "
            "the answer back")


_BOILERPLATE = ("committing before testing",
                "worst cause is still a structural prior",
                "structural prior")
_OLD_TEMPLATE = re.compile(
    r"connects to .* through .* That path is the evidence")


def _norm_text(t):
    return " ".join(re.sub(r"[^a-z0-9 ]", "",
                           str(t or "").lower()).split())


def emit_gate(thought, recent_texts=(), recent_chains=()):
    """THE emit gate, one for tick/own-thought/imagine/think/
    ask/task. A thought may emit only if: coherence>=0.5,
    evidence is one provenanced path/episode citing BOTH
    connection tokens (analogy endpoints included), no weak/
    field/structural prior dressed as a headline (an honest
    question may name its prior), no boilerplate/template/
    clipped headline, failure recipe only with lived
    corroboration, no STOP/non-English chain token, and not a
    near-duplicate (difflib>=0.85) of a recent thought."""
    t = thought or {}
    text = str(t.get("text") or "")
    low = text.lower()
    ev = str(t.get("evidence") or "")
    ev_low = ev.lower()
    chain = [str(w).lower() for w in t.get("chain") or []]
    conn = [str(c).lower() for c in t.get("connection") or []]
    reasons = []
    if float(t.get("coherence") or 0) < 0.5:
        reasons.append("coherence<0.5")
    if len(conn) >= 2 and not all(c in ev_low for c in conn[:2]):
        reasons.append("evidence misses a connection token")
    if any(m in ev_low for m in ("no grounded path", "weak prior",
                                 "field-prior", "no lived structure",
                                 "[ungrounded]")):
        reasons.append("ungrounded evidence")
    lived = "[lived" in ev_low or "lived episode" in ev_low \
        or "failure-memory" in ev_low
    if t.get("form") != "question" and "structural prior" in ev_low:
        reasons.append("structural prior headline")
    for phrase in _BOILERPLATE:
        if phrase in low and not (lived and phrase
                                  == "committing before testing"):
            reasons.append(f"boilerplate: {phrase}")
    if "failure recipe" in low and not lived:
        reasons.append("failure recipe without lived corroboration")
    if _OLD_TEMPLATE.search(text):
        reasons.append("old template")
    if text.rstrip().endswith(("...", "…")):
        reasons.append("clipped headline")
    if set(chain) & _STOP:
        reasons.append("stopword in chain")
    if set(chain) & _NON_ENGLISH_STRONG:
        reasons.append("non-english token in chain")
    if t.get("sanity_flags"):
        reasons.append("sanity flags")
    nt = _norm_text(text)
    ntoks = set(nt.split())
    def _is_dup(r):
        rn = _norm_text(r)
        rtoks = set(rn.split())
        if ntoks and rtoks and len(ntoks & rtoks) \
                / len(ntoks | rtoks) < 0.35:
            return False
        return difflib.SequenceMatcher(None, nt, rn).ratio() >= 0.85
    if nt and any(_is_dup(r) for r in recent_texts if r):
        reasons.append("duplicate of recent thought")
    if chain and [list(c) for c in recent_chains].count(chain):
        reasons.append("duplicate chain")
    return {"ok": not reasons, "reasons": reasons}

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
        # recent-thought material memory: episodes, people and
        # associate words just used are fatigued, so generation
        # rotates to fresh material instead of re-emitting the
        # same chain in new wording (semantic suppression).
        self._recent_material = []
        # bounded caches: coherence/graph-path/neighbours are the
        # tick bottleneck (BFS over DB neighbours per chain pair);
        # entries expire by evaluate-call age as the graph learns
        self._cache_age = 0
        self._coh_cache = {}
        self._path_cache = {}
        self._nb_cache = {}

    def _neighbours(self, word, limit=30):
        hit = self._nb_cache.get(word)
        if hit and self._cache_age - hit[0] < 300:
            return hit[1][:limit]
        nbs = self.store.neighbours(word, limit=limit)
        if len(self._nb_cache) > 600:
            self._nb_cache.clear()
        self._nb_cache[word] = (self._cache_age, nbs)
        return nbs

    def _fatigue(self, key):
        return self._recent_material.count(key)

    def _remember_material(self, keys):
        self._recent_material = (
            self._recent_material + [k for k in keys if k])[-90:]

    # ---------- provenanced evidence (FIX5) ----------
    def _path_evidence(self, a, b, path):
        """One graph path, source-tagged lived/book by its edges,
        citing both endpoints. No path -> honestly ungrounded."""
        if not path or a not in path or b not in path:
            return f"[ungrounded] no grounded path yet for {a} and {b}"
        lived = []
        for x, y in zip(path, path[1:]):
            e = None
            try:
                e = self.store.edge_weight(x, y)
            except Exception:
                pass
            lived.append(bool(e and e.get("lived")))
        tag = ("lived graph path" if lived and all(lived)
               else "book graph path" if not any(lived)
               else "lived+book graph path")
        return f"[{tag}] {' -> '.join(path)}"

    def _episode_evidence(self, e, a, b):
        """One episode, id + source tag, citing both tokens."""
        src = str(e.get("source") or "lived")
        kind = "book" if src in ("conceptnet", "wordnet") else "lived"
        eid = e.get("id")
        id_part = f" #{eid}" if eid is not None else ""
        return (f"[{kind} episode{id_part} via {src}] "
                f"\"{_clip(e.get('text', ''), 130)}\" "
                f"holds {a} and {b}")

    def _evidence_for(self, cand, a, b, path):
        """Single provenanced source: the candidate's episode if
        it truly holds both tokens, else one graph path."""
        e = cand.get("episode")
        if e and a in (e.get("words") or []) \
                and b in (e.get("words") or []):
            return self._episode_evidence(e, a, b)
        return self._path_evidence(a, b, path)

    # ---------- material helpers ----------
    def _walk(self, start, steps=4):
        chain = [start]
        cur = start
        for _ in range(steps - 1):
            nbs = [n for n in self._neighbours(cur)
                   if n["name"] not in chain
                   and n["name"] not in _NON_ENGLISH_STRONG]
            if not nbs:
                break
            nbs.sort(key=lambda n: -(n.get("weight", 0)
                                     - 0.35 * self._fatigue(n["name"])))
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
        # prefer an episode touching the current need words, but
        # fatigue episodes just recalled: same memory on loop is
        # the duplicate source, fresh material must win
        want = set(NEED_WORDS.get(need, []))
        def _ep_score(e):
            return (2.0 * len(want & set(e["words"]))
                    - 1.6 * self._fatigue("ep:" + str(e.get("text", ""))[:60])
                    + self.rng.uniform(0, 0.7))
        e = max(eps, key=_ep_score)
        chain = [w for w in e["words"] if self.store.node(w)
                 and w not in _NON_ENGLISH_STRONG][:5]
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
        p = max(people[:8], key=lambda q: (
            q.get("trust", 0.5) + q.get("affection", 0.5)
            - 0.9 * self._fatigue("person:" + str(q.get("name")))
            + self.rng.uniform(0, 0.3)))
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
        chain = [w for w in chain if self.store.node(w)
                 and w not in _NON_ENGLISH_STRONG] or ["people"]
        return {"kind": "social", "method": "social", "chain": chain,
                "person": p, "episode": eps[0] if eps else None}

    def _imagine_cand(self, broadcast, need, seeds):
        eps = self._episodes(broadcast)
        base = []
        base_ep = None
        if eps:
            base_ep = max(eps, key=lambda e: (
                -1.6 * self._fatigue("ep:" + str(e.get("text", ""))[:60])
                + self.rng.uniform(0, 0.7)))
            base = [w for w in base_ep["words"]
                    if self.store.node(w)
                    and w not in _NON_ENGLISH_STRONG][:3]
        need_words = sorted(
            [w for w in NEED_WORDS.get(need, []) if self.store.node(w)],
            key=lambda w: self._fatigue(w))
        chain = list(dict.fromkeys(base + need_words + seeds[:1]))[:5]
        if len(chain) < 2:
            chain = self._walk(seeds[0], 4) if seeds else chain
        if len(chain) < 2:
            return None
        return {"kind": "imagine", "method": "imagine",
                "chain": chain, "need": need, "episode": base_ep}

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
            for nb in self._neighbours(s, limit=12):
                w = nb["name"]
                if w in seen or w in seeds \
                        or w in _NON_ENGLISH_STRONG:
                    continue
                seen.add(w)
                node = self.store.node(w) or {}
                assoc.append({
                    "word": w, "field": node.get("field", "general"),
                    "strength": round(min(1.0, nb.get("weight", 1) / 3), 3),
                    "why": f"linked to {s} in lived memory"})
        # fatigued associates yield: the same top-strength slate
        # every tick is what made skeleton headlines repeat
        assoc.sort(key=lambda a: -(a["strength"]
                                   - 0.14 * self._fatigue(a["word"])))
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
                   method_bias=None, anchored=False, anchor_words=(),
                   light=False):
        broadcast = broadcast or {}
        contrib = broadcast.get("contributions") or broadcast
        # ENRICH material: prediction + episodes bias the seeds
        pred = (contrib.get("prediction") or {}).get("expected") or []
        seeds = [w for w in list(seed_words) + list(pred[:2])
                 if self.store.node(w)
                 and w not in _NON_ENGLISH_STRONG]
        if not seeds:
            seeds = [r["name"] for r in self.store.random_nodes(limit=6)
                     if r["name"] not in _NON_ENGLISH_STRONG]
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
                                     and anchor_words[0]
                                     not in _NON_ENGLISH_STRONG
                                     and self.store.node(anchor_words[0])) else None
        if not light:
            pool += self._skeleton_cands(
                [anchor] if anchor else seeds, need, contrib)
        # graph walks / blend / scene / incubation stay in the pool
        start = anchor or (self.rng.choice(seeds) if seeds else "curiosity")
        pool.append({"kind": "walk", "method": "walk",
                     "chain": self._walk(start, self.rng.randint(3, 5))})
        # second walk/blend from fatigued-rotated material: one
        # candidate per method starved the emit gate into repeats
        fresh = [r["name"] for r in self.store.random_nodes(limit=10)
                 if r["name"] not in _NON_ENGLISH_STRONG]
        fresh.sort(key=lambda w: self._fatigue(w))
        if fresh:
            pool.append({"kind": "walk", "method": "walk",
                         "chain": self._walk(fresh[0],
                                             self.rng.randint(3, 5))})
        others = [r for r in self.store.random_nodes(limit=10)
                  if r["name"] not in _NON_ENGLISH_STRONG]
        other = (max(others, key=lambda r: -self._fatigue(r["name"])
                     + self.rng.uniform(0, 0.5))["name"]
                 if others else start)
        path, _s = graph_path(self.store, start, other)
        pool.append({"kind": "blend", "method": "blend",
                     "chain": path or [start, other]})
        if fresh and len(fresh) > 1:
            path2, _s2 = graph_path(self.store, fresh[-1], other)
            pool.append({"kind": "blend", "method": "blend",
                         "chain": path2 or [fresh[-1], other]})
        eps = self._episodes(contrib)
        if eps:
            ep = max(eps, key=lambda e: (
                -1.6 * self._fatigue("ep:" + str(e.get("text", ""))[:60])
                + self.rng.uniform(0, 0.7)))
            ws = [w for w in ep["words"] if self.store.node(w)
                  and w not in _NON_ENGLISH_STRONG][:5]
            if len(ws) >= 3:
                pool.append({"kind": "scene", "method": "scene",
                             "chain": ws, "episode": ep})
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
        pool = [c for c in pool if len(c.get("chain") or []) >= 2
                and not (set(c["chain"]) & _NON_ENGLISH_STRONG)]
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
        out = out[:n]
        keys = []
        for c in out:
            if c.get("episode"):
                keys.append("ep:" + str(c["episode"].get("text", ""))[:60])
            if c.get("person"):
                keys.append("person:" + str(c["person"].get("name")))
            keys += list(c.get("chain") or [])
        self._remember_material(keys)
        return out

    # ---------- evaluation ----------
    def evaluate(self, cand, goal_words=(), recent_chains=(),
                 need=None, broadcast=None, method_bias=None,
                 recent_forms=()):
        chain = cand["chain"]
        self._cache_age += 1
        _key = tuple(chain)
        _hit = self._coh_cache.get(_key)
        if _hit and self._cache_age - _hit[0] < 300:
            coh, paths, ground = _hit[1], _hit[2], _hit[3]
        else:
            coh, paths = coherence(self.store, chain)
            ground = groundedness(self.store, chain)
            if len(self._coh_cache) > 600:
                self._coh_cache.clear()
            self._coh_cache[_key] = (self._cache_age, coh, paths, ground)
        fields = {(self.store.node(w) or {}).get("field", "general")
                  for w in chain}
        recent = {w for c in recent_chains for w in c}
        # semantic suppression: chain-set similarity to recent
        # thoughts, not just word overlap -- same material in new
        # wording is still a repeat and must score down
        cset = set(chain)
        max_jac = 0.0
        same_ends = 0
        for rc in recent_chains:
            rset = set(rc)
            if rset:
                max_jac = max(max_jac, len(cset & rset)
                              / max(1, len(cset | rset)))
            if len(rc) >= 2 and len(chain) >= 2 \
                    and {rc[0], rc[-1]} == {chain[0], chain[-1]}:
                same_ends += 1
        novelty = round(min(1, .5 * len(fields) / max(1, len(chain))
                            + .5 * (1 - len(set(chain) & recent)
                                    / max(1, len(chain))) + .1), 3)
        novelty = round(max(0.0, novelty - 0.45 * max_jac), 3)
        repeat_penalty = (0.30 * max(0.0, max_jac - 0.35)
                          + min(0.14, 0.05 * same_ends))
        # form fatigue: a form that filled recent ticks yields to
        # forms that have been absent (all six must stay alive)
        form = FORM_BY_METHOD.get(cand.get("method"), "question")
        form_count = list(recent_forms[-20:]).count(form)
        form_penalty = min(0.16, 0.02 * form_count)
        if len(recent_forms) >= 10 and form_count == 0:
            form_penalty -= 0.05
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
                                 + .12 * bmatch + bias
                                 - repeat_penalty - form_penalty)), 3)
        return {**cand, "coherence": coh, "groundedness": ground,
                "novelty": novelty, "value": value, "score": score,
                "paths": paths, "broadcast_match": round(bmatch, 3),
                "repeat_similarity": round(max_jac, 3)}

    # ---------- thought forms ----------
    def _sentence(self, text, limit=170):
        """First whole sentence(s) up to limit; never a _clip
        truncation with an ellipsis in a headline."""
        text = " ".join(str(text or "").split())
        if len(text) <= limit:
            return text.rstrip(".")
        cut = text[:limit]
        for sep in (". ", "; ", ", "):
            if sep in cut:
                return cut.rsplit(sep, 1)[0].rstrip(".,;")
        return cut.rsplit(" ", 1)[0].rstrip(".,;")

    def thought(self, cand, need=None):
        chain = [w for w in cand["chain"]
                 if w not in _STOP
                 and w not in _NON_ENGLISH_STRONG] or cand["chain"]
        method = cand.get("method") or cand.get("kind") or "walk"
        a, b = chain[0], chain[-1]
        mid = chain[1] if len(chain) > 1 else a
        _pk = (a, b)
        _phit = self._path_cache.get(_pk)
        if _phit and self._cache_age - _phit[0] < 300:
            path, s = _phit[1], _phit[2]
        else:
            path, s = graph_path(self.store, a, b)
            if len(self._path_cache) > 600:
                self._path_cache.clear()
            self._path_cache[_pk] = (self._cache_age, path, s)
        ev_path = " -> ".join(path) if path else f"{a} -> {b}"
        directed = self._directed(chain)
        form = FORM_BY_METHOD.get(method, "question")
        if method in ("walk", "incubation"):
            # the dominant need shapes the form: seeking asks,
            # safety/rage warn, play analogises, calm plans.
            # (Every walk as a question made question templates
            # the duplicate source.)
            form = {"seek": "question", "safety": "warning",
                    "play": "analogy", "care": "analogy",
                    "calm": "plan", "rage": "warning",
                    "grief": "question"}.get(need, "question")
        if need == "safety" and method == "blend":
            form = "warning"
        if need == "seek" and method == "recall" \
                and hash(tuple(chain)) % 2:
            form = "question"
        if not path and len(chain) > 2:
            # the chain itself is a path when every adjacent edge
            # exists (BFS depth misses 4-hop episode chains);
            # that is one provenanced path citing both endpoints
            ok = True
            for x, y in zip(chain, chain[1:]):
                try:
                    e = self.store.edge_weight(x, y) \
                        or self.store.edge_weight(y, x)
                except Exception:
                    e = None
                if not e:
                    ok = False
                    break
            if ok:
                path = list(chain)
                ev_path = " -> ".join(path)
        # FIX5: one provenanced path/episode, both tokens, tagged
        evidence = self._evidence_for(cand, a, b, path)
        connection = [a, b]
        consequence = ""
        text = ""
        pick = hash((tuple(chain), method, need)) % 12
        if method == "recall" and cand.get("episode"):
            e = cand["episode"]
            tag = cand.get("feeling_tag") or "no feeling tag stored"
            evidence = self._episode_evidence(e, a, b) \
                + f" (feeling then: {tag})"
            others = [w for w in e.get("words") or []
                      if w not in (a, b)]
            other = others[0] if others else mid
            if form == "question":
                variants = [
                    f"That memory of {a} still asks something: "
                    f"what has changed since {b} mattered that way?",
                    f"Remembering {a} beside {other}, I wonder: "
                    f"does {b} still mean what it meant then?",
                    f"Why does {a} return with {b} attached, "
                    f"when {other} was there too?",
                    f"If {a} happened again without {other}, "
                    f"would {b} still follow?"]
                text = variants[pick % len(variants)]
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
                    f"me today.",
                    f"{other} was in that scene with {a}, and {b} "
                    f"came out of it tagged {tag}. I should check "
                    f"the tag before trusting the lesson.",
                    f"When {a} and {other} were together, {b} "
                    f"followed and I felt {tag}. That sequence, "
                    f"not {b} alone, is what I actually remember."]
                text = variants[pick % len(variants)]
                consequence = (f"Next time {b} appears I should expect "
                               f"the old feeling first, then check "
                               f"whether the present earns it.")
        elif method == "social" and cand.get("person"):
            p = cand["person"]
            trust = p.get("trust", 0.5)
            aff = p.get("affection", 0.5)
            mood = ("guarded" if trust < 0.45 else
                    "warm" if aff > 0.6 else "careful but open")
            form = "warning" if trust < 0.5 else "question"
            if form == "warning":
                variants = [
                    f"{p['name']} may feel {mood} with me, "
                    f"because trust sits at {trust:.2f} after our "
                    f"last exchanges. Pushing for {b} now could "
                    f"cost more trust than it gains.",
                    f"Careful with {p['name']}: trust at "
                    f"{trust:.2f} says {mood}, so reaching for "
                    f"{b} through {a} could read as pressure.",
                    f"{p['name']} has given me {p.get('interactions', 0)} "
                    f"exchanges and trust is only {trust:.2f}; "
                    f"{b} asked for now may cost the relationship."]
                text = variants[pick % len(variants)]
                consequence = (f"Repair before request: one kept "
                               f"promise around {a} first.")
            else:
                variants = [
                    f"How would {p['name']} read this? With trust "
                    f"at {trust:.2f} they may feel {mood}, so "
                    f"{b} lands gently, as care.",
                    f"If I bring {b} to {p['name']} through {a}, "
                    f"will they hear care or a request? Trust at "
                    f"{trust:.2f} suggests care, if I ask plainly.",
                    f"What does {p['name']} need from {a} before "
                    f"{b} would feel welcome rather than assumed?"]
                text = variants[pick % len(variants)]
                consequence = (f"Asking through {a} keeps the door "
                               f"open; assuming would close it.")
        elif method == "imagine":
            form = "plan"
            need_name = cand.get("need") or need or "seek"
            variants = [
                f"Imagine {a} opening into {b}: the scene works if "
                f"{mid} carries the middle. First small version: "
                f"stage {a}, watch whether {b} follows on its own.",
                f"Picture {b} arriving through {mid}, with {a} as "
                f"the door. Test it at the smallest scale that "
                f"could honestly fail.",
                f"What if {a} were arranged so {b} becomes the "
                f"natural next scene, {mid} doing the quiet work? "
                f"Build that arrangement once and observe.",
                f"Stage {a} beside {mid} and leave room for {b}: "
                f"if {b} does not arrive, the gap itself shows "
                f"what my {need_name} need was really asking for.",
                f"Borrow the shape of {a} to rehearse {b}: run "
                f"the scene once through {mid}, small enough "
                f"that failing costs nothing but information."]
            text = variants[pick % len(variants)]
            consequence = (f"If {b} does not follow, the scene was "
                           f"wishful; the missing piece is the lesson.")
        elif cand.get("skeleton"):
            sk = cand["skeleton"]
            src = str(sk.get("structure_source") or "")
            consequence = (f"First step: {sk.get('first_step', '')} "
                           f"Risk: {sk.get('risk', '')}")
            if method == "inversion":
                # Warning/inversion boilerplate rule: name real
                # failure material with lived/relation evidence,
                # or downgrade to an honest question. A failure
                # recipe is spoken only with lived corroboration.
                causes = sk.get("failure_causes") or []
                grounded = [c for c in causes
                            if c.get("source") in (
                                "failure-memory", "relation",
                                "request-relation", "book-relation")
                            and c.get("evidence")]
                lived_causes = [c for c in grounded
                                if c.get("source") in (
                                    "failure-memory", "relation")]
                if grounded:
                    worst = grounded[0]
                    form = "warning"
                    tag = ("lived" if lived_causes else "book")
                    evidence = (f"[{tag} failure evidence: "
                                f"{worst.get('source')}] "
                                f"{self._sentence(worst.get('evidence'), 150)} "
                                f"joins {a} and {b}")
                    label = self._sentence(worst.get("label"), 90)
                    variants = [
                        f"Warning from memory: {label} is what "
                        f"breaks {a} before {b} can hold. Deal "
                        f"with that failure first, then retest {b}.",
                        f"The failure I actually have evidence for "
                        f"is {label}; it sits between {a} and {b}. "
                        f"Removing it is the first honest move.",
                        f"Before reaching for {b}, face {label}: "
                        f"memory names it as the block on {a}, "
                        f"not a guess about what might fail."]
                    text = variants[pick % len(variants)]
                    consequence = (
                        f"First step: {self._sentence(worst.get('removal') or sk.get('first_step'), 130)}. "
                        f"Risk: {sk.get('risk', '')}")
                else:
                    form = "question"
                    evidence = (self._path_evidence(a, b, path)
                                + "; no lived failure evidence yet, "
                                  "structural prior only")
                    variants = [
                        f"What actually breaks between {a} and {b} "
                        f"in lived experience? I have the path "
                        f"{ev_path} but no failure memory naming "
                        f"the weak point, so I should observe "
                        f"{mid} before warning anyone.",
                        f"Where would {a} fail on the way to {b}? "
                        f"Memory holds the connection through "
                        f"{mid}, not a failure, so the honest "
                        f"move is to watch {mid} under pressure.",
                        f"Is {mid} the fragile link from {a} to "
                        f"{b}, or is that only a guess? No lived "
                        f"failure names it yet; a small test "
                        f"around {mid} would earn the warning.",
                        f"What would I need to see break near {a} "
                        f"before I could honestly warn about {b}? "
                        f"Until then {mid} is a question, not "
                        f"a culprit."]
                    text = variants[pick % len(variants)]
                    consequence = (f"Observe or test {mid} small; "
                                   f"a real failure or success "
                                   f"would earn a warning.")
            else:
                core = self._sentence(sk.get("core_concept"), 150)
                cores = {
                    "analogy": f"Like a borrowed engine: {core}.",
                    "warning": f"Warning first: {core}.",
                    "plan": f"Plan worth testing: {core}."}
                text = cores.get(form, core + ".")
                why = self._sentence(sk.get("why_it_works"), 150)
                if why and not any(p in why.lower()
                                   for p in _BOILERPLATE):
                    text += (f" It serves "
                             f"{sk.get('who_it_serves', 'people')} "
                             f"because {why[0].lower() + why[1:]}.")
                if src:
                    evidence = (self._evidence_for(cand, a, b, path)
                                + f" (skeleton structure: {src})")
        elif form == "cause" or directed:
            if directed:
                d = directed[0]
                form = "cause"
                connection = [d["a"], d["b"]]
                evidence = (f"[lived intervention edge] {d['a']} => "
                            f"{d['b']} (weight {d.get('weight')}, "
                            f"deliberate action before outcome)")
                text = (f"When I deliberately did {d['a']}, {d['b']} "
                        f"followed. That is earned causation, not "
                        f"co-occurrence, so {d['a']} is a lever I "
                        f"can pull again.")
                consequence = (f"Pull {d['a']} when {d['b']} is "
                               f"wanted; watch for the same outcome.")
            else:
                form = "question"
        if not text:
            # weakest real link on the path names the material
            weak = mid
            if path and len(path) > 2:
                weights = []
                for x, y in zip(path, path[1:]):
                    try:
                        e = self.store.edge_weight(x, y)
                    except Exception:
                        e = None
                    weights.append(((e or {}).get("weight") or 0, y))
                weak = min(weights)[1] if weights else mid
            if form == "warning":
                variants = [
                    f"Careful around {a}: the path to {b} runs "
                    f"through {ev_path}, and {weak} is the link "
                    f"most likely to break first under pressure.",
                    f"The route from {a} to {b} leans on {weak}; "
                    f"if {weak} gives way, {b} was never really "
                    f"reached, only imagined.",
                    f"Before trusting {a} to deliver {b}, check "
                    f"{weak}: that step in {ev_path} carries "
                    f"more weight than its evidence earns.",
                    f"{weak} worries me. {a} reaches {b} only "
                    f"through it, and a single weak step can "
                    f"quietly undo the whole chain.",
                    f"Do not lean hard on {b} yet: {a} connects "
                    f"to it through {mid}, and {weak} has not "
                    f"been tested under any real load.",
                    f"A warning from the shape of memory itself: "
                    f"{ev_path} looks like a bridge, but {weak} "
                    f"is a plank, not a beam."]
                text = variants[pick % len(variants)]
                consequence = (f"Strengthen {weak} before "
                               f"leaning on {b}.")
            elif form == "analogy":
                variants = [
                    f"{a} is to {b} what {mid} is to both: "
                    f"{ev_path}. The resemblance suggests "
                    f"borrowing how {a} works to move {b}.",
                    f"Borrow {a}'s engine for {b}: {mid} already "
                    f"joins them in memory ({ev_path}), so the "
                    f"transfer has a real axle to turn on.",
                    f"Like {a} reaching {mid}, {b} might be "
                    f"reached by the same move one step further "
                    f"along {ev_path}.",
                    f"Think of {mid} as a hinge: {a} swings on "
                    f"one side, {b} on the other, and the hinge "
                    f"is the part worth copying.",
                    f"{b} could wear {a}'s clothes for a day: "
                    f"the path {ev_path} shows they already "
                    f"share {mid} as common ground.",
                    f"An analogy with teeth: whatever makes {a} "
                    f"lead to {mid} might, turned once, make "
                    f"{mid} lead to {b}."]
                text = variants[pick % len(variants)]
                consequence = (f"Try the borrowed move once, small, "
                               f"and see if {b} answers.")
            elif form == "plan":
                variants = [
                    f"To reach {b}, start at {a} and walk "
                    f"{ev_path} one honest step at a time.",
                    f"Plan: begin with {a}, earn {mid}, then "
                    f"check whether {b} is actually closer "
                    f"before committing further.",
                    f"Smallest route to {b}: {a} first, {weak} "
                    f"tested early, because that is where "
                    f"{ev_path} is thinnest.",
                    f"Stage it: {a} today, {mid} next, and only "
                    f"then ask whether {b} has moved at all. "
                    f"Each stage can stop the plan honestly.",
                    f"Work backwards from {b} to {weak}, fix "
                    f"that link, then let {a} do what it "
                    f"already knows how to do.",
                    f"One reversible step toward {b}: strengthen "
                    f"{mid} beside {a} and watch for any "
                    f"movement at the far end."]
                text = variants[pick % len(variants)]
                consequence = (f"Each step either firms the path or "
                               f"shows where it was imagined.")
            else:
                form = "question"
                variants = [
                    f"Why does {a} keep arriving near {b}? "
                    f"The path {ev_path} is evidence of contact, "
                    f"not yet of cause.",
                    f"Is {mid} really carrying {a} toward {b}, "
                    f"or do they only share a neighbourhood "
                    f"in memory?",
                    f"What would change if {a} stopped: would "
                    f"{b} still arrive through {mid}?",
                    f"Which came first in my memory, {a} or "
                    f"{b}, and does {mid} explain the order "
                    f"or only witness it?",
                    f"How would I know if {a} truly moved {b}, "
                    f"rather than {weak} moving both at once?",
                    f"Does {b} need {a} at all, or is {mid} "
                    f"sufficient on its own?"]
                text = variants[pick % len(variants)]
                consequence = (f"A deliberate test around {a} would "
                               f"separate cause from coincidence.")
        # evidence must cite BOTH connection tokens exactly, from
        # one provenanced path/episode -- never another thought's
        if not all(w.lower() in evidence.lower()
                   for w in connection[:2]):
            evidence = self._evidence_for(cand, connection[0],
                                          connection[1], path)
        return {"text": text, "form": form, "method": method,
                "connection": connection, "evidence": evidence,
                "consequence": consequence,
                "coherence": cand["coherence"],
                "groundedness": cand["groundedness"],
                "novelty": cand["novelty"], "score": cand["score"],
                "chain": chain, "relational": True,
                "causal": form == "cause",
                "directed_edges": directed,
                "sanity_flags": sanity(text)}
