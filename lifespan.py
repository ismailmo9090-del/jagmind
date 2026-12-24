"""Lifespan development (round 35).

Abilities move in opposite directions: fluid novelty-handling is
costly where crystallized knowledge is dense, while compiled
retrieval gets cheaper (Hartshorne & Germine; Cattell/Horn; Baltes).
Goals follow perceived time horizon, not age (Carstensen SST):
expansive horizon favours knowledge/novelty, limited horizon favours
emotionally meaningful familiar goals -- reversibly. Positivity in
free recall is motivational, small, and vanishes under accuracy
demands or load. Adaptation is selection/optimisation/compensation.
Nothing here claims a human age: maturity is lived mass only; an
idle server does not age.
"""
import math, sqlite3, threading

def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

class LifespanMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS lifespan_state(
              id INTEGER PRIMARY KEY CHECK(id=1), horizon REAL DEFAULT 0.85,
              horizon_set INTEGER DEFAULT 0)""")
            db.execute("INSERT OR IGNORE INTO lifespan_state(id) VALUES(1)")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _count(self, db, table):
        try:
            return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        except sqlite3.Error:
            return 0

    def maturity(self):
        """Lived mass x diversity. Wall-clock alone adds nothing."""
        with self._db() as db:
            episodes = self._count(db, "episodes")
            thoughts = self._count(db, "thoughts")
            people = self._count(db, "people")
            try:
                fields = [r[1] for r in db.execute(
                    "SELECT field,COUNT(*) c FROM nodes GROUP BY field")]
                total = sum(fields) or 1
                entropy = -sum((c / total) * math.log(c / total + 1e-9)
                               for c in fields) if fields else 0.0
            except sqlite3.Error:
                entropy = 0.0
        mass = math.log1p(episodes * 2 + thoughts + people * 3)
        diversity = _clip(entropy / 2.0)
        return {"lived_mass": round(mass, 3), "diversity": round(diversity, 3),
                "maturity": round(_clip(mass / 6.0) * (0.5 + 0.5 * diversity), 3),
                "episodes": episodes, "thoughts": thoughts, "people": people}

    def region_profile(self, region):
        """Crystallized strength vs fluid cost, per region (decalage:
        one region can be old while another stays young)."""
        with self._db() as db:
            visits, nodes = 0, 0
            try:
                r = db.execute("SELECT COALESCE(SUM(visits),0),COUNT(*) FROM nodes "
                               "WHERE field=?", (region,)).fetchone()
                visits, nodes = r[0], r[1]
            except sqlite3.Error:
                pass
            competence, plasticity = 0.0, 1.0
            try:
                r = db.execute("SELECT ema_error,plasticity,visits FROM competence "
                               "WHERE region=?", (region,)).fetchone()
                if r:
                    competence = _clip(1 - r[0]) * _clip(r[2] / 20.0)
                    plasticity = r[1]
            except sqlite3.Error:
                pass
        crystallized = _clip(0.6 * competence + 0.4 * _clip(visits / 60.0))
        return {"region": region, "nodes": nodes, "visits": visits,
                "crystallized": round(crystallized, 3),
                "plasticity": round(plasticity, 3),
                # compiled patterns: familiar retrieval gets cheaper
                "retrieval_steps": round(4.0 * (1 - 0.65 * crystallized), 3),
                # strong priors: genuinely new transfer needs more evidence
                "novel_evidence_needed": round(1.0 + 2.5 * crystallized
                                               * (1.1 - plasticity), 3)}

    def set_horizon(self, horizon):
        """Explicit real constraint (deadline/budget) overrides drift."""
        with self.lock, self._db() as db:
            db.execute("UPDATE lifespan_state SET horizon=?,horizon_set=1 "
                       "WHERE id=1", (_clip(horizon),))
        return self.horizon()

    def horizon(self):
        with self._db() as db:
            r = db.execute("SELECT horizon,horizon_set FROM lifespan_state "
                           "WHERE id=1").fetchone()
            pending_due = 0
            try:
                pending_due = db.execute(
                    "SELECT COUNT(*) FROM intentions WHERE status='pending' "
                    "AND due_ts IS NOT NULL").fetchone()[0]
            except sqlite3.Error:
                pass
        if r[1]:
            h = r[0]
        else:
            # no finite end known: stays expansive, drifts only slightly
            # as the world becomes familiar; real deadlines pull it down
            h = _clip(0.9 - 0.25 * self.maturity()["maturity"]
                      - 0.05 * min(4, pending_due), 0.35, 0.95)
        return {"horizon": round(h, 3), "explicit": bool(r[1]),
                "pending_deadlines": pending_due}

    def goal_bids(self, learning_progress=0.5, attachment=0.5,
                  present_payoff=0.5, novelty=0.5):
        """SST signature: horizon, not age, sets the goal mix."""
        h = self.horizon()["horizon"]
        knowledge = h * (0.6 * learning_progress + 0.4 * novelty)
        meaning = (1 - h) * (0.6 * attachment + 0.4 * present_payoff) \
            + 0.15 * attachment
        return {"horizon": h, "knowledge_bid": round(knowledge, 3),
                "meaning_bid": round(meaning, 3),
                "favoured": "knowledge" if knowledge >= meaning else "meaning",
                # SOC: as horizon narrows, selection concentrates practice
                "selection_focus": round(1 - h, 3)}

    def positivity_weight(self, accuracy_mode=False, load=0.0,
                          control_available=1.0):
        """Small motivational tilt in free recall only. Hard-off for
        accuracy/safety and under load; never hides negative facts."""
        if accuracy_mode or load > 0.6:
            return 0.0
        h = self.horizon()["horizon"]
        return round(min(0.25, 0.3 * (1 - h) * _clip(control_available)
                         * (1 - _clip(load))), 3)

    def compensation_route(self, region, fluid_cost_high=None):
        """When fluid handling is costly, route via compiled chunks,
        notes, tools or asking -- recorded, never hidden."""
        p = self.region_profile(region)
        costly = (p["novel_evidence_needed"] > 2.0
                  if fluid_cost_high is None else fluid_cost_high)
        return {"region": region, "route": "compiled_chunks_and_tools"
                if costly else "direct_fluid", "profile": p}

    def stats(self):
        m = self.maturity(); h = self.horizon()
        return {"maturity": m["maturity"], "lived_mass": m["lived_mass"],
                "diversity": m["diversity"], "horizon": h["horizon"],
                "goal_mix": self.goal_bids(),
                "note": "developmental profile from lived experience; "
                        "no human age is claimed"}
