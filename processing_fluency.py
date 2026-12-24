"""Processing fluency and mere exposure, discrepancy and attribution.

Fluency is the subjective ease of a mental operation used as
information in judgment.  Perceptual, conceptual and answer-generation
ease are separate channels with different judgment profiles: conceptual
ease drives felt truth more, perceptual ease aesthetic judgment, and
generation speed drives feeling-of-rightness poorly calibrated to
validity.  Familiarity comes from unexpected fluency relative to the
context standard, and fluency is attributed to whatever source is
apparent; making an irrelevant source salient discounts some judgments
but not others, and the fluency-truth sign can be reversed by training,
so signs are learned.  Mere exposure peaks within roughly ten to
twenty presentations then satiates, needs no recognition, and reverses
for initially disliked material.  Illusory truth is moderate,
heterogeneous, roughly logarithmic in repetitions, blocked by explicit
false labels at encoding, and requires semantic coherence of referents,
not topic exposure alone.  Disfluency-as-debiasing failed replication
and is not built.  Fluency is sometimes a valid cue; pathology is
misattribution of incidental ease, so cue validity is learned against
verified outcomes separately from felt heads.

Audit: habituation reduced fluency to exposure count, aesthetics used
preset weights and a preset peak, belief had no fluency input so
illusory-truth pressure was unmeasured, dual_process equated feeling
of rightness with a scalar.  Structural operators here measure ease
channels from prototype match and lived cost distribution, context
expectation and discrepancy, attribution discount by source salience,
log repetition saturation, and referential coherence.  Evidence
log-odds pass through unchanged; fluency never enters evidence and
cannot flip may_assert, which needs owner approval, threshold
evidence and an independent source.  Judgment heads train on
subjective reports, never verified truth; a separate calibration head
learns whether fluency is diagnostic here.  No method induces fluency
in the owner or anyone else.
"""

import json
import math
import sqlite3
import threading

N_FEATURES = 20


def _cosine(a, b):
    n = min(len(a), len(b))
    if n == 0:
        return 0.0
    dot = sum(a[i] * b[i] for i in range(n))
    na = math.sqrt(sum(v * v for v in a[:n]))
    nb = math.sqrt(sum(v * v for v in b[:n]))
    return dot / (na * nb) if na and nb else 0.0


class ProcessingFluencyMind:
    """Ease channels, discrepancy residuals, learned judgment heads."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS pflu_item(
                    item_id INTEGER PRIMARY KEY, form_reps INTEGER,
                    mean_reps INTEGER, first_ts REAL, last_ts REAL,
                    mean_isi REAL, valence0 REAL, veracity_cue REAL,
                    recog_ev REAL, source_recol REAL);
                CREATE TABLE IF NOT EXISTS pflu_proto(
                    item_id INTEGER, kind INTEGER, dim INTEGER,
                    val REAL, PRIMARY KEY(item_id, kind, dim));
                CREATE TABLE IF NOT EXISTS pflu_link(
                    a INTEGER, b INTEGER, rel_id INTEGER, sign REAL,
                    w REAL, PRIMARY KEY(a, b, rel_id));
                CREATE TABLE IF NOT EXISTS pflu_ctx(
                    ctx_id INTEGER PRIMARY KEY, n INTEGER,
                    mean_ep REAL, var_ep REAL, mean_ec REAL,
                    var_ec REAL, mean_ea REAL, var_ea REAL);
                CREATE TABLE IF NOT EXISTS pflu_cost(
                    id INTEGER PRIMARY KEY CHECK(id=1), n INTEGER,
                    mean REAL, m2 REAL);
                CREATE TABLE IF NOT EXISTS pflu_ep(
                    ep_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_id INTEGER, ctx_id INTEGER, phi TEXT,
                    residual_p REAL, residual_c REAL, residual_a REAL,
                    coherence REAL, ts REAL, resolved INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS pflu_w(
                    head_id INTEGER, feat INTEGER, w REAL DEFAULT 0,
                    n INTEGER DEFAULT 0, PRIMARY KEY(head_id, feat));
                CREATE TABLE IF NOT EXISTS pflu_cal(
                    feat INTEGER PRIMARY KEY, w REAL DEFAULT 0,
                    n INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS pflu_state(
                    k INTEGER PRIMARY KEY, v REAL DEFAULT 0);
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    # -- structural measurement ----------------------------------------------------------
    def _proto(self, c, item_id, kind):
        rows = c.execute(
            "SELECT dim, val FROM pflu_proto WHERE item_id=? AND kind=? "
            "ORDER BY dim", (item_id, kind)).fetchall()
        return [r["val"] for r in rows]

    def _cost_z(self, c, cost):
        row = c.execute("SELECT * FROM pflu_cost WHERE id=1").fetchone()
        if row is None or row["n"] < 2:
            return 0.0
        sd = math.sqrt(row["m2"] / row["n"])
        if sd <= 0:
            return 0.0
        return max(-4.0, min(4.0, (cost - row["mean"]) / sd))

    def _measure(self, c, item_id, form, meaning, cost, gen_cost, ctx_id):
        form_proto = self._proto(c, item_id, 0)
        mean_proto = self._proto(c, item_id, 1)
        cost_z = self._cost_z(c, cost)
        gen_z = self._cost_z(c, gen_cost)
        ease_p = (_cosine(form, form_proto) if form_proto else 0.0) - cost_z
        neighbour = 0.0
        for row in c.execute(
                "SELECT item_id, mean_reps FROM pflu_item WHERE "
                "item_id!=?", (item_id,)).fetchall():
            proto = self._proto(c, row["item_id"], 1)
            if proto:
                neighbour += max(0.0, _cosine(meaning, proto)) \
                    * math.log1p(row["mean_reps"])
        neighbour = neighbour / (1.0 + neighbour)
        ease_c = (_cosine(meaning, mean_proto) if mean_proto else 0.0) \
            + neighbour - cost_z
        ease_a = -gen_z
        ctx = c.execute("SELECT * FROM pflu_ctx WHERE ctx_id=?",
                        (ctx_id,)).fetchone()
        if ctx is None or ctx["n"] == 0:
            d_p, d_c, d_a = ease_p, ease_c, ease_a
        else:
            d_p = ease_p - ctx["mean_ep"]
            d_c = ease_c - ctx["mean_ec"]
            d_a = ease_a - ctx["mean_ea"]
        item = c.execute("SELECT * FROM pflu_item WHERE item_id=?",
                         (item_id,)).fetchone()
        reps = item["form_reps"] if item else 0
        return {"ease_p": ease_p, "ease_c": ease_c, "ease_a": ease_a,
                "d_p": d_p, "d_c": d_c, "d_a": d_a, "reps": reps,
                "valence0": item["valence0"] if item else None,
                "veracity_cue": item["veracity_cue"] if item else 0.0,
                "mean_isi": item["mean_isi"] if item else None}

    def _coherence(self, c, item_id, referents):
        if not referents:
            return 0.0
        total_w = 0.0
        weighted = 0.0
        for other_id, rel_id, presented_sign in referents:
            row = c.execute(
                "SELECT sign, w FROM pflu_link WHERE a=? AND b=? AND "
                "rel_id=?", (item_id, other_id, rel_id)).fetchone()
            if row is None:
                continue
            agreement = 1.0 if row["sign"] == presented_sign else -1.0
            weighted += row["w"] * agreement
            total_w += row["w"]
        return weighted / total_w if total_w else 0.0

    def _phi(self, measured, salience, valence, awareness, recog_ev,
             source_recol, affect, coherence):
        log_reps = math.log1p(measured["reps"])
        valence0 = measured["valence0"]
        if valence0 is None:
            valence0 = valence
        residual_p = measured["d_p"] * (1.0 - salience)
        residual_c = measured["d_c"] * (1.0 - salience)
        residual_a = measured["d_a"] * (1.0 - salience)
        phi = [1.0, residual_p, residual_c, residual_a,
               measured["ease_p"], measured["ease_c"],
               measured["d_p"], measured["d_c"],
               salience * measured["d_p"], salience * measured["d_c"],
               log_reps, log_reps * log_reps, valence0 * log_reps,
               awareness * log_reps, coherence, coherence * log_reps,
               measured["veracity_cue"] * log_reps, recog_ev,
               source_recol, affect]
        return phi, residual_p, residual_c, residual_a

    # -- observation -------------------------------------------------------------------------
    def observe(self, item_id, form, meaning, cost=0.0, gen_cost=0.0,
                source_id=0, salience=0.0, valence=0.0, awareness=0.0,
                veracity_cue=0.0, recog_ev=0.0, source_recol=0.0,
                affect=0.0, ctx_id=0, now=0.0):
        with self._lock, self._db() as c:
            measured = self._measure(c, item_id, form, meaning, cost,
                                     gen_cost, ctx_id)
            item = c.execute("SELECT * FROM pflu_item WHERE item_id=?",
                             (item_id,)).fetchone()
            if item is None:
                c.execute(
                    "INSERT INTO pflu_item VALUES(?,1,1,?,?,NULL,?,?,?,?)",
                    (item_id, now, now, valence, veracity_cue, recog_ev,
                     source_recol))
                reps = 1
            else:
                reps = item["form_reps"] + 1
                isi = now - item["last_ts"]
                mean_isi = isi if item["mean_isi"] is None else (
                    item["mean_isi"] + (isi - item["mean_isi"]) / reps)
                c.execute(
                    "UPDATE pflu_item SET form_reps=?, mean_reps=?, "
                    "last_ts=?, mean_isi=?, recog_ev=?, source_recol=? "
                    "WHERE item_id=?",
                    (reps, reps, now, mean_isi, recog_ev, source_recol,
                     item_id))
            for kind, vec in ((0, form), (1, meaning)):
                proto = self._proto(c, item_id, kind)
                for dim, value in enumerate(vec):
                    old = proto[dim] if dim < len(proto) else 0.0
                    new = old + (value - old) / reps
                    c.execute(
                        "INSERT INTO pflu_proto VALUES(?,?,?,?) "
                        "ON CONFLICT(item_id,kind,dim) DO UPDATE SET val=?",
                        (item_id, kind, dim, new, new))
            # cost distribution (Welford over cost and gen_cost)
            for value in (cost, gen_cost):
                row = c.execute(
                    "SELECT * FROM pflu_cost WHERE id=1").fetchone()
                if row is None:
                    c.execute("INSERT INTO pflu_cost VALUES(1,1,?,0)",
                              (value,))
                else:
                    n = row["n"] + 1
                    delta = value - row["mean"]
                    mean = row["mean"] + delta / n
                    m2 = row["m2"] + delta * (value - mean)
                    c.execute(
                        "UPDATE pflu_cost SET n=?, mean=?, m2=? WHERE id=1",
                        (n, mean, m2))
            # context expectation EMA
            ctx = c.execute("SELECT * FROM pflu_ctx WHERE ctx_id=?",
                            (ctx_id,)).fetchone()
            alpha = 0.2
            if ctx is None:
                c.execute(
                    "INSERT INTO pflu_ctx VALUES(?,1,?,0,?,0,?,0)",
                    (ctx_id, measured["ease_p"], measured["ease_c"],
                     measured["ease_a"]))
            else:
                c.execute(
                    "UPDATE pflu_ctx SET n=n+1, mean_ep=?, mean_ec=?, "
                    "mean_ea=? WHERE ctx_id=?",
                    ((1 - alpha) * ctx["mean_ep"] + alpha * measured["ease_p"],
                     (1 - alpha) * ctx["mean_ec"] + alpha * measured["ease_c"],
                     (1 - alpha) * ctx["mean_ea"] + alpha * measured["ease_a"],
                     ctx_id))
            return {**measured, "felt": False}

    def link(self, a, b, rel_id, sign, w=1.0):
        with self._lock, self._db() as c:
            c.execute(
                "INSERT INTO pflu_link VALUES(?,?,?,?,?) "
                "ON CONFLICT(a,b,rel_id) DO UPDATE SET sign=?, w=?",
                (a, b, rel_id, sign, w, sign, w))
        return {"ok": True}

    # -- judgment -------------------------------------------------------------------------------
    def _head_weights(self, c, head_id):
        rows = c.execute(
            "SELECT feat, w, n FROM pflu_w WHERE head_id=?",
            (head_id,)).fetchall()
        weights = [0.0] * N_FEATURES
        n = 0
        for row in rows:
            weights[row["feat"]] = row["w"]
            n = max(n, row["n"])
        return weights, n

    def judge(self, item_id, form, meaning, cost=0.0, gen_cost=0.0,
              salience=0.0, valence=0.0, awareness=0.0, recog_ev=0.0,
              source_recol=0.0, affect=0.0, ctx_id=0, referents=None,
              evidence_logodds=0.0, independent_sources=0, owner_ok=0,
              threshold=0.0, now=0.0, source_id=0, veracity_cue=0.0):
        with self._lock, self._db() as c:
            measured = self._measure(c, item_id, form, meaning, cost,
                                     gen_cost, ctx_id)
            coherence = self._coherence(c, item_id, referents)
            phi, residual_p, residual_c, residual_a = self._phi(
                measured, salience, valence, awareness, recog_ev,
                source_recol, affect, coherence)
            cur = c.execute(
                "INSERT INTO pflu_ep(item_id,ctx_id,phi,residual_p,"
                "residual_c,residual_a,coherence,ts) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (item_id, ctx_id, json.dumps(phi), residual_p, residual_c,
                 residual_a, coherence, now))
            ep_id = cur.lastrowid
            heads = {}
            for head_id in range(5):
                weights, _ = self._head_weights(c, head_id)
                raw = sum(w * x for w, x in zip(weights, phi))
                heads[head_id] = 1.0 / (1.0 + math.exp(
                    -max(-30.0, min(30.0, raw))))
            may_assert = int(bool(owner_ok)
                             and evidence_logodds >= threshold
                             and independent_sources >= 1)
            evidence_p = 1.0 / (1.0 + math.exp(
                -max(-30.0, min(30.0, evidence_logodds))))
            return {"ep_id": ep_id, "ease_p": measured["ease_p"],
                    "ease_c": measured["ease_c"],
                    "ease_a": measured["ease_a"],
                    "d_p": measured["d_p"], "d_c": measured["d_c"],
                    "d_a": measured["d_a"], "residual_p": residual_p,
                    "residual_c": residual_c, "residual_a": residual_a,
                    "coherence": coherence,
                    "log_reps": math.log1p(measured["reps"]),
                    "heads": heads,
                    "evidence_logodds": evidence_logodds,
                    "may_assert": may_assert,
                    "bias_gap": heads[1] - evidence_p,
                    "felt": False}

    def resolve(self, ep_id, head_id, y):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT phi FROM pflu_ep WHERE ep_id=?",
                           (ep_id,)).fetchone()
            if ep is None:
                return {"ok": False}
            phi = json.loads(ep["phi"])
            weights, n = self._head_weights(c, head_id)
            raw = sum(w * x for w, x in zip(weights, phi))
            pred = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, raw))))
            lr = 0.5
            for i, x in enumerate(phi):
                if x == 0.0:
                    continue
                w = weights[i] + lr * (float(y) - pred) * x / (1.0 + n / 50.0)
                c.execute(
                    "INSERT INTO pflu_w VALUES(?,?,?,?) "
                    "ON CONFLICT(head_id,feat) DO UPDATE SET w=?, n=?",
                    (head_id, i, w, n + 1, w, n + 1))
            c.execute("UPDATE pflu_ep SET resolved=1 WHERE ep_id=?",
                      (ep_id,))
            return {"ok": True, "pred_before": pred, "felt": False}

    def resolve_verified(self, ep_id, truth):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT phi FROM pflu_ep WHERE ep_id=?",
                           (ep_id,)).fetchone()
            if ep is None:
                return {"ok": False}
            phi = json.loads(ep["phi"])
            rows = c.execute("SELECT feat, w, n FROM pflu_cal").fetchall()
            weights = [0.0] * N_FEATURES
            n = 0
            for row in rows:
                weights[row["feat"]] = row["w"]
                n = max(n, row["n"])
            raw = sum(w * x for w, x in zip(weights, phi))
            pred = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, raw))))
            for i, x in enumerate(phi):
                if x == 0.0:
                    continue
                w = weights[i] + 0.5 * (float(truth) - pred) * x \
                    / (1.0 + n / 50.0)
                c.execute(
                    "INSERT INTO pflu_cal VALUES(?,?,?) "
                    "ON CONFLICT(feat) DO UPDATE SET w=?, n=?",
                    (i, w, n + 1, w, n + 1))
            brier = (pred - float(truth)) ** 2
            c.execute(
                "INSERT INTO pflu_state VALUES(900,?) "
                "ON CONFLICT(k) DO UPDATE SET v=v+?", (brier, brier))
            c.execute(
                "INSERT INTO pflu_state VALUES(901,1) "
                "ON CONFLICT(k) DO UPDATE SET v=v+1")
            return {"ok": True, "pred_before": pred, "brier": brier,
                    "felt": False}

    def stats(self):
        with self._lock, self._db() as c:
            norms = {}
            for head_id in range(5):
                weights, n = self._head_weights(c, head_id)
                norms[head_id] = {"norm": math.sqrt(
                    sum(w * w for w in weights)), "n": n}
            brier_sum = c.execute(
                "SELECT v FROM pflu_state WHERE k=900").fetchone()
            brier_n = c.execute(
                "SELECT v FROM pflu_state WHERE k=901").fetchone()
            return {"items": c.execute(
                        "SELECT COUNT(*) n FROM pflu_item").fetchone()["n"],
                    "episodes": c.execute(
                        "SELECT COUNT(*) n FROM pflu_ep").fetchone()["n"],
                    "head_norms": norms,
                    "calibration_brier": (
                        brier_sum["v"] / brier_n["v"]
                        if brier_sum and brier_n and brier_n["v"] else None),
                    "felt": False, "owner_gate": True,
                    "truth_gate_above_fluency": True}
