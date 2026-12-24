"""Habit formation (round 44).

A mature habit is a context-response association: stable cues
activate the routine, outcome value matters progressively less --
behaviour persists despite devaluation (Miller). Automaticity
grows asymptotically, one miss barely matters (Lally). Cached
value, wanting and liking are separable. Extinction is
context-specific inhibition, not erasure: renewal on context
return (Bouton). Cue exposure without execution strengthens
nothing. Friction changes choice without stronger motivation.
Arbitration: habit weight rises with load/fatigue, goal weight
with stakes/novelty/devaluation.
"""
import json, math, sqlite3, threading

def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

class HabitMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS habit_mind(
              routine TEXT PRIMARY KEY, automaticity REAL DEFAULT 0,
              cached_value REAL DEFAULT 0, wanting REAL DEFAULT 0,
              liking REAL DEFAULT 0, friction REAL DEFAULT 0.2,
              complexity REAL DEFAULT 0.5, successes INTEGER DEFAULT 0,
              failures INTEGER DEFAULT 0, misses INTEGER DEFAULT 0,
              contexts TEXT DEFAULT '{}');
            CREATE TABLE IF NOT EXISTS habit_inhibition(
              routine TEXT, context TEXT, inhibition REAL DEFAULT 0,
              PRIMARY KEY(routine,context));
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _row(self, db, routine):
        r = db.execute("SELECT * FROM habit_mind WHERE routine=?",
                       (routine,)).fetchone()
        if r is None:
            db.execute("INSERT INTO habit_mind(routine) VALUES(?)", (routine,))
            r = db.execute("SELECT * FROM habit_mind WHERE routine=?",
                           (routine,)).fetchone()
        return dict(r)

    def set_friction(self, routine, friction, complexity=None):
        with self.lock, self._db() as db:
            self._row(db, routine)
            if complexity is None:
                db.execute("UPDATE habit_mind SET friction=? WHERE routine=?",
                           (_clip(friction), routine))
            else:
                db.execute("UPDATE habit_mind SET friction=?,complexity=? "
                           "WHERE routine=?",
                           (_clip(friction), _clip(complexity), routine))
        return self.state(routine)

    def cue_exposure(self, routine, context):
        """Cue/plan firing without execution: no free strengthening."""
        return self.state(routine)

    def execute(self, routine, context, reward, success=True, affect=None,
                context_consistency=1.0):
        with self.lock, self._db() as db:
            h = self._row(db, routine)
            delta = reward - h["cached_value"]
            q = h["cached_value"] + 0.25 * delta
            alpha_a = 0.12 / (1 + 2 * h["complexity"])
            a = h["automaticity"]
            if success:
                a = a + alpha_a * _clip(context_consistency) * (1 - a)
            wanting = _clip(h["wanting"] + 0.2 * max(0.0, delta)
                            - 0.02 * h["wanting"])
            liking = h["liking"] if affect is None else \
                h["liking"] * 0.8 + _clip(affect) * 0.2
            contexts = json.loads(h["contexts"] or "{}")
            contexts[context] = contexts.get(context, 0) + 1
            db.execute("UPDATE habit_mind SET automaticity=?,cached_value=?,"
                       "wanting=?,liking=?,successes=successes+?,"
                       "failures=failures+?,contexts=? WHERE routine=?",
                       (a, q, wanting, liking, 1 if success else 0,
                        0 if success else 1, json.dumps(contexts), routine))
            if reward <= 0:
                # unrewarded execution builds context inhibition, not erasure
                db.execute("INSERT INTO habit_inhibition VALUES(?,?,0.15) "
                           "ON CONFLICT(routine,context) DO UPDATE SET "
                           "inhibition=MIN(1,inhibition+0.15)",
                           (routine, context))
        return self.state(routine)

    def miss(self, routine, context):
        """One miss: negligible. Repeated misses: inhibition, not reset."""
        with self.lock, self._db() as db:
            h = self._row(db, routine)
            db.execute("UPDATE habit_mind SET misses=misses+1 WHERE routine=?",
                       (routine,))
            db.execute("INSERT INTO habit_inhibition VALUES(?,?,0.05) "
                       "ON CONFLICT(routine,context) DO UPDATE SET "
                       "inhibition=MIN(1,inhibition+0.05)",
                       (routine, context))
        return self.state(routine)

    def context_similarity(self, routine, context):
        with self._db() as db:
            h = self._row(db, routine)
        contexts = json.loads(h["contexts"] or "{}")
        total = sum(contexts.values())
        if not total:
            return 0.3
        return round(0.25 + 0.75 * contexts.get(context, 0) / total, 3)

    def inhibition(self, routine, context):
        with self._db() as db:
            r = db.execute("SELECT inhibition FROM habit_inhibition WHERE "
                           "routine=? AND context=?",
                           (routine, context)).fetchone()
        return r[0] if r else 0.0

    def arbitrate(self, routine, context, current_outcome_value,
                  goal_relevance=0.5, load=0.0, stakes=0.5, novelty=0.0):
        h = self.state(routine)
        sim = self.context_similarity(routine, context)
        inhib = self.inhibition(routine, context)
        habit_pull = (h["automaticity"] * sim * (0.4 + h["wanting"])
                      - 0.5 * h["friction"] - inhib)
        goal_score = current_outcome_value * goal_relevance \
            - 0.3 * h["friction"]
        w_habit = _clip(0.3 + 0.5 * h["automaticity"] + 0.3 * load
                        - 0.3 * stakes - 0.2 * novelty)
        score = w_habit * habit_pull + (1 - w_habit) * goal_score
        return {"routine": routine, "habit_pull": round(habit_pull, 3),
                "goal_score": round(goal_score, 3),
                "habit_weight": round(w_habit, 3),
                "score": round(score, 3), "similarity": sim,
                "inhibition": round(inhib, 3)}

    def choose(self, routines, context, values, **kw):
        scored = [self.arbitrate(r, context, values.get(r, 0.0), **kw)
                  for r in routines]
        return max(scored, key=lambda s: s["score"]) if scored else None

    def state(self, routine):
        with self._db() as db:
            h = self._row(db, routine)
        return {"routine": routine,
                "automaticity": round(h["automaticity"], 3),
                "cached_value": round(h["cached_value"], 3),
                "wanting": round(h["wanting"], 3),
                "liking": round(h["liking"], 3),
                "friction": h["friction"], "successes": h["successes"],
                "misses": h["misses"]}

    def stats(self):
        with self._db() as db:
            rows = [dict(r) for r in db.execute(
                "SELECT routine,automaticity FROM habit_mind "
                "ORDER BY automaticity DESC LIMIT 5")]
        return {"habits": [{"routine": r["routine"],
                            "automaticity": round(r["automaticity"], 3)}
                           for r in rows]}
