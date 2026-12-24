"""Group mind (round 49).

Transactive memory: differentiated knowledge + directory of who
knows what + retrieval coordination (Wegner). Collective
intelligence is process: equal turns, social sensitivity (Woolley).
Wisdom of crowds needs independence -- blind first judgments,
post-discussion convergence never replaces them (Lorenz). Hidden
profiles: unique information surfaced first, shared counted once.
Groupthink guard computed: fast unanimity + low unique ratio +
leader first + no counter-evidence blocks finalisation. Correlated
members share one cluster weight: clones cannot outvote experts.
"""
import hashlib, json, math, sqlite3, threading, time

class GroupMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS tms_directory(
              member TEXT, domain TEXT, alpha REAL DEFAULT 1,
              beta REAL DEFAULT 1, cluster TEXT DEFAULT 'solo',
              last_verified REAL DEFAULT 0, PRIMARY KEY(member,domain));
            CREATE TABLE IF NOT EXISTS group_rounds(
              id INTEGER PRIMARY KEY AUTOINCREMENT, question TEXT,
              domain TEXT, leader TEXT, leader_first INTEGER DEFAULT 0,
              status TEXT DEFAULT 'open', created REAL);
            CREATE TABLE IF NOT EXISTS group_ballots(
              round_id INTEGER, member TEXT, choice TEXT, estimate REAL,
              confidence REAL, evidence TEXT, blind INTEGER DEFAULT 1,
              ts REAL, PRIMARY KEY(round_id,member));
            CREATE TABLE IF NOT EXISTS group_dissent(
              id INTEGER PRIMARY KEY AUTOINCREMENT, round_id INTEGER,
              member TEXT, alternative TEXT, counter_evidence TEXT);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def register(self, member, domain, cluster="solo", self_declared=0.0):
        """Self-declaration is only a weak prior."""
        with self.lock, self._db() as db:
            db.execute("INSERT INTO tms_directory(member,domain,alpha,beta,"
                       "cluster) VALUES(?,?,?,?,?) ON CONFLICT(member,domain) "
                       "DO UPDATE SET cluster=excluded.cluster",
                       (member, domain, 1 + self_declared, 1, cluster))
        return self.credibility(member, domain)

    def credibility(self, member, domain):
        with self._db() as db:
            r = db.execute("SELECT alpha,beta FROM tms_directory WHERE "
                           "member=? AND domain=?", (member, domain)).fetchone()
        if not r:
            return 0.5
        return round(r[0] / (r[0] + r[1]), 3)

    def verify(self, member, domain, correct, ts=None):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO tms_directory(member,domain) VALUES(?,?) "
                       "ON CONFLICT(member,domain) DO NOTHING",
                       (member, domain))
            col = "alpha" if correct else "beta"
            db.execute(f"UPDATE tms_directory SET {col}={col}+1,"
                       "last_verified=? WHERE member=? AND domain=?",
                       (ts or time.time(), member, domain))
        return self.credibility(member, domain)

    def route(self, domain, loads=None):
        """Who should hold/retrieve this: credibility x availability."""
        loads = loads or {}
        with self._db() as db:
            rows = [dict(r) for r in db.execute(
                "SELECT * FROM tms_directory WHERE domain=?", (domain,))]
        scored = []
        for r in rows:
            cred = r["alpha"] / (r["alpha"] + r["beta"])
            scored.append({"member": r["member"], "cluster": r["cluster"],
                           "credibility": round(cred, 3),
                           "score": round(cred - 0.1 * loads.get(r["member"], 0), 3)})
        scored.sort(key=lambda s: -s["score"])
        owner = scored[0] if scored else None
        shadow = next((s for s in scored[1:]
                       if owner and s["cluster"] != owner["cluster"]), None)
        return {"owner": owner, "shadow": shadow, "ranked": scored}

    def open_round(self, question, domain, leader=None, leader_first=False):
        with self.lock, self._db() as db:
            cur = db.execute("INSERT INTO group_rounds(question,domain,leader,"
                             "leader_first,created) VALUES(?,?,?,?,?)",
                             (question, domain, leader,
                              1 if leader_first else 0, time.time()))
            return cur.lastrowid

    def ballot(self, round_id, member, choice=None, estimate=None,
               confidence=0.5, evidence=(), blind=True):
        ev = json.dumps(sorted({str(e) for e in evidence}))
        with self.lock, self._db() as db:
            db.execute("INSERT OR REPLACE INTO group_ballots VALUES"
                       "(?,?,?,?,?,?,?,?)",
                       (round_id, member, choice, estimate, confidence, ev,
                        1 if blind else 0, time.time()))
        return {"member": member, "blind": blind,
                "commitment": hashlib.sha256(
                    f"{round_id}:{member}:{choice}:{estimate}".encode()
                ).hexdigest()[:12]}

    def dissent(self, round_id, member, alternative, counter_evidence):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO group_dissent(round_id,member,alternative,"
                       "counter_evidence) VALUES(?,?,?,?)",
                       (round_id, member, alternative, counter_evidence))
        return {"recorded": True, "alternative": alternative}

    def _ballots(self, db, round_id, blind_only=True):
        q = "SELECT * FROM group_ballots WHERE round_id=?"
        if blind_only:
            q += " AND blind=1"
        return [dict(r) for r in db.execute(q, (round_id,))]

    def unique_first(self, round_id):
        """Singly-held evidence first; shared counted once."""
        with self._db() as db:
            ballots = self._ballots(db, round_id)
        counts = {}
        for b in ballots:
            for e in json.loads(b["evidence"] or "[]"):
                counts[e] = counts.get(e, 0) + 1
        ordered = sorted(counts, key=lambda e: (counts[e], e))
        return {"evidence_order": ordered,
                "unique": [e for e in ordered if counts[e] == 1],
                "shared": [e for e in ordered if counts[e] > 1],
                "unique_ratio": round(
                    sum(1 for e in counts if counts[e] == 1)
                    / max(1, len(counts)), 3)}

    def aggregate(self, round_id):
        """Blind ballots only; correlated cluster shares one weight."""
        with self.lock, self._db() as db:
            rnd = dict(db.execute("SELECT * FROM group_rounds WHERE id=?",
                                  (round_id,)).fetchone())
            ballots = self._ballots(db, round_id, blind_only=True)
            dissents = db.execute("SELECT COUNT(*) FROM group_dissent "
                                  "WHERE round_id=?", (round_id,)).fetchone()[0]
            clusters = {}
            for b in ballots:
                r = db.execute("SELECT cluster FROM tms_directory WHERE "
                               "member=? AND domain=?",
                               (b["member"], rnd["domain"])).fetchone()
                b["cluster"] = r[0] if r else b["member"]
                clusters.setdefault(b["cluster"], []).append(b)
            scores, estimates = {}, []
            for cluster, members in clusters.items():
                for b in members:
                    cred = self.credibility(b["member"], rnd["domain"])
                    w = (0.2 + cred) * b["confidence"] / len(members)
                    if b["choice"] is not None:
                        scores[b["choice"]] = scores.get(b["choice"], 0) \
                            + w * math.log(max(0.01, cred)
                                           / max(0.01, 1 - cred)) \
                            if cred != 0.5 else scores.get(b["choice"], 0) + w * 0.1
                    if b["estimate"] is not None:
                        estimates.append(b["estimate"])
            uf = self.unique_first(round_id)
            choices = {b["choice"] for b in ballots if b["choice"]}
            unanimous = len(choices) == 1 and len(ballots) > 1
            guard_reasons = []
            if unanimous and uf["unique_ratio"] < 0.2:
                guard_reasons.append("fast unanimity, low unique info")
            if rnd["leader_first"]:
                guard_reasons.append("leader spoke first")
            if dissents == 0 and unanimous:
                guard_reasons.append("no counter-evidence")
            blocked = unanimous and (rnd["leader_first"]
                                     or (uf["unique_ratio"] < 0.2
                                         and dissents == 0))
            winner = max(scores, key=scores.get) if scores else None
            median_est = sorted(estimates)[len(estimates) // 2] \
                if estimates else None
            db.execute("UPDATE group_rounds SET status=? WHERE id=?",
                       ("blocked_groupthink_guard" if blocked else "decided",
                        round_id))
        return {"winner": None if blocked else winner,
                "provisional_winner": winner,
                "scores": {k: round(v, 3) for k, v in scores.items()},
                "median_estimate": median_est,
                "blind_ballots": len(ballots),
                "unique_first": uf, "dissents": dissents,
                "blocked": blocked, "guard_reasons": guard_reasons}

    def stats(self):
        with self._db() as db:
            members = db.execute("SELECT COUNT(DISTINCT member) FROM "
                                 "tms_directory").fetchone()[0]
            rounds = db.execute("SELECT COUNT(*) FROM group_rounds").fetchone()[0]
        return {"members": members, "rounds": rounds}
