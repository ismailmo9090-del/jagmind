"""Predictive world model (v2).

The human brain predicts first and learns from prediction error.
This model learns word transitions and co-occurrence from lived
experience (episodes, thoughts, senses), predicts what comes next,
and reports surprise when reality disagrees. Surprise drives
attention, curiosity and learning rate.
"""
import math, re, threading, time
class _Shared:
    """Context manager over shared connection: commit, never close."""
    def __init__(self,db): self.db=db
    def __enter__(self): return self.db
    def __exit__(self,*a): self.db.commit()

# Closed-class function words carry grammar, not meaning: they must
# never become nodes, links, episode words or task seeds ("does"
# surfaced as a live associate because only auxiliaries were missing).
# meaning.is_meta reuses this set, so one list gates every surface.
STOP = set(
    "the a an and or of to in is are was were for on with as at by so if "
    "from that this it its be has have had not but because like when "
    "near how can get more little "
    # auxiliaries / modals
    "am been being do does did doing done having will would shall "
    "should could may might must ought "
    # pronouns / determiners / question words
    "me my mine we us our ours you your yours he him his she her hers "
    "they them their theirs these those who whom whose which what "
    "where why whatever whoever whichever "
    # prepositions
    "about above across after against along among around before "
    "behind below beneath beside between beyond during inside into "
    "off onto out over past per through toward towards under until "
    "upon via within without "
    # conjunctions / quantifiers / function adverbs
    "although though while whereas unless since whether both either "
    "neither nor very too also just only even still already yet ever "
    "all any some none each every few many much most other another "
    "same such please almost nearly quite rather instead hence "
    "therefore thus however nevertheless nonetheless otherwise "
    "meanwhile anyway besides moreover furthermore "
    # number words are closed-class quantifiers, not concepts:
    # "exam in one week" seeded PPMI from "one" and "species"
    # (one species...) headed a live exam slate at full strength.
    "one two three four five six seven eight nine ten eleven "
    "twelve thirteen fourteen fifteen sixteen seventeen "
    "eighteen nineteen twenty thirty forty fifty sixty seventy "
    "eighty ninety hundred thousand million billion dozen "
    "than then there here "
    # Hinglish function words (grammar, not content): they must
    # never become nodes/focus from any input; content words
    # like chai are NOT here
    "hai hain aaj bahut rahi raha rahe aur ka ki ke me mein se "
    "ko par nahi bhi tha thi kya ye wo jo kar karke karna "
    "mera meri mujhe tum aap hum woh yeh is us ek do bhi toh "
    "mat kab kahan kaun kaisa kaisi kyun wala wali wale "
    # owner audit list: remaining Hinglish grammar words
    "ho hua hui na kaise gaya gayi abhi tera teri main batao "
    "karo lag accha acchi bohot thoda "
    # remaining English function words
    "said says new first last".split())

def words_of(text):
    return [w for w in re.findall(r"[a-z][a-z\-]{2,}", (text or "").lower())
            if w not in STOP]

class Predictor:
    def __init__(self, db):
        """db: the ONE Store connection (shared, WAL)."""
        self.db = db
        self.lock = threading.RLock()
        with self.lock:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS transitions(
              a TEXT, b TEXT, n REAL DEFAULT 1, PRIMARY KEY(a,b));
            CREATE TABLE IF NOT EXISTS word_freq(
              word TEXT PRIMARY KEY, n REAL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS predictions(
              ts REAL, expected TEXT, actual TEXT, surprise REAL);
            CREATE TABLE IF NOT EXISTS cue_associability(
              word TEXT PRIMARY KEY, alpha REAL DEFAULT 0.25,
              n REAL DEFAULT 0);
            """)
        self.last_detail = None

    def _db(self):
        return _Shared(self.db)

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
        return [(r[0], round(r[1] / total, 3)) for r in rows]

    def uncertainty(self, word):
        """Per-word prediction uncertainty in [0,1]: how little
        the learned transitions concentrate on one continuation.
        No transitions at all = fully uncertain; one dominant
        continuation = near certain. Read-only (no predictions
        row written, unlike surprise())."""
        nxt = self.predict_next(word, 5)
        if not nxt:
            return 1.0
        return round(max(0.0, min(1.0, 1.0 - nxt[0][1])), 4)

    def expected_words(self, context_words, k=12):
        scores = {}
        for w in context_words[-4:]:
            for nxt, p in self.predict_next(w, 8):
                scores[nxt] = scores.get(nxt, 0) + p
        return sorted(scores, key=scores.get, reverse=True)[:k]

    def associability(self, words):
        """Pearce-Hall cue associability: mean alpha for words,
        default 0.25 for a cue never yet mispredicted. Alpha is
        raised by unsigned prediction error and decays when a
        cue predicts well, so a cue that just surprised is
        learned about faster next time (Pearce & Hall 1980)."""
        words = list(dict.fromkeys(words or []))
        if not words:
            return 0.25
        with self._db() as db:
            rows = dict(db.execute(
                "SELECT word,alpha FROM cue_associability "
                "WHERE word IN (%s)" % ",".join("?" * len(words)),
                words).fetchall())
        return round(sum(float(rows.get(w, 0.25)) for w in words)
                     / len(words), 4)

    def update_associability(self, words, unsigned_error):
        """alpha <- 0.6*alpha + 0.4*|error| per cue: unsigned,
        so an outcome better OR worse than predicted both raise
        attention to the cue; a well-predicted cue loses it."""
        err = max(0.0, min(1.0, float(unsigned_error)))
        with self.lock, self._db() as db:
            for w in dict.fromkeys(words or []):
                row = db.execute(
                    "SELECT alpha FROM cue_associability "
                    "WHERE word=?", (w,)).fetchone()
                alpha = float(row[0]) if row else 0.25
                alpha = 0.6 * alpha + 0.4 * err
                db.execute(
                    "INSERT INTO cue_associability(word,alpha,n) "
                    "VALUES(?,?,1) ON CONFLICT(word) DO UPDATE "
                    "SET alpha=?, n=n+1", (w, alpha, alpha))

    def surprise(self, text, context_words=None):
        """0 = exactly as expected, 1 = completely unexpected.

        Probabilistic (Shannon) surprise: each actual transition
        is scored by -log2 p(next|prev) under the learned
        transitions, so a seen-but-rare continuation (p=0.01)
        surprises far more than a seen common one (p=0.49) --
        the old unseen-pair ratio scored them alike. An
        expected-but-absent continuation adds a signed omission
        error. A large error after a stable run is read as a
        probable change point (Nassar et al. 2010), the same
        error amid recent noise is not; observe() turns both
        that and Pearce-Hall associability into learning rate.
        """
        actual = words_of(text)
        if not actual:
            # keep the last meaningful detail: empty sensing
            # ticks must not blank the live prediction record
            return 0.0, []
        with self._db() as db:
            known = {r[0] for r in db.execute(
                "SELECT word FROM word_freq WHERE word IN (%s)"
                % ",".join("?" * len(actual)), actual)}
            trans = {}
            totals = {}
            tops = {}
            if len(actual) > 1:
                for a, b, n in db.execute(
                        "SELECT a,b,n FROM transitions "
                        "WHERE a IN (%s)"
                        % ",".join("?" * len(actual)), actual):
                    trans[(a, b)] = float(n)
                    totals[a] = totals.get(a, 0.0) + float(n)
                    if a not in tops or n > tops[a][1]:
                        tops[a] = (b, float(n))
            prior = [r[0] for r in db.execute(
                "SELECT surprise FROM predictions "
                "ORDER BY ts DESC LIMIT 12")]
        unknown_ratio = 1 - len(known) / len(actual)
        pair_scores, omissions, pair_probs = [], [], []
        for a, b in zip(actual, actual[1:]):
            total = totals.get(a, 0.0)
            if total > 0:
                p_raw = trans.get((a, b), 0.0) / total
                p = (trans.get((a, b), 0.0) + 0.05) / (total + 1.0)
                top_word, top_n = tops[a]
                omissions.append(
                    max(0.0, top_n / total - p_raw)
                    if top_word != b else 0.0)
            else:
                p = 0.02 if b in known else 0.005
                omissions.append(0.0)
            # bits beyond the first: p=0.5 is barely news,
            # p=0.01 is a genuine misprediction
            pair_scores.append(min(
                1.0, max(0.0, (-math.log2(p) - 1.0) / 6.0)))
            if len(pair_probs) < 8:
                pair_probs.append(
                    {"from": a, "to": b, "p": round(p, 4)})
        if pair_scores:
            prob_surprise = sum(pair_scores) / len(pair_scores)
            s = 0.70 * prob_surprise + 0.30 * unknown_ratio
        else:
            prob_surprise = unknown_ratio
            s = 0.9 * unknown_ratio
        omission = (sum(omissions) / len(omissions)
                    if omissions else 0.0)
        s = round(min(1.0, s), 3)
        prior_mean = (sum(prior) / len(prior)) if prior else None
        if prior_mean is None:
            change_point = 0.0
        else:
            # stable history + sudden large error = the world
            # probably changed; noisy history = error expected
            change_point = max(0.0, min(1.0,
                (s - prior_mean) * (1.0 - prior_mean) * 1.6))
        self.last_detail = {
            "probabilistic_surprise": round(prob_surprise, 4),
            "omission_error": round(omission, 4),
            "signed_error": round(s - omission, 4),
            "associability_before": self.associability(actual),
            "change_point_probability": round(change_point, 4),
            "prior_error_mean": (round(prior_mean, 4)
                                 if prior_mean is not None
                                 else None),
            "pair_probabilities": pair_probs}
        expected = self.expected_words(context_words or actual[:2])
        with self.lock, self._db() as db:
            db.execute("INSERT INTO predictions(ts,expected,actual,surprise) "
                       "VALUES(?,?,?,?)",
                       (time.time(), ",".join(expected[:6]),
                        " ".join(actual[:10]), s))
        return s, expected

    def curiosity(self):
        """Mean recent error -> explore; ~0 for long -> boredom."""
        with self._db() as db:
            rows=[r[0] for r in db.execute(
                "SELECT surprise FROM predictions ORDER BY ts DESC LIMIT 30")]
        if not rows: return {"mean_error":.5,"mode":"explore","boredom":0}
        mean=sum(rows)/len(rows)
        boredom=sum(1 for r in rows if r<.05)
        mode="bored" if boredom>=20 else "explore" if mean>.45 else "exploit"
        return {"mean_error":round(mean,3),"mode":mode,"boredom":boredom}
    def stats(self):
        with self._db() as db:
            t = db.execute("SELECT COUNT(*) FROM transitions").fetchone()[0]
            w = db.execute("SELECT COUNT(*) FROM word_freq").fetchone()[0]
            avg = db.execute("SELECT AVG(surprise) FROM (SELECT surprise "
                             "FROM predictions ORDER BY ts DESC LIMIT 50)"
                             ).fetchone()[0]
        return {"transitions_learned": t, "words_modelled": w,
                "recent_surprise": round(avg, 3) if avg is not None else None}
