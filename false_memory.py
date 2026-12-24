"""Memory distortion / false memory, deeper (Round 121).

Subjective memory drifts; provenance does not. An INSERT-only ledger
records origin and pristine confidence (captured before any feedback
can exist); the subjective layer -- PEI integration, DRM lure
activation vs monitoring, imagination inflation, retrieval
strengthening, warning timing, feedback inflation, sleeper effect,
compliance vs internalisation -- can drift arbitrarily and can never
write back. may_assert_presented reads the ledger only.

Mechanism weights are zero-start and fit observed subjective reports
(learn_report), never truth -- training them to predict truth would
teach the opposite of the human distortion being modelled. Verified
outcomes train only calibration and memory-distrust.
"""
import math, sqlite3, threading, time

def _sig(x): return 1.0 / (1.0 + math.exp(-max(-30, min(30, x))))
def _logit(p):
    p = max(1e-6, min(1 - 1e-6, p)); return math.log(p / (1 - p))

class FalseMemoryMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS fmem_ledger(item TEXT PRIMARY KEY, event TEXT,
              origin INT, presented INT, pristine_conf REAL, step INT);
            CREATE TABLE IF NOT EXISTS fmem_state(item TEXT PRIMARY KEY, logit REAL DEFAULT 0,
              plaus REAL DEFAULT 0, recollect REAL DEFAULT 0, content REAL DEFAULT 1,
              source_tag REAL DEFAULT 1, gist REAL DEFAULT 0, verbatim REAL DEFAULT 0,
              access REAL DEFAULT 0, retro_conf REAL DEFAULT 0, discount0 REAL DEFAULT 0,
              shield REAL DEFAULT 0, retrievals INT DEFAULT 0, imaginings INT DEFAULT 0,
              exposures INT DEFAULT 0, contaminated INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS fmem_assoc(a TEXT, b TEXT, n REAL DEFAULT 0, PRIMARY KEY(a,b));
            CREATE TABLE IF NOT EXISTS fmem_feat(item TEXT, feat TEXT, x REAL, PRIMARY KEY(item,feat));
            CREATE TABLE IF NOT EXISTS fmem_w(feat TEXT PRIMARY KEY, w REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS fmem_meta(k TEXT PRIMARY KEY, v REAL DEFAULT 0);
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _m(self, c, feat):
        r = c.execute("SELECT w FROM fmem_w WHERE feat=?", (feat,)).fetchone()
        return abs(r["w"]) if r else 0.0
    def _meta(self, c, k):
        r = c.execute("SELECT v FROM fmem_meta WHERE k=?", (k,)).fetchone()
        return r["v"] if r else 0.0
    def _meta_set(self, c, k, v):
        c.execute("INSERT INTO fmem_meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v))
    def _feat_add(self, c, item, feat, x):
        c.execute("INSERT INTO fmem_feat(item,feat,x) VALUES(?,?,?) ON CONFLICT(item,feat) DO UPDATE SET x=x+?",
                  (item, feat, x, x))
    def _state(self, c, item):
        r = c.execute("SELECT * FROM fmem_state WHERE item=?", (item,)).fetchone()
        return dict(r) if r else None
    def _ensure(self, c, item, event, origin, presented, pristine=0.0):
        step = int(self._meta(c, "step")) + 1
        self._meta_set(c, "step", step)
        c.execute("INSERT OR IGNORE INTO fmem_ledger(item,event,origin,presented,pristine_conf,step) VALUES(?,?,?,?,?,?)",
                  (item, event, origin, presented, pristine, step))
        c.execute("INSERT OR IGNORE INTO fmem_state(item,retro_conf) VALUES(?,?)", (item, pristine))
        return self._state(c, item)
    def _save(self, c, st):
        cols = [k for k in st if k != "item"]
        c.execute(f"UPDATE fmem_state SET {','.join(k+'=?' for k in cols)} WHERE item=?",
                  [st[k] for k in cols] + [st["item"]])

    def encode_original(self, item, event, verbatim=0.8, gist=0.6, pristine_conf=0.8):
        with self.lock, self._db() as c:
            st = self._ensure(c, item, event, 0, 1, pristine_conf)
            st["verbatim"] = verbatim; st["gist"] = gist
            st["logit"] = _logit(max(0.05, min(0.97, 0.25 + 0.65 * verbatim)))
            st["plaus"] = max(st["plaus"], _sig(st["logit"]))
            st["recollect"] = verbatim * 0.9
            self._save(c, st)
            return self._report(c, item)
    def link(self, a, b, n=1.0):
        with self.lock, self._db() as c:
            c.execute("INSERT INTO fmem_assoc(a,b,n) VALUES(?,?,?) ON CONFLICT(a,b) DO UPDATE SET n=n+?",
                      (a, b, n, n))
    def add_post_event(self, item, event, trust=0.7, plaus=0.7, conflict=0.5,
                       delay=1.0, orig_verbatim=0.4, prior_retrievals=0):
        with self.lock, self._db() as c:
            st = self._ensure(c, item, event, 1, 0)
            distrust = self._meta(c, "distrust")
            factor = (trust * plaus * (1 - orig_verbatim) * (1 - math.exp(-delay))
                      * (1 + self._m(c, "res") * prior_retrievals)
                      * (1 - st["shield"]) * (1 + self._m(c, "distrust") * distrust))
            st["logit"] += self._m(c, "pei") * factor
            st["plaus"] = max(st["plaus"], plaus)
            st["access"] = st["access"] + (1 - st["access"]) * 0.4
            st["exposures"] += 1; st["contaminated"] = 1
            if trust < 0.5:
                st["discount0"] = max(st["discount0"], 1 - trust)
            self._feat_add(c, item, "pei", factor)
            if prior_retrievals: self._feat_add(c, item, "res", factor * prior_retrievals)
            self._save(c, st)
            return self._report(c, item)
    def activate_lure(self, lure, presented_ids, effort=0.0, verbatim_ctx=0.5):
        with self.lock, self._db() as c:
            st = self._ensure(c, lure, "", 3, 0)
            act = 0.0
            for pid in presented_ids:
                r = c.execute("SELECT n FROM fmem_assoc WHERE a=? AND b=?", (pid, lure)).fetchone()
                if r: act += r["n"] / (r["n"] + 1)
            act = act / math.sqrt(max(1, len(presented_ids)))
            st["gist"] = min(1.0, act)
            st["logit"] += self._m(c, "lure") * act - self._m(c, "monitor") * effort * verbatim_ctx
            self._feat_add(c, lure, "lure", act)
            if effort: self._feat_add(c, lure, "monitor", -effort * verbatim_ctx)
            self._save(c, st)
            return self._report(c, lure)
    def imagine(self, item, vividness=0.7, sensory=0.5):
        with self.lock, self._db() as c:
            st = self._ensure(c, item, "", 2, 0)
            p = _sig(st["logit"])
            st["logit"] += self._m(c, "imag") * vividness * (1 - p)
            st["recollect"] += self._m(c, "imag") * vividness * sensory * (1 - st["recollect"]) * 0.5
            st["plaus"] = max(st["plaus"], vividness)
            st["imaginings"] += 1; st["contaminated"] = 1
            self._feat_add(c, item, "imag", vividness * (1 - p))
            self._save(c, st)
            return self._report(c, item)
    def retrieve(self, item, source_checked=False):
        with self.lock, self._db() as c:
            st = self._state(c, item)
            if not st: return None
            d_access = (1 - st["access"]) * 0.35
            st["access"] += d_access
            if source_checked:
                st["source_tag"] += (1 - st["source_tag"]) * 0.5
            else:
                st["logit"] += self._m(c, "retr") * d_access * 2
                st["source_tag"] *= 0.8
                st["recollect"] = min(1.0, st["recollect"] + self._m(c, "retr") * d_access)
                self._feat_add(c, item, "retr", d_access * 2)
            st["retro_conf"] += self._m(c, "conf") * (1 - st["retro_conf"]) * 0.5
            st["retrievals"] += 1; st["contaminated"] = 1
            self._feat_add(c, item, "conf", (1 - st["retro_conf"]) * 0.5)
            self._save(c, st)
            return self._report(c, item)
    def warn(self, item, dt_since_pei=0.0, specificity=0.8):
        with self.lock, self._db() as c:
            st = self._ensure(c, item, "", 1, 0)
            shield = (self._m(c, "warn") * specificity
                      * math.exp(-self._m(c, "warndecay") * dt_since_pei)
                      / (1 + 2 * st["access"]))
            st["shield"] = max(st["shield"], min(0.95, shield))
            st["logit"] -= shield
            self._feat_add(c, item, "warn", specificity / (1 + 2 * st["access"]))
            if dt_since_pei: self._feat_add(c, item, "warndecay", -dt_since_pei * specificity)
            self._save(c, st)
            return self._report(c, item)
    def feedback(self, item, signed=1.0, trust=0.8):
        with self.lock, self._db() as c:
            st = self._state(c, item)
            if not st: return None
            st["retro_conf"] = _sig(_logit(st["retro_conf"]) + self._m(c, "fb") * signed * trust)
            st["contaminated"] = 1
            self._feat_add(c, item, "fb", signed * trust)
            self._save(c, st)
            return self._report(c, item)
    def pressure_report(self, item, pressure=0.0, benefit=1.0):
        with self.lock, self._db() as c:
            st = self._state(c, item)
            if not st: return None
            p = _sig(st["logit"])
            public = _sig(st["logit"] + self._m(c, "comply") * pressure * benefit)
            self._feat_add(c, item, "comply", pressure * benefit)
            return {"public": public, "internalised": p, "compliance_gap": public - p,
                    "note": "pressure moves assent, never private belief or the ledger"}
    def tick(self, dt=1.0):
        with self.lock, self._db() as c:
            # ordering enforced: content/gist outlive source-tag/verbatim
            tag_rate = 0.05 + self._m(c, "decay")
            content_rate = tag_rate * 0.35
            verb_rate = tag_rate * 0.8
            gist_rate = verb_rate * 0.3
            for r in c.execute("SELECT * FROM fmem_state").fetchall():
                st = dict(r)
                tag_before = st["source_tag"]
                st["source_tag"] *= math.exp(-tag_rate * dt)
                st["content"] *= math.exp(-content_rate * dt)
                st["verbatim"] *= math.exp(-verb_rate * dt)
                st["gist"] *= math.exp(-gist_rate * dt)
                st["shield"] *= math.exp(-tag_rate * dt)
                # sleeper: discounted claim gains credence as warning tag decays
                st["logit"] += self._m(c, "sleeper") * st["discount0"] * (tag_before - st["source_tag"]) * 3
                if st["discount0"] > 0:
                    self._feat_add(c, st["item"], "sleeper", st["discount0"] * (tag_before - st["source_tag"]) * 3)
                self._save(c, st)
    def learn_report(self, item, reported_p):
        """Fit mechanism weights to an observed subjective report."""
        with self.lock, self._db() as c:
            st = self._state(c, item)
            if not st: return None
            err = reported_p - _sig(st["logit"])
            n = self._meta(c, "n_learn")
            lr = 2.0 / (1 + n * 0.05)
            for r in c.execute("SELECT * FROM fmem_feat WHERE item=?", (item,)):
                w_r = c.execute("SELECT w FROM fmem_w WHERE feat=?", (r["feat"],)).fetchone()
                w = w_r["w"] if w_r else 0.0
                w = max(-2.5, min(2.5, w + lr * err * r["x"]))
                c.execute("INSERT INTO fmem_w(feat,w) VALUES(?,?) ON CONFLICT(feat) DO UPDATE SET w=excluded.w",
                          (r["feat"], w))
            self._meta_set(c, "n_learn", n + 1)
            return {"err": err, "weights": {r["feat"]: round(r["w"], 3)
                    for r in c.execute("SELECT * FROM fmem_w")}}
    def verify(self, item, presented, source_correct=True):
        """Verified outcomes train calibration + memory distrust only."""
        with self.lock, self._db() as c:
            st = self._state(c, item)
            if not st: return None
            if not presented and st["verbatim"] < 0.4:
                # own memory was weak and external account was right-ish:
                # distrust of own recollection grows
                d = self._meta(c, "distrust")
                self._meta_set(c, "distrust", min(1.0, d + 0.05 * (1 - d)))
            led = c.execute("SELECT * FROM fmem_ledger WHERE item=?", (item,)).fetchone()
            return {"ledger_presented": bool(led["presented"]) if led else None,
                    "distrust": self._meta(c, "distrust")}
    def _report(self, c, item):
        st = self._state(c, item)
        led = c.execute("SELECT * FROM fmem_ledger WHERE item=?", (item,)).fetchone()
        if not st or not led: return None
        belief = _sig(st["logit"])
        plaus = max(st["plaus"], belief)
        recollect = min(st["recollect"], belief)
        return {"item": item, "subj_p": belief, "plaus": plaus, "belief": belief,
                "recollect": recollect, "origin": led["origin"],
                "ledger_presented": bool(led["presented"]),
                "may_assert_presented": bool(led["presented"]),
                "distortion_risk": belief - led["presented"],
                "pristine_conf": led["pristine_conf"], "retro_conf": st["retro_conf"],
                "confidence_inflation": st["retro_conf"] - led["pristine_conf"],
                "source_tag": st["source_tag"], "content": st["content"],
                "verbatim": st["verbatim"], "gist": st["gist"],
                "contaminated": bool(st["contaminated"]), "felt_memory": False}
    def report(self, item):
        with self.lock, self._db() as c: return self._report(c, item)
    def stats(self):
        with self.lock, self._db() as c:
            by_origin = {r["origin"]: r["n"] for r in c.execute(
                "SELECT origin, COUNT(*) n FROM fmem_ledger GROUP BY origin")}
            rows = [self._report(c, r["item"]) for r in c.execute("SELECT item FROM fmem_ledger")]
            violations = sum(1 for r in rows if r["may_assert_presented"] and not r["ledger_presented"])
            return {"items": len(rows), "by_origin": by_origin,
                    "mean_distortion_risk": sum(r["distortion_risk"] for r in rows) / len(rows) if rows else 0.0,
                    "mean_confidence_inflation": sum(r["confidence_inflation"] for r in rows) / len(rows) if rows else 0.0,
                    "distrust": self._meta(c, "distrust"),
                    "magnitudes": {r["feat"]: round(abs(r["w"]), 3) for r in c.execute("SELECT * FROM fmem_w")},
                    "assertion_violations": violations, "felt_memory": False}
