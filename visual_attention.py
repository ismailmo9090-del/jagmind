"""Visual attention / priority map (functional analogue only).
Items are opaque IDs with numeric feature vectors, a grid cell, an
object id, and opaque feature tokens. All weights zero-start and
learned from lived episodes; contrast is measured from the scene,
never seeded. No felt-experience claim.

Guided Search: preattentive feature contrast, top-down template gain,
selection history, reward/threat, and scene priors combine into a
spatial priority map; selection is winner-take-all with inhibition of
return producing a scanpath. Salience is relational (centre-surround
contrast against the current scene), not intrinsic. Capture is
contingent on attentional set and can be prevented by learned signal
suppression: the attend signal is generated but gated, and both are
reported separately. Value-driven and threat-driven capture are
additive and independent of statistical distractor suppression (never
netted into one valence). Cueing/IOR is biphasic: facilitation early,
inhibition later, recovery last. Feature-similarity gain is global;
object spread co-selects same-object mates. Attentional blink stays
owned by access_dynamics; an optional access_gate multiplier can
modulate report of the winner.
"""
import math, sqlite3, threading, time

def _median(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])

class VisualAttentionMind:
    def __init__(self, db_path):
        self.db_path, self.lock = db_path, threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS vatt_dim(dim INT PRIMARY KEY,
              w REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS vatt_token(token TEXT PRIMARY KEY,
              reward REAL DEFAULT 0, threat REAL DEFAULT 0,
              suppress REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS vatt_cell(cell TEXT PRIMARY KEY,
              x REAL, y REAL, suppress REAL DEFAULT 0,
              target_prior REAL DEFAULT 0,
              last_attended REAL, ior_amp REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS vatt_object(oid TEXT PRIMARY KEY,
              boost REAL DEFAULT 0, last_ts REAL);
            CREATE TABLE IF NOT EXISTS vatt_meta(k TEXT PRIMARY KEY, v REAL);
            CREATE TABLE IF NOT EXISTS vatt_event(id INTEGER PRIMARY KEY
              AUTOINCREMENT, ts REAL, selected TEXT, target TEXT,
              reward REAL, threat REAL);""")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _meta(self, db, k, default):
        r = db.execute("SELECT v FROM vatt_meta WHERE k=?", (k,)).fetchone()
        return r[0] if r else default

    def _set_meta(self, db, k, v):
        db.execute("INSERT INTO vatt_meta VALUES(?,?) ON CONFLICT(k) "
                   "DO UPDATE SET v=?", (k, v, v))

    def _cell(self, db, cell, x=0.0, y=0.0):
        db.execute("INSERT OR IGNORE INTO vatt_cell(cell,x,y) VALUES(?,?,?)",
                   (str(cell), x, y))
        return db.execute("SELECT * FROM vatt_cell WHERE cell=?",
                          (str(cell),)).fetchone()

    def _token(self, db, token):
        if token is None:
            return None
        db.execute("INSERT OR IGNORE INTO vatt_token(token) VALUES(?)",
                   (str(token),))
        return db.execute("SELECT * FROM vatt_token WHERE token=?",
                          (str(token),)).fetchone()

    def _kernel(self, db, dt):
        """Biphasic cue/IOR kernel: facilitation, inhibition, recovery."""
        if dt is None or dt < 0:
            return 0.0
        tau_f = self._meta(db, "tau_f", 0.2)
        tau_i = self._meta(db, "tau_i", 0.5)
        tau_r = self._meta(db, "tau_r", 3.0)
        kappa = self._meta(db, "kappa", 1.5)
        return math.exp(-dt / tau_f) \
            - kappa * (1 - math.exp(-dt / tau_i)) * math.exp(-dt / tau_r)

    def priority_map(self, items, template=None, cue=None, now=None,
                     access_gate=1.0):
        """items: [{id, vec, cell, x, y, oid, token}]. cue: {x,y,ts}."""
        now = time.time() if now is None else now
        with self.lock, self._db() as db:
            dims = max((len(it["vec"]) for it in items), default=0)
            med, mad = [], []
            for d in range(dims):
                vals = [it["vec"][d] for it in items]
                m = _median(vals)
                med.append(m)
                # denominator: MAD plus a fraction of scene range, so a
                # lone singleton among identical items gives bounded
                # contrast instead of exploding on MAD=0
                mad.append(_median([abs(v - m) for v in vals])
                           + 0.05 * (max(vals) - min(vals)) + 1e-9)
            dim_w = {r["dim"]: r["w"] for r in
                     db.execute("SELECT * FROM vatt_dim")}
            sigma = self._meta(db, "sigma", 1.0)
            beta = self._meta(db, "beta_surround", 0.0)
            out = []
            for it in items:
                vec = it["vec"]
                contrast = []
                attend = 0.0        # raw scene contrast (signal generated)
                weighted = 0.0      # learned dimension gain applied
                for d in range(dims):
                    c = abs(vec[d] - med[d]) / mad[d]
                    contrast.append(c)
                    attend += c
                    weighted += math.exp(dim_w.get(d, 0.0)) * c
                # top-down template gain + surround suppression
                match_gain = 0.0
                set_match = 0.0
                if template is not None:
                    dist2 = sum((vec[d] - template[d]) ** 2
                                for d in range(dims))
                    dist = math.sqrt(dist2)
                    match_gain = math.exp(-dist2 / (2 * sigma * sigma)) \
                        - beta * math.exp(-((dist - sigma) ** 2)
                                          / (2 * sigma * sigma))
                    # set match: share of template deviation energy on
                    # this item's deviant dimensions
                    dev = [abs(template[d] - med[d]) for d in range(dims)]
                    tot_dev = sum(dev) or 1.0
                    set_match = sum(dev[d] / tot_dev
                                    for d in range(dims)
                                    if contrast[d] > 1.0)
                    set_match = min(1.0, set_match)
                cell = self._cell(db, it.get("cell", ""), it.get("x", 0.0),
                                  it.get("y", 0.0))
                tok = self._token(db, it.get("token"))
                suppress = (tok["suppress"] if tok else 0.0) \
                    + cell["suppress"]
                gate = set_match + (1 - set_match) * math.exp(-suppress)
                reward = tok["reward"] if tok else 0.0
                threat = tok["threat"] if tok else 0.0
                # cue + IOR spatial kernel
                temporal = 0.0
                if cue is not None:
                    dt = now - cue.get("ts", now)
                    d2 = (it.get("x", 0.0) - cue.get("x", 0.0)) ** 2 \
                        + (it.get("y", 0.0) - cue.get("y", 0.0)) ** 2
                    temporal += self._kernel(db, dt) * math.exp(-d2 / 2.0)
                if cell["last_attended"] is not None:
                    dt = now - cell["last_attended"]
                    temporal += cell["ior_amp"] * self._kernel(db, dt)
                obj_boost = 0.0
                if it.get("oid") is not None:
                    r = db.execute("SELECT * FROM vatt_object WHERE oid=?",
                                   (str(it["oid"]),)).fetchone()
                    if r and r["last_ts"] is not None:
                        obj_boost = r["boost"] \
                            * math.exp(-max(0.0, now - r["last_ts"]) / 2.0)
                priority = weighted * gate + match_gain + reward + threat \
                    + cell["target_prior"] + temporal + obj_boost
                out.append({"id": it["id"], "priority": round(priority, 4),
                            "attend_signal": round(attend, 4),
                            "gate": round(gate, 4),
                            "match_gain": round(match_gain, 4),
                            "reward": round(reward, 4),
                            "threat": round(threat, 4),
                            "target_prior": round(cell["target_prior"], 4),
                            "temporal": round(temporal, 4),
                            "object_boost": round(obj_boost, 4),
                            "contrast": [round(c, 3) for c in contrast]})
            # divisive normalisation (biased competition)
            tot = sum(max(0.0, o["priority"]) for o in out) or 1.0
            for o in out:
                o["share"] = round(max(0.0, o["priority"]) / tot
                                   * access_gate, 4)
            out.sort(key=lambda o: -o["priority"])
            return out

    def attend(self, item, now=None):
        now = time.time() if now is None else now
        with self.lock, self._db() as db:
            cell = self._cell(db, item.get("cell", ""), item.get("x", 0.0),
                              item.get("y", 0.0))
            db.execute("UPDATE vatt_cell SET last_attended=?,ior_amp=1.0,"
                       "n=n+1 WHERE cell=?", (now, str(item.get("cell", ""))))
            if item.get("oid") is not None:
                db.execute("INSERT INTO vatt_object VALUES(?,?,?) "
                           "ON CONFLICT(oid) DO UPDATE SET boost=1.0,"
                           "last_ts=?",
                           (str(item["oid"]), 1.0, now, now))

    def scan(self, items, template=None, target_id=None, now=None,
             steps=None):
        now = time.time() if now is None else now
        remaining = list(items)
        order = []
        steps = steps or len(items)
        for s in range(steps):
            if not remaining:
                break
            ranked = self.priority_map(remaining, template=template,
                                       now=now + s * 0.05)
            winner_id = ranked[0]["id"]
            winner = next(it for it in remaining if it["id"] == winner_id)
            order.append(winner_id)
            self.attend(winner, now=now + s * 0.05)
            remaining = [it for it in remaining if it["id"] != winner_id]
            if target_id is not None and winner_id == target_id:
                break
        return {"order": order,
                "steps_to_target": (order.index(target_id) + 1
                                    if target_id in order else None)}

    def learn_episode(self, items, selected_id, target_id, reward=0.0,
                      threat=0.0, now=None):
        now = time.time() if now is None else now
        with self.lock, self._db() as db:
            dims = max((len(it["vec"]) for it in items), default=0)
            med = [_median([it["vec"][d] for it in items])
                   for d in range(dims)]
            mad = [_median([abs(it["vec"][d] - med[d]) for it in items])
                   + 0.05 * (max(it["vec"][d] for it in items)
                             - min(it["vec"][d] for it in items)) + 1e-9
                   for d in range(dims)]
            for it in items:
                cell = self._cell(db, it.get("cell", ""), it.get("x", 0.0),
                                  it.get("y", 0.0))
                tok = self._token(db, it.get("token"))
                lr_cell = 0.3 / (1 + 0.05 * cell["n"])
                if it["id"] == target_id:
                    db.execute("UPDATE vatt_cell SET target_prior="
                               "target_prior+?*(1-target_prior),n=n+1 "
                               "WHERE cell=?",
                               (lr_cell, str(it.get("cell", ""))))
                    if tok is not None:
                        lr = 0.3 / (1 + 0.05 * tok["n"])
                        db.execute("UPDATE vatt_token SET reward=reward+?*(?-reward),"
                                   "threat=threat+?*(?-threat),n=n+1 "
                                   "WHERE token=?",
                                   (lr, reward, lr, threat,
                                    str(it.get("token"))))
                    # dimension gains: contrast predicted the target
                    for d in range(dims):
                        c = abs(it["vec"][d] - med[d]) / mad[d]
                        db.execute("INSERT OR IGNORE INTO vatt_dim(dim) "
                                   "VALUES(?)", (d,))
                        r = db.execute("SELECT w,n FROM vatt_dim WHERE dim=?",
                                       (d,)).fetchone()
                        grad = 0.05 * (min(c, 3.0) - 1.0) / (1 + 0.05 * r[1])
                        # cap learned gain so exp(w) cannot explode
                        new_w = max(-2.0, min(2.0, r[0] + grad))
                        db.execute("UPDATE vatt_dim SET w=?,n=n+1 "
                                   "WHERE dim=?", (new_w, d))
                else:
                    # present-but-not-target: statistical suppression
                    db.execute("UPDATE vatt_cell SET suppress=suppress+?*(1-suppress),"
                               "target_prior=target_prior*(1-?),n=n+1 "
                               "WHERE cell=?",
                               (lr_cell, lr_cell, str(it.get("cell", ""))))
                    if tok is not None:
                        lr = 0.3 / (1 + 0.05 * tok["n"])
                        db.execute("UPDATE vatt_token SET suppress="
                                   "suppress+?*(1-suppress),n=n+1 "
                                   "WHERE token=?",
                                   (lr, str(it.get("token"))))
                        # value/threat capture also attaches to selected
                        # distractor tokens when outcome followed
                        if it["id"] == selected_id and (reward or threat):
                            db.execute("UPDATE vatt_token SET reward="
                                       "reward+?*(?-reward),threat=threat+?*(?-threat) "
                                       "WHERE token=?",
                                       (lr, reward, lr, threat,
                                        str(it.get("token"))))
            db.execute("INSERT INTO vatt_event(ts,selected,target,reward,"
                       "threat) VALUES(?,?,?,?,?)",
                       (now, str(selected_id), str(target_id), reward, threat))

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return {"events": q("SELECT COUNT(*) FROM vatt_event"),
                    "cells": q("SELECT COUNT(*) FROM vatt_cell"),
                    "tokens": q("SELECT COUNT(*) FROM vatt_token"),
                    "mean_suppression": round(q(
                        "SELECT AVG(suppress) FROM vatt_token"), 4),
                    "mean_reward_capture": round(q(
                        "SELECT AVG(ABS(reward)) FROM vatt_token"), 4),
                    "mean_threat_capture": round(q(
                        "SELECT AVG(ABS(threat)) FROM vatt_token"), 4),
                    "ior_kappa": self._meta(db, "kappa", 1.5),
                    "template_sigma": self._meta(db, "sigma", 1.0),
                    "phenomenal_experience":
                        "not measured; not claimed"}
