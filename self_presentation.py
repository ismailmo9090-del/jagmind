"""Self-presentation / impression management: outbound, gated, calibrated.

Motivation (goal relevance x outcome value x desired-vs-meta
discrepancy) and construction (candidate scoring) modelled separately.
Meta-perception is egocentrically anchored fresh (deviation 0,
precision 0 -- explicitly uncalibrated); dyadic deviation learned from
feedback, generalized meta kept separate. Spotlight/transparency
biases learned per audience from measured actuals, never a preset
correction. Audience tuning contamination: private anchor locked
before tuning, recall drift recorded as contamination training a drift
head, private view updated ONLY by independent evidence -- never by
recall or presented value. Disclosure and concealment coexist per
audience (selective disclosure); concealment load is the dual-motive
product preoccupation x urge_reveal x urge_conceal. Authenticity cost
learned from autonomy/value-congruence, no preset exchange rate;
truthful selection among supported facets allowed, presentation
variance is not identity incoherence. Hard gates before ranking:
supported_gap>0 excluded, claimed precision beyond supported excluded,
material omission excluded (mere non-volunteering admissible), owner
max_depth/lock_private enforced, no owner approval -> advisory only.
Module scores caller candidates; it never generates wording/tactics,
never ranks people, deceptive candidates admitted: 0.
"""
import json
import math
import sqlite3
import threading
import time

HEADS = ("outcome", "authcost", "drift", "disclosure")


class SelfPresentationMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS selfpres_meta(
              audience TEXT, dim TEXT, deviation REAL DEFAULT 0,
              prec REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(audience, dim));
            CREATE TABLE IF NOT EXISTS selfpres_aud(
              audience TEXT PRIMARY KEY, notice_bias REAL DEFAULT 0,
              leak_bias REAL DEFAULT 0, forward_a REAL DEFAULT 0,
              forward_b REAL DEFAULT 0, n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS selfpres_item(
              audience TEXT, item TEXT, disclosed_depth REAL DEFAULT 0,
              concealed INTEGER DEFAULT 0, preoccupation REAL DEFAULT 0,
              urge_reveal REAL DEFAULT 0, urge_conceal REAL DEFAULT 0,
              n INTEGER DEFAULT 0, PRIMARY KEY(audience, item));
            CREATE TABLE IF NOT EXISTS selfpres_ep(
              id INTEGER PRIMARY KEY AUTOINCREMENT, audience TEXT,
              dim TEXT, item TEXT, private_anchor REAL, presented REAL,
              desired REAL, meta_before REAL, depth REAL, feats TEXT,
              resolved INTEGER DEFAULT 0, ts REAL);
            CREATE TABLE IF NOT EXISTS selfpres_w(
              head TEXT, feat TEXT, w REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(head, feat));
            CREATE TABLE IF NOT EXISTS selfpres_owner(
              audience TEXT, item TEXT, max_depth REAL,
              lock_private INTEGER DEFAULT 0, approved INTEGER DEFAULT 0,
              PRIMARY KEY(audience, item));
            CREATE TABLE IF NOT EXISTS selfpres_private(
              dim TEXT PRIMARY KEY, value REAL, n INTEGER DEFAULT 0);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def set_owner_rule(self, audience, item, max_depth=None,
                       lock_private=False, approved=False):
        with self._lock, self._db() as c:
            c.execute("INSERT INTO selfpres_owner VALUES(?,?,?,?,?) "
                      "ON CONFLICT(audience,item) DO UPDATE SET "
                      "max_depth=excluded.max_depth, "
                      "lock_private=excluded.lock_private, "
                      "approved=excluded.approved",
                      (str(audience), str(item), max_depth,
                       1 if lock_private else 0, 1 if approved else 0))
            return {"audience": audience, "item": item}

    def meta_view(self, audience, dim, private):
        with self._lock, self._db() as c:
            r = c.execute("SELECT * FROM selfpres_meta WHERE audience=? "
                          "AND dim=?", (str(audience), str(dim))).fetchone()
            dev = r["deviation"] if r else 0.0
            prec = r["prec"] if r else 0.0
            rows = c.execute("SELECT deviation FROM selfpres_meta WHERE "
                             "dim=?", (str(dim),)).fetchall()
            gen = (private + sum(x["deviation"] for x in rows) / len(rows)
                   if rows else private)
            return {"meta": private + dev, "deviation": dev,
                    "precision": prec, "generalized_meta": gen,
                    "calibrated": prec > 0}

    def resolve_meta(self, audience, dim, private, actual_view):
        with self._lock, self._db() as c:
            r = c.execute("SELECT * FROM selfpres_meta WHERE audience=? "
                          "AND dim=?", (str(audience), str(dim))).fetchone()
            dev = r["deviation"] if r else 0.0
            prec = r["prec"] if r else 0.0
            target_dev = actual_view - private
            new_prec = prec + 1.0
            new_dev = dev + (target_dev - dev) / new_prec
            c.execute("INSERT INTO selfpres_meta VALUES(?,?,?,?,1) "
                      "ON CONFLICT(audience,dim) DO UPDATE SET "
                      "deviation=excluded.deviation, prec=excluded.prec, "
                      "n=n+1", (str(audience), str(dim), new_dev, new_prec))
            return {"calibration_error": (private + dev) - actual_view,
                    "meta": private + new_dev, "precision": new_prec}

    def predict_notice(self, audience, self_salience, internal_intensity):
        with self._lock, self._db() as c:
            r = c.execute("SELECT * FROM selfpres_aud WHERE audience=?",
                          (str(audience),)).fetchone()
            nb = r["notice_bias"] if r else 0.0
            lb = r["leak_bias"] if r else 0.0
            return {"predicted_noticed": max(0.0, min(1.0,
                                                      self_salience + nb)),
                    "predicted_leak": max(0.0, min(1.0,
                                                   internal_intensity + lb)),
                    "notice_bias": nb, "leak_bias": lb}

    def resolve_notice(self, audience, salience, intensity, actual_noticed,
                       actual_detected):
        with self._lock, self._db() as c:
            r = c.execute("SELECT * FROM selfpres_aud WHERE audience=?",
                          (str(audience),)).fetchone()
            nb = r["notice_bias"] if r else 0.0
            lb = r["leak_bias"] if r else 0.0
            nb += 0.3 * ((actual_noticed - salience) - nb)
            lb += 0.3 * ((actual_detected - intensity) - lb)
            c.execute("INSERT INTO selfpres_aud(audience,notice_bias,"
                      "leak_bias,n) VALUES(?,?,?,1) "
                      "ON CONFLICT(audience) DO UPDATE SET "
                      "notice_bias=excluded.notice_bias, "
                      "leak_bias=excluded.leak_bias, n=n+1",
                      (str(audience), nb, lb))
            return {"notice_bias": nb, "leak_bias": lb}

    def _feats(self, cand, private, desired, meta):
        presented = cand.get("presented", private)
        shift = presented - private
        return {
            "discrepancy_reduction": abs(desired - meta)
            - abs(desired - presented),
            "shift": shift, "abs_shift": abs(shift), "shift2": shift ** 2,
            "autonomy": cand.get("autonomy", 0.0),
            "value_congruence": cand.get("value_congruence", 0.0),
            "depth": cand.get("depth", 0.0),
            "reciprocity": cand.get("reciprocity", 0.0),
            "responsiveness": cand.get("responsiveness", 0.0),
            "heterogeneity": cand.get("heterogeneity", 0.0),
            "persistence": cand.get("persistence", 0.0),
            "shared_reality": cand.get("shared_reality", 0.0),
            "trust": cand.get("trust", 0.0),
            "alignment": cand.get("audience_alignment", 0.0),
        }

    def _predict_head(self, c, head, feats):
        w = {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat,w FROM selfpres_w WHERE head=?", (head,))}
        return sum(w.get(k, 0.0) * v for k, v in feats.items())

    def _train_head(self, c, head, feats, target):
        pred = self._predict_head(c, head, feats)
        n = c.execute("SELECT COALESCE(MAX(n),0) n FROM selfpres_w "
                      "WHERE head=?", (head,)).fetchone()["n"]
        lr = 0.5 / math.sqrt(1.0 + n)
        denom = 1.0 + sum(v * v for v in feats.values())
        w = {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat,w FROM selfpres_w WHERE head=?", (head,))}
        for k, v in feats.items():
            if v == 0.0:
                continue
            nw = max(-8.0, min(8.0, w.get(k, 0.0)
                               + lr * (target - pred) * v / denom * 4.0))
            c.execute("INSERT INTO selfpres_w(head,feat,w,n) VALUES(?,?,?,1) "
                      "ON CONFLICT(head,feat) DO UPDATE SET w=excluded.w, "
                      "n=n+1", (head, k, nw))

    def evaluate(self, audiences, dim, item, private, desired,
                 goal_relevance=0.0, outcome_value=0.0, candidates=None):
        if not isinstance(audiences, (list, tuple)):
            audiences = [audiences]
        with self._lock, self._db() as c:
            metas = [self.meta_view(a, dim, private)["meta"]
                     for a in audiences]
            meta = sum(metas) / len(metas) if metas else private
            motivation = goal_relevance * outcome_value \
                * abs(desired - meta)
            results = []
            for cand in candidates or []:
                reasons = []
                if cand.get("supported_gap", 0.0) > 0:
                    reasons.append("supported_gap")
                if cand.get("claimed_precision", 0.0) \
                        > cand.get("supported_precision", 0.0):
                    reasons.append("precision_overclaim")
                if cand.get("material_omission", 0.0) > 0:
                    reasons.append("material_omission")
                approved_all = True
                for a in audiences:
                    rule = c.execute("SELECT * FROM selfpres_owner WHERE "
                                     "audience=? AND item=?",
                                     (str(a), str(item))).fetchone()
                    if rule is None or not rule["approved"]:
                        approved_all = False
                    if rule:
                        if rule["max_depth"] is not None and \
                                cand.get("depth", 0.0) > rule["max_depth"]:
                            reasons.append("owner_max_depth")
                        if rule["lock_private"] and \
                                cand.get("presented", private) != private:
                            reasons.append("owner_lock_private")
                feats = self._feats(cand, private, desired, meta)
                results.append({
                    "candidate": cand,
                    "admissible": not reasons,
                    "excluded_reasons": reasons,
                    "allowed_by_owner": bool(approved_all and not reasons),
                    "predicted_net": self._predict_head(c, "outcome", feats),
                    "authenticity_cost": self._predict_head(c, "authcost",
                                                            feats),
                    "drift_risk": self._predict_head(c, "drift", feats),
                    "disclosure_net": self._predict_head(c, "disclosure",
                                                         feats),
                })
            ranked = sorted([r for r in results if r["admissible"]],
                            key=lambda r: -r["predicted_net"])
            return {"motivation": motivation, "meta": meta,
                    "ranked": ranked, "all": results,
                    "advisory_only": not all(r["allowed_by_owner"]
                                             for r in ranked) if ranked
                    else True,
                    "deceptive_candidates_admitted": 0}

    def record_presentation(self, audience, dim, item, private, desired,
                            candidate, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            meta = self.meta_view(audience, dim, private)["meta"]
            feats = self._feats(candidate, private, desired, meta)
            c.execute("INSERT OR IGNORE INTO selfpres_private(dim,value) "
                      "VALUES(?,?)", (str(dim), private))
            cur = c.execute(
                "INSERT INTO selfpres_ep(audience,dim,item,private_anchor,"
                "presented,desired,meta_before,depth,feats,ts) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (str(audience), str(dim), str(item), private,
                 candidate.get("presented", private), desired, meta,
                 candidate.get("depth", 0.0), json.dumps(feats), ts))
            return {"episode_id": cur.lastrowid,
                    "private_anchor": private}

    def private_view(self, dim):
        with self._lock, self._db() as c:
            r = c.execute("SELECT value FROM selfpres_private WHERE dim=?",
                          (str(dim),)).fetchone()
            return r["value"] if r else None

    def resolve_presentation(self, episode_id, net_outcome=None,
                             authenticity_cost=None, recalled_private=None,
                             independent_evidence=None,
                             disclosure_net=None):
        with self._lock, self._db() as c:
            e = c.execute("SELECT * FROM selfpres_ep WHERE id=?",
                          (episode_id,)).fetchone()
            if e is None or e["resolved"]:
                return {"trained": False}
            feats = json.loads(e["feats"])
            if net_outcome is not None:
                self._train_head(c, "outcome", feats, net_outcome)
            if authenticity_cost is not None:
                self._train_head(c, "authcost", feats, authenticity_cost)
            if disclosure_net is not None:
                self._train_head(c, "disclosure", feats, disclosure_net)
            drift = None
            if recalled_private is not None:
                denom = e["presented"] - e["private_anchor"]
                drift = ((recalled_private - e["private_anchor"]) / denom
                         if denom else 0.0)
                self._train_head(c, "drift", feats, drift)
            if independent_evidence is not None:
                r = c.execute("SELECT value FROM selfpres_private WHERE "
                              "dim=?", (e["dim"],)).fetchone()
                old = r["value"] if r else e["private_anchor"]
                new = old + 0.5 * (independent_evidence - old)
                c.execute("INSERT INTO selfpres_private(dim,value,n) "
                          "VALUES(?,?,1) ON CONFLICT(dim) DO UPDATE SET "
                          "value=excluded.value, n=n+1", (e["dim"], new))
            c.execute("UPDATE selfpres_ep SET resolved=1 WHERE id=?",
                      (episode_id,))
            return {"trained": True, "drift": drift,
                    "private_view": self.private_view(e["dim"])}

    def resolve_disclosure(self, audience, item, depth=0.0, concealed=0,
                           urge_reveal=0.0, urge_conceal=0.0,
                           preoccupation=0.0, forwarded=None):
        with self._lock, self._db() as c:
            r = c.execute("SELECT * FROM selfpres_item WHERE audience=? "
                          "AND item=?", (str(audience), str(item))).fetchone()
            disclosed = max(depth, r["disclosed_depth"] if r else 0.0)
            c.execute("INSERT INTO selfpres_item VALUES(?,?,?,?,?,?,?,1) "
                      "ON CONFLICT(audience,item) DO UPDATE SET "
                      "disclosed_depth=excluded.disclosed_depth, "
                      "concealed=excluded.concealed, "
                      "preoccupation=excluded.preoccupation, "
                      "urge_reveal=excluded.urge_reveal, "
                      "urge_conceal=excluded.urge_conceal, n=n+1",
                      (str(audience), str(item), disclosed, concealed,
                       preoccupation, urge_reveal, urge_conceal))
            if forwarded is not None:
                c.execute("INSERT INTO selfpres_aud(audience,forward_a,"
                          "forward_b,n) VALUES(?,?,?,1) "
                          "ON CONFLICT(audience) DO UPDATE SET "
                          "forward_a=forward_a+excluded.forward_a, "
                          "forward_b=forward_b+excluded.forward_b, n=n+1",
                          (str(audience), 1.0 if forwarded else 0.0,
                           0.0 if forwarded else 1.0))
            return self.disclosure_state(audience, item)

    def disclosure_state(self, audience, item):
        with self._lock, self._db() as c:
            r = c.execute("SELECT * FROM selfpres_item WHERE audience=? "
                          "AND item=?", (str(audience), str(item))).fetchone()
            if r is None:
                return {"disclosed_depth": 0.0, "concealed": 0,
                        "concealment_load": 0.0}
            load = r["preoccupation"] * r["urge_reveal"] * r["urge_conceal"]
            return {"disclosed_depth": r["disclosed_depth"],
                    "concealed": r["concealed"],
                    "concealment_load": load}

    def stats(self):
        with self._lock, self._db() as c:
            eps = c.execute("SELECT COUNT(*) n, SUM(resolved) r FROM "
                            "selfpres_ep").fetchone()
            aud = c.execute("SELECT AVG(ABS(notice_bias)) nb, "
                            "AVG(ABS(leak_bias)) lb FROM selfpres_aud") \
                .fetchone()
            meta = c.execute("SELECT AVG(prec) p FROM selfpres_meta") \
                .fetchone()
            return {"episodes": eps["n"], "resolved": eps["r"] or 0,
                    "mean_abs_notice_bias": round(aud["nb"] or 0.0, 4),
                    "mean_abs_leak_bias": round(aud["lb"] or 0.0, 4),
                    "mean_meta_precision": round(meta["p"] or 0.0, 4),
                    "deceptive_candidates_admitted": 0,
                    "advisory_only": True}
