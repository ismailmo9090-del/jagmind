"""Sentence-first thinking (Round 120, owner priority).

The unit of thought is a whole proposition, not an isolated word.
The mind thinks a full sentence, dives into it, picks the constituent
carrying the most surprise / curiosity / affect, builds a new whole
sentence around that constituent, and dives into the new sentence --
recursion with branching and backtracking on dead ends or boredom.
The word graph is substrate only; the sentence stack is what working
memory holds.

Sentences are generated from transitions learned from lived text
(episodes, senses, its own thoughts) -- no ready-made sentence
templates. Constituent-choice weights are zero-start and learned
from dive outcomes (coherence x novelty of the sentence produced).
"""
import json, math, random, re, sqlite3, threading, time

FEATS = ["surprise", "novelty", "affect", "curiosity", "centrality"]

def _tokens(text):
    return re.findall(r"[a-z][a-z\-']*", (text or "").lower())

def _sentences(text):
    parts = re.split(r"[.!?\n]+", text or "")
    return [t for t in (_tokens(p) for p in parts) if len(t) >= 3]

class SentenceDiveMind:
    def __init__(self, db_path, rng=None):
        self.db_path = db_path
        self.lock = threading.RLock()
        self.rng = rng or random.Random()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS sent_trans(a TEXT, b TEXT, n REAL DEFAULT 0, PRIMARY KEY(a,b));
            CREATE TABLE IF NOT EXISTS sent_start(word TEXT PRIMARY KEY, n REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS sent_end(word TEXT PRIMARY KEY, n REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS sent_freq(word TEXT PRIMARY KEY, n REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS sent_node(id INTEGER PRIMARY KEY AUTOINCREMENT,
              parent INT, sentence TEXT, focus TEXT, depth INT, score REAL,
              coherence REAL, branch INT DEFAULT 0, ts REAL);
            CREATE TABLE IF NOT EXISTS sent_stack(pos INT PRIMARY KEY, node_id INT);
            CREATE TABLE IF NOT EXISTS sent_w(k TEXT PRIMARY KEY, w REAL DEFAULT 0, g REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS sent_meta(k TEXT PRIMARY KEY, v REAL DEFAULT 0);
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c

    # ---------- learning from lived text ----------
    def ingest(self, text, weight=1.0):
        with self.lock, self._db() as c:
            return self._ingest(c, text, weight)
    def _ingest(self, c, text, weight=1.0):
        sents = _sentences(text)
        if not sents:
            return 0
        if True:
            for toks in sents:
                c.execute("INSERT INTO sent_start(word,n) VALUES(?,?) ON CONFLICT(word) DO UPDATE SET n=n+?",
                          (toks[0], weight, weight))
                c.execute("INSERT INTO sent_end(word,n) VALUES(?,?) ON CONFLICT(word) DO UPDATE SET n=n+?",
                          (toks[-1], weight, weight))
                for w in toks:
                    c.execute("INSERT INTO sent_freq(word,n) VALUES(?,?) ON CONFLICT(word) DO UPDATE SET n=n+?",
                              (w, weight, weight))
                for a, b in zip(toks, toks[1:]):
                    if a == b: continue
                    c.execute("INSERT INTO sent_trans(a,b,n) VALUES(?,?,?) ON CONFLICT(a,b) DO UPDATE SET n=n+?",
                              (a, b, weight, weight))
            self._meta_add(c, "ingested_sentences", len(sents))
        return len(sents)
    def _meta_add(self, c, k, dv):
        c.execute("INSERT INTO sent_meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=v+?", (k, dv, dv))
    def _meta(self, c, k):
        r = c.execute("SELECT v FROM sent_meta WHERE k=?", (k,)).fetchone()
        return r["v"] if r else 0.0

    # ---------- generation: learned transitions, no templates ----------
    def _next_dist(self, c, word, reverse=False):
        if reverse:
            rows = c.execute("SELECT a w, n FROM sent_trans WHERE b=?", (word,)).fetchall()
        else:
            rows = c.execute("SELECT b w, n FROM sent_trans WHERE a=?", (word,)).fetchall()
        return [(r["w"], r["n"]) for r in rows]
    def _sample(self, dist, avoid=()):
        dist = [(w, n ** 0.7) for w, n in dist if w not in avoid]
        if not dist: return None
        total = sum(n for _, n in dist)
        r = self.rng.random() * total
        for w, n in dist:
            r -= n
            if r <= 0: return w
        return dist[-1][0]
    def _generate(self, c, focus=None, drive_words=None):
        """A whole sentence, grown around `focus` if given (the word
        dived into), else started from a drive-biased opening."""
        target = self.rng.randint(6, 11)
        if focus:
            left, right = [], []
            cur = focus
            for _ in range(target // 2):
                nxt = self._sample(self._next_dist(c, cur, reverse=True),
                                   avoid=set(left + [focus]))
                if not nxt: break
                left.append(nxt); cur = nxt
                starts = c.execute("SELECT n FROM sent_start WHERE word=?", (cur,)).fetchone()
                if starts and len(left) >= 2 and self.rng.random() < 0.5: break
            cur = focus
            for _ in range(target - len(left) - 1):
                nxt = self._sample(self._next_dist(c, cur),
                                   avoid=set(right + [focus]))
                if not nxt: break
                right.append(nxt); cur = nxt
                ends = c.execute("SELECT n FROM sent_end WHERE word=?", (cur,)).fetchone()
                if ends and len(right) >= 2 and self.rng.random() < 0.5: break
            toks = list(reversed(left)) + [focus] + right
        else:
            starts = [(r["word"], r["n"]) for r in
                      c.execute("SELECT word,n FROM sent_start ORDER BY n DESC LIMIT 60")]
            if drive_words:
                boosted = []
                for w, n in starts:
                    boosted.append((w, n * (1.0 + 4.0 * drive_words.get(w, 0.0))))
                # a drive word can also open a sentence if it has transitions
                for w, dw in drive_words.items():
                    if dw > 0 and self._next_dist(c, w):
                        boosted.append((w, 2.0 * dw))
                starts = boosted
            first = self._sample(starts)
            if not first:
                return []
            toks = [first]; cur = first
            for _ in range(target - 1):
                nxt = self._sample(self._next_dist(c, cur), avoid=set(toks))
                if not nxt: break
                toks.append(nxt); cur = nxt
                ends = c.execute("SELECT n FROM sent_end WHERE word=?", (cur,)).fetchone()
                if ends and len(toks) >= 5 and self.rng.random() < 0.45: break
        return toks
    def _coherence(self, c, toks):
        if len(toks) < 2: return 0.0
        vals = []
        for a, b in zip(toks, toks[1:]):
            dist = dict(self._next_dist(c, a))
            tot = sum(dist.values())
            vals.append(math.log((dist.get(b, 0.0) + 0.05) / (tot + 0.05 * max(1, len(dist)))))
        return max(0.0, min(1.0, 1.0 + (sum(vals) / len(vals)) / 3.0))
    def _proposition(self, c, toks):
        """Predicate = constituent with the richest learned continuation
        structure; the rest are its arguments. Structural, no lexicon."""
        best, best_div = None, -1
        for w in toks:
            div = len(self._next_dist(c, w)) + len(self._next_dist(c, w, reverse=True))
            if div > best_div:
                best, best_div = w, div
        i = toks.index(best) if best in toks else 0
        return {"predicate": best, "arguments_before": toks[:i],
                "arguments_after": toks[i + 1:]}

    # ---------- constituent choice: learned weights ----------
    def _weights(self, c):
        w = {f: 0.0 for f in FEATS}
        for r in c.execute("SELECT * FROM sent_w"): w[r["k"]] = r["w"]
        return w
    def _learn(self, c, feats, reward):
        for f in FEATS:
            x = feats.get(f, 0.0)
            if x == 0: continue
            r = c.execute("SELECT w,g,n FROM sent_w WHERE k=?", (f,)).fetchone()
            w, g, n = (r["w"], r["g"], r["n"]) if r else (0.0, 0.0, 0)
            grad = (reward - 0.5) * x
            g += grad * grad
            w = max(-3.0, min(3.0, w + 0.4 * grad / (math.sqrt(g) + 1e-9)))
            c.execute("INSERT INTO sent_w(k,w,g,n) VALUES(?,?,?,?) ON CONFLICT(k) DO UPDATE SET w=excluded.w,g=excluded.g,n=excluded.n",
                      (f, w, g, n + 1))
    def _constituents(self, c, toks, affect=None, curiosity_words=None, used=None):
        affect = affect or {}; curiosity_words = curiosity_words or set()
        used = used or {}
        w = self._weights(c)
        out = []
        for i, tok in enumerate(toks):
            freq_r = c.execute("SELECT n FROM sent_freq WHERE word=?", (tok,)).fetchone()
            freq = freq_r["n"] if freq_r else 0.0
            if i > 0:
                dist = dict(self._next_dist(c, toks[i - 1]))
                tot = sum(dist.values())
                p = (dist.get(tok, 0.0) + 0.05) / (tot + 0.05 * max(1, len(dist)))
                surprise = min(1.0, -math.log(p) / 4.0)
            else:
                surprise = 0.3
            div = len(self._next_dist(c, tok)) + len(self._next_dist(c, tok, reverse=True))
            feats = {"surprise": surprise,
                     "novelty": 1.0 / (1.0 + freq),
                     "affect": float(affect.get(tok, 0.0)),
                     "curiosity": 1.0 if tok in curiosity_words else 0.0,
                     "centrality": min(1.0, div / 12.0)}
            # feature mass itself is the cold-start signal; learned
            # weights reshape it from dive outcomes
            score = sum((0.2 + w[f]) * feats[f] for f in FEATS)
            total = c.execute("SELECT COALESCE(SUM(n),0) s FROM sent_freq").fetchone()["s"]
            if total > 0 and freq / total > 0.02:
                score *= 0.12    # function-like token: everywhere, says little
            score -= 0.35 * used.get(tok, 0)          # boredom / repetition
            score += self.rng.uniform(0, 0.02)        # neural noise
            out.append({"word": tok, "position": i, "features": feats, "score": score})
        return sorted(out, key=lambda x: -x["score"])

    # ---------- the dive ----------
    def _stack(self, c):
        rows = c.execute("""SELECT n.* FROM sent_stack s JOIN sent_node n ON n.id=s.node_id
                            ORDER BY s.pos""").fetchall()
        return [dict(r) for r in rows]
    def _push(self, c, parent_id, toks, focus, depth, coherence, branch=0):
        sentence = " ".join(toks).capitalize() + "."
        cur = c.execute("""INSERT INTO sent_node(parent,sentence,focus,depth,score,coherence,branch,ts)
                           VALUES(?,?,?,?,?,?,?,?)""",
                        (parent_id, sentence, focus, depth, coherence, coherence, branch, time.time()))
        node_id = cur.lastrowid
        pos = c.execute("SELECT COALESCE(MAX(pos),-1)+1 p FROM sent_stack").fetchone()["p"]
        c.execute("INSERT INTO sent_stack(pos,node_id) VALUES(?,?)", (pos, node_id))
        return node_id, sentence
    def _pop(self, c):
        row = c.execute("SELECT MAX(pos) p FROM sent_stack").fetchone()
        if row["p"] is not None:
            c.execute("DELETE FROM sent_stack WHERE pos=?", (row["p"],))

    def step(self, drive_words=None, affect=None, curiosity_words=None):
        """One beat: think a whole sentence, or dive into the current
        one. Returns the new sentence node plus the sentence stack
        (working memory holds sentences, not words)."""
        with self.lock, self._db() as c:
            stack = self._stack(c)
            used = {}
            for n in stack:
                if n["focus"]: used[n["focus"]] = used.get(n["focus"], 0) + 1
            action = "dive"
            # backtrack: too deep, or the same focus keeps recurring (boredom)
            if stack and (len(stack) >= 10 or max(used.values(), default=0) >= 3):
                keep = max(1, len(stack) // 2)
                for _ in range(len(stack) - keep):
                    self._pop(c)
                self._meta_add(c, "backtracks", 1)
                stack = self._stack(c)
                action = "backtrack"
            if not stack:
                toks = self._generate(c, drive_words=drive_words or {})
                if len(toks) < 3:
                    return {"kind": "dive", "thought": "", "sentence": "",
                            "note": "not enough lived language yet to think a sentence",
                            "stack": [], "depth": 0}
                coh = self._coherence(c, toks)
                node_id, sentence = self._push(c, None, toks, None, 0, coh)
                self._meta_add(c, "roots", 1)
                result = {"kind": "dive", "action": "root", "thought": sentence,
                          "sentence": sentence, "focus": None, "depth": 0,
                          "coherence": round(coh, 3),
                          "proposition": self._proposition(c, toks)}
            else:
                parent = stack[-1]
                parent_toks = _tokens(parent["sentence"])
                ranked = self._constituents(c, parent_toks, affect, curiosity_words, used)
                # branch sometimes: second constituent opens a sibling line
                branch = 0
                pick = ranked[0]
                if len(ranked) > 2 and self.rng.random() < 0.18:
                    pick = ranked[1]; branch = 1
                    self._meta_add(c, "branches", 1)
                focus = pick["word"]
                toks = self._generate(c, focus=focus)
                tries = 0
                while toks == parent_toks and tries < 2 and len(ranked) > tries + 1:
                    pick = ranked[tries + 1]; focus = pick["word"]
                    toks = self._generate(c, focus=focus); tries += 1
                coh = self._coherence(c, toks) if len(toks) >= 3 else 0.0
                mean_coh = self._meta(c, "coh_sum") / max(1.0, self._meta(c, "coh_n"))
                if len(toks) < 3 or (self._meta(c, "coh_n") >= 5 and coh < 0.45 * mean_coh):
                    # dead end: backtrack and let the parent offer another word
                    self._pop(c); self._meta_add(c, "dead_ends", 1)
                    stack2 = self._stack(c)
                    if not stack2:
                        toks = self._generate(c, drive_words=drive_words or {})
                        if len(toks) < 3:
                            return {"kind": "dive", "thought": "", "sentence": "",
                                    "stack": [], "depth": 0}
                        coh = self._coherence(c, toks)
                        nid, sentence = self._push(c, None, toks, None, 0, coh)
                        self._meta_add(c, "roots", 1)
                        self._ingest(c, sentence, weight=0.25)
                        return {"kind": "dive", "action": "root", "thought": sentence,
                                "sentence": sentence, "focus": None, "depth": 0,
                                "stack": [sentence],
                                "chain": [{"sentence": sentence, "focus": None, "depth": 0}]}
                    return {"kind": "dive", "action": "backtrack",
                            "thought": stack2[-1]["sentence"],
                            "sentence": stack2[-1]["sentence"],
                            "focus": focus, "depth": stack2[-1]["depth"],
                            "note": f"'{focus}' led nowhere coherent; backtracked",
                            "stack": [n["sentence"] for n in stack2]}
                novelty = 1.0 - len(set(toks) & set(parent_toks)) / max(1, len(set(toks)))
                reward = coh * (0.4 + 0.6 * novelty)
                self._learn(c, pick["features"], reward)
                self._meta_add(c, "coh_sum", coh); self._meta_add(c, "coh_n", 1)
                self._meta_add(c, "dives", 1)
                node_id, sentence = self._push(c, parent["id"], toks, focus,
                                               parent["depth"] + 1, coh, branch)
                result = {"kind": "dive", "action": action, "thought": sentence,
                          "sentence": sentence, "focus": focus,
                          "parent_sentence": parent["sentence"],
                          "depth": parent["depth"] + 1,
                          "coherence": round(coh, 3), "branch": bool(branch),
                          "constituent_features": {k: round(v, 3) for k, v in pick["features"].items()},
                          "proposition": self._proposition(c, toks)}
            stack = self._stack(c)
            result["stack"] = [n["sentence"] for n in stack]
            result["chain"] = [{"sentence": n["sentence"], "focus": n["focus"],
                                "depth": n["depth"]} for n in stack]
            # its own sentence becomes lived language, weakly
            self._ingest(c, result["sentence"], weight=0.25)
            return result

    def chain(self, limit=30):
        with self.lock, self._db() as c:
            stack = self._stack(c)
            recent = [dict(r) for r in c.execute(
                "SELECT * FROM sent_node ORDER BY id DESC LIMIT ?", (limit,))]
            return {"stack": [{"sentence": n["sentence"], "focus": n["focus"],
                               "depth": n["depth"], "coherence": n["coherence"]} for n in stack],
                    "recent": [{"sentence": n["sentence"], "focus": n["focus"],
                                "depth": n["depth"], "parent": n["parent"],
                                "branch": n["branch"]} for r in [recent] for n in reversed(r)]}
    def stats(self):
        with self.lock, self._db() as c:
            stack = self._stack(c)
            nodes = c.execute("SELECT COUNT(*) n, COALESCE(MAX(depth),0) d FROM sent_node").fetchone()
            return {"sentences_thought": nodes["n"], "max_depth": nodes["d"],
                    "stack_depth": len(stack),
                    "current_sentence": stack[-1]["sentence"] if stack else None,
                    "dives": int(self._meta(c, "dives")), "roots": int(self._meta(c, "roots")),
                    "branches": int(self._meta(c, "branches")),
                    "backtracks": int(self._meta(c, "backtracks")),
                    "dead_ends": int(self._meta(c, "dead_ends")),
                    "ingested_sentences": int(self._meta(c, "ingested_sentences")),
                    "constituent_weights": {k: round(v, 3) for k, v in self._weights(c).items()},
                    "chain": self.chain()["stack"]}
