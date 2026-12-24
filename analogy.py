"""Analogical reasoning and structure mapping (round 89).

Retrieval (surface-heavy, lure-prone) vs mapping (structural)
separate learned weights; one-to-one + parallel connectivity;
systematicity; candidate inferences pending until confirmed;
schema induction by comparison; relational shift learned.
Functional analogue only.
"""
import itertools, json, math, sqlite3, threading, time


def _sig(x):
    return 1 / (1 + math.exp(-max(-30, min(30, x))))


def _cos(a, b):
    d = math.sqrt(sum(x * x for x in a) * sum(y * y for y in b)) or 1e-9
    return sum(x * y for x, y in zip(a, b)) / d


class AnalogyMind:
    W0 = dict(ret_surf=.8, ret_rel=.2, map_surf=.5, map_rel=.5, sys=.5,
              inf_a=1.0, inf_b=0.0, theta=0.55)

    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS ana_domains(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL);
            CREATE TABLE IF NOT EXISTS ana_entities(
              domain INT, idx INT, feat TEXT, PRIMARY KEY(domain,idx));
            CREATE TABLE IF NOT EXISTS ana_relations(
              id INTEGER PRIMARY KEY AUTOINCREMENT, domain INT,
              rtype INT, a_kind INT, a INT, b_kind INT, b INT);
            CREATE TABLE IF NOT EXISTS ana_weights(
              key TEXT PRIMARY KEY, val REAL, n INT);
            CREATE TABLE IF NOT EXISTS ana_rtype_sim(
              r1 INT, r2 INT, s REAL, n INT, PRIMARY KEY(r1,r2));
            CREATE TABLE IF NOT EXISTS ana_mappings(
              id INTEGER PRIMARY KEY AUTOINCREMENT, src INT, tgt INT,
              pairs TEXT, feats TEXT, score REAL, mode TEXT);
            CREATE TABLE IF NOT EXISTS ana_inferences(
              id INTEGER PRIMARY KEY AUTOINCREMENT, mapping INT,
              rtype INT, a INT, b INT, conf REAL,
              status TEXT DEFAULT 'pending');
            CREATE TABLE IF NOT EXISTS ana_schemas(
              id INTEGER PRIMARY KEY AUTOINCREMENT, signature TEXT,
              support INT DEFAULT 0, ok INT DEFAULT 0, bad INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS ana_transfers(
              id INTEGER PRIMARY KEY AUTOINCREMENT, mapping INT,
              noticed INT, success INT);
            """)
            for k, v in self.W0.items():
                db.execute("INSERT OR IGNORE INTO ana_weights VALUES"
                           "(?,?,0)", (k, v))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _w(self, db, k):
        return db.execute("SELECT val FROM ana_weights WHERE key=?",
                          (k,)).fetchone()["val"]

    def _learn(self, db, k, grad, lr=0.3):
        v = max(-2.0, min(3.0, self._w(db, k) + lr * grad))
        db.execute("UPDATE ana_weights SET val=?,n=n+1 WHERE key=?",
                   (v, k))

    def observe_domain(self, entities, relations):
        with self.lock, self._db() as db:
            cur = db.execute("INSERT INTO ana_domains(ts) VALUES(?)",
                             (time.time(),))
            d = cur.lastrowid
            for i, f in enumerate(entities):
                db.execute("INSERT INTO ana_entities VALUES(?,?,?)",
                           (d, i, json.dumps(f)))
            ids = []
            for rtype, a, b in relations:
                ka, va = (1, ids[a[1]]) if isinstance(a, tuple) else (0, a)
                kb, vb = (1, ids[b[1]]) if isinstance(b, tuple) else (0, b)
                ids.append(db.execute(
                    "INSERT INTO ana_relations(domain,rtype,a_kind,a,"
                    "b_kind,b) VALUES(?,?,?,?,?,?)",
                    (d, rtype, ka, va, kb, vb)).lastrowid)
            return d

    def _load(self, db, d):
        ent = {r["idx"]: json.loads(r["feat"]) for r in db.execute(
            "SELECT idx,feat FROM ana_entities WHERE domain=?", (d,))}
        rel = [dict(id=r["id"], rtype=r["rtype"], ak=r["a_kind"],
                    a=r["a"], bk=r["b_kind"], b=r["b"])
               for r in db.execute(
                   "SELECT * FROM ana_relations WHERE domain=?", (d,))]
        return ent, rel

    def _rtype_sim(self, db, r1, r2):
        if r1 == r2:
            return 1.0
        row = db.execute("SELECT s FROM ana_rtype_sim WHERE r1=? AND r2=?",
                         (r1, r2)).fetchone()
        return row["s"] if row else 0.0

    @staticmethod
    def _surface(ea, eb):
        pairs = sorted(((_cos(fa, fb), i, j)
                        for i, fa in ea.items() for j, fb in eb.items()),
                       reverse=True)
        used_a, used_b, tot = set(), set(), 0.0
        for s, i, j in pairs:
            if i not in used_a and j not in used_b:
                used_a.add(i); used_b.add(j); tot += max(0.0, s)
        return tot / max(1, min(len(ea), len(eb)))

    @staticmethod
    def _rel_signature(rel):
        h = {}
        for r in rel:
            h[r["rtype"]] = h.get(r["rtype"], 0) + 1
        return h

    def _schema_match(self, db, rel):
        sig = self._rel_signature(rel)
        best = 0.0
        for r in db.execute("SELECT * FROM ana_schemas"):
            sh = {int(k): v for k, v in json.loads(r["signature"]).items()}
            keys = set(sig) | set(sh)
            ov = (sum(min(sig.get(k, 0), sh.get(k, 0)) for k in keys)
                  / max(1, sum(sh.values())))
            quality = (r["ok"] + 1) / (r["ok"] + r["bad"] + 2)
            best = max(best, ov * quality * math.log1p(r["support"]))
        return best

    def retrieve(self, target, k=3):
        with self._db() as db:
            et, rt = self._load(db, target)
            ht = self._rel_signature(rt)
            out = []
            for r in db.execute("SELECT id FROM ana_domains WHERE id!=?",
                                (target,)):
                d = r["id"]
                e, rel = self._load(db, d)
                h = self._rel_signature(rel)
                keys = set(h) | set(ht)
                rel_ov = (sum(min(h.get(x, 0), ht.get(x, 0)) for x in keys)
                          / max(1, sum(ht.values())))
                act = (self._w(db, "ret_surf") * self._surface(e, et)
                       + self._w(db, "ret_rel") * rel_ov
                       + 0.5 * self._schema_match(db, rel))
                out.append((d, round(act, 4), act > self._w(db, "theta")))
            return sorted(out, key=lambda x: -x[1])[:k]

    def align(self, src, tgt, mode="instructed"):
        with self.lock, self._db() as db:
            return self._align(db, src, tgt, mode)

    def _align(self, db, src, tgt, mode):
        es, rs = self._load(db, src)
        et, rt = self._load(db, tgt)
        depth = {r["id"]: 0 for r in rs}
        for r in rs:
            for kind, v in ((r["ak"], r["a"]), (r["bk"], r["b"])):
                if kind == 1:
                    depth[v] = depth.get(v, 0) + 1
        cand = []
        for a in rs:
            for b in rt:
                s = self._rtype_sim(db, a["rtype"], b["rtype"])
                if s > 0 and a["ak"] == b["ak"] == 0 and a["bk"] == b["bk"] == 0:
                    cand.append((s * (1 + depth[a["id"]]), a, b))
        cand.sort(key=lambda x: -x[0])
        mapping, used_t, matched = {}, set(), []
        for s, a, b in cand:
            pairs = [(a["a"], b["a"]), (a["b"], b["b"])]
            if any(mapping.get(x, y) != y
                   or (y in used_t and mapping.get(x) != y)
                   for x, y in pairs):
                continue
            for x, y in pairs:
                mapping[x] = y; used_t.add(y)
            matched.append((s, a, b))
        surf = (self._surface({i: es[i] for i in mapping},
                              {mapping[i]: et[mapping[i]]
                               for i in mapping}) if mapping else 0)
        rel_score = sum(s for s, _, _ in matched) / max(1, len(rs))
        governed = {v for r in rs
                    for kind, v in ((r["ak"], r["a"]), (r["bk"], r["b"]))
                    if kind == 1}
        syst = (sum(1 for _, a, _ in matched if a["id"] in governed)
                / max(1, len(matched))) if matched else 0
        feats = dict(surf=surf, rel=rel_score, sys=syst)
        score = (self._w(db, "map_surf") * surf
                 + self._w(db, "map_rel") * rel_score
                 + self._w(db, "sys") * syst)
        mid = db.execute("INSERT INTO ana_mappings(src,tgt,pairs,feats,"
                         "score,mode) VALUES(?,?,?,?,?,?)",
                         (src, tgt, json.dumps(mapping), json.dumps(feats),
                          score, mode)).lastrowid
        matched_ids = {a["id"] for _, a, _ in matched}
        infs = []
        for r in rs:
            if r["id"] in matched_ids or r["ak"] or r["bk"]:
                continue
            if r["a"] in mapping and r["b"] in mapping:
                connected = r["id"] in governed or any(
                    r["a"] in (a["a"], a["b"]) or r["b"] in (a["a"], a["b"])
                    for _, a, _ in matched)
                conf = _sig(self._w(db, "inf_a") * (score - 0.5)
                            + self._w(db, "inf_b")
                            + (0.8 if connected else -0.8))
                iid = db.execute("INSERT INTO ana_inferences(mapping,"
                                 "rtype,a,b,conf) VALUES(?,?,?,?,?)",
                                 (mid, r["rtype"], mapping[r["a"]],
                                  mapping[r["b"]], conf)).lastrowid
                infs.append(dict(id=iid, rtype=r["rtype"],
                                 a=mapping[r["a"]], b=mapping[r["b"]],
                                 conf=round(conf, 4), connected=connected))
        return dict(mapping_id=mid, pairs=mapping, score=round(score, 4),
                    feats={k: round(v, 4) for k, v in feats.items()},
                    inferences=infs)

    def induce_schema(self, src_ids):
        with self.lock, self._db() as db:
            common = None
            for x, y in itertools.combinations(src_ids, 2):
                m = self._align(db, x, y, "compare")
                _, rx = self._load(db, x)
                matched_types = {}
                mapped = {int(k) for k in m["pairs"]}
                for r in rx:
                    if r["ak"] == 0 and r["a"] in mapped and r["b"] in mapped:
                        matched_types[r["rtype"]] = (
                            matched_types.get(r["rtype"], 0) + 1)
                common = (matched_types if common is None else
                          {k: min(v, common[k])
                           for k, v in matched_types.items()
                           if k in common})
            sigj = json.dumps(common or {})
            row = db.execute("SELECT id FROM ana_schemas WHERE signature=?",
                             (sigj,)).fetchone()
            if row:
                db.execute("UPDATE ana_schemas SET support=support+1 "
                           "WHERE id=?", (row["id"],))
            else:
                db.execute("INSERT INTO ana_schemas(signature,support) "
                           "VALUES(?,1)", (sigj,))
            return common

    def record_outcome(self, mapping_id, success, inference_id=None,
                       noticed=False):
        with self.lock, self._db() as db:
            row = db.execute("SELECT * FROM ana_mappings WHERE id=?",
                             (mapping_id,)).fetchone()
            f = json.loads(row["feats"])
            y = 1.0 if success else 0.0
            err = y - _sig(row["score"] - 0.5)
            self._learn(db, "map_rel", err * f["rel"])
            self._learn(db, "map_surf", err * f["surf"])
            self._learn(db, "sys", err * f["sys"])
            es, _ = self._load(db, row["src"])
            et, _ = self._load(db, row["tgt"])
            dom_surf = self._surface(es, et)
            self._learn(db, "ret_rel", err * f["rel"])
            self._learn(db, "ret_surf", err * dom_surf)
            if not noticed and success:
                self._learn(db, "theta", -0.2)
            if noticed and not success:
                self._learn(db, "theta", 0.2)
            if inference_id:
                conf = db.execute("SELECT conf FROM ana_inferences "
                                  "WHERE id=?",
                                  (inference_id,)).fetchone()["conf"]
                e = y - conf
                self._learn(db, "inf_a", e * (row["score"] - 0.5))
                self._learn(db, "inf_b", e)
                db.execute("UPDATE ana_inferences SET status=? WHERE id=?",
                           ("confirmed" if success else "refuted",
                            inference_id))
            _, rs = self._load(db, row["src"])
            if self._schema_match(db, rs) > 0:
                db.execute("UPDATE ana_schemas SET ok=ok+?,bad=bad+?",
                           (1 if success else 0, 0 if success else 1))
            db.execute("INSERT INTO ana_transfers(mapping,noticed,success) "
                       "VALUES(?,?,?)",
                       (mapping_id, int(noticed), int(success)))

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return dict(
                domains=q("SELECT COUNT(*) FROM ana_domains"),
                mappings=q("SELECT COUNT(*) FROM ana_mappings"),
                inferences=q("SELECT COUNT(*) FROM ana_inferences"),
                confirmed=q("SELECT COUNT(*) FROM ana_inferences "
                            "WHERE status='confirmed'"),
                schemas=q("SELECT COUNT(*) FROM ana_schemas"),
                transfers=q("SELECT COUNT(*) FROM ana_transfers"),
                transfer_rate=round(q(
                    "SELECT COALESCE(AVG(success),0) FROM ana_transfers"), 3),
                weights={k: round(self._w(db, k), 3) for k in self.W0})
