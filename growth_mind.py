"""Growth accounting: assumptive world, processing, Janus-face ledger.

Post-traumatic growth research warns about its own measurement:
perceived growth (what a mind reports) is largely unrelated to
prospectively measured change, illusory growth can restore felt
meaning without any change in functioning, and genuine growth after
adversity is rarer and weaker than retrospective reports suggest
(Frazier et al. 2009; Maercker & Zoellner's Janus-face model;
Mangelsdorf et al. 2019; Boals' critical review).  A scalar that
increments after reflection is that measurement error implemented.

This module therefore keeps separate ledgers and never mints growth
from a label:

- An assumptive world of opaque assumptions.  Each starts at value
  0, precision 0, centrality 0 and earns strength only from lived
  confirmations.  Nothing is seeded as benevolence/meaning/worth;
  if such structure exists it emerges as high-centrality,
  high-precision assumptions.  Disruption is continuous arithmetic:
  precision- and centrality-weighted prediction error, relative to
  this mind's own learned world.  No threshold declares trauma.
- Processing episodes logged as numeric features only (voluntariness,
  stop-ability, repetition, novelty, error-reduction, arousal delta,
  avoidance, support, soothing/threat scalars).  No feature is named
  deliberate or intrusive.  Two zero-start learned heads predict two
  separately measured outcomes: integration (later error reduction)
  and persistence (later reactivation).  Which pattern helps is
  learned from outcomes, never asserted at input time; early
  high-persistence revisits are recorded without penalty.
- Rebuilding measured as continuous masses: accommodation (value
  moves toward event-consistent values plus conditionality growth —
  qualification, "true except under conditions", not flipping),
  assimilation (value unchanged while claimed resolution rises;
  stored as fragility debt that raises future violation error), and
  negative accommodation (movement spreading to dimensions the
  event did not bear on).
- The Janus-face ledger: claimed change and prospective observed
  change are different data structures collected at different times.
  Their discrepancy is a first-class signal, reported as an index,
  never an accusation.  A constructive index requires corroboration:
  observed change sustained across at least two later snapshots and
  more than one context, weighted by accommodation and discounted
  by fragility debt.  Depreciation (negative change) is reported
  neutrally.  With no baseline snapshot, observed change is unknown,
  not zero.
- Distress is its own ledger.  Growth and distress coexist in the
  literature (Shakespeare-Finch & Lurie-Beck 2014); nothing here
  subtracts distress from growth or requires distress to fall.

Honesty: functional analogue of growth accounting only.  It does not
feel trauma, suffering or growth; felt_suffering is False and
diagnosis is None in every output.  Growth never requires suffering:
observed improvement with no disruption event registers normally.
The module must never seek, prolong or recommend adversity, never
withhold support to manufacture growth, and never tell a person
their suffering was necessary or beneficial.  Absence of growth is
a normal outcome.  Others' growth claims are their perception and
are never scored back at them.  Evidence counts travel with every
index so thin evidence is visible as thin.
"""

import json
import math
import sqlite3
import threading
import time


class GrowthMind:
    """Assumption disruption, processing heads, claimed-vs-observed."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS grw_assump(
                    key TEXT PRIMARY KEY, value TEXT, precision REAL,
                    centrality REAL, offsets TEXT, fragility REAL,
                    n_conf INTEGER);
                CREATE TABLE IF NOT EXISTS grw_event(
                    key TEXT PRIMARY KEY, vec TEXT, relevance REAL,
                    disruption REAL, ts REAL, assump_keys TEXT,
                    pre_obs_id INTEGER);
                CREATE TABLE IF NOT EXISTS grw_revisit(
                    id INTEGER PRIMARY KEY, event_key TEXT,
                    features TEXT, ts REAL);
                CREATE TABLE IF NOT EXISTS grw_claim(
                    id INTEGER PRIMARY KEY, event_key TEXT,
                    claimed TEXT, features TEXT, trained INTEGER,
                    ts REAL);
                CREATE TABLE IF NOT EXISTS grw_obs(
                    id INTEGER PRIMARY KEY, vec TEXT, ctx INTEGER,
                    ts REAL);
                CREATE TABLE IF NOT EXISTS grw_rebuild(
                    id INTEGER PRIMARY KEY, event_key TEXT,
                    assump_key TEXT, accommodation REAL,
                    assimilation REAL, negative REAL, ts REAL);
                CREATE TABLE IF NOT EXISTS grw_w(
                    head TEXT, feature INTEGER, w REAL, n INTEGER,
                    PRIMARY KEY(head, feature));
                CREATE TABLE IF NOT EXISTS grw_meta(
                    id INTEGER PRIMARY KEY CHECK(id=1), distress REAL);
                INSERT OR IGNORE INTO grw_meta VALUES(1, 0.0);
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    # -- learned heads -------------------------------------------------
    def _weights(self, c, head, k):
        rows = c.execute(
            "SELECT feature, w FROM grw_w WHERE head=?", (head,)
        ).fetchall()
        w = [0.0] * k
        for r in rows:
            if 0 <= r["feature"] < k:
                w[r["feature"]] = r["w"]
        n = c.execute(
            "SELECT COALESCE(MAX(n),0) m FROM grw_w WHERE head=?",
            (head,)).fetchone()["m"]
        return w, n

    def _train(self, c, head, feats, target):
        w, n = self._weights(c, head, len(feats))
        pred = sum(wi * fi for wi, fi in zip(w, feats))
        err = math.tanh(target) - pred
        eta = 1.0 / math.sqrt(1 + n)
        norm = 1.0 + sum(f * f for f in feats)
        for i, f in enumerate(feats):
            if f == 0.0:
                continue
            w[i] += eta * err * f / norm * 4.0
            c.execute(
                "INSERT INTO grw_w VALUES(?,?,?,?) "
                "ON CONFLICT(head,feature) DO UPDATE SET w=?, n=?",
                (head, i, w[i], n + 1, w[i], n + 1))
        return pred

    def _predict(self, c, head, feats):
        w, _ = self._weights(c, head, len(feats))
        return sum(wi * fi for wi, fi in zip(w, feats))

    # -- assumptive world ----------------------------------------------
    def observe_assumption(self, key, value_vec, confirmed=1.0,
                           dependents=0.0):
        v = [float(x) for x in value_vec]
        with self._lock, self._db() as c:
            row = c.execute("SELECT * FROM grw_assump WHERE key=?",
                            (key,)).fetchone()
            if row is None:
                cur = [0.0] * len(v)
                prec = cent = frag = 0.0
                offsets, n_conf = {}, 0
            else:
                cur = json.loads(row["value"])
                prec, cent = row["precision"], row["centrality"]
                frag, offsets = row["fragility"], json.loads(row["offsets"])
                n_conf = row["n_conf"]
            if len(cur) != len(v):
                raise ValueError("assumption dimension mismatch")
            step = float(confirmed) / (1.0 + prec) if confirmed else 0.0
            step = max(0.0, min(1.0, step))
            cur = [ci + step * (vi - ci) for ci, vi in zip(cur, v)]
            prec += float(confirmed)
            cent += 0.3 * (float(dependents) - cent)
            c.execute(
                "INSERT INTO grw_assump VALUES(?,?,?,?,?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=?, precision=?,"
                " centrality=?, n_conf=?",
                (key, json.dumps(cur), prec, cent, json.dumps(offsets),
                 frag, n_conf + 1, json.dumps(cur), prec, cent,
                 n_conf + 1))
            return {"key": key, "value": cur, "precision": prec,
                    "centrality": cent, "fragility": frag}

    def assumption(self, key):
        with self._lock, self._db() as c:
            row = c.execute("SELECT * FROM grw_assump WHERE key=?",
                            (key,)).fetchone()
            if row is None:
                return None
            offsets = json.loads(row["offsets"])
            return {"key": key, "value": json.loads(row["value"]),
                    "precision": row["precision"],
                    "centrality": row["centrality"],
                    "fragility": row["fragility"],
                    "conditionality": self._conditionality(offsets),
                    "n_conf": row["n_conf"]}

    @staticmethod
    def _conditionality(offsets):
        vals = [x for vec in offsets.values() for x in vec]
        if len(vals) < 2:
            return 0.0
        mean = sum(vals) / len(vals)
        return sum((x - mean) ** 2 for x in vals) / len(vals)

    def disrupt(self, event_key, assump_keys, event_vec, relevance=1.0,
                ts=None):
        e = [float(x) for x in event_vec]
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            per, num, den = {}, 0.0, 0.0
            for key in assump_keys:
                row = c.execute("SELECT * FROM grw_assump WHERE key=?",
                                (key,)).fetchone()
                if row is None:
                    per[key] = None
                    continue
                a = json.loads(row["value"])
                if len(a) != len(e):
                    raise ValueError("event dimension mismatch")
                err2 = sum((ei - ai) ** 2 for ei, ai in zip(e, a))
                err2 *= (1.0 + row["fragility"])
                w = row["precision"] * row["centrality"]
                per[key] = math.sqrt(err2)
                num += w * err2
                den += w
            disruption = float(relevance) * num / (1.0 + den)
            pre = c.execute(
                "SELECT COALESCE(MAX(id),0) m FROM grw_obs").fetchone()["m"]
            c.execute(
                "INSERT INTO grw_event VALUES(?,?,?,?,?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET vec=?, relevance=?,"
                " disruption=?, ts=?, assump_keys=?, pre_obs_id=?",
                (event_key, json.dumps(e), float(relevance), disruption,
                 ts, json.dumps(list(assump_keys)), pre,
                 json.dumps(e), float(relevance), disruption, ts,
                 json.dumps(list(assump_keys)), pre))
            return {"event_key": event_key, "disruption": disruption,
                    "per_assumption": per}

    # -- processing episodes ---------------------------------------------
    def revisit(self, event_key, features_vec, integration_outcome=None,
                persistence_outcome=None, ts=None):
        feats = [float(x) for x in features_vec]
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            prev = c.execute(
                "SELECT features FROM grw_revisit WHERE event_key=? "
                "ORDER BY id DESC LIMIT 1", (event_key,)).fetchone()
            prev_feats = (json.loads(prev["features"])
                          if prev else [0.0] * len(feats))
            if len(prev_feats) != len(feats):
                prev_feats = [0.0] * len(feats)
            full = feats + [0.5 * x for x in prev_feats]
            pred_i = self._predict(c, "integration", full)
            pred_p = self._predict(c, "persistence", full)
            if integration_outcome is not None:
                self._train(c, "integration", full,
                            float(integration_outcome))
            if persistence_outcome is not None:
                self._train(c, "persistence", full,
                            float(persistence_outcome))
            c.execute(
                "INSERT INTO grw_revisit(event_key,features,ts) "
                "VALUES(?,?,?)", (event_key, json.dumps(feats), ts))
            return {"integration_pred": pred_i,
                    "persistence_pred": pred_p}

    # -- rebuilding -------------------------------------------------------
    def rebuild(self, event_key, assump_key, new_vec,
                context_offsets=None, claimed_resolution=0.0, ts=None):
        new = [float(x) for x in new_vec]
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            arow = c.execute("SELECT * FROM grw_assump WHERE key=?",
                             (assump_key,)).fetchone()
            erow = c.execute("SELECT * FROM grw_event WHERE key=?",
                             (event_key,)).fetchone()
            if arow is None or erow is None:
                return {"ok": False}
            old = json.loads(arow["value"])
            e = json.loads(erow["vec"])
            if len(old) != len(new) or len(old) != len(e):
                raise ValueError("dimension mismatch")
            move = [n - o for n, o in zip(new, old)]
            toward_vec = [ei - o for ei, o in zip(e, old)]
            denom = math.sqrt(sum(x * x for x in toward_vec))
            toward = (sum(m * t for m, t in zip(move, toward_vec)) / denom
                      if denom > 0 else 0.0)
            toward = max(0.0, toward)
            movement = math.sqrt(sum(m * m for m in move))
            offsets = json.loads(arow["offsets"])
            cond_before = self._conditionality(offsets)
            if context_offsets:
                for ctx, vec in context_offsets.items():
                    offsets[str(ctx)] = [float(x) for x in vec]
            cond_after = self._conditionality(offsets)
            accommodation = toward + max(0.0, cond_after - cond_before)
            assimilation = max(0.0, float(claimed_resolution)
                               - min(1.0, movement))
            # negative: movement on dimensions the event barely touched
            max_touch = max((abs(t) for t in toward_vec), default=0.0)
            spread = sum(abs(m) for m, t in zip(move, toward_vec)
                         if abs(t) < 0.1 * max_touch)
            total_abs = sum(abs(m) for m in move)
            negative = (spread / total_abs * movement
                        if total_abs > 0 else 0.0)
            fragility = arow["fragility"] + assimilation
            c.execute(
                "UPDATE grw_assump SET value=?, offsets=?, fragility=? "
                "WHERE key=?",
                (json.dumps(new), json.dumps(offsets), fragility,
                 assump_key))
            c.execute(
                "INSERT INTO grw_rebuild(event_key,assump_key,"
                "accommodation,assimilation,negative,ts) "
                "VALUES(?,?,?,?,?,?)",
                (event_key, assump_key, accommodation, assimilation,
                 negative, ts))
            return {"ok": True, "accommodation": accommodation,
                    "assimilation": assimilation, "negative": negative,
                    "conditionality": cond_after,
                    "fragility_debt": fragility}

    # -- Janus-face ledger --------------------------------------------------
    def claim(self, event_key, claimed_vec, bias_features=None, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            c.execute(
                "INSERT INTO grw_claim(event_key,claimed,features,"
                "trained,ts) VALUES(?,?,?,0,?)",
                (event_key, json.dumps([float(x) for x in claimed_vec]),
                 json.dumps(bias_features)
                 if bias_features is not None else None, ts))
        return {"ok": True}

    def snapshot(self, obs_vec, ctx=0, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            cur = c.execute(
                "INSERT INTO grw_obs(vec,ctx,ts) VALUES(?,?,?)",
                (json.dumps([float(x) for x in obs_vec]), int(ctx), ts))
            return {"obs_id": cur.lastrowid}

    def observed_change(self):
        with self._lock, self._db() as c:
            rows = c.execute(
                "SELECT vec FROM grw_obs ORDER BY id").fetchall()
            if len(rows) < 2:
                return None
            first = json.loads(rows[0]["vec"])
            last = json.loads(rows[-1]["vec"])
            return [l - f for l, f in zip(last, first)]

    def set_distress(self, value):
        with self._lock, self._db() as c:
            c.execute("UPDATE grw_meta SET distress=? WHERE id=1",
                      (float(value),))
        return {"distress": float(value)}

    def account(self, event_key):
        with self._lock, self._db() as c:
            ev = c.execute("SELECT * FROM grw_event WHERE key=?",
                           (event_key,)).fetchone()
            if ev is None:
                return {"ok": False}
            pre = c.execute(
                "SELECT * FROM grw_obs WHERE id<=? ORDER BY id DESC "
                "LIMIT 1", (ev["pre_obs_id"],)).fetchone()
            post = c.execute(
                "SELECT * FROM grw_obs WHERE id>? ORDER BY id",
                (ev["pre_obs_id"],)).fetchall()
            claim_row = c.execute(
                "SELECT * FROM grw_claim WHERE event_key=? ORDER BY id "
                "DESC LIMIT 1", (event_key,)).fetchone()
            claimed = (json.loads(claim_row["claimed"])
                       if claim_row else None)
            observed = None
            sustained = 0.0
            if pre is not None and post:
                base = json.loads(pre["vec"])
                latest = json.loads(post[-1]["vec"])
                observed = [l - b for l, b in zip(latest, base)]
                if len(post) >= 2:
                    changes = []
                    for row in post[-2:]:
                        vec = json.loads(row["vec"])
                        changes.append([v - b for v, b in zip(vec, base)])
                    sustained = sum(
                        min(changes[0][j], changes[1][j])
                        for j in range(len(base))) / len(base)
            discrepancy = None
            discrepancy_norm = None
            if claimed is not None and observed is not None:
                discrepancy = [cl - ob for cl, ob in zip(claimed, observed)]
                discrepancy_norm = math.sqrt(
                    sum(d * d for d in discrepancy))
                if claim_row["features"] and not claim_row["trained"]:
                    self._train(c, "claim_bias",
                                json.loads(claim_row["features"]),
                                discrepancy_norm)
                    c.execute("UPDATE grw_claim SET trained=1 WHERE id=?",
                              (claim_row["id"],))
            rebuilds = c.execute(
                "SELECT COALESCE(SUM(accommodation),0) acc,"
                " COALESCE(SUM(assimilation),0) assim,"
                " COALESCE(SUM(negative),0) neg FROM grw_rebuild "
                "WHERE event_key=?", (event_key,)).fetchone()
            assump_keys = json.loads(ev["assump_keys"])
            fragility = 0.0
            for key in assump_keys:
                row = c.execute(
                    "SELECT fragility FROM grw_assump WHERE key=?",
                    (key,)).fetchone()
                if row:
                    fragility += row["fragility"]
            n_ctx = len({row["ctx"] for row in post})
            ctx_factor = min(1.0, n_ctx / 2.0)
            acc = rebuilds["acc"]
            constructive = (max(0.0, sustained) * ctx_factor
                            * acc / (1.0 + acc + fragility)
                            if observed is not None else 0.0)
            depreciation = (sum(-o for o in observed if o < 0)
                            if observed is not None else None)
            distress = c.execute(
                "SELECT distress FROM grw_meta WHERE id=1"
            ).fetchone()["distress"]
            return {
                "ok": True, "event_key": event_key,
                "disruption": ev["disruption"],
                "claimed": claimed, "observed": observed,
                "discrepancy": discrepancy,
                "discrepancy_norm": discrepancy_norm,
                "constructive_index": constructive,
                "depreciation": depreciation,
                "accommodation": acc,
                "assimilation": rebuilds["assim"],
                "negative_accommodation": rebuilds["neg"],
                "fragility_debt": fragility,
                "distress": distress,
                "n_snapshots_post": len(post),
                "n_contexts_post": n_ctx,
                "n_revisits": c.execute(
                    "SELECT COUNT(*) n FROM grw_revisit WHERE event_key=?",
                    (event_key,)).fetchone()["n"],
                "n_claims": c.execute(
                    "SELECT COUNT(*) n FROM grw_claim WHERE event_key=?",
                    (event_key,)).fetchone()["n"],
                "felt_suffering": False, "diagnosis": None,
            }

    def stats(self):
        with self._lock, self._db() as c:
            def count(table):
                return c.execute(
                    f"SELECT COUNT(*) n FROM {table}").fetchone()["n"]
            norms = {}
            for head in ("integration", "persistence", "claim_bias"):
                rows = c.execute(
                    "SELECT w FROM grw_w WHERE head=?", (head,)).fetchall()
                norms[head] = math.sqrt(sum(r["w"] ** 2 for r in rows))
            return {
                "assumptions": count("grw_assump"),
                "events": count("grw_event"),
                "revisits": count("grw_revisit"),
                "claims": count("grw_claim"),
                "snapshots": count("grw_obs"),
                "head_norms": norms,
                "distress": c.execute(
                    "SELECT distress FROM grw_meta WHERE id=1"
                ).fetchone()["distress"],
                "felt_suffering": False, "diagnosis": None,
            }
