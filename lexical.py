"""Lexical processing: incremental surprisal + commitment-weighted
reanalysis, activation competition, sense ambiguity, tip-of-the-tongue,
self-monitoring by comprehension mismatch, situation-model coherence,
rate adaptation. Opaque token IDs, numeric only, zero-start.

Comprehension is incremental and predictive: per-token cost tracks
surprisal -log P(w|context) and entropy; garden-path reanalysis cost is
belief-update magnitude weighted by prior commitment, not lexical
surprisal alone. Lexical access is competitive: cohort candidates,
frequency resting level, priming spreading to associates, margin-based
latency proxy. Ambiguous tokens carry plastic sense posteriors from
context clusters. Production separates lemma (meaning) from form access;
TOT is lemma preserved with form transmission decayed by infrequency/
staleness, thresholds learned from own success distribution. Self-
monitoring runs own output through the comprehension model and detects
slips by mismatch. Situation model coherence with bridging inference and
segment-shift cost. Rate capacity adapts per source with partial
transfer; load = rate x difficulty / capacity. No stored sentences,
templates, or keywords; caller owns any string mapping.
"""
import json, math, sqlite3, threading
from collections import defaultdict

class LexicalMind:
    def __init__(self, db_path):
        self.db_path, self.lock = db_path, threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS lex_freq(tok INT PRIMARY KEY,
              n REAL DEFAULT 0, last INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS lex_trans(a INT, b INT,
              n REAL DEFAULT 0, PRIMARY KEY(a,b));
            CREATE TABLE IF NOT EXISTS lex_assoc(a INT, b INT,
              w REAL DEFAULT 0, PRIMARY KEY(a,b));
            CREATE TABLE IF NOT EXISTS lex_sense(tok INT, sense INT,
              centroid TEXT, n REAL DEFAULT 0, PRIMARY KEY(tok,sense));
            CREATE TABLE IF NOT EXISTS lex_form(concept INT, form INT,
              w REAL DEFAULT 0, last INT DEFAULT 0,
              PRIMARY KEY(concept,form));
            CREATE TABLE IF NOT EXISTS lex_act(tok INT PRIMARY KEY,
              act REAL, step INT);
            CREATE TABLE IF NOT EXISTS lex_rate(source TEXT PRIMARY KEY,
              capacity REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS lex_sit(id INT PRIMARY KEY,
              vec TEXT DEFAULT '{}');
            CREATE TABLE IF NOT EXISTS lex_meta(k TEXT PRIMARY KEY, v REAL);
            INSERT OR IGNORE INTO lex_sit(id) VALUES(1);""")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _meta(self, db, k, d=0.0):
        r = db.execute("SELECT v FROM lex_meta WHERE k=?", (k,)).fetchone()
        return r[0] if r else d

    def _set_meta(self, db, k, v):
        db.execute("INSERT INTO lex_meta VALUES(?,?) ON CONFLICT(k) "
                   "DO UPDATE SET v=?", (k, v, v))

    def _step(self, db):
        s = self._meta(db, "step") + 1
        self._set_meta(db, "step", s)
        return int(s)

    def _welford(self, db, key, x):
        n = self._meta(db, key + "_n") + 1
        m = self._meta(db, key + "_m")
        d = x - m; m += d / n
        m2 = self._meta(db, key + "_m2") + d * (x - m)
        for k, v in ((key + "_n", n), (key + "_m", m), (key + "_m2", m2)):
            self._set_meta(db, k, v)

    def _thresh(self, db, key, sign=1):
        n, m = self._meta(db, key + "_n"), self._meta(db, key + "_m")
        if n < 3:
            return None
        return m + sign * math.sqrt(self._meta(db, key + "_m2") / n)

    def _dist(self, db, prev):
        rows = db.execute("SELECT b,n FROM lex_trans WHERE a=?",
                          (prev,)).fetchall()
        tot_f = db.execute("SELECT COALESCE(SUM(n),0) FROM lex_freq"
                           ).fetchone()[0]
        prior = {r[0]: r[1] / tot_f for r in
                 db.execute("SELECT tok,n FROM lex_freq")} if tot_f else {}
        tot = sum(r[1] for r in rows); alpha = 1.0
        p = {b: (n + alpha * prior.get(b, 0)) / (tot + alpha)
             for b, n in rows}
        for b, pr in prior.items():
            p.setdefault(b, alpha * pr / (tot + alpha))
        s = sum(p.values()) or 1.0
        return {b: v / s for b, v in p.items()}

    def observe(self, token_ids, source="s", rate=None, success=True):
        out, prev, ctx = [], None, defaultdict(float)
        with self.lock, self._db() as db:
            for tok in token_ids:
                step = self._step(db)
                p = self._dist(db, prev) if prev is not None else {}
                pt = p.get(tok, 1e-9)
                ent = -sum(v * math.log2(v) for v in p.values() if v > 0)
                commit = max(p.values()) if p else 0.0
                p_after = self._dist(db, tok)
                kl = sum(v * math.log2(v / max(p.get(k, 1e-9), 1e-9))
                         for k, v in p_after.items() if v > 0)
                out.append({"tok": tok, "surprisal": -math.log2(pt),
                            "entropy": ent, "commitment": commit,
                            "reanalysis": commit * max(0.0, kl),
                            "senses": self._sense_post(db, tok, ctx)})
                self._learn(db, prev, tok, ctx, step)
                prev = tok
                for k in list(ctx):
                    ctx[k] *= 0.7
                ctx[tok] += 1.0
            load = self._rate(db, source, rate, out, success)
        return {"trace": out,
                "mean_surprisal": sum(o["surprisal"] for o in out)
                                  / max(1, len(out)),
                "load": load, "situation": self._situation(token_ids)}

    def _learn(self, db, prev, tok, ctx, step):
        db.execute("INSERT INTO lex_freq VALUES(?,1,?) ON CONFLICT(tok) "
                   "DO UPDATE SET n=n+1,last=?", (tok, step, step))
        if prev is not None:
            db.execute("INSERT INTO lex_trans VALUES(?,?,1) "
                       "ON CONFLICT(a,b) DO UPDATE SET n=n+1", (prev, tok))
        for c, w in ctx.items():
            if c != tok:
                db.execute("INSERT INTO lex_assoc VALUES(?,?,?) "
                           "ON CONFLICT(a,b) DO UPDATE SET w=w+?",
                           (c, tok, 0.1 * w, 0.1 * w))
        self._sense_update(db, tok, ctx)
        self._prime(db, tok, 1.0, step)

    def _sense_post(self, db, tok, ctx):
        rows = db.execute("SELECT sense,centroid,n FROM lex_sense "
                          "WHERE tok=?", (tok,)).fetchall()
        if not rows or not ctx:
            return {}
        sc = {}
        for sense, cent, n in rows:
            c = {int(k): v for k, v in json.loads(cent).items()}
            dot = sum(ctx.get(k, 0) * v for k, v in c.items())
            sc[sense] = dot / (math.sqrt(sum(v * v for v in c.values()))
                               + 1e-9) + 0.1 * math.log1p(n)
        m = max(sc.values())
        e = {k: math.exp(v - m) for k, v in sc.items()}
        return {k: round(v / sum(e.values()), 3) for k, v in e.items()}

    def _sense_update(self, db, tok, ctx):
        if not ctx:
            return
        post = self._sense_post(db, tok, ctx)
        best = max(post, key=post.get) if post else None
        # spawn by context fit (cosine to best centroid), not posterior:
        # a single sense always has posterior 1.0 and would never split
        fit = None
        if best is not None:
            cent = {int(k): v for k, v in json.loads(db.execute(
                "SELECT centroid FROM lex_sense WHERE tok=? AND sense=?",
                (tok, best)).fetchone()[0]).items()}
            dot = sum(ctx.get(k, 0) * v for k, v in cent.items())
            fit = dot / ((math.sqrt(sum(v * v for v in ctx.values())) + 1e-9)
                         * (math.sqrt(sum(v * v for v in cent.values()))
                            + 1e-9))
        if best is None or (fit is not None and fit < 0.5
                            and len(post) < 8):
            sid = db.execute("SELECT COALESCE(MAX(sense),-1)+1 "
                             "FROM lex_sense WHERE tok=?",
                             (tok,)).fetchone()[0]
            db.execute("INSERT INTO lex_sense VALUES(?,?,?,1)",
                       (tok, sid, json.dumps(dict(ctx))))
            return
        r = db.execute("SELECT centroid,n FROM lex_sense WHERE tok=? "
                       "AND sense=?", (tok, best)).fetchone()
        c = {int(k): v for k, v in json.loads(r[0]).items()}
        n = r[1]
        for k, v in ctx.items():
            c[k] = c.get(k, 0) + (v - c.get(k, 0)) / (n + 1)
        db.execute("UPDATE lex_sense SET centroid=?,n=n+1 WHERE tok=? "
                   "AND sense=?", (json.dumps(c), tok, best))

    def _prime(self, db, tok, amount, step):
        db.execute("INSERT INTO lex_act VALUES(?,?,?) ON CONFLICT(tok) "
                   "DO UPDATE SET act=act+?,step=?",
                   (tok, amount, step, amount, step))
        for b, w in db.execute("SELECT b,w FROM lex_assoc WHERE a=? "
                               "ORDER BY w DESC LIMIT 20", (tok,)):
            db.execute("INSERT INTO lex_act VALUES(?,?,?) ON CONFLICT(tok) "
                       "DO UPDATE SET act=act+?,step=?",
                       (b, amount * w / (1 + w), step,
                        amount * w / (1 + w), step))

    def activate(self, cue_ids, context_prev=None):
        with self.lock, self._db() as db:
            step = self._meta(db, "step")
            act = defaultdict(float)
            for tok, n in db.execute("SELECT tok,n FROM lex_freq"):
                act[tok] += math.log1p(n)
            for cue in cue_ids:
                for b, w in db.execute("SELECT b,w FROM lex_assoc "
                                       "WHERE a=?", (cue,)):
                    act[b] += w / (1 + w)
            if context_prev is not None:
                for b, p in self._dist(db, context_prev).items():
                    act[b] += 2.0 * p
            for tok, a, st in db.execute("SELECT tok,act,step FROM lex_act"):
                act[tok] += a * math.exp(-(step - st) / 50.0)
            ranked = sorted(act.items(), key=lambda kv: -kv[1])
            top = ranked[:5]
            margin = (top[0][1] - top[1][1]) if len(top) > 1 else top[0][1]
            tot = sum(x for _, x in top if x > 0) or 1.0
            competition = -sum((v / tot) * math.log2(v / tot)
                               for _, v in top if v > 0)
            return {"candidates": top, "margin": margin,
                    "latency_proxy": 1.0 / (0.1 + abs(margin)),
                    "competition": competition}

    def learn_pair(self, concept, form):
        with self.lock, self._db() as db:
            step = self._step(db)
            db.execute("INSERT INTO lex_form VALUES(?,?,1,?) "
                       "ON CONFLICT(concept,form) DO UPDATE SET w=w+1,last=?",
                       (concept, form, step, step))

    def produce(self, concept, cue_ids=()):
        with self.lock, self._db() as db:
            step = self._meta(db, "step")
            rows = db.execute("SELECT form,w,last FROM lex_form "
                              "WHERE concept=?", (concept,)).fetchall()
            if not rows:
                return {"form": None, "tot": False, "reason": "unknown"}
            scored = []
            for form, w, last in rows:
                lemma = math.log1p(w)
                # strength protects transmission: frequent links decay slower
                transmit = w / (1 + w) * math.exp(
                    -(step - last) / (200.0 * (1 + math.log1p(w))))
                cue = 0.0
                if cue_ids:
                    cue = sum(r[0] for r in db.execute(
                        "SELECT w FROM lex_assoc WHERE b=? AND a IN (%s)"
                        % ",".join("?" * len(cue_ids)),
                        (form, *cue_ids)))
                scored.append((form, lemma,
                               lemma * transmit + 0.5 * cue / (1 + cue)))
            scored.sort(key=lambda x: -x[1])
            form, lemma, form_act = scored[0]
            thr = self._thresh(db, "succ", sign=-2)  # success acts ramp
            # during learning; mean-2sd is the robust floor
            tot = thr is not None and form_act < thr
            return {"form": None if tot else form, "tot": tot,
                    "lemma_act": lemma, "form_act": form_act,
                    "interloper": scored[1][0] if len(scored) > 1 else None,
                    "imminence": form_act / thr if thr else None}

    def confirm_production(self, concept, form, success):
        if success:
            r = self.produce(concept)
            with self.lock, self._db() as db:
                self._welford(db, "succ", r["form_act"])
            self.learn_pair(concept, form)

    def monitor(self, intended, produced, accepted=None):
        with self.lock, self._db() as db:
            def cost(seq):
                prev, tot = None, 0.0
                for t in seq:
                    if prev is not None:
                        tot += -math.log2(self._dist(db, prev).get(t, 1e-9))
                    prev = t
                return tot / max(1, len(seq) - 1)
            mismatch = cost(produced) - cost(intended) + \
                sum(a != b for a, b in zip(intended, produced))
            thr = self._thresh(db, "mon", sign=+1)
            detected = mismatch > (thr if thr is not None else 0.0)
            if accepted:
                self._welford(db, "mon", mismatch)
            return {"mismatch": mismatch, "detected": detected,
                    "repair": intended if detected else produced}

    def _situation(self, token_ids):
        with self.lock, self._db() as db:
            sit = {int(k): v for k, v in json.loads(db.execute(
                "SELECT vec FROM lex_sit WHERE id=1").fetchone()[0]).items()}
            chunk = defaultdict(float)
            for t in token_ids:
                chunk[t] += 1.0
            dot = sum(chunk.get(k, 0) * v for k, v in sit.items())
            coh = dot / ((math.sqrt(sum(v * v for v in chunk.values()))
                          + 1e-9)
                         * (math.sqrt(sum(v * v for v in sit.values()))
                            + 1e-9)) if sit else 1.0
            bridge = None
            if coh < 0.3 and sit:
                cand = defaultdict(lambda: [0.0, 0.0])
                for a, b, w in db.execute("SELECT a,b,w FROM lex_assoc"):
                    if a in chunk:
                        cand[b][0] = max(cand[b][0], w)
                    if a in sit:
                        cand[b][1] = max(cand[b][1], w)
                bridge = max(cand, key=lambda m: min(cand[m]), default=None)
            for k in list(sit):
                sit[k] *= 0.8 if coh >= 0.3 else 0.2
            for k, v in chunk.items():
                sit[k] = sit.get(k, 0) + v
            db.execute("UPDATE lex_sit SET vec=? WHERE id=1",
                       (json.dumps(sit),))
            return {"coherence": coh, "shift_cost": 1 - coh,
                    "bridge_via": bridge}

    def _rate(self, db, source, rate, trace, success):
        if rate is None:
            return None
        for src in (source, "*"):
            r = db.execute("SELECT capacity,n FROM lex_rate WHERE source=?",
                           (src,)).fetchone()
            cap, n = (r[0], r[1]) if r else (rate, 0)
            cap += (rate - cap) / (n + 2) if success else -0.05 * cap
            db.execute("INSERT INTO lex_rate VALUES(?,?,?) "
                       "ON CONFLICT(source) DO UPDATE SET capacity=?,n=?",
                       (src, cap, n + 1, cap, n + 1))
        r = db.execute("SELECT capacity,n FROM lex_rate WHERE source=?",
                       (source,)).fetchone()
        g = db.execute("SELECT capacity FROM lex_rate WHERE source='*'"
                       ).fetchone()[0]
        eff = (r[1] * r[0] + g) / (r[1] + 1)
        ms = sum(o["surprisal"] for o in trace) / max(1, len(trace))
        return rate * ms / max(eff, 1e-9)

    def rate_capacity(self, source):
        with self._db() as db:
            r = db.execute("SELECT capacity,n FROM lex_rate WHERE source=?",
                           (source,)).fetchone()
            g = db.execute("SELECT capacity FROM lex_rate WHERE source='*'"
                           ).fetchone()
            if not r:
                return g[0] if g else 0.0
            return (r[1] * r[0] + (g[0] if g else 0.0)) / (r[1] + 1)

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0]
            return {"tokens": q("SELECT COUNT(*) FROM lex_freq"),
                    "transitions": q("SELECT COUNT(*) FROM lex_trans"),
                    "associations": q("SELECT COUNT(*) FROM lex_assoc"),
                    "senses": q("SELECT COUNT(*) FROM lex_sense"),
                    "ambiguous_tokens": q(
                        "SELECT COUNT(*) FROM (SELECT tok FROM lex_sense "
                        "GROUP BY tok HAVING COUNT(*)>1)"),
                    "form_links": q("SELECT COUNT(*) FROM lex_form")}
