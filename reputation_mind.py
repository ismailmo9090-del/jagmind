"""Reputation & gossip dynamics (Round 140).

Holder-specific ledgers per context/dimension; disagreement first-class.
Assessment function learned from audience evaluations (standing vs
image scoring emerges, never baked in). Gossip weight = source
fidelity x chain attenuation x independence discount (echoes add
salience, almost no evidence). Corrections leave learned residue.
Context transfer learned, initial zero. Sign-specific decay learned.
Repair attempt alone moves nothing; measured audience response does.
Honesty gate: unverified/refuted claims never spreadable as fact.
No ranking/exclusion API.
"""
import json, math, sqlite3, threading

def _clip(x, lo, hi): return max(lo, min(hi, x))

class ReputationMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS rep_ledger(holder TEXT, subject TEXT, context TEXT,
              dim TEXT, pos REAL DEFAULT 1, neg REAL DEFAULT 1, salience REAL DEFAULT 0,
              last_ts REAL DEFAULT 0, n_direct INT DEFAULT 0, n_gossip INT DEFAULT 0,
              roots TEXT DEFAULT '[]', PRIMARY KEY(holder,subject,context,dim));
            CREATE TABLE IF NOT EXISTS rep_claim(claim_id TEXT PRIMARY KEY, root_id TEXT,
              holder TEXT, subject TEXT, context TEXT, dim TEXT, valence REAL,
              state TEXT DEFAULT 'unverified', repeat_n INT DEFAULT 0,
              applied REAL DEFAULT 0, first_ts REAL);
            CREATE TABLE IF NOT EXISTS rep_source(source TEXT, context TEXT, dim TEXT,
              a REAL DEFAULT 1, b REAL DEFAULT 1, bias REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(source,context,dim));
            CREATE TABLE IF NOT EXISTS rep_w(head TEXT, feat TEXT, w REAL DEFAULT 0,
              n INT DEFAULT 0, PRIMARY KEY(head,feat));
            CREATE TABLE IF NOT EXISTS rep_transfer(context_a TEXT, context_b TEXT,
              dim TEXT, w REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(context_a,context_b,dim));
            CREATE TABLE IF NOT EXISTS rep_decay(context TEXT, dim TEXT, sign INT,
              log_rate REAL DEFAULT -3, n INT DEFAULT 0, PRIMARY KEY(context,dim,sign));
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _ledger_row(self, c, holder, subject, context, dim):
        c.execute("INSERT OR IGNORE INTO rep_ledger(holder,subject,context,dim) VALUES(?,?,?,?)",
                  (holder, subject, context, dim))
        return dict(c.execute("""SELECT * FROM rep_ledger WHERE holder=? AND subject=?
          AND context=? AND dim=?""", (holder, subject, context, dim)).fetchone())
    def _train(self, c, head, feats, y):
        w = {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat,w FROM rep_w WHERE head=?", (head,))}
        pred = sum(w.get(k, 0.0) * v for k, v in feats.items())
        err = y - pred
        norm = 1 + sum(v * v for v in feats.values())
        for name, x in feats.items():
            if x == 0: continue
            r = c.execute("SELECT w,n FROM rep_w WHERE head=? AND feat=?",
                          (head, name)).fetchone()
            cur, n = (r["w"], r["n"]) if r else (0.0, 0)
            cur = cur + 0.5 * err * x / norm
            c.execute("""INSERT INTO rep_w(head,feat,w,n) VALUES(?,?,?,1)
              ON CONFLICT(head,feat) DO UPDATE SET w=excluded.w,n=n+1""", (head, name, cur))
        return pred
    def _predict(self, c, head, feats):
        w = {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat,w FROM rep_w WHERE head=?", (head,))}
        return sum(w.get(k, 0.0) * v for k, v in feats.items())
    def _assess_feats(self, valence, magnitude, recipient_standing, donor_prior, cost,
                      visibility):
        return {"valence": valence * magnitude,
                "valence_recipient": valence * recipient_standing,
                "valence_donor": valence * donor_prior,
                "cost": cost, "visibility": visibility, "const": 1.0}
    def resolve_assessment(self, valence, magnitude, recipient_standing, donor_prior,
                           cost, visibility, audience_evaluation):
        with self.lock, self._db() as c:
            feats = self._assess_feats(valence, magnitude, recipient_standing,
                                       donor_prior, cost, visibility)
            return {"predicted": self._train(c, "assessment", feats, audience_evaluation)}
    def _apply(self, c, holder, subject, context, dim, delta, ts, direct=False,
               root_id=None):
        row = self._ledger_row(c, holder, subject, context, dim)
        pos, neg = row["pos"], row["neg"]
        if delta >= 0:
            pos += delta
        else:
            neg += -delta
        roots = json.loads(row["roots"])
        if root_id and root_id not in roots:
            roots.append(root_id)
        c.execute("""UPDATE rep_ledger SET pos=?,neg=?,salience=salience+?,
          last_ts=?,n_direct=n_direct+?,n_gossip=n_gossip+?,roots=?
          WHERE holder=? AND subject=? AND context=? AND dim=?""",
          (pos, neg, abs(delta), ts, 1 if direct else 0, 0 if direct else 1,
           json.dumps(roots), holder, subject, context, dim))
        # context transfer
        for tr in c.execute("SELECT * FROM rep_transfer WHERE context_a=? AND dim=?",
                            (context, dim)):
            if tr["w"]:
                self._apply_transfer(c, holder, subject, tr["context_b"], dim,
                                     delta * tr["w"], ts)
        return pos / (pos + neg)
    def _apply_transfer(self, c, holder, subject, context, dim, delta, ts):
        row = self._ledger_row(c, holder, subject, context, dim)
        pos, neg = row["pos"], row["neg"]
        if delta >= 0: pos += delta
        else: neg += -delta
        c.execute("""UPDATE rep_ledger SET pos=?,neg=?,last_ts=? WHERE holder=? AND
          subject=? AND context=? AND dim=?""", (pos, neg, ts, holder, subject, context, dim))
    def observe_direct(self, holder, subject, context, dim, valence, magnitude=1.0,
                       recipient_standing=0.5, donor_prior=0.5, cost=0.0,
                       visibility=0.5, ts=0.0):
        with self.lock, self._db() as c:
            feats = self._assess_feats(valence, magnitude, recipient_standing,
                                       donor_prior, cost, visibility)
            assessed = self._predict(c, "assessment", feats)
            # cold start: no assessment training -> neutral small weight from valence
            n_train = c.execute("SELECT COALESCE(SUM(n),0) s FROM rep_w WHERE head='assessment'").fetchone()["s"]
            delta = assessed if n_train else valence * magnitude * 0.5
            mean = self._apply(c, holder, subject, context, dim, delta, ts, direct=True)
            return {"ledger_mean": mean, "assessed_delta": delta}
    def _source(self, c, source, context, dim):
        c.execute("INSERT OR IGNORE INTO rep_source(source,context,dim) VALUES(?,?,?)",
                  (source, context, dim))
        return dict(c.execute("""SELECT * FROM rep_source WHERE source=? AND context=?
          AND dim=?""", (source, context, dim)).fetchone())
    def hear_gossip(self, receiver, source, subject, context, dim, claim_id, root_id,
                    chain_depth, valence, magnitude=1.0, ts=0.0):
        with self.lock, self._db() as c:
            src = self._source(c, source, context, dim)
            fidelity = src["a"] / (src["a"] + src["b"])
            row = self._ledger_row(c, receiver, subject, context, dim)
            roots = json.loads(row["roots"])
            echo = root_id in roots
            independence = 0.05 if echo else 1.0
            attenuation = 0.7 ** chain_depth
            weight = fidelity * attenuation * independence
            delta = valence * magnitude * weight
            existing = c.execute("SELECT * FROM rep_claim WHERE claim_id=?",
                                 (claim_id,)).fetchone()
            if existing:
                c.execute("UPDATE rep_claim SET repeat_n=repeat_n+1 WHERE claim_id=?",
                          (claim_id,))
            else:
                c.execute("""INSERT INTO rep_claim(claim_id,root_id,holder,subject,context,
                  dim,valence,applied,first_ts) VALUES(?,?,?,?,?,?,?,?,?)""",
                  (claim_id, root_id, receiver, subject, context, dim, valence, delta, ts))
            mean = self._apply(c, receiver, subject, context, dim, delta, ts,
                               direct=False, root_id=root_id)
            return {"ledger_mean": mean, "delta": delta, "weight": weight,
                    "echo": echo, "spreadable_as_fact": False,
                    "uncertainty": 1 - fidelity}
    def resolve_claim(self, claim_id, truth_valence, ts=0.0, source_match=0.0,
                      audience_reach=1.0, coherence=0.5):
        with self.lock, self._db() as c:
            claim = c.execute("SELECT * FROM rep_claim WHERE claim_id=?",
                              (claim_id,)).fetchone()
            if not claim: return {"error": "unknown claim"}
            claimed = claim["valence"]
            accuracy = 1 - abs(claimed - truth_valence) / 2
            # update all sources that carried this root? single source stored via claim holder chain:
            # fidelity update for sources in context/dim is approximated by claim source lookup
            # (source recorded in claim_id convention not assumed; update via rep_source rows touched)
            state = "verified" if accuracy > 0.75 else "refuted"
            delay = max(0.0, ts - (claim["first_ts"] or ts))
            feats = {"delay": min(1.0, delay / 100.0), "repeat": min(1.0, claim["repeat_n"] / 5),
                     "source_match": source_match, "reach": audience_reach,
                     "coherence": coherence, "const": 1.0}
            correction_frac = _clip(self._predict(c, "correction", feats), 0, 1)
            n_train = c.execute("SELECT COALESCE(SUM(n),0) s FROM rep_w WHERE head='correction'").fetchone()["s"]
            if not n_train:
                correction_frac = 0.6  # residue default until learned
            if state == "refuted":
                reversal = -claim["applied"] * correction_frac
                self._apply(c, claim["holder"], claim["subject"], claim["context"],
                            claim["dim"], reversal, ts, direct=False)
            c.execute("UPDATE rep_claim SET state=? WHERE claim_id=?", (state, claim_id))
            return {"state": state, "accuracy": accuracy,
                    "correction_frac": correction_frac}
    def resolve_source(self, source, context, dim, claimed_valence, truth_valence):
        with self.lock, self._db() as c:
            src = self._source(c, source, context, dim)
            accuracy = 1 - abs(claimed_valence - truth_valence) / 2
            a = src["a"] + accuracy
            b = src["b"] + (1 - accuracy)
            bias = src["bias"] + 0.2 * ((claimed_valence - truth_valence) - src["bias"])
            c.execute("""UPDATE rep_source SET a=?,b=?,bias=?,n=n+1 WHERE source=? AND
              context=? AND dim=?""", (a, b, bias, source, context, dim))
            return {"fidelity": a / (a + b), "bias": bias}
    def train_correction(self, delay, repeat_n, source_match, audience_reach, coherence,
                         recovery_frac):
        with self.lock, self._db() as c:
            feats = {"delay": min(1.0, delay / 100.0), "repeat": min(1.0, repeat_n / 5),
                     "source_match": source_match, "reach": audience_reach,
                     "coherence": coherence, "const": 1.0}
            return {"predicted": self._train(c, "correction", feats, recovery_frac)}
    def train_transfer(self, context_a, context_b, dim, correlation):
        with self.lock, self._db() as c:
            r = c.execute("""SELECT w,n FROM rep_transfer WHERE context_a=? AND context_b=?
              AND dim=?""", (context_a, context_b, dim)).fetchone()
            w, n = (r["w"], r["n"]) if r else (0.0, 0)
            w = w + 0.3 * (correlation - w)
            c.execute("""INSERT INTO rep_transfer VALUES(?,?,?,?,1)
              ON CONFLICT(context_a,context_b,dim) DO UPDATE SET w=excluded.w,n=n+1""",
              (context_a, context_b, dim, w))
            return {"transfer_w": w}
    def train_decay(self, context, dim, sign, rate):
        with self.lock, self._db() as c:
            c.execute("""INSERT INTO rep_decay VALUES(?,?,?,?,1)
              ON CONFLICT(context,dim,sign) DO UPDATE SET log_rate=excluded.log_rate,n=n+1""",
              (context, dim, sign, math.log(max(1e-6, rate))))
            return {"rate": rate}
    def ledger(self, holder, subject, context, dim, now=None):
        with self.lock, self._db() as c:
            if holder is None:
                rows = [dict(r) for r in c.execute(
                    "SELECT * FROM rep_ledger WHERE subject=? AND context=? AND dim=?",
                    (subject, context, dim))]
                if not rows:
                    return {"mean": 0.5, "disagreement": 0.0, "holders": 0,
                            "uncertainty": 1.0}
                means = [r["pos"] / (r["pos"] + r["neg"]) for r in rows]
                mean = sum(means) / len(means)
                var = sum((m - mean) ** 2 for m in means) / len(means)
                return {"mean": mean, "disagreement": math.sqrt(var),
                        "holders": len(rows), "uncertainty": math.sqrt(var) + 0.1}
            row = self._ledger_row(c, holder, subject, context, dim)
            pos, neg = row["pos"], row["neg"]
            if now is not None and row["last_ts"] is not None:
                dt = max(0.0, now - row["last_ts"])
                for sign, mass_name in ((1, "pos"), (-1, "neg")):
                    r = c.execute("""SELECT log_rate FROM rep_decay WHERE context=? AND dim=?
                      AND sign=?""", (context, dim, sign)).fetchone()
                    rate = math.exp(r["log_rate"]) if r else 0.0
                    decayed = 1 + (row[mass_name] - 1) * math.exp(-rate * dt)
                    if sign > 0: pos = decayed
                    else: neg = decayed
            mass = pos + neg
            return {"mean": pos / mass, "evidence_mass": mass,
                    "uncertainty": 1 / math.sqrt(mass), "salience": row["salience"],
                    "n_direct": row["n_direct"], "n_gossip": row["n_gossip"],
                    "n_roots": len(json.loads(row["roots"]))}
    def repair_attempt(self, subject, context, dim, holder, cost=0.0, reach=0.5,
                       source_match=0.0, delay=0.0, consistency=0.5):
        with self.lock, self._db() as c:
            feats = {"cost": cost, "reach": reach, "source_match": source_match,
                     "delay": min(1.0, delay / 100.0), "consistency": consistency,
                     "const": 1.0}
            predicted = self._predict(c, "repair", feats)
            return {"predicted_recovery": predicted, "ledger_moved": False,
                    "feats": feats}
    def repair_outcome(self, subject, context, dim, holder, feats, audience_delta, ts=0.0):
        with self.lock, self._db() as c:
            self._train(c, "repair", feats, audience_delta)
            mean = self._apply(c, holder, subject, context, dim, audience_delta, ts,
                               direct=False)
            return {"ledger_mean": mean}
    def spread_gate(self, claim_id, as_fact=True):
        with self.lock, self._db() as c:
            claim = c.execute("SELECT * FROM rep_claim WHERE claim_id=?",
                              (claim_id,)).fetchone()
            if not claim:
                return {"allowed": False, "reason": "unknown claim"}
            if as_fact and claim["state"] != "verified":
                return {"allowed": False, "state": claim["state"],
                        "permitted": "uncertainty-labelled statement only"}
            return {"allowed": True, "state": claim["state"]}
    def stats(self):
        with self.lock, self._db() as c:
            return {"ledgers": c.execute("SELECT COUNT(*) n FROM rep_ledger").fetchone()["n"],
                    "claims": c.execute("SELECT COUNT(*) n FROM rep_claim").fetchone()["n"],
                    "ranking_api": False, "felt": False}
