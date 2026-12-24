"""Conversation + pragmatics (round 42).

Turn-taking is prediction: listeners project turn endings and
prepare during the partner's turn (Levinson & Torreira). Common
ground needs presentation plus graded acceptance evidence, least
effort for current purposes (Clark & Brennan). Repair is normal
machinery, self-repair preferred, misunderstanding detected by
violated expectation against this partner's own history
(Schegloff). Implicature depends on omitted alternatives and
whether the speaker had access to them -- learned, no Grice rules.
Alignment is cheap priming whose value is learned per partner;
mentalizing is recruited on prediction error. Speech acts are
outcome distributions, not preset labels.
"""
import json, sqlite3, statistics, threading

STRATEGIES = ("repeat", "expand", "replace", "check", "narrow")

def _ratio(ok, bad):
    return ok / (ok + bad) if ok + bad else 0.0

class ConversationMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS conv_turns(
              id INTEGER PRIMARY KEY AUTOINCREMENT, partner TEXT,
              speaker TEXT, concepts TEXT, goal TEXT, latency REAL,
              dur REAL, surprise REAL);
            CREATE TABLE IF NOT EXISTS conv_cg(
              partner TEXT, concept TEXT, pres REAL DEFAULT 0,
              acc REAL DEFAULT 0, rep REAL DEFAULT 0,
              PRIMARY KEY(partner,concept));
            CREATE TABLE IF NOT EXISTS conv_seqend(
              partner TEXT, concept TEXT, ended REAL DEFAULT 0,
              cont REAL DEFAULT 0, PRIMARY KEY(partner,concept));
            CREATE TABLE IF NOT EXISTS conv_trans(
              partner TEXT, a TEXT, b TEXT, n REAL DEFAULT 0,
              PRIMARY KEY(partner,a,b));
            CREATE TABLE IF NOT EXISTS conv_alt(
              partner TEXT, chosen TEXT, omitted TEXT, knew INTEGER,
              acted_not REAL DEFAULT 0, acted_yes REAL DEFAULT 0,
              PRIMARY KEY(partner,chosen,omitted,knew));
            CREATE TABLE IF NOT EXISTS conv_repair(
              partner TEXT, locus TEXT, strategy TEXT, tried REAL DEFAULT 0,
              ok REAL DEFAULT 0, effort REAL DEFAULT 0,
              PRIMARY KEY(partner,locus,strategy));
            CREATE TABLE IF NOT EXISTS conv_actout(
              partner TEXT, goal TEXT, ckey TEXT, outcome TEXT,
              n REAL DEFAULT 0, PRIMARY KEY(partner,goal,ckey,outcome));
            CREATE TABLE IF NOT EXISTS conv_align(
              partner TEXT, reused INTEGER, ok REAL DEFAULT 0,
              bad REAL DEFAULT 0, PRIMARY KEY(partner,reused));
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def grounded(self, partner, concept):
        with self._db() as db:
            r = db.execute("SELECT pres,acc,rep FROM conv_cg WHERE partner=? "
                           "AND concept=?", (partner, concept)).fetchone()
            if not r:  # communal ground for unknown partners
                r = db.execute("SELECT SUM(pres),SUM(acc),SUM(rep) FROM "
                               "conv_cg WHERE concept=?",
                               (concept,)).fetchone()
        if not r or not r[0]:
            return 0.0
        return round(_ratio(r[1], r[2] + max(0.0, r[0] - r[1])), 3)

    def _surprise(self, db, partner, prev, actual):
        pred = {}
        for a in prev:
            for b, n in db.execute("SELECT b,n FROM conv_trans WHERE "
                                   "partner=? AND a=?", (partner, a)):
                pred[b] = pred.get(b, 0) + n
        if not pred or not actual:
            return 0.0
        hit = sum(pred.get(c, 0) for c in actual) / (sum(pred.values()) + 1e-9)
        return 1.0 - hit

    def log_turn(self, partner, speaker, concepts, goal="g", latency=200,
                 dur=800, goal_progress=0.0, stronger_outcomes=None,
                 speaker_knew_alternative=True):
        concepts = [str(c) for c in concepts]
        with self.lock, self._db() as db:
            prev = db.execute("SELECT speaker,concepts,goal FROM conv_turns "
                              "WHERE partner=? ORDER BY id DESC LIMIT 1",
                              (partner,)).fetchone()
            s = 0.0
            if prev:
                pc = json.loads(prev[1])
                s = self._surprise(db, partner, pc, concepts)
                overlap = len(set(pc) & set(concepts)) / max(1, len(pc))
                ev = overlap + max(0.0, goal_progress)
                for c in pc:
                    db.execute("UPDATE conv_cg SET acc=acc+? WHERE partner=? "
                               "AND concept=?", (ev, partner, c))
                for a in pc:
                    for b in concepts:
                        db.execute("INSERT INTO conv_trans VALUES(?,?,?,1) "
                                   "ON CONFLICT(partner,a,b) DO UPDATE "
                                   "SET n=n+1", (partner, a, b))
                    col = "ended" if prev[0] != speaker else "cont"
                    db.execute(f"INSERT INTO conv_seqend(partner,concept,{col}) "
                               f"VALUES(?,?,1) ON CONFLICT(partner,concept) "
                               f"DO UPDATE SET {col}={col}+1", (partner, a))
                if speaker == "self" and prev[0] == "other":
                    reused = int(bool(set(pc) & set(concepts)))
                    ok = 1.0 if ev > 0 else 0.0
                    db.execute("INSERT INTO conv_align VALUES(?,?,?,?) "
                               "ON CONFLICT(partner,reused) DO UPDATE SET "
                               "ok=ok+excluded.ok,bad=bad+excluded.bad",
                               (partner, reused, ok, 1 - ok))
                db.execute("INSERT INTO conv_actout VALUES(?,?,?,?,1) "
                           "ON CONFLICT(partner,goal,ckey,outcome) DO UPDATE "
                           "SET n=n+1",
                           (partner, prev[2], json.dumps(sorted(pc)), goal))
            for c in concepts:
                db.execute("INSERT INTO conv_cg(partner,concept,pres) "
                           "VALUES(?,?,1) ON CONFLICT(partner,concept) "
                           "DO UPDATE SET pres=pres+1", (partner, c))
            if stronger_outcomes:
                for omitted, was_true in stronger_outcomes.items():
                    for c in concepts:
                        db.execute(
                            "INSERT INTO conv_alt VALUES(?,?,?,?,?,?) "
                            "ON CONFLICT(partner,chosen,omitted,knew) DO "
                            "UPDATE SET acted_not=acted_not+excluded.acted_not,"
                            "acted_yes=acted_yes+excluded.acted_yes",
                            (partner, c, omitted,
                             1 if speaker_knew_alternative else 0,
                             0.0 if was_true else 1.0,
                             1.0 if was_true else 0.0))
            db.execute("INSERT INTO conv_turns(partner,speaker,concepts,goal,"
                       "latency,dur,surprise) VALUES(?,?,?,?,?,?,?)",
                       (partner, speaker, json.dumps(concepts), goal,
                        latency, dur, s))
        return {"surprise": round(s, 3)}

    def completion_ready(self, partner, concepts):
        e = c = 0.0
        with self._db() as db:
            for x in concepts:
                r = db.execute("SELECT ended,cont FROM conv_seqend WHERE "
                               "partner=? AND concept=?",
                               (partner, x)).fetchone()
                if r:
                    e += r[0]; c += r[1]
        return e > c

    def latency_signal(self, partner, latency):
        with self._db() as db:
            rows = db.execute("SELECT latency,goal FROM conv_turns WHERE "
                              "partner=? AND speaker='other'",
                              (partner,)).fetchall()
        if len(rows) < 4:
            return None
        med = statistics.median(r[0] for r in rows)
        return {"is_slow": latency > med, "median_latency": med,
                "slow_outcomes": [g for l, g in rows if l > med],
                "fast_outcomes": [g for l, g in rows if l <= med]}

    def repair_cost(self, partner):
        with self._db() as db:
            r = db.execute("SELECT SUM(effort),SUM(tried) FROM conv_repair "
                           "WHERE partner=?", (partner,)).fetchone()
        return r[0] / r[1] if r and r[1] else 0.3

    def choose_reference(self, partner, candidates, target_feats,
                         competitor_feats=()):
        rc = self.repair_cost(partner)
        best, best_score = None, None
        for cand in candidates:
            # head concept carries grounding; extra discriminating
            # description pays only when the head is not yet grounded
            # with this partner (audience design, least effort)
            head_g = self.grounded(partner, cand[0]) if cand else 0.0
            disc = sum(1 for c in cand[1:] if c in target_feats and all(
                c not in f for f in competitor_feats))
            score = (head_g + disc * (1 - head_g) * 0.4
                     - len(cand) * rc * 0.05)
            if best_score is None or score > best_score:
                best, best_score = cand, score
        return best

    def implicature(self, partner, chosen, omitted, speaker_had_access):
        with self._db() as db:
            r = db.execute("SELECT acted_not,acted_yes FROM conv_alt WHERE "
                           "partner=? AND chosen=? AND omitted=? AND knew=?",
                           (partner, chosen, omitted,
                            int(bool(speaker_had_access)))).fetchone()
        return round(_ratio(r[0], r[1]), 3) if r else 0.0

    def expected_followup(self, partner, goal, concepts):
        with self._db() as db:
            rows = db.execute("SELECT outcome,n FROM conv_actout WHERE "
                              "partner=? AND goal=? AND ckey=?",
                              (partner, goal,
                               json.dumps(sorted(concepts)))).fetchall()
        return max(rows, key=lambda r: r[1])[0] if rows else None

    def alignment_boost(self, partner):
        with self._db() as db:
            r = {row[0]: _ratio(row[1], row[2]) for row in db.execute(
                "SELECT reused,ok,bad FROM conv_align WHERE partner=?",
                (partner,))}
        return round(r.get(1, 0.0) - r.get(0, 0.0), 3)

    def detect_trouble(self, partner, prev_concepts, actual_concepts):
        with self._db() as db:
            s = self._surprise(db, partner, prev_concepts, actual_concepts)
            hist = [r[0] for r in db.execute(
                "SELECT surprise FROM conv_turns WHERE partner=?", (partner,))]
        if not hist or s <= statistics.median(hist):
            return None
        locus = min(prev_concepts, key=lambda c: self.grounded(partner, c))
        return {"locus": locus, "surprise": round(s, 3)}

    def choose_repair(self, partner, locus):
        rc = self.repair_cost(partner)
        best, best_score = None, None
        with self._db() as db:
            for st in STRATEGIES:
                r = db.execute("SELECT tried,ok,effort FROM conv_repair "
                               "WHERE partner=? AND locus=? AND strategy=?",
                               (partner, locus, st)).fetchone()
                tried, ok, eff = r if r else (0, 0, 0)
                # self-repair operations structurally cheaper (face)
                face = 0.1 if st in ("repeat", "expand", "replace") else 0.0
                score = (_ratio(ok, tried - ok)
                         - (eff / tried if tried else rc) * 0.2
                         + 1.0 / (1 + tried) + face)
                if best_score is None or score > best_score:
                    best, best_score = st, score
        return best

    def log_repair(self, partner, locus, strategy, succeeded, effort=1.0):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO conv_repair VALUES(?,?,?,?,?,?) "
                       "ON CONFLICT(partner,locus,strategy) DO UPDATE SET "
                       "tried=tried+1,ok=ok+excluded.ok,"
                       "effort=effort+excluded.effort",
                       (partner, locus, strategy, 1,
                        1.0 if succeeded else 0.0, effort))
            db.execute("UPDATE conv_cg SET rep=rep+1 WHERE partner=? "
                       "AND concept=?", (partner, locus))
        return self.choose_repair(partner, locus)

    def stats(self):
        with self._db() as db:
            turns = db.execute("SELECT COUNT(*) FROM conv_turns").fetchone()[0]
            partners = db.execute("SELECT COUNT(DISTINCT partner) FROM "
                                  "conv_turns").fetchone()[0]
            repairs = db.execute("SELECT COALESCE(SUM(tried),0) FROM "
                                 "conv_repair").fetchone()[0]
        return {"turns": turns, "partners": partners,
                "repairs_tried": int(repairs)}
