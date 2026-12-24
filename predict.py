"""Predictive world model (v2).

The human brain predicts first and learns from prediction error.
This model learns word transitions and co-occurrence from lived
experience (episodes, thoughts, senses), predicts what comes next,
and reports surprise when reality disagrees. Surprise drives
attention, curiosity and learning rate.
"""
import math, re, sqlite3, threading, time

STOP = set("the a an and or of to in is are was were for on with as at by from that this it its be has have had not but".split())

def words_of(text):
    return [w for w in re.findall(r"[a-z][a-z\-]{2,}", (text or "").lower())
            if w not in STOP]

class Predictor:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS transitions(
              a TEXT, b TEXT, n REAL DEFAULT 1, PRIMARY KEY(a,b));
            CREATE TABLE IF NOT EXISTS word_freq(
              word TEXT PRIMARY KEY, n REAL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS predictions(
              ts REAL, expected TEXT, actual TEXT, surprise REAL);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        return db

    def learn_sequence(self, words, weight=1.0):
        if len(words) < 2:
            return
        with self.lock, self._db() as db:
            for w in words:
                db.execute("INSERT INTO word_freq(word,n) VALUES(?,?) "
                           "ON CONFLICT(word) DO UPDATE SET n=n+?",
                           (w, weight, weight))
            for a, b in zip(words, words[1:]):
                if a == b:
                    continue
                db.execute("INSERT INTO transitions(a,b,n) VALUES(?,?,?) "
                           "ON CONFLICT(a,b) DO UPDATE SET n=n+?",
                           (a, b, weight, weight))

    def predict_next(self, word, k=5):
        with self._db() as db:
            rows = db.execute(
                "SELECT b,n FROM transitions WHERE a=? ORDER BY n DESC LIMIT ?",
                (word, k)).fetchall()
            total = db.execute(
                "SELECT COALESCE(SUM(n),0) FROM transitions WHERE a=?",
                (word,)).fetchone()[0]
        if not rows or total == 0:
            return []
        return [(b, round(n / total, 3)) for b, n in rows]

    def expected_words(self, context_words, k=12):
        scores = {}
        for w in context_words[-4:]:
            for nxt, p in self.predict_next(w, 8):
                scores[nxt] = scores.get(nxt, 0) + p
        return sorted(scores, key=scores.get, reverse=True)[:k]

    def surprise(self, text, context_words=None):
        """0 = exactly as expected, 1 = completely unexpected."""
        actual = words_of(text)
        if not actual:
            return 0.0, []
        with self._db() as db:
            known = {r[0] for r in db.execute(
                "SELECT word FROM word_freq WHERE word IN (%s)"
                % ",".join("?" * len(actual)), actual)}
            pairs = set()
            if len(actual) > 1:
                rows = db.execute(
                    "SELECT a,b FROM transitions WHERE a IN (%s)"
                    % ",".join("?" * len(actual)), actual).fetchall()
                pairs = {(a, b) for a, b in rows}
        unknown_ratio = 1 - len(known) / len(actual)
        if len(actual) > 1:
            seq = list(zip(actual, actual[1:]))
            unseen_ratio = sum(1 for p in seq if p not in pairs) / len(seq)
        else:
            unseen_ratio = unknown_ratio
        s = round(min(1.0, 0.55 * unknown_ratio + 0.45 * unseen_ratio), 3)
        expected = self.expected_words(context_words or actual[:2])
        with self.lock, self._db() as db:
            db.execute("INSERT INTO predictions(ts,expected,actual,surprise) "
                       "VALUES(?,?,?,?)",
                       (time.time(), ",".join(expected[:6]),
                        " ".join(actual[:10]), s))
        return s, expected

    def stats(self):
        with self._db() as db:
            t = db.execute("SELECT COUNT(*) FROM transitions").fetchone()[0]
            w = db.execute("SELECT COUNT(*) FROM word_freq").fetchone()[0]
            avg = db.execute("SELECT AVG(surprise) FROM (SELECT surprise "
                             "FROM predictions ORDER BY ts DESC LIMIT 50)"
                             ).fetchone()[0]
        return {"transitions_learned": t, "words_modelled": w,
                "recent_surprise": round(avg, 3) if avg is not None else None}
