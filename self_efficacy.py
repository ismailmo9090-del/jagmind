"""Self-efficacy: judged capability from four sources, calibrated.

Competence (skill), performance prediction (expertise), hope/agency
and competence-need satisfaction exist; missing was the belief itself:
level/strength/generality, built from mastery/vicarious/persuasion/
physiology evidence through interpretation features (assisted/easy
success and effortful failure carry different mass), source weights
learned sign-free from resolved own outcomes -- mastery dominance and
persuasion fragility are discoveries, not assumptions (belief follows
performance more than it leads it). Cold cell abstains (raw=None), no
fake 0.5. Persuader credibility zero-start earned from claim accuracy:
unknown persuaders move belief by exactly 0. Raw belief vs calibrated
estimate vs gap reported separately; bias/accuracy/discrimination
tracked prequentially. Behavioural heads learned sign-free, no preset
target success rate. felt_confidence=False always; never reported
about the owner, no coaching/clinical claim.
"""
import json
import math
import sqlite3
import threading
import time


class SelfEfficacyMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS seff_evidence(
              task_id INTEGER, ctx_id INTEGER, feats TEXT, n INTEGER DEFAULT 0,
              PRIMARY KEY(task_id, ctx_id));
            CREATE TABLE IF NOT EXISTS seff_pers_ev(
              task_id INTEGER, ctx_id INTEGER, persuader_id INTEGER,
              feats TEXT, claim REAL, PRIMARY KEY(task_id, ctx_id, persuader_id));
            CREATE TABLE IF NOT EXISTS seff_w(
              head TEXT, dim TEXT, w REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(head, dim));
            CREATE TABLE IF NOT EXISTS seff_persuader(
              persuader_id INTEGER PRIMARY KEY, cred REAL DEFAULT 0,
              n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS seff_probe(
              id INTEGER PRIMARY KEY AUTOINCREMENT, task_id INTEGER,
              ctx_id INTEGER, difficulty REAL, raw REAL, ts REAL,
              resolved INTEGER DEFAULT 0, outcome REAL);
            CREATE TABLE IF NOT EXISTS seff_couple(
              a_task INTEGER, a_ctx INTEGER, b_task INTEGER, b_ctx INTEGER,
              w REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(a_task, a_ctx, b_task, b_ctx));
            CREATE TABLE IF NOT EXISTS seff_meta(
              k TEXT PRIMARY KEY, v REAL DEFAULT 0, n INTEGER DEFAULT 0);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _weights(self, c, head="belief"):
        return {r["dim"]: r["w"] for r in c.execute(
            "SELECT dim,w FROM seff_w WHERE head=?", (head,))}

    def _train_w(self, c, head, feats, err):
        denom = 1.0 + sum(v * v for v in feats.values())
        for k, v in feats.items():
            if v == 0.0:
                continue
            r = c.execute("SELECT w,n FROM seff_w WHERE head=? AND dim=?",
                          (head, k)).fetchone()
            cw, cn = (r["w"], r["n"]) if r else (0.0, 0)
            lr = 0.5 / math.sqrt(1.0 + cn)
            nw = max(-8.0, min(8.0, cw + lr * err * v / denom * 4.0))
            c.execute("INSERT INTO seff_w VALUES(?,?,?,1) "
                      "ON CONFLICT(head,dim) DO UPDATE SET "
                      "w=excluded.w, n=n+1", (head, k, nw))

    def _add_evidence(self, c, task, ctx, feats):
        # running-mean evidence profile per feature (strength is the
        # event count, reported separately) so belief cannot saturate
        # merely from repetition count
        r = c.execute("SELECT feats,n FROM seff_evidence WHERE task_id=? "
                      "AND ctx_id=?", (task, ctx)).fetchone()
        cur = json.loads(r["feats"]) if r else {"mean": {}, "cnt": {}}
        for k, v in feats.items():
            cnt = cur["cnt"].get(k, 0) + 1
            cur["cnt"][k] = cnt
            cur["mean"][k] = cur["mean"].get(k, 0.0) \
                + (v - cur["mean"].get(k, 0.0)) / cnt
        c.execute("INSERT INTO seff_evidence VALUES(?,?,?,1) "
                  "ON CONFLICT(task_id,ctx_id) DO UPDATE SET "
                  "feats=excluded.feats, n=n+1",
                  (task, ctx, json.dumps(cur)))

    def mastery(self, task, ctx, outcome, difficulty=0.5, assistance=0.0,
                effort=0.5, novelty=0.0):
        o = float(outcome)
        feats = {"m_outcome": o, "m_fail": 1 - o,
                 "m_outcome_x_diff": o * difficulty,
                 "m_outcome_x_unassisted": o * (1 - assistance),
                 "m_outcome_x_effort": o * effort,
                 "m_fail_x_diff": (1 - o) * difficulty,
                 "m_fail_x_effort": (1 - o) * effort,
                 "m_novelty_x_outcome": novelty * o}
        with self._lock, self._db() as c:
            self._add_evidence(c, task, ctx, feats)
            return {"recorded": True}

    def vicarious(self, task, ctx, model_outcome, similarity=0.5,
                  struggle=0.0, model_assistance=0.0):
        o = float(model_outcome)
        feats = {"v_sim_x_outcome": similarity * o,
                 "v_sim_x_fail": similarity * (1 - o),
                 "v_struggle_x_outcome_x_sim": struggle * o * similarity,
                 "v_distant_x_outcome": (1 - similarity) * o,
                 "v_assist_x_outcome": model_assistance * o}
        with self._lock, self._db() as c:
            self._add_evidence(c, task, ctx, feats)
            return {"recorded": True}

    def physiology(self, task, ctx, arousal=0.0, valence=0.0, fatigue=0.0,
                   load=0.0, appraisal=0.5):
        feats = {"p_arousal_x_appraisal": arousal * appraisal,
                 "p_arousal_x_threat": arousal * (1 - appraisal),
                 "p_arousal_sq": arousal * arousal,
                 "p_fatigue": fatigue, "p_load": load,
                 "p_valence_x_arousal": valence * arousal}
        with self._lock, self._db() as c:
            self._add_evidence(c, task, ctx, feats)
            return {"recorded": True}

    def persuasion(self, task, ctx, persuader_id, claim, specificity=0.5,
                   controlling=0.0):
        feats = {"s_claim_x_specific": claim * specificity,
                 "s_claim_x_generic": claim * (1 - specificity),
                 "s_claim_x_controlling": claim * controlling}
        with self._lock, self._db() as c:
            r = c.execute("SELECT feats FROM seff_pers_ev WHERE task_id=? "
                          "AND ctx_id=? AND persuader_id=?",
                          (task, ctx, persuader_id)).fetchone()
            cur = json.loads(r["feats"]) if r else {"mean": {}, "cnt": {}}
            for k, v in feats.items():
                cnt = cur["cnt"].get(k, 0) + 1
                cur["cnt"][k] = cnt
                cur["mean"][k] = cur["mean"].get(k, 0.0) \
                    + (v - cur["mean"].get(k, 0.0)) / cnt
            c.execute("INSERT INTO seff_pers_ev VALUES(?,?,?,?,?) "
                      "ON CONFLICT(task_id,ctx_id,persuader_id) DO UPDATE "
                      "SET feats=excluded.feats, claim=excluded.claim",
                      (task, ctx, persuader_id, json.dumps(cur), claim))
            return {"recorded": True}

    def _evidence(self, c, task, ctx):
        r = c.execute("SELECT feats,n FROM seff_evidence WHERE task_id=? "
                      "AND ctx_id=?", (task, ctx)).fetchone()
        feats = json.loads(r["feats"])["mean"] if r else {}
        n = r["n"] if r else 0
        return feats, n

    def _logit(self, c, task, ctx, difficulty, competence_in=None):
        w = self._weights(c)
        feats, n = self._evidence(c, task, ctx)
        logit = sum(w.get(k, 0.0) * v for k, v in feats.items())
        # persuasion evidence scaled by earned credibility (0 unknown)
        pers_n = 0
        for r in c.execute("SELECT persuader_id, feats FROM seff_pers_ev "
                           "WHERE task_id=? AND ctx_id=?", (task, ctx)):
            cred_row = c.execute("SELECT cred FROM seff_persuader WHERE "
                                 "persuader_id=?",
                                 (r["persuader_id"],)).fetchone()
            cred = cred_row["cred"] if cred_row else 0.0
            pf = json.loads(r["feats"])["mean"]
            logit += cred * sum(w.get(k, 0.0) * v for k, v in pf.items())
            pers_n += 1
        # coupled evidence from other cells, learned coupling only
        coupled = 0.0
        for r in c.execute("SELECT * FROM seff_couple WHERE b_task=? AND "
                           "b_ctx=?", (task, ctx)):
            af, an = self._evidence(c, r["a_task"], r["a_ctx"])
            coupled += r["w"] * sum(w.get(k, 0.0) * v
                                    for k, v in af.items())
        logit += coupled
        logit += w.get("difficulty", 0.0) * difficulty \
            + w.get("difficulty_sq", 0.0) * difficulty * difficulty
        if competence_in is not None:
            logit += w.get("competence_in", 0.0) * competence_in
        total_n = n + pers_n
        return logit, total_n, feats

    def belief(self, task, ctx, difficulty=0.5, competence_in=None):
        with self._lock, self._db() as c:
            logit, n, feats = self._logit(c, task, ctx, difficulty,
                                          competence_in)
            if n == 0:
                return {"raw": None, "abstain": True, "uncertainty": 1.0,
                        "n": 0, "level": None, "generality": 0.0,
                        "felt_confidence": False}
            raw = 1.0 / (1.0 + math.exp(-logit))
            wa = self._meta(c, "cal_a")
            wb = self._meta(c, "cal_b")
            corrected = 1.0 / (1.0 + math.exp(
                -(math.exp(wa) * logit + wb)))
            # level: difficulty where raw crosses 0.5
            level = None
            prev = None
            for i in range(201):
                d = i / 100.0
                lg, _, _ = self._logit(c, task, ctx, d, competence_in)
                if prev is not None and prev[1] > 0 >= lg:
                    level = prev[0] + (d - prev[0]) * prev[1] \
                        / (prev[1] - lg)
                    break
                prev = (d, lg)
            gen = c.execute("SELECT COALESCE(SUM(ABS(w)),0) s FROM "
                            "seff_couple WHERE a_task=? AND a_ctx=?",
                            (task, ctx)).fetchone()["s"]
            mass = sum(abs(v) for v in feats.values())
            return {"raw": raw, "corrected": corrected,
                    "gap": corrected - raw, "abstain": False,
                    "uncertainty": 1.0 / (1.0 + mass), "n": n,
                    "level": level, "strength_mass": mass,
                    "generality": gen, "felt_confidence": False}

    def _meta(self, c, k):
        r = c.execute("SELECT v FROM seff_meta WHERE k=?", (k,)).fetchone()
        return r["v"] if r else 0.0

    def _meta_add(self, c, k, delta):
        c.execute("INSERT INTO seff_meta VALUES(?,?,1) "
                  "ON CONFLICT(k) DO UPDATE SET v=v+excluded.v, n=n+1",
                  (k, delta))

    def probe(self, task, ctx, difficulty=0.5, ts=None):
        ts = time.time() if ts is None else ts
        b = self.belief(task, ctx, difficulty)
        with self._lock, self._db() as c:
            cur = c.execute("INSERT INTO seff_probe(task_id,ctx_id,"
                            "difficulty,raw,ts) VALUES(?,?,?,?,?)",
                            (task, ctx, difficulty, b["raw"], ts))
            return {"probe_id": cur.lastrowid, "raw": b["raw"],
                    "abstain": b["abstain"]}

    def resolve(self, probe_id, outcome):
        with self._lock, self._db() as c:
            p = c.execute("SELECT * FROM seff_probe WHERE id=?",
                          (probe_id,)).fetchone()
            if p is None or p["resolved"]:
                return {"trained": False}
            task, ctx, diff = p["task_id"], p["ctx_id"], p["difficulty"]
            logit, n, feats = self._logit(c, task, ctx, diff)
            raw = 1.0 / (1.0 + math.exp(-logit)) if n else 0.5
            # prequential scoring before training
            if p["raw"] is not None:
                self._meta_add(c, "bias_sum", p["raw"] - outcome)
                self._meta_add(c, "abs_err_sum", abs(p["raw"] - outcome))
                self._meta_add(c, "brier_sum", (p["raw"] - outcome) ** 2)
                self._meta_add(c, "scored", 1.0)
            err = outcome - raw
            train_feats = dict(feats)
            train_feats["difficulty"] = diff
            train_feats["difficulty_sq"] = diff * diff
            # persuasion features scaled by credibility
            for r in c.execute("SELECT persuader_id, feats, claim FROM "
                               "seff_pers_ev WHERE task_id=? AND ctx_id=?",
                               (task, ctx)):
                cred_row = c.execute("SELECT cred,n FROM seff_persuader "
                                     "WHERE persuader_id=?",
                                     (r["persuader_id"],)).fetchone()
                cred = cred_row["cred"] if cred_row else 0.0
                pf = json.loads(r["feats"])["mean"]
                for k, v in pf.items():
                    train_feats[k] = train_feats.get(k, 0.0) + cred * v
                # credibility earned from claim accuracy
                implied = 0.5 + 0.5 * max(-1.0, min(1.0, r["claim"]))
                accuracy = 1.0 - abs(implied - outcome)
                cn = cred_row["n"] if cred_row else 0
                new_cred = cred + (accuracy - cred) / (cn + 1)
                c.execute("INSERT INTO seff_persuader VALUES(?,?,1) "
                          "ON CONFLICT(persuader_id) DO UPDATE SET "
                          "cred=excluded.cred, n=n+1",
                          (r["persuader_id"], new_cred))
            self._train_w(c, "belief", train_feats, err)
            # coupling gradient
            w = self._weights(c)
            for r in c.execute("SELECT * FROM seff_couple WHERE b_task=? "
                               "AND b_ctx=?", (task, ctx)):
                af, _ = self._evidence(c, r["a_task"], r["a_ctx"])
                a_logit = sum(w.get(k, 0.0) * v for k, v in af.items())
                nw = max(-4.0, min(4.0, r["w"] + 0.1 * err * a_logit))
                c.execute("UPDATE seff_couple SET w=?, n=n+1 WHERE "
                          "a_task=? AND a_ctx=? AND b_task=? AND b_ctx=?",
                          (nw, r["a_task"], r["a_ctx"], task, ctx))
            # calibration layer
            wa = self._meta(c, "cal_a")
            wb = self._meta(c, "cal_b")
            z = math.exp(wa) * logit + wb
            corr = 1.0 / (1.0 + math.exp(-z))
            cerr = outcome - corr
            self._meta_add(c, "cal_b", 0.1 * cerr)
            self._meta_add(c, "cal_a", 0.05 * cerr * logit)
            c.execute("UPDATE seff_probe SET resolved=1, outcome=? "
                      "WHERE id=?", (outcome, probe_id))
            return {"trained": True, "raw_before": raw, "err": err}

    def link_cells(self, a_task, a_ctx, b_task, b_ctx):
        with self._lock, self._db() as c:
            c.execute("INSERT OR IGNORE INTO seff_couple VALUES"
                      "(?,?,?,?,0,0)", (a_task, a_ctx, b_task, b_ctx))
            return {"linked": True}

    def attempt_bid(self, task, ctx, difficulty=0.5, cost=0.0, value=1.0):
        b = self.belief(task, ctx, difficulty)
        if b["abstain"]:
            return {"bid": 0.0, "abstain": True}
        feats = {"raw": b["raw"], "corrected": b["corrected"],
                 "gap": b["gap"], "uncertainty": b["uncertainty"],
                 "cost": cost, "value": value,
                 "raw_x_value": b["raw"] * value,
                 "gap_x_cost": b["gap"] * cost}
        with self._lock, self._db() as c:
            w = self._weights(c, "attempt")
            if not w:
                return {"bid": 0.0, "abstain": True, "features": feats}
            return {"bid": sum(w.get(k, 0.0) * v for k, v in feats.items()),
                    "abstain": False, "features": feats}

    def record_choice(self, task, ctx, difficulty, attempted, cost=0.0,
                      value=1.0):
        bid = self.attempt_bid(task, ctx, difficulty, cost, value)
        feats = bid.get("features")
        if feats is None:
            b = self.belief(task, ctx, difficulty)
            if b["abstain"]:
                return {"trained": False}
            feats = {"raw": b["raw"], "corrected": b["corrected"],
                     "gap": b["gap"], "uncertainty": b["uncertainty"],
                     "cost": cost, "value": value,
                     "raw_x_value": b["raw"] * value,
                     "gap_x_cost": b["gap"] * cost}
        with self._lock, self._db() as c:
            w = self._weights(c, "attempt")
            pred = sum(w.get(k, 0.0) * v for k, v in feats.items())
            self._train_w(c, "attempt", feats, attempted - pred)
            return {"trained": True}

    def stats(self):
        with self._lock, self._db() as c:
            scored = self._meta(c, "scored")
            return {"scored_probes": int(scored),
                    "bias": (self._meta(c, "bias_sum") / scored
                             if scored else None),
                    "mean_abs_err": (self._meta(c, "abs_err_sum") / scored
                                     if scored else None),
                    "brier": (self._meta(c, "brier_sum") / scored
                              if scored else None),
                    "felt_confidence": False}
