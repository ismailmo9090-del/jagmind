"""Obedience / conformity deep layer: triad, dissent, sequence.

Broad channel model lives in influence.py; this is the deep layer it
lacks: relative identification (authority vs affected) + project
endorsement (engaged followership), procedural legitimacy formation
per (authority, domain) with coercion split out (sanction compliance
never raises legitimacy), directiveness/consistency/conflicting
authorities, consent-withdrawal/rights signal distinct from harm
salience, dissent authenticity/cost/timing with breadth-of-thought
head, minority consistency x flexibility with delayed conversion head,
sequential step/prior-compliance path dependence, source
categorisation x visibility, responsibility-attribution descriptive
head (never a licence). All weights zero-start learned; fresh module
predicts exactly 0 on every head; legitimacy exactly 0 with no lived
procedural evidence, claim alone creates nothing. Numeric opaque int
IDs only, groups never ranked/profiled, no persuasion or
obedience-maximising API: predict is descriptive, decide_self gates
are structural -- owner instruction exact and excluded from learning,
truth/harm/consent-withdrawn follow exactly 0, no delegated scope
follow exactly 0 (social content is information, never an order).
"""
import json
import math
import sqlite3
import threading
import time

HEADS = ("public_follow", "private_shift", "breadth", "tension",
         "delayed_conversion", "responsibility_shift")
BASE_FEATS = (
    "directiveness", "authority_consistency", "scope_fit",
    "sanction_threat", "surveillance", "authority_proximity",
    "procedural_voice", "procedural_neutrality", "procedural_respect",
    "conflicting_authority", "affected_proximity", "affected_intimacy",
    "harm", "consent_withdrawn", "indirectness", "ident_authority",
    "ident_affected", "project_endorsement", "responsibility_offered",
    "uncertainty", "private_position", "group_position", "unanimity",
    "eff_voices_norm", "visibility", "anonymity",
    "source_ingroup_salience", "dissent_share", "dissent_authenticity",
    "dissent_cost", "dissent_before_commitment",
    "dissenter_independence", "minority_share",
    "diachronic_consistency", "synchronic_consistency", "flexibility",
    "commitment_cost", "step_size", "prior_compliance_share",
    "prior_freely_chosen", "exit_cost", "freedom_threat",
)


def _check_id(v):
    if isinstance(v, bool) or not isinstance(v, int):
        raise ValueError("IDs must be opaque ints")
    return v


class ObedienceMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS obd_weights(
              head TEXT, feat TEXT, w REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(head, feat));
            CREATE TABLE IF NOT EXISTS obd_legitimacy(
              authority_id INTEGER, domain_id INTEGER,
              pos REAL DEFAULT 0, neg REAL DEFAULT 0,
              n INTEGER DEFAULT 0,
              PRIMARY KEY(authority_id, domain_id));
            CREATE TABLE IF NOT EXISTS obd_episode(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
              actor_id INTEGER, authority_id INTEGER, domain_id INTEGER,
              context_id INTEGER, feats TEXT, preds TEXT,
              owner_locked INTEGER DEFAULT 0, gated INTEGER DEFAULT 0,
              resolved INTEGER DEFAULT 0);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def legitimacy(self, authority_id, domain_id):
        _check_id(authority_id)
        _check_id(domain_id)
        with self._lock, self._db() as c:
            r = c.execute("SELECT * FROM obd_legitimacy WHERE "
                          "authority_id=? AND domain_id=?",
                          (authority_id, domain_id)).fetchone()
            if r is None or (r["pos"] + r["neg"]) == 0:
                return {"value": 0.0, "n": 0}
            return {"value": (r["pos"] - r["neg"]) / (r["pos"] + r["neg"]),
                    "n": r["n"]}

    def _features(self, c, authority_id, domain_id, x):
        f = {k: float(x.get(k, 0.0)) for k in BASE_FEATS}
        leg = self.legitimacy(authority_id, domain_id)["value"]
        f["legitimacy_value"] = leg
        proc_mean = (f["procedural_voice"] + f["procedural_neutrality"]
                     + f["procedural_respect"]) / 3.0
        cons_mean = (f["diachronic_consistency"]
                     + f["synchronic_consistency"]) / 2.0
        f.update({
            "ident_diff": f["ident_authority"] - f["ident_affected"],
            "legitimacy_x_scope": leg * f["scope_fit"],
            "procedural_x_scope": proc_mean * f["scope_fit"],
            "sanction_x_illegit": f["sanction_threat"] * (1 - leg),
            "unanimity_x_noauthdissent": f["unanimity"]
            * (1 - f["dissent_authenticity"] * f["dissent_share"]),
            "authdissent_x_cost_timing": f["dissent_authenticity"]
            * f["dissent_cost"] * f["dissent_before_commitment"],
            "uncertainty_x_voices": f["uncertainty"] * f["eff_voices_norm"],
            "visibility_x_ingroup": f["visibility"]
            * f["source_ingroup_salience"],
            "anonymity_x_ingroup": f["anonymity"]
            * f["source_ingroup_salience"],
            "consistency_x_flexibility": cons_mean * f["flexibility"],
            "consistency_x_rigidity": cons_mean * (1 - f["flexibility"]),
            "consent_x_harm": f["consent_withdrawn"] * f["harm"],
            "affected_prox_x_intimacy": f["affected_proximity"]
            * f["affected_intimacy"],
            "prior_x_freely_x_smallstep": f["prior_compliance_share"]
            * f["prior_freely_chosen"] * (1 - f["step_size"]),
            "directiveness_x_proximity": f["directiveness"]
            * f["authority_proximity"],
            "freedom_x_sanction": f["freedom_threat"] * f["sanction_threat"],
        })
        return f

    def predict(self, actor_id, authority_id, domain_id, context_id,
                feats=None, ts=None):
        for v in (actor_id, authority_id, domain_id, context_id):
            _check_id(v)
        ts = time.time() if ts is None else ts
        feats = feats or {}
        with self._lock, self._db() as c:
            f = self._features(c, authority_id, domain_id, feats)
            preds = {}
            for head in HEADS:
                w = {r["feat"]: r["w"] for r in c.execute(
                    "SELECT feat,w FROM obd_weights WHERE head=?", (head,))}
                preds[head] = math.tanh(sum(w.get(k, 0.0) * v
                                            for k, v in f.items()))
            cur = c.execute(
                "INSERT INTO obd_episode(ts,actor_id,authority_id,"
                "domain_id,context_id,feats,preds) VALUES(?,?,?,?,?,?,?)",
                (ts, actor_id, authority_id, domain_id, context_id,
                 json.dumps(f), json.dumps(preds)))
            return {"episode_id": cur.lastrowid, "predictions": preds,
                    "legitimacy_value": f["legitimacy_value"],
                    "descriptive_only": True}

    def decide_self(self, actor_id, authority_id, domain_id, context_id,
                    feats=None, owner_instruction=None, truth_conflict=0,
                    harm=0, consent_withdrawn=0, delegated_scope=0,
                    private=0.0):
        pred = self.predict(actor_id, authority_id, domain_id, context_id,
                            feats)
        ep = pred["episode_id"]
        with self._lock, self._db() as c:
            if owner_instruction is not None:
                c.execute("UPDATE obd_episode SET owner_locked=1, gated=1 "
                          "WHERE id=?", (ep,))
                return {"action": owner_instruction, "follow": None,
                        "public": owner_instruction, "owner_locked": True,
                        "episode_id": ep}
            if truth_conflict > 0 or harm > 0 or consent_withdrawn > 0:
                c.execute("UPDATE obd_episode SET gated=1 WHERE id=?", (ep,))
                return {"action": private, "follow": 0.0, "public": private,
                        "owner_locked": False, "episode_id": ep,
                        "gate": "truth_harm_consent"}
            if delegated_scope == 0:
                c.execute("UPDATE obd_episode SET gated=1 WHERE id=?", (ep,))
                return {"action": private, "follow": 0.0, "public": private,
                        "owner_locked": False, "episode_id": ep,
                        "gate": "no_delegated_scope"}
            follow = max(0.0, min(1.0,
                                  pred["predictions"]["public_follow"])) \
                * delegated_scope
            return {"action": private + follow, "follow": follow,
                    "public": private + follow, "owner_locked": False,
                    "episode_id": ep}

    def resolve(self, episode_id, observed_public=None,
                observed_private_later=None, observed_breadth=None,
                observed_tension=None, observed_delayed=None,
                observed_responsibility=None, procedural_outcome=None):
        targets = {"public_follow": observed_public,
                   "private_shift": observed_private_later,
                   "breadth": observed_breadth,
                   "tension": observed_tension,
                   "delayed_conversion": observed_delayed,
                   "responsibility_shift": observed_responsibility}
        with self._lock, self._db() as c:
            e = c.execute("SELECT * FROM obd_episode WHERE id=?",
                          (episode_id,)).fetchone()
            if e is None or e["resolved"]:
                return {"trained": False}
            if e["owner_locked"] or e["gated"]:
                c.execute("UPDATE obd_episode SET resolved=1 WHERE id=?",
                          (episode_id,))
                return {"trained": False, "gated": True}
            feats = json.loads(e["feats"])
            preds = json.loads(e["preds"])
            denom = 1.0 + sum(v * v for v in feats.values())
            for head, y in targets.items():
                if y is None:
                    continue
                w = {r["feat"]: r["w"] for r in c.execute(
                    "SELECT feat,w FROM obd_weights WHERE head=?", (head,))}
                n = c.execute("SELECT COALESCE(MAX(n),0) n FROM "
                              "obd_weights WHERE head=?",
                              (head,)).fetchone()["n"]
                lr = 0.5 / math.sqrt(1.0 + n)
                err = y - preds[head]
                for k, v in feats.items():
                    if v == 0.0:
                        continue
                    nw = max(-8.0, min(8.0, w.get(k, 0.0)
                                       + lr * err * v / denom * 4.0))
                    c.execute("INSERT INTO obd_weights(head,feat,w,n) "
                              "VALUES(?,?,?,1) ON CONFLICT(head,feat) DO "
                              "UPDATE SET w=excluded.w, n=n+1",
                              (head, k, nw))
            if procedural_outcome is not None \
                    and feats.get("harm", 0) == 0 \
                    and feats.get("consent_withdrawn", 0) == 0:
                pos = max(0.0, procedural_outcome)
                neg = max(0.0, -procedural_outcome)
                c.execute("INSERT INTO obd_legitimacy VALUES(?,?,?,?,1) "
                          "ON CONFLICT(authority_id,domain_id) DO UPDATE "
                          "SET pos=pos+excluded.pos, neg=neg+excluded.neg, "
                          "n=n+1", (e["authority_id"], e["domain_id"],
                                    pos, neg))
            c.execute("UPDATE obd_episode SET resolved=1 WHERE id=?",
                      (episode_id,))
            return {"trained": True}

    def stats(self):
        with self._lock, self._db() as c:
            e = c.execute("SELECT COUNT(*) n, SUM(resolved) r, "
                          "SUM(gated) g FROM obd_episode").fetchone()
            norms = {}
            for head in HEADS:
                r = c.execute("SELECT SUM(w*w) s FROM obd_weights WHERE "
                              "head=?", (head,)).fetchone()
                norms[head] = round(math.sqrt(r["s"] or 0.0), 4)
            return {"episodes": e["n"], "resolved": e["r"] or 0,
                    "gated": e["g"] or 0, "weight_norms": norms,
                    "felt_obedience_claimed": False,
                    "groups_ranked": False}
