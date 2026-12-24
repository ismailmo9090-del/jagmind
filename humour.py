"""Humour (round 24).

Incongruity-resolution (Suls): disconfirmed expectation + a rule
that reconciles. Benign violation (Warren & McGraw): violation AND
benign simultaneously, never netted. Laughter is a social play
signal (Bateson/Dunbar); shared laughter bonds (Kurtz & Algoe).
Teasing only inside closeness + play frame (Keltner).
"""
import sqlite3, threading, time

class HumourMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS play_frames(
              person TEXT PRIMARY KEY, active INTEGER DEFAULT 0,
              shared_laughs INTEGER DEFAULT 0, revoked_topics TEXT DEFAULT '')""")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def appraise(self, surprise, resolution, benign_signals):
        """benign_signals: dict play_frame, security, hurt, fear, hypothetical"""
        violation = min(1.0, surprise)
        benign = (0.35 * benign_signals.get("play_frame", 0)
                  + 0.3 * benign_signals.get("security", 0)
                  + 0.2 * benign_signals.get("hypothetical", 0)
                  + 0.15 * (1 - max(benign_signals.get("hurt", 0),
                                     benign_signals.get("fear", 0))))
        benign = round(min(1.0, benign), 3)
        amusement = round(violation * benign * (0.4 + 0.6 * resolution), 3)
        if violation > 0.5 and benign < 0.3:
            kind = "threat/offence, not humour"
        elif violation > 0.5 and resolution < 0.2:
            kind = "confusion; curiosity, park it"
        elif amusement > 0.25:
            kind = "amusement"
        else:
            kind = "pleasant or dull"
        return {"violation": round(violation, 3), "benign": benign,
                "resolution": resolution, "amusement": amusement, "kind": kind}

    def open_play_frame(self, person):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO play_frames(person,active) VALUES(?,1) "
                       "ON CONFLICT(person) DO UPDATE SET active=1", (person,))
        return {"person": person, "play_frame": True}

    def teasing_allowed(self, person, security, hurt, topic_revoked=False):
        with self._db() as db:
            r = db.execute("SELECT active FROM play_frames WHERE person=?",
                           (person,)).fetchone()
        frame = bool(r and r[0])
        allowed = frame and security > 0.6 and hurt < 0.3 and not topic_revoked
        return {"allowed": allowed, "play_frame": frame,
                "reason": "closeness + frame + low hurt" if allowed
                          else "gate closed: needs frame, security, low hurt"}

    def shared_laughter(self, person, simultaneous=True):
        gain = 0.25 if simultaneous else 0.05
        with self.lock, self._db() as db:
            db.execute("INSERT INTO play_frames(person,active,shared_laughs) "
                       "VALUES(?,1,1) ON CONFLICT(person) DO UPDATE SET "
                       "shared_laughs=shared_laughs+1", (person,))
        return {"person": person, "bonding_gain": gain,
                "note": "simultaneous shared laughter bonds most"}

    def stats(self):
        with self._db() as db:
            rows = db.execute("SELECT person,shared_laughs FROM play_frames").fetchall()
        return {"play_frames": {r[0]: r[1] for r in rows}}
