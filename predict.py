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

# =====================================================================
# Phase 2 (Stages 9-16): world model, imagination simulator,
# mechanism recombination, parallel hypotheses, attention/workspace,
# prediction/counterfactual, metacognition/consolidation helpers.
#
# Functional decomposition only (research brief 2026-12-29): state
# estimation + explicit dynamics + bounded imagination rollouts +
# counted terminal value. No LLM, no ML, no sentence-frame generation:
# every function consumes and emits structured records; the calling
# agent verbalises. Simulated output is always flagged simulated and
# is never a measurement or real learning. Analogy is never proof.
# Values are never invented silently: a property carries
# source=stated|assumed|simulated, and a model that cannot be built
# from what was supplied names its missing slots instead of filling
# them by template.
# =====================================================================
import copy as _copy
import hashlib as _hashlib
import json as _json

_WORLD_SOURCES = ("stated", "assumed", "simulated")
_OPS = ("<", "<=", ">", ">=", "==", "!=")
_DEMAND_WORDS = ("demand", "load", "usage", "consumption",
                 "consumes", "inflow", "arrival", "arrivals",
                 "requests", "traffic", "intake")
_CAPACITY_WORDS = ("capacity", "supply", "stock", "available",
                   "budget", "reserve", "stored", "inventory",
                   "charge", "energy", "water", "fuel", "space",
                   "seats", "slots", "bandwidth", "memory",
                   "amount", "level", "balance", "count")


def _wid(*parts):
    raw = "|".join(str(p) for p in parts)
    return _hashlib.sha1(raw.encode()).hexdigest()[:16]


def _num(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


def _slug(text):
    s = re.sub(r"[^a-z0-9]+", "_",
               str(text or "").strip().lower()).strip("_")
    return s[:48] or "entity"


def _prop_role(entity_id, prop_name, prop):
    role = str((prop or {}).get("role") or "").lower()
    if role in ("demand", "capacity", "resource", "rate",
                "cost", "time", "state"):
        return "capacity" if role == "resource" else role
    hay = f"{entity_id} {prop_name}".lower()
    if any(w in hay for w in _DEMAND_WORDS):
        return "demand"
    if any(w in hay for w in _CAPACITY_WORDS):
        return "capacity"
    return "state"


def _norm_property(raw):
    """{value, unit, source, role} or None when unusable.
    A bare scalar is an agent-supplied value: source assumed
    unless the spec tags it stated -- never silently stated."""
    if isinstance(raw, dict):
        if "value" not in raw:
            return None
        value = raw.get("value")
        source = str(raw.get("source") or "assumed").lower()
        if source not in _WORLD_SOURCES:
            source = "assumed"
        out = {"value": value, "unit": raw.get("unit"),
               "source": source}
        if raw.get("role"):
            out["role"] = str(raw["role"]).lower()
        return out
    if isinstance(raw, (int, float, bool, str)):
        return {"value": raw, "unit": None, "source": "assumed"}
    return None


def _norm_condition(raw, errors, where):
    if not isinstance(raw, dict):
        errors.append(f"{where}: condition not an object")
        return None
    entity = _slug(raw.get("entity") or "")
    prop = _slug(raw.get("property") or "")
    op = str(raw.get("op") or ">=")
    if op not in _OPS:
        errors.append(f"{where}: bad op {op!r}")
        return None
    if "value" not in raw:
        errors.append(f"{where}: condition without value")
        return None
    return {"entity": entity, "property": prop, "op": op,
            "value": raw.get("value")}


def validate_world_spec(spec):
    """Validate/normalise an agent-supplied structured spec.
    Returns a typed model record; invalid pieces are dropped
    with named errors, missing pieces named in missing_slots.
    Nothing is invented: absent actions/constraints/outcomes
    stay absent and the model is marked partial."""
    spec = spec if isinstance(spec, dict) else {}
    errors = []
    entities, seen = [], set()
    for raw in (spec.get("entities") or [])[:24]:
        if not isinstance(raw, dict):
            errors.append("entity not an object")
            continue
        eid = _slug(raw.get("id") or raw.get("name") or "")
        if eid in seen:
            errors.append(f"duplicate entity {eid}")
            continue
        seen.add(eid)
        props = {}
        for pname, praw in list(
                (raw.get("properties") or {}).items())[:16]:
            prop = _norm_property(praw)
            if prop is None:
                errors.append(
                    f"{eid}.{pname}: unusable property")
                continue
            key = _slug(pname)
            prop["role"] = _prop_role(eid, key, prop)
            props[key] = prop
        entities.append({
            "id": eid,
            "name": str(raw.get("name") or eid)[:80],
            "kind": str(raw.get("kind") or "entity")[:40],
            "properties": props})
    relations = []
    for raw in (spec.get("relations") or [])[:48]:
        if isinstance(raw, dict) and raw.get("a") \
                and raw.get("b"):
            relations.append({
                "a": _slug(raw["a"]),
                "rel": _slug(raw.get("rel") or "related_to"),
                "b": _slug(raw["b"])})
    actions = []
    for raw in (spec.get("actions") or [])[:24]:
        if not isinstance(raw, dict):
            errors.append("action not an object")
            continue
        aid = _slug(raw.get("id") or raw.get("name") or "")
        pre = [c for c in (_norm_condition(
            p, errors, f"action {aid} precondition")
            for p in (raw.get("preconditions") or [])[:8]) if c]
        effects = []
        for e in (raw.get("effects") or [])[:8]:
            if not isinstance(e, dict) or "value" not in e:
                errors.append(f"action {aid}: bad effect")
                continue
            eop = str(e.get("op") or "add").lower()
            if eop not in ("add", "sub", "set", "mul"):
                errors.append(f"action {aid}: bad effect op")
                continue
            effects.append({
                "entity": _slug(e.get("entity") or ""),
                "property": _slug(e.get("property") or ""),
                "op": eop, "value": e.get("value")})
        actions.append({
            "id": aid,
            "name": str(raw.get("name") or aid)[:80],
            "trigger": str(raw.get("trigger") or "plan")[:60],
            "preconditions": pre, "effects": effects,
            "cost": _num(raw.get("cost")) or 1.0,
            "tags": [str(t).lower()[:30] for t in
                     (raw.get("tags") or [])][:6],
            "channel": str(raw.get("channel") or "")[:30]})
    constraints = []
    for i, raw in enumerate((spec.get("constraints")
                             or [])[:32]):
        if isinstance(raw, dict) and raw.get("kind") in (
                "prohibition", "wall"):
            constraints.append({
                "id": _slug(raw.get("id") or f"wall_{i}"),
                "kind": raw["kind"],
                "text": str(raw.get("text") or "")[:160],
                "executable": False})
            continue
        cond = _norm_condition(raw, errors, "constraint")
        if cond:
            cond["id"] = _slug(
                (raw or {}).get("id") or f"constraint_{i}")
            cond["kind"] = str(
                (raw or {}).get("kind") or "bound")[:30]
            cond["executable"] = True
            constraints.append(cond)
    outcomes = []
    for i, raw in enumerate((spec.get("outcomes") or [])[:16]):
        cond = _norm_condition(raw, errors, "outcome")
        if cond:
            cond["id"] = _slug(
                (raw or {}).get("id") or f"outcome_{i}")
            cond["label"] = str(
                (raw or {}).get("label") or cond["id"])[:80]
            outcomes.append(cond)
    plan = []
    for item in (spec.get("plan") or [])[:64]:
        if isinstance(item, dict):
            plan.append({
                "action": _slug(item.get("action") or ""),
                "repeat": max(1, min(50, int(
                    item.get("repeat") or 1)))})
        elif item:
            plan.append({"action": _slug(item), "repeat": 1})
    assumptions = []
    for raw in (spec.get("assumptions") or [])[:24]:
        if isinstance(raw, dict):
            assumptions.append({
                "slot": _slug(raw.get("slot") or "assumption"),
                "entity": _slug(raw["entity"])
                if raw.get("entity") else None,
                "property": _slug(raw["property"])
                if raw.get("property") else None,
                "value": raw.get("value"),
                "confidence": max(0.0, min(1.0, float(
                    raw.get("confidence") or 0.5))),
                "source": "assumed"})
        elif raw:
            assumptions.append({
                "slot": _slug(raw), "entity": None,
                "property": None, "value": None,
                "confidence": 0.5, "source": "assumed"})
    unknowns = [{"slot": _slug(u.get("slot") or u)
                 if isinstance(u, dict) else _slug(u)}
                for u in (spec.get("unknowns") or [])[:24]]
    dependencies = []
    for raw in (spec.get("dependencies") or [])[:32]:
        if isinstance(raw, dict) and raw.get("a") \
                and raw.get("b"):
            dependencies.append({
                "a": _slug(raw["a"]), "b": _slug(raw["b"]),
                "kind": str(raw.get("kind")
                            or "depends_on")[:30]})
    if not dependencies:
        # dependencies are read off the structure itself:
        # an action depends on the entities it reads/writes
        for act in actions:
            touched = sorted({
                c["entity"] for c in
                act["preconditions"] + act["effects"]})
            for ent in touched:
                dependencies.append({
                    "a": act["id"], "b": ent,
                    "kind": "reads_or_writes"})
    events = [{"id": _slug(e.get("id") or e.get("name") or i),
               "trigger": str(e.get("trigger") or "")[:60]}
              for i, e in enumerate(spec.get("events") or [])
              if isinstance(e, dict)][:16]
    transitions = spec.get("transitions") or [
        {"action": a["id"], "trigger": a["trigger"],
         "preconditions": a["preconditions"],
         "effects": a["effects"]} for a in actions]
    missing = []
    if not entities:
        missing.append("entities")
    if entities and not any(e["properties"] for e in entities):
        missing.append("entity_properties")
    if not actions:
        missing.append("actions")
    if not constraints:
        missing.append("constraints")
    if not outcomes:
        missing.append("outcomes")
    if not relations:
        missing.append("relations")
    model = {
        "model_id": _wid("world", _json.dumps(
            spec, sort_keys=True, default=str)[:4000]),
        "objective": str(spec.get("objective") or "")[:300],
        "entities": entities, "relations": relations,
        "states": [{"entity": e["id"],
                    "properties": {
                        k: v["value"] for k, v in
                        e["properties"].items()}}
                   for e in entities],
        "events": events, "actions": actions,
        "constraints": constraints,
        "dependencies": dependencies,
        "transitions": transitions, "outcomes": outcomes,
        "assumptions": assumptions, "unknowns": unknowns,
        "plan": plan, "missing_slots": missing,
        "partial": bool(missing), "errors": errors,
        "provenance": {
            "built_from": str(spec.get("built_from")
                              or "agent_spec")[:40],
            "value_sources": sorted({
                p["source"] for e in entities
                for p in e["properties"].values()})},
        "simulated": False, "is_measurement": False}
    return model


_QTY_RE = re.compile(
    r"(?P<num>\d+(?:\.\d+)?)\s*"
    r"(?P<unit>units?|kg|litres?|liters?|hours?|hrs?|minutes?|"
    r"mins?|days?|people|users?|requests?|seats?|slots?|"
    r"percent|%|rupees?|rs|watts?|kw|mb|gb)?\b\s*"
    r"(?:of\s+)?(?P<noun>[a-z][a-z-]{2,})?")
_SKIP_NOUN = {"per", "each", "every", "and", "with", "without",
              "the", "for", "from", "into", "than", "then",
              "when", "hour", "hours", "day", "days"}


def build_model_from_text(task, ledger=None):
    """Partial model from task text: stated quantities become
    entities with source=stated properties, ledger resources
    become entities with qualitative properties, walls become
    non-executable constraint records. No action/outcome is
    invented when the text does not state one -- those slots
    are named missing for the agent to supply as a spec."""
    low = " " + str(task or "").lower() + " "
    entities = {}

    def ent(eid):
        return entities.setdefault(eid, {
            "id": eid, "name": eid.replace("_", " "),
            "properties": {}})

    for m in _QTY_RE.finditer(low):
        noun = m.group("noun") or ""
        unit = m.group("unit") or None
        value = float(m.group("num"))
        before = low[max(0, m.start() - 40):m.start()]
        if noun and noun not in _SKIP_NOUN:
            eid = _slug(noun)
            prop = "amount"
            if any(w in before for w in
                   ("capacity", "maximum", "max", "up to",
                    "at most", "limit")):
                prop = "capacity"
            elif any(w in before for w in
                     ("demand", "needs", "need", "load",
                      "arrive", "arrives", "requests")):
                prop = "demand"
            e = ent(eid)
            if prop not in e["properties"]:
                e["properties"][prop] = {
                    "value": value, "unit": unit,
                    "source": "stated"}
        elif unit:
            # "capacity 100 units" / "demand 30 units per hour":
            # the role word before the number names the entity
            role = None
            for w in ("capacity", "demand", "budget", "stock",
                      "supply", "load", "reserve"):
                if w in before:
                    role = w
            if role:
                e = ent(role)
                e["properties"].setdefault("amount", {
                    "value": value, "unit": unit,
                    "source": "stated",
                    "role": "demand" if role in
                    ("demand", "load") else "capacity"})
    # "each X uses/consumes/takes N" -> consumption rate entity
    for m in re.finditer(
            r"each\s+([a-z][a-z-]{2,})\s+"
            r"(?:uses|consumes|takes|needs)\s+"
            r"(\d+(?:\.\d+)?)", low):
        e = ent(_slug(m.group(1)))
        e["properties"].setdefault("consumption", {
            "value": float(m.group(2)), "unit": None,
            "source": "stated", "role": "demand"})
    constraints = []
    for i, m in enumerate(re.finditer(
            r"(?:at most|maximum|max|up to|no more than)\s+"
            r"(\d+(?:\.\d+)?)\s*(?:units?\s+of\s+)?"
            r"([a-z][a-z-]{2,})?", low)):
        noun = m.group(2)
        if noun and noun not in _SKIP_NOUN:
            constraints.append({
                "id": f"stated_max_{i}",
                "entity": _slug(noun), "property": "amount",
                "op": "<=", "value": float(m.group(1))})
    for res in (ledger or {}).get("resources") or []:
        e = ent(_slug(res.get("name") or ""))
        for adj in res.get("properties") or []:
            e["properties"].setdefault(_slug(adj), {
                "value": True, "unit": None,
                "source": "stated"})
    for i, wall in enumerate((ledger or {}).get("walls")
                             or []):
        constraints.append({
            "id": f"wall_{i}", "kind": "wall",
            "text": str(wall.get("text") or "")[:160]})
    spec = {"objective": str(task or "")[:300],
            "entities": list(entities.values()),
            "constraints": constraints,
            "built_from": "task_text"}
    model = validate_world_spec(spec)
    model["provenance"]["parser"] = "quantity+ledger"
    return model


def build_world_model(spec=None, task=None, ledger=None):
    if spec:
        return validate_world_spec(spec)
    return build_model_from_text(task or "", ledger=ledger)


def model_state(model):
    state = {}
    for e in model.get("entities") or []:
        for pname, prop in (e.get("properties")
                            or {}).items():
            state[f"{e['id']}.{pname}"] = prop.get("value")
    return state


# ---- Stage 10: imagination simulator -----------------------------
# Scenarios are parameter perturbations of the model, never text.
# A perturbation that finds nothing to perturb says so in
# `applied` (empty) instead of pretending the scenario differed.

SCENARIOS = ("normal", "heavy_usage", "low_resource",
             "unexpected_input", "network_failure",
             "interruption", "conflicting_requirements")


def _check(cond, state):
    key = f"{cond['entity']}.{cond['property']}"
    actual = state.get(key)
    want = cond.get("value")
    a, w = _num(actual), _num(want)
    if a is not None and w is not None:
        met = {"<": a < w, "<=": a <= w, ">": a > w,
               ">=": a >= w, "==": a == w, "!=": a != w
               }[cond["op"]]
    else:
        met = {"==": actual == want, "!=": actual != want,
               "<": False, "<=": False, ">": False,
               ">=": False}[cond["op"]]
    return {"entity": cond["entity"],
            "property": cond["property"], "op": cond["op"],
            "value": want, "actual": actual, "met": bool(met)}


def _slack(cond, state, reference=None):
    """Normalised margin: >0 inside the bound, <0 violated."""
    key = f"{cond['entity']}.{cond['property']}"
    a, w = _num(state.get(key)), _num(cond.get("value"))
    if a is None or w is None:
        return None
    scale = max(1.0, abs(w), abs(_num(reference) or 0.0))
    if cond["op"] in ("<", "<="):
        return round((w - a) / scale, 4)
    if cond["op"] in (">", ">="):
        return round((a - w) / scale, 4)
    if cond["op"] == "==":
        return round(-abs(a - w) / scale, 4)
    return 0.0 if a == w else 0.1


def _perturb(model, scenario):
    """(state, constraints, unavailable_actions, applied,
    pause_after_first) for one scenario."""
    state = model_state(model)
    constraints = _copy.deepcopy(model.get("constraints")
                                 or [])
    applied, unavailable, pause = [], set(), False
    effect_scale = 1.0
    roles = {}
    for e in model.get("entities") or []:
        for pname, prop in (e.get("properties")
                            or {}).items():
            roles[f"{e['id']}.{pname}"] = prop.get("role") \
                or _prop_role(e["id"], pname, prop)

    def scale(role, factor, label):
        for key in sorted(state):
            if roles.get(key) == role \
                    and _num(state[key]) is not None:
                state[key] = round(state[key] * factor, 6)
                applied.append({"parameter": key,
                                "perturbation": label,
                                "factor": factor})

    if scenario == "heavy_usage":
        scale("demand", 2.0, "demand_scale")
        # consumption effects scale with demand: serving
        # twice the demand drains the resource twice as fast
        effect_scale = 2.0
        applied.append({"parameter": "effects:consumption",
                        "perturbation": "effect_scale",
                        "factor": 2.0})
    elif scenario == "low_resource":
        scale("capacity", 0.5, "capacity_scale")
    elif scenario == "unexpected_input":
        scale("demand", 1.5, "demand_spike")
        scale("capacity", 0.9, "resource_dip")
        effect_scale = 1.5
        applied.append({"parameter": "effects:consumption",
                        "perturbation": "effect_scale",
                        "factor": 1.5})
    elif scenario == "network_failure":
        for act in model.get("actions") or []:
            hay = " ".join([act["id"], act.get("channel")
                            or ""] + list(act.get("tags")
                                          or []))
            if any(w in hay for w in
                   ("network", "online", "internet",
                    "sync", "cloud", "remote")):
                unavailable.add(act["id"])
                applied.append({
                    "parameter": f"action:{act['id']}",
                    "perturbation": "action_unavailable"})
    elif scenario == "interruption":
        pause = True
        applied.append({"parameter": "plan",
                        "perturbation": "pause_after_first"})
    elif scenario == "conflicting_requirements":
        for c in constraints:
            if not c.get("executable"):
                continue
            w = _num(c.get("value"))
            if w is None:
                continue
            if c["op"] in ("<", "<="):
                c["value"] = round(w * 0.8, 6)
            elif c["op"] in (">", ">="):
                c["value"] = round(w * 1.2, 6)
            else:
                continue
            applied.append({
                "parameter": f"constraint:{c['id']}",
                "perturbation": "constraint_tightening",
                "value": c["value"]})
    return (state, constraints, unavailable, applied, pause,
            effect_scale)


def simulate(model, scenario="normal", plan=None,
             deadline=None, simultaneous=False):
    """Execute the plan over model state. Deterministic:
    same model+scenario -> byte-identical trace (no clocks
    or randomness inside the record). Every output carries
    simulated=True; nothing here is a measurement."""
    import time as _time
    if scenario not in SCENARIOS:
        scenario = "normal"
    actions = {a["id"]: a for a in model.get("actions")
               or []}
    raw_plan = plan if plan is not None else (
        model.get("plan") or
        [{"action": a["id"], "repeat": 1}
         for a in model.get("actions") or []])
    steps_plan = []
    for item in raw_plan[:64]:
        if isinstance(item, dict):
            steps_plan += [item.get("action")] * max(
                1, min(50, int(item.get("repeat") or 1)))
        elif item:
            steps_plan.append(item)
    steps_plan = steps_plan[:200]
    state, constraints, unavailable, applied, pause, \
        effect_scale = _perturb(model, scenario)
    initial = dict(state)
    trace, failures, total_cost = [], [], 0.0
    truncated = False

    def constraint_failures(where):
        out = []
        for c in constraints:
            if not c.get("executable"):
                continue
            chk = _check(c, state)
            if not chk["met"]:
                out.append({"kind": "constraint_violated",
                            "constraint_id": c["id"],
                            "where": where, **chk})
        return out

    failures += constraint_failures("initial_state")
    if simultaneous and steps_plan:
        # counterfactual mode: every precondition is read on
        # the initial state, effects land together
        base = dict(state)
        deltas = {}
        for aid in steps_plan:
            act = actions.get(aid)
            if act is None or aid in unavailable:
                failures.append({
                    "kind": "action_unavailable",
                    "action": aid})
                continue
            pre = [_check(p, base)
                   for p in act["preconditions"]]
            if not all(p["met"] for p in pre):
                failures.append({
                    "kind": "precondition_unmet",
                    "action": aid, "preconditions": pre})
                continue
            total_cost += float(act.get("cost") or 1.0)
            for eff in act["effects"]:
                key = f"{eff['entity']}.{eff['property']}"
                cur = _num(base.get(key)) or 0.0
                val = _num(eff.get("value")) or 0.0
                new = {"add": cur + val, "sub": cur - val,
                       "set": val, "mul": cur * val
                       }[eff["op"]]
                deltas[key] = round(new, 6)
            trace.append({
                "step": len(trace), "trigger": "simultaneous",
                "action": aid, "preconditions": pre,
                "state_delta": {}, "errors": [],
                "alternatives": []})
        state.update(deltas)
        if trace:
            trace[-1]["state_delta"] = {
                k: {"from": base.get(k), "to": v}
                for k, v in sorted(deltas.items())}
        failures += constraint_failures("final_state")
    else:
        for idx, aid in enumerate(steps_plan):
            if deadline is not None \
                    and _time.monotonic() > deadline:
                truncated = True
                break
            if pause and idx == 1:
                total_cost += 1.0
                trace.append({
                    "step": len(trace),
                    "trigger": "interruption",
                    "action": None, "preconditions": [],
                    "state_delta": {},
                    "errors": [{"kind": "paused"}],
                    "alternatives": []})
            act = actions.get(aid)
            if act is None:
                failures.append({"kind": "unknown_action",
                                 "action": aid})
                trace.append({
                    "step": len(trace), "trigger": "plan",
                    "action": aid, "preconditions": [],
                    "state_delta": {},
                    "errors": [{"kind": "unknown_action"}],
                    "alternatives": sorted(actions)[:4]})
                continue
            if aid in unavailable:
                failures.append({
                    "kind": "action_unavailable",
                    "action": aid, "scenario": scenario})
                trace.append({
                    "step": len(trace),
                    "trigger": act.get("trigger") or "plan",
                    "action": aid, "preconditions": [],
                    "state_delta": {},
                    "errors": [{"kind":
                                "action_unavailable"}],
                    "alternatives": [
                        a for a in sorted(actions)
                        if a != aid
                        and a not in unavailable][:4]})
                continue
            pre = [_check(p, state)
                   for p in act["preconditions"]]
            unmet = [p for p in pre if not p["met"]]
            if unmet:
                failures.append({
                    "kind": "precondition_unmet",
                    "action": aid, "preconditions": unmet})
                alternatives = []
                for other_id in sorted(actions):
                    if other_id == aid \
                            or other_id in unavailable:
                        continue
                    other = actions[other_id]
                    if all(_check(p, state)["met"]
                           for p in other["preconditions"]):
                        alternatives.append(other_id)
                trace.append({
                    "step": len(trace),
                    "trigger": act.get("trigger") or "plan",
                    "action": aid, "preconditions": pre,
                    "state_delta": {},
                    "errors": [{"kind":
                                "precondition_unmet",
                                "unmet": unmet}],
                    "alternatives": alternatives[:4]})
                continue
            delta = {}
            for eff in act["effects"]:
                key = f"{eff['entity']}.{eff['property']}"
                before = state.get(key)
                cur, val = _num(before), _num(
                    eff.get("value"))
                if val is not None and eff["op"] in (
                        "add", "sub") and effect_scale != 1.0:
                    val = round(val * effect_scale, 6)
                if cur is not None and val is not None:
                    new = {"add": cur + val,
                           "sub": cur - val, "set": val,
                           "mul": cur * val}[eff["op"]]
                    new = round(new, 6)
                elif eff["op"] == "set":
                    new = eff.get("value")
                else:
                    continue
                state[key] = new
                delta[key] = {"from": before, "to": new}
            total_cost += float(act.get("cost") or 1.0)
            step_errors = constraint_failures(
                f"after:{aid}")
            failures += step_errors
            trace.append({
                "step": len(trace),
                "trigger": act.get("trigger") or "plan",
                "action": aid, "preconditions": pre,
                "state_delta": delta,
                "errors": step_errors,
                "alternatives": []})
    outcome_rows = []
    for o in model.get("outcomes") or []:
        chk = _check(o, state)
        outcome_rows.append({"outcome_id": o["id"],
                             "label": o.get("label"),
                             **chk})
    slacks = [s for s in (_slack(
                              c, state,
                              initial.get(
                                  f"{c['entity']}."
                                  f"{c['property']}"))
                          for c in constraints
                          if c.get("executable"))
              if s is not None]
    outcomes_met = sum(1 for o in outcome_rows if o["met"])
    feasible = not failures and (
        not outcome_rows
        or outcomes_met == len(outcome_rows))
    metrics = {
        "feasible": bool(feasible),
        "feasibility": round(
            (1.0 if not failures else 0.0) * 0.5
            + (outcomes_met / len(outcome_rows)
               if outcome_rows else 1.0) * 0.5, 4),
        "margin": round(min(slacks), 4) if slacks else None,
        "cost": round(total_cost, 4),
        "failures": len(failures),
        "outcomes_met": outcomes_met,
        "outcomes_total": len(outcome_rows),
        "steps": len(trace)}
    return {
        "simulated": True, "is_measurement": False,
        "model_id": model.get("model_id"),
        "scenario": scenario, "applied_perturbations": applied,
        "initial_state": {k: initial[k]
                          for k in sorted(initial)},
        "trace": trace, "failures": failures,
        "final_state": {k: state[k] for k in sorted(state)},
        "outcomes": outcome_rows, "metrics": metrics,
        "truncated": truncated,
        "provenance_tier": "simulated"}


def simulate_scenarios(model, scenarios=None, deadline=None):
    """All scenario perturbations + comparison metrics.
    Robustness = fraction of scenarios feasible; a scenario
    whose perturbation applied to nothing is reported as
    such and excluded from the robustness denominator."""
    rows = []
    for name in (scenarios or SCENARIOS):
        sim = simulate(model, name, deadline=deadline)
        rows.append(sim)
        if sim["truncated"]:
            break
    informative = [r for r in rows
                   if r["scenario"] == "normal"
                   or r["applied_perturbations"]]
    feasible_n = sum(1 for r in informative
                     if r["metrics"]["feasible"])
    margins = [r["metrics"]["margin"] for r in informative
               if r["metrics"]["margin"] is not None]
    comparison = {
        "simulated": True,
        "scenarios_run": [r["scenario"] for r in rows],
        "informative_scenarios": [r["scenario"]
                                  for r in informative],
        "robustness": round(feasible_n
                            / max(1, len(informative)), 4),
        "worst_margin": min(margins) if margins else None,
        "mean_cost": round(sum(r["metrics"]["cost"]
                               for r in rows)
                           / max(1, len(rows)), 4),
        "failure_kinds": sorted({
            f["kind"] for r in rows for f in r["failures"]}),
        "per_scenario": {
            r["scenario"]: r["metrics"] for r in rows}}
    return {"simulated": True, "is_measurement": False,
            "model_id": model.get("model_id"),
            "scenarios": rows, "comparison": comparison}


def _failure_signature(comparison_rows):
    sig = []
    for r in comparison_rows:
        for f in r["failures"]:
            sig.append((r["scenario"], f["kind"],
                        f.get("constraint_id")
                        or f.get("action") or ""))
    return tuple(sorted(set(sig)))


def _propose_revision(model, rows):
    """One computed design revision from the largest
    normalised failure deficit: add reserve, reduce an
    effect, or reduce demand. Returns (new_model, record)
    or (None, None). The revision is an assumption, tagged
    as such, with the original value preserved."""
    worst = None  # (deficit, kind, failure)
    for r in rows:
        for f in r["failures"]:
            if f["kind"] == "constraint_violated":
                a, w = _num(f.get("actual")), _num(
                    f.get("value"))
                if a is None or w is None:
                    continue
                deficit = abs(a - w) / max(1.0, abs(w))
                if worst is None or deficit > worst[0]:
                    worst = (deficit, "constraint", f)
            elif f["kind"] == "precondition_unmet":
                for p in f.get("preconditions") or []:
                    a, w = _num(p.get("actual")), _num(
                        p.get("value"))
                    if a is None or w is None:
                        continue
                    deficit = abs(a - w) / max(1.0, abs(w))
                    if worst is None or deficit > worst[0]:
                        worst = (deficit, "precondition",
                                 {**p, "action":
                                  f.get("action")})
    if worst is None:
        return None, None
    deficit, kind, f = worst
    entity, prop = f["entity"], f["property"]
    actual, want, op = _num(f["actual"]), _num(f["value"]), \
        f["op"]
    new_model = _copy.deepcopy(model)
    target = next((e for e in new_model["entities"]
                   if e["id"] == entity), None)
    if target is None:
        return None, None
    record = {"kind": None, "entity": entity,
              "property": prop, "deficit": round(deficit, 4),
              "because": {"failure_kind": kind, "op": op,
                          "actual": actual, "wanted": want},
              "source": "assumed", "simulated": True}
    if op in (">=", ">") and actual < want:
        # shortfall: computed reserve/buffer on the initial
        # value, sized from the deficit with 10% headroom
        add = round((want - actual) * 1.1 + 0.01, 6)
        cur = target["properties"].get(prop) or {
            "value": 0, "unit": None, "source": "assumed"}
        record.update({
            "kind": "add_reserve", "amount": add,
            "original_value": cur.get("value"),
            "revised_value": round(
                (_num(cur.get("value")) or 0.0) + add, 6)})
        cur = dict(cur)
        cur["value"] = record["revised_value"]
        cur["source"] = "assumed"
        target["properties"][prop] = cur
    elif op in ("<=", "<") and actual > want:
        excess = actual - want
        # first try reducing positive effects on the property
        reduced = 0.0
        for act in new_model["actions"]:
            for eff in act["effects"]:
                if eff["entity"] == entity \
                        and eff["property"] == prop \
                        and eff["op"] == "add" \
                        and (_num(eff["value"]) or 0) > 0:
                    cut = min(eff["value"],
                              excess * 1.1)
                    eff["value"] = round(
                        eff["value"] - cut, 6)
                    reduced += cut
                    if reduced >= excess:
                        break
        if reduced > 0:
            record.update({"kind": "reduce_effect",
                           "amount": round(reduced, 6)})
        else:
            # no effect to trim: reduce the initial demand
            cur = target["properties"].get(prop) or {
                "value": actual, "unit": None,
                "source": "assumed"}
            cut = round(min(_num(cur.get("value")) or 0.0,
                            excess * 1.1), 6)
            if cut <= 0:
                return None, None
            record.update({
                "kind": "reduce_demand", "amount": cut,
                "original_value": cur.get("value"),
                "revised_value": round(
                    (_num(cur.get("value")) or 0.0) - cut,
                    6)})
            cur = dict(cur)
            cur["value"] = record["revised_value"]
            cur["source"] = "assumed"
            target["properties"][prop] = cur
    else:
        return None, None
    new_model.setdefault("revisions", []).append(record)
    new_model.setdefault("assumptions", []).append({
        "slot": f"revision_{record['kind']}_{entity}_{prop}",
        "entity": entity, "property": prop,
        "value": record.get("revised_value"),
        "confidence": 0.5, "source": "assumed"})
    new_model["model_id"] = _wid(
        model.get("model_id"), "revision",
        _json.dumps(record, sort_keys=True, default=str))
    return new_model, record


def discovery_loop(model, max_iterations=4, deadline=None,
                   time_budget_s=None):
    """Bounded simulate -> fail -> revise -> re-simulate
    loop (Part 10). Stops on: feasible everywhere,
    iteration/time budget, repeated failure pattern, or a
    revision that does not improve robustness/margin.
    Simulated improvement is never real learning."""
    import time as _time
    t0 = _time.monotonic()
    if time_budget_s is not None:
        dl = t0 + float(time_budget_s)
        deadline = dl if deadline is None else min(
            deadline, dl)
    current = model
    history, seen_signatures = [], set()
    stop_reason = "iteration_budget"
    best = simulate_scenarios(current, deadline=deadline)
    for iteration in range(max(1, int(max_iterations))):
        comp = best["comparison"]
        entry = {"iteration": iteration,
                 "model_id": current.get("model_id"),
                 "robustness": comp["robustness"],
                 "worst_margin": comp["worst_margin"],
                 "failure_kinds": comp["failure_kinds"],
                 "revision": None, "simulated": True}
        history.append(entry)
        if comp["robustness"] >= 1.0:
            stop_reason = "feasible_all_scenarios"
            break
        sig = _failure_signature(best["scenarios"])
        if sig in seen_signatures:
            stop_reason = "repeated_failure_pattern"
            break
        seen_signatures.add(sig)
        if deadline is not None \
                and _time.monotonic() > deadline:
            stop_reason = "time_budget"
            break
        revised, record = _propose_revision(
            current, best["scenarios"])
        if revised is None:
            stop_reason = "no_computable_revision"
            break
        entry["revision"] = record
        trial = simulate_scenarios(revised,
                                   deadline=deadline)
        tcomp = trial["comparison"]
        improved = (
            tcomp["robustness"] > comp["robustness"]
            or (tcomp["robustness"] == comp["robustness"]
                and (tcomp["worst_margin"] or -9)
                > (comp["worst_margin"] or -9) + 1e-9))
        entry["trial_robustness"] = tcomp["robustness"]
        entry["trial_worst_margin"] = tcomp["worst_margin"]
        entry["improved"] = bool(improved)
        if not improved:
            stop_reason = "no_improvement"
            break
        current, best = revised, trial
    else:
        stop_reason = "iteration_budget"
    return {"simulated": True, "is_measurement": False,
            "iterations": history,
            "stop_reason": stop_reason,
            "final_model": current,
            "final_comparison": best["comparison"],
            "elapsed_s": round(_time.monotonic() - t0, 4)}


def counterfactual(model, flip, deadline=None):
    """Re-simulate with exactly one thing flipped (Part 9).
    flip kinds: remove_component {entity}, resource_scale
    {factor}, assumption_false {entity, property},
    alternative_mechanism {action, replacement_action spec},
    simultaneous {}. Labelled hypothetical; diff names the
    flipped assumption and the outcome delta."""
    flip = flip if isinstance(flip, dict) else {}
    kind = str(flip.get("kind") or "")
    base = simulate(model, "normal", deadline=deadline)
    cf_model = _copy.deepcopy(model)
    simultaneous = False
    flipped = {"kind": kind}
    if kind == "remove_component":
        ent = _slug(flip.get("entity") or "")
        flipped["entity"] = ent
        cf_model["entities"] = [
            e for e in cf_model["entities"]
            if e["id"] != ent]
        cf_model["relations"] = [
            r for r in cf_model["relations"]
            if ent not in (r["a"], r["b"])]
        # actions touching the removed component now read a
        # missing property: that is the dependency surfacing
    elif kind == "resource_scale":
        factor = float(flip.get("factor") or 0.1)
        flipped["factor"] = factor
        for e in cf_model["entities"]:
            for pname, prop in e["properties"].items():
                role = prop.get("role") or _prop_role(
                    e["id"], pname, prop)
                if role == "capacity" \
                        and _num(prop.get("value")) \
                        is not None:
                    prop["value"] = round(
                        prop["value"] * factor, 6)
                    prop["source"] = "simulated"
    elif kind == "assumption_false":
        ent = _slug(flip.get("entity") or "")
        prop_name = _slug(flip.get("property") or "")
        flipped.update({"entity": ent,
                        "property": prop_name})
        for e in cf_model["entities"]:
            if e["id"] == ent \
                    and prop_name in e["properties"]:
                cur = e["properties"][prop_name]
                v = cur.get("value")
                cur["value"] = (not v if isinstance(v, bool)
                                else 0)
                cur["source"] = "simulated"
                flipped["original_value"] = v
                flipped["flipped_value"] = cur["value"]
    elif kind == "alternative_mechanism":
        aid = _slug(flip.get("action") or "")
        repl = flip.get("replacement_action") or {}
        flipped["action"] = aid
        validated = validate_world_spec(
            {"actions": [repl]})["actions"]
        if validated:
            new_act = validated[0]
            new_act["id"] = aid
            cf_model["actions"] = [
                new_act if a["id"] == aid else a
                for a in cf_model["actions"]]
            flipped["replacement_effects"] = \
                new_act["effects"]
    elif kind == "simultaneous":
        simultaneous = True
    else:
        return {"ok": False,
                "refused": "unknown_flip_kind",
                "kinds": ["remove_component",
                          "resource_scale",
                          "assumption_false",
                          "alternative_mechanism",
                          "simultaneous"]}
    cf = simulate(cf_model, "normal", deadline=deadline,
                  simultaneous=simultaneous)
    state_diff = {}
    for key in sorted(set(base["final_state"])
                      | set(cf["final_state"])):
        if base["final_state"].get(key) \
                != cf["final_state"].get(key):
            state_diff[key] = {
                "base": base["final_state"].get(key),
                "counterfactual":
                    cf["final_state"].get(key)}
    base_fail = {(f["kind"], f.get("action")
                  or f.get("constraint_id"))
                 for f in base["failures"]}
    new_failures = [f for f in cf["failures"]
                    if (f["kind"], f.get("action")
                        or f.get("constraint_id"))
                    not in base_fail]
    hidden = sorted({
        f.get("action") for f in new_failures
        if f.get("action")} | {
        d["a"] for d in model.get("dependencies") or []
        if flipped.get("entity")
        and d.get("b") == flipped["entity"]})
    return {"simulated": True, "hypothetical": True,
            "is_measurement": False,
            "flipped": flipped,
            "base_metrics": base["metrics"],
            "counterfactual_metrics": cf["metrics"],
            "outcome_delta": {
                "feasibility": round(
                    cf["metrics"]["feasibility"]
                    - base["metrics"]["feasibility"], 4),
                "margin": (round(
                    cf["metrics"]["margin"]
                    - base["metrics"]["margin"], 4)
                    if cf["metrics"]["margin"] is not None
                    and base["metrics"]["margin"]
                    is not None else None),
                "cost": round(cf["metrics"]["cost"]
                              - base["metrics"]["cost"], 4)},
            "state_diff": state_diff,
            "new_failures": new_failures,
            "hidden_dependencies": hidden,
            "counterfactual_trace": cf["trace"]}


# ---- Stage 11: mechanism-level recombination ---------------------
# Operators transform mechanism STRUCTURE (relations, action
# preconditions/effects, constraints), never object names alone.
# Gentner structure-mapping (brief Tier A/B): relations map,
# attributes do not; a transferred inference is a hypothesis
# with analogy_is_proof=False, simulated before scoring when a
# model can be instantiated. Template-only candidates (no
# structure, no simulation) rank below model-simulated ones.

RECOMBINATION_OPERATORS = (
    "functional_transfer", "mechanism_transfer",
    "structural_transfer", "constraint_based", "inversion",
    "abstraction_reinstantiation", "emergent_combination",
    "mechanism_replacement")


def extract_mechanism(record):
    """Mechanism structure from a candidate/memory/model
    record: entities, relations, actions, constraints,
    function. Word lists alone yield a thin mechanism,
    labelled as such -- it cannot outrank a simulated one."""
    record = record if isinstance(record, dict) else {}
    entities = [str(e).lower() for e in
                record.get("entities") or []][:8]
    relations = []
    bridge = record.get("bridge") or {}
    path = bridge.get("bridge_path") or []
    rel_type = bridge.get("relation_type") or "related_to"
    for a, b in zip(path, path[1:]):
        if isinstance(a, str) and isinstance(b, str):
            relations.append({"a": _slug(a), "rel": rel_type,
                              "b": _slug(b)})
    for r in record.get("relations") or []:
        if isinstance(r, dict) and r.get("a") and r.get("b"):
            relations.append({
                "a": _slug(r["a"]),
                "rel": _slug(r.get("rel") or "related_to"),
                "b": _slug(r["b"])})
    actions = []
    for a in record.get("actions") or []:
        if isinstance(a, dict):
            actions.append(a)
    return {
        "mechanism_id": record.get("candidate_id")
        or _wid("mech", ",".join(sorted(entities)),
                str(record.get("move") or "")),
        "function": str(record.get("function")
                        or record.get("move") or "")[:60],
        "entities": entities, "relations": relations,
        "actions": actions,
        "constraints": list(record.get("constraints")
                            or []),
        "source_memory_ids": list(
            record.get("source_memory_ids") or []),
        "thin": not actions and not relations}


def _map_entity(name, mapping, target_entities):
    if name in mapping:
        return mapping[name]
    idx = len(mapping) % max(1, len(target_entities))
    mapped = _slug(target_entities[idx]) \
        if target_entities else name
    mapping[name] = mapped
    return mapped


def _transfer_actions(actions, mapping, target_entities,
                      prop_index=None):
    out = []
    for act in actions:
        validated = validate_world_spec(
            {"actions": [act]})["actions"]
        if not validated:
            continue
        a = validated[0]
        for cond in a["preconditions"] + a["effects"]:
            # role mapping by property fit first: a source
            # entity whose level is read maps to the target
            # entity that actually has a level, not by order
            fit = (prop_index or {}).get(cond["property"])
            if fit and cond["entity"] not in mapping:
                mapping[cond["entity"]] = fit[0]
            cond["entity"] = _map_entity(
                cond["entity"], mapping, target_entities)
        out.append(a)
    return out


def recombine_mechanisms(sources, target_entities,
                         base_model=None, deadline=None):
    """Eight operators over source mechanism structure.
    Each record carries the full Part 4 field set; when the
    resulting mechanism instantiates on the base model it is
    simulated and its robustness feeds rank_score."""
    target_entities = [str(t).lower() for t in
                       target_entities or []][:8]
    mechs = [extract_mechanism(s) for s in sources or []]
    if not mechs or not target_entities:
        return []
    records = []

    def emit(operator, source_mechs, transformation,
             resulting, assumptions, prediction):
        mapping = resulting.pop("_mapping", {})
        candidate_model = None
        simulation = None
        if base_model is not None and resulting["actions"]:
            spec = _copy.deepcopy(base_model)
            known = {e["id"] for e in spec["entities"]}
            for ent in resulting["entities"]:
                if _slug(ent) not in known:
                    spec["entities"].append({
                        "id": _slug(ent), "name": ent,
                        "properties": {}})
            spec["actions"] = resulting["actions"]
            spec["plan"] = [{"action": a["id"], "repeat": 1}
                            for a in resulting["actions"]]
            candidate_model = validate_world_spec(spec)
            sim = simulate_scenarios(candidate_model,
                                     deadline=deadline)
            simulation = {
                "simulated": True,
                "robustness":
                    sim["comparison"]["robustness"],
                "worst_margin":
                    sim["comparison"]["worst_margin"],
                "failure_kinds":
                    sim["comparison"]["failure_kinds"]}
        structure = (len(resulting["relations"])
                     + 2 * len(resulting["actions"])
                     + len(resulting["constraints"]))
        confidence = round(min(0.85, 0.3 + 0.08 * structure
                               + (0.2 if simulation else 0.0)),
                           4)
        rank = round(0.35 * min(1.0, structure / 6.0)
                     + (0.65 * simulation["robustness"]
                        if simulation else 0.0), 4)
        records.append({
            "operator": operator,
            "source_concepts": sorted({
                e for m in source_mechs
                for e in m["entities"]})[:8],
            "original_functions": [m["function"]
                                   for m in source_mechs],
            "underlying_mechanisms": [
                m["mechanism_id"] for m in source_mechs],
            "transformation": transformation,
            "resulting_mechanism": resulting,
            "role_mapping": mapping,
            "expected_benefit": {
                "structure_units": structure,
                "simulated_robustness":
                    simulation["robustness"]
                    if simulation else None},
            "assumptions": assumptions,
            "supporting_memory_ids": sorted({
                str(i) for m in source_mechs
                for i in m["source_memory_ids"]}),
            "confidence": confidence,
            "testable_prediction": prediction,
            "analogy_is_proof": False,
            "simulated": bool(simulation),
            "simulation": simulation,
            "template_only": structure == 0,
            "rank_score": rank})

    primary = mechs[0]
    secondary = mechs[1] if len(mechs) > 1 else primary

    prop_index = {}
    for e in (base_model or {}).get("entities") or []:
        for pname in (e.get("properties") or {}):
            prop_index.setdefault(pname, []).append(e["id"])

    def mapped(mech):
        mapping = {}
        # actions first: property-fit role mapping must win
        # over relation-order mapping (battery.level belongs
        # on the target entity that has a level)
        actions = _transfer_actions(mech["actions"], mapping,
                                    target_entities,
                                    prop_index)
        relations = [{
            "a": _map_entity(r["a"], mapping,
                             target_entities),
            "rel": r["rel"],
            "b": _map_entity(r["b"], mapping,
                             target_entities)}
            for r in mech["relations"]]
        return {"entities": target_entities[:],
                "relations": relations, "actions": actions,
                "constraints": list(mech["constraints"]),
                "_mapping": mapping}

    # 1 functional transfer: function kept, mechanism thinned
    r = mapped(primary)
    r["actions"] = []
    emit("functional_transfer", [primary],
         {"kind": "function_to_target",
          "function": primary["function"]}, r,
         [{"slot": "function_needed_in_target",
           "confidence": 0.45}],
         {"check": "target outcome improves when the "
                   "function is present vs absent"})
    # 2 mechanism transfer: action structure mapped by role
    emit("mechanism_transfer", [primary],
         {"kind": "action_structure_role_mapped"},
         mapped(primary),
         [{"slot": "preconditions_hold_in_target",
           "confidence": 0.45}],
         {"check": "simulated robustness holds under "
                   "heavy_usage and low_resource"})
    # 3 structural transfer: relation topology only
    r = mapped(primary)
    r["actions"] = []
    emit("structural_transfer", [primary],
         {"kind": "relation_topology_mapped",
          "relations": len(r["relations"])}, r,
         [{"slot": "topology_fits_target",
           "confidence": 0.4}],
         {"check": "mapped relations verified in target "
                   "evidence, not assumed"})
    # 4 constraint-based: tighten a resource bound, keep mech
    r = mapped(primary)
    tightened = []
    for e in (base_model or {}).get("entities") or []:
        for pname, prop in (e.get("properties")
                            or {}).items():
            if prop.get("role") == "capacity" \
                    and _num(prop.get("value")) is not None:
                tightened.append({
                    "id": f"tight_{e['id']}_{pname}",
                    "entity": e["id"], "property": pname,
                    "op": ">=", "value": round(
                        prop["value"] * 0.25, 6),
                    "kind": "reserve_floor",
                    "executable": True})
                break
        if tightened:
            break
    r["constraints"] = list(r["constraints"]) + tightened
    emit("constraint_based", [primary],
         {"kind": "resource_bound_tightened",
          "constraints_added": len(tightened)}, r,
         [{"slot": "works_under_tight_bound",
           "confidence": 0.4}],
         {"check": "feasible with the tightened bound in "
                   "simulation, then in a bounded trial"})
    # 5 inversion: reverse relation direction + effect sign
    r = mapped(primary)
    r["relations"] = [{"a": x["b"], "rel": x["rel"],
                       "b": x["a"]}
                      for x in r["relations"]]
    for act in r["actions"]:
        for eff in act["effects"]:
            if eff["op"] == "add":
                eff["op"] = "sub"
            elif eff["op"] == "sub":
                eff["op"] = "add"
    emit("inversion", [primary],
         {"kind": "direction_and_effect_sign_reversed"}, r,
         [{"slot": "reversed_direction_viable",
           "confidence": 0.35}],
         {"check": "inverted mechanism reaches the outcome "
                   "bound in simulation"})
    # 6 abstraction + reinstantiation: roles, then target
    abstract_roles = []
    for i, e in enumerate(primary["entities"][:4]):
        abstract_roles.append({"role": f"role_{i}",
                               "source_entity": e})
    r = mapped(primary)
    emit("abstraction_reinstantiation", [primary],
         {"kind": "abstract_roles_reinstantiated",
          "abstract_roles": abstract_roles}, r,
         [{"slot": "abstraction_preserves_mechanism",
           "confidence": 0.4}],
         {"check": "role-mapped actions keep their "
                   "precondition/effect pattern"})
    # 7 emergent combination: merge two mechanisms; the
    # interaction is a coupling precondition from one's
    # effect property onto the other's first action
    r1, r2 = mapped(primary), mapped(secondary)
    merged_actions = r1["actions"] + [
        a for a in r2["actions"]
        if a["id"] not in {x["id"] for x in r1["actions"]}]
    coupling = None
    if r1["actions"] and r2["actions"] \
            and r1["actions"][0]["effects"]:
        eff = r1["actions"][0]["effects"][0]
        coupling = {"entity": eff["entity"],
                    "property": eff["property"],
                    "op": ">=", "value": 0}
        merged_actions[-1] = dict(merged_actions[-1])
        merged_actions[-1]["preconditions"] = list(
            merged_actions[-1]["preconditions"]) + [coupling]
    emit("emergent_combination", [primary, secondary],
         {"kind": "mechanisms_merged_with_coupling",
          "coupling": coupling},
         {"entities": target_entities[:],
          "relations": r1["relations"] + r2["relations"],
          "actions": merged_actions,
          "constraints": r1["constraints"]
          + r2["constraints"],
          "_mapping": {**r1["_mapping"], **r2["_mapping"]}},
         [{"slot": "interaction_creates_capability",
           "confidence": 0.35}],
         {"check": "combined mechanism feasible where "
                   "either alone is not"})
    # 8 mechanism replacement: keep outcome/constraints,
    # swap the action set for the secondary's
    r = mapped(secondary)
    r["constraints"] = list(primary["constraints"]) \
        + r["constraints"]
    emit("mechanism_replacement", [primary, secondary],
         {"kind": "outcome_kept_action_set_replaced"}, r,
         [{"slot": "replacement_reaches_same_outcome",
           "confidence": 0.4}],
         {"check": "replacement meets the original outcome "
                   "bound at equal or lower cost"})
    records.sort(key=lambda x: -x["rank_score"])
    return records


# ---- Stage 12: parallel hypotheses -------------------------------
# Competing structured claims with evidence-linked confidence.
# Updates are Bayesian-odds with a likelihood ratio; supporting
# one hypothesis in a competing group moves its rivals the
# other way. The same evidence id never counts twice, and
# simulated evidence is recorded but never moves confidence
# (simulated is not real learning).

def _hypothesis(claim, group, confidence, support=(),
                contradict=(), investigation=None, cost=1.0):
    p = max(0.02, min(0.98, float(confidence)))
    eig = round(4.0 * p * (1.0 - p)
                * float((investigation or {}).get(
                    "impact") or 0.6), 4)
    return {
        "hypothesis_id": _wid(
            "hyp", group,
            _json.dumps(claim, sort_keys=True, default=str)),
        "claim": claim, "group": group,
        "supporting_evidence_ids": list(support),
        "contradicting_evidence_ids": list(contradict),
        "confidence": round(p, 4),
        "required_investigation": investigation or {},
        "expected_information_gain": eig,
        "investigation_cost": float(cost),
        "status": "open", "history": [],
        "simulated": False}


def generate_hypotheses(gaps=(), candidates=(),
                        sim_failures=(), max_hypotheses=8):
    out = []
    # competing explanations per gap: mechanism holds vs a
    # named unknown is load-bearing
    for gap in list(gaps or [])[:3]:
        entities = list(gap.get("entities") or [])[:6]
        unknowns = [u.get("slot") for u in
                    gap.get("unknowns") or []
                    if isinstance(u, dict)]
        group = f"gap:{gap.get('signature') or entities}"
        unc = float((gap.get("components") or {}).get(
            "uncertainty") or 0.6)
        out.append(_hypothesis(
            {"kind": "mechanism_explains", "entities": entities,
             "gap_type": gap.get("gap_type")},
            group, 1.0 - unc * 0.7,
            support=gap.get("support_ids") or [],
            investigation={
                "kind": "research_dispatch",
                "gap_signature": gap.get("signature"),
                "unknown_slots": unknowns, "impact": 0.8},
            cost=float((gap.get("components") or {}).get(
                "cost") or 1.0)))
        out.append(_hypothesis(
            {"kind": "unknown_load_bearing",
             "entities": entities,
             "unknown_slots": unknowns},
            group, unc * 0.7,
            investigation={
                "kind": "research_dispatch",
                "gap_signature": gap.get("signature"),
                "unknown_slots": unknowns, "impact": 0.8},
            cost=float((gap.get("components") or {}).get(
                "cost") or 1.0)))
    # candidate disagreement: top moves compete
    cands = list(candidates or [])
    if len(cands) >= 2:
        group = "candidate_winner"
        for cand in cands[:3]:
            out.append(_hypothesis(
                {"kind": "candidate_best",
                 "candidate_id": cand.get("candidate_id"),
                 "move": cand.get("move"),
                 "entities": cand.get("entities")},
                group, 0.4,
                support=cand.get("source_memory_ids") or [],
                investigation={
                    "kind": "experiment_dispatch",
                    "candidate_id":
                        cand.get("candidate_id"),
                    "impact": 0.7}, cost=2.0))
    # simulation failures: resource shortfall vs demand excess
    kinds = {f.get("kind") for f in sim_failures or []}
    if kinds:
        group = "simulation_failure_cause"
        out.append(_hypothesis(
            {"kind": "resource_shortfall",
             "failure_kinds": sorted(kinds)},
            group, 0.5,
            investigation={"kind": "counterfactual",
                           "flip": "resource_scale",
                           "impact": 0.6}, cost=0.5))
        out.append(_hypothesis(
            {"kind": "demand_excess",
             "failure_kinds": sorted(kinds)},
            group, 0.5,
            investigation={"kind": "counterfactual",
                           "flip": "assumption_false",
                           "impact": 0.6}, cost=0.5))
    # dedup + rank by EIG/cost: hypotheses steer which
    # investigation is worth dispatching first
    seen, uniq = set(), []
    for h in out:
        if h["hypothesis_id"] not in seen:
            seen.add(h["hypothesis_id"])
            uniq.append(h)
    uniq.sort(key=lambda h: -h["expected_information_gain"]
              / max(0.1, h["investigation_cost"]))
    return uniq[:max_hypotheses]


def update_hypotheses(hypotheses, evidence_id,
                      supports=(), contradicts=(),
                      strength=0.7, simulated=False):
    """Evidence arrives (dispatch report-back). Returns new
    records; originals untouched. Opposite-direction update
    inside a competing group; repeat evidence is a no-op;
    simulated evidence is logged, confidence unmoved."""
    strength = max(0.05, min(0.95, float(strength)))
    lr = strength / (1.0 - strength)  # likelihood ratio >1
    out = []
    support_set, contra_set = set(supports), set(contradicts)
    groups_touched = {h["group"] for h in hypotheses
                      if h["hypothesis_id"] in support_set
                      or h["hypothesis_id"] in contra_set}
    for h in hypotheses:
        h = _copy.deepcopy(h)
        hid = h["hypothesis_id"]
        already = evidence_id in (
            h["supporting_evidence_ids"]
            + h["contradicting_evidence_ids"]
            + [e.get("evidence_id") for e in h["history"]])
        if already:
            h["history"].append({
                "evidence_id": evidence_id,
                "effect": "repeat_not_counted"})
            out.append(h)
            continue
        if simulated:
            h["history"].append({
                "evidence_id": evidence_id,
                "effect": "simulated_not_counted",
                "simulated": True})
            out.append(h)
            continue
        factor = None
        if hid in support_set:
            factor = lr
            h["supporting_evidence_ids"].append(evidence_id)
        elif hid in contra_set:
            factor = 1.0 / lr
            h["contradicting_evidence_ids"].append(evidence_id)
        elif h["group"] in groups_touched \
                and h["status"] == "open":
            # competing rival: evidence for a rival is
            # evidence against this one, at half strength
            factor = 1.0 / (lr ** 0.5)
        if factor is not None:
            p = h["confidence"]
            odds = p / max(1e-9, 1.0 - p) * factor
            new_p = round(odds / (1.0 + odds), 4)
            h["history"].append({
                "evidence_id": evidence_id,
                "effect": "supported" if factor > 1
                else "contradicted",
                "confidence_before": p,
                "confidence_after": new_p,
                "simulated": False})
            h["confidence"] = new_p
            p_now = new_p
            eig = 4.0 * p_now * (1.0 - p_now)
            h["expected_information_gain"] = round(
                eig * float((h.get("required_investigation")
                             or {}).get("impact") or 0.6), 4)
            if p_now < 0.05:
                h["status"] = "pruned"
                h["prune_reason"] = \
                    "confidence_below_floor_after_evidence"
            elif p_now > 0.95:
                h["status"] = "supported"
        out.append(h)
    return out


# ---- Stage 13: attention + working-memory workspace --------------
# Attention signals are explicit and weighted; feelings steer
# the weights (curiosity deficit raises novelty/EIG, caution
# raises importance) -- modulation, never a verdict by itself.
# Switching needs a challenger to beat the incumbent by a
# factor, and a distraction guard caps switch rate.

_ATTENTION_WEIGHTS = {
    "goal_relevance": 0.24, "novelty": 0.12,
    "importance": 0.18, "uncertainty": 0.14,
    "expected_information_gain": 0.16, "impact": 0.10,
    "time_sensitivity": 0.06}


def attention_score(item, feelings=None):
    weights = dict(_ATTENTION_WEIGHTS)
    deficits = (feelings or {}).get("deficits") or {}
    curiosity = float(deficits.get("curiosity") or 0.0)
    caution = max(float(deficits.get("safety") or 0.0),
                  float(deficits.get("rest") or 0.0))
    weights["novelty"] += 0.5 * curiosity
    weights["expected_information_gain"] += 0.5 * curiosity
    weights["importance"] += 0.5 * caution
    total_w = sum(weights.values())
    signals = {}
    score = 0.0
    for key, w in weights.items():
        v = max(0.0, min(1.0, float(item.get(key) or 0.0)))
        signals[key] = v
        score += w * v
    score = score / total_w
    cost = max(0.1, float(item.get("cost") or 1.0))
    return {"item_id": item.get("item_id"),
            "signals": signals,
            "score": round(score, 4),
            "score_per_cost": round(score / cost, 4),
            "cost": cost}


def decide_attention(items, current_focus_id=None,
                     feelings=None, recent_switches=0,
                     switch_factor=1.5):
    scored = []
    for item in items or []:
        row = attention_score(item, feelings)
        s = row["score"]
        if s >= 0.55 and row["signals"][
                "expected_information_gain"] >= 0.3:
            decision = "investigate"
        elif s >= 0.45:
            decision = "attend"
        elif row["signals"]["importance"] >= 0.6:
            decision = "remember"
        elif s >= 0.25:
            decision = "revisit"
        else:
            decision = "ignore"
        row["decision"] = decision
        scored.append(row)
    scored.sort(key=lambda r: -r["score_per_cost"])
    focus = next((r for r in scored
                  if r["item_id"] == current_focus_id), None)
    challenger = scored[0] if scored else None
    switched, switch_reason = False, "no_challenger"
    if challenger and focus \
            and challenger["item_id"] != current_focus_id:
        if recent_switches >= 3:
            switch_reason = "distraction_guard"
        elif challenger["score"] > focus["score"] \
                * switch_factor + 0.05:
            switched = True
            switch_reason = "challenger_clearly_better"
        else:
            switch_reason = "incumbent_held"
    elif challenger and not focus:
        switched = True
        switch_reason = "no_incumbent"
    return {"ranked": scored,
            "focus_item_id": (challenger["item_id"]
                              if switched and challenger
                              else current_focus_id),
            "switched": switched,
            "switch_reason": switch_reason,
            "investigate_first": next(
                (r["item_id"] for r in scored
                 if r["decision"] == "investigate"), None)}


def compress_workspace(workspace, max_items=12):
    """Bounded problem workspace. Compression preserves
    decision-changing fields -- objective, model id,
    assumptions, contradictions, unresolved hypotheses,
    open questions, next action -- and demotes resolved
    branches / traces / evidence to references."""
    ws = workspace or {}
    hyps = ws.get("hypotheses") or []
    open_hyps = [h for h in hyps
                 if h.get("status") == "open"][:6]
    resolved_refs = [h.get("hypothesis_id") for h in hyps
                     if h.get("status") != "open"][:12]
    compressed = {
        "workspace_id": ws.get("workspace_id"),
        "objective": str(ws.get("objective") or "")[:300],
        "model_id": ws.get("model_id"),
        "hypotheses": [{
            "hypothesis_id": h.get("hypothesis_id"),
            "claim": h.get("claim"),
            "confidence": h.get("confidence"),
            "status": h.get("status"),
            "expected_information_gain":
                h.get("expected_information_gain")}
            for h in open_hyps],
        "resolved_hypothesis_refs": resolved_refs,
        "simulation_trace_refs": list(
            ws.get("simulation_trace_refs") or [])[:8],
        "evidence_ids": list(ws.get("evidence_ids")
                             or [])[:max_items],
        "assumptions": list(ws.get("assumptions")
                            or [])[:12],
        "contradictions": list(ws.get("contradictions")
                               or [])[:8],
        "open_questions": list(ws.get("open_questions")
                               or [])[:8],
        "candidates": [{
            "candidate_id": c.get("candidate_id"),
            "move": c.get("move")}
            for c in (ws.get("candidates") or [])[:6]],
        "next_action": ws.get("next_action"),
        "compressed": True,
        "dropped": {
            "resolved_hypotheses_demoted":
                len(resolved_refs),
            "evidence_truncated": max(
                0, len(ws.get("evidence_ids") or [])
                - max_items)}}
    return compressed


# ---- Stage 14: prediction records + calibration ------------------
# A prediction is a falsifiable statement over a model
# property, committed before the outcome. Scoring is Brier
# (proper scoring rule, brief Tier A formal); a miss names
# candidate missing variables / wrong assumptions instead of
# silently raising confidence on repetition.

def make_prediction(model_id, entity, prop, op, value,
                    confidence, evidence_ids=(),
                    assumptions=(), unknowns=(),
                    source="simulation"):
    conf = max(0.02, min(0.98, float(confidence)))
    statement = {"entity": _slug(entity),
                 "property": _slug(prop), "op": op,
                 "value": value}
    return {
        "prediction_id": _wid(
            "pred", model_id,
            _json.dumps(statement, sort_keys=True,
                        default=str), conf, source),
        "model_id": model_id, "statement": statement,
        "evidence_ids": list(evidence_ids),
        "assumptions": list(assumptions),
        "unknowns": list(unknowns),
        "confidence": round(conf, 4),
        "falsification_condition": {
            "entity": statement["entity"],
            "property": statement["property"],
            "op": {"<": ">=", "<=": ">", ">": "<=",
                   ">=": "<", "==": "!=", "!=": "=="}[op],
            "value": value},
        "actual_outcome": None, "score": None,
        "status": "open", "source": source,
        "simulated": source == "simulation"}


def score_prediction(prediction, actual_value,
                     simulated=False):
    """Score against a reported actual. A simulated actual
    never scores a prediction as real calibration data."""
    pred = _copy.deepcopy(prediction)
    if simulated:
        pred["history_note"] = \
            "simulated_outcome_not_scored"
        return pred
    stmt = pred["statement"]
    chk = _check(stmt, {f"{stmt['entity']}."
                         f"{stmt['property']}":
                         actual_value})
    outcome = 1.0 if chk["met"] else 0.0
    brier = round((pred["confidence"] - outcome) ** 2, 4)
    pred["actual_outcome"] = actual_value
    pred["status"] = "scored"
    pred["score"] = {"brier": brier,
                     "correct": bool(chk["met"]),
                     "outcome": outcome}
    if not chk["met"]:
        pred["miss_analysis"] = {
            "missing_variables": [
                u.get("slot") if isinstance(u, dict) else u
                for u in pred.get("unknowns") or []],
            "possibly_wrong_assumptions": [
                a.get("slot") if isinstance(a, dict) else a
                for a in pred.get("assumptions") or []],
            "unmodelled_dependency_check":
                "counterfactual_flip_each_assumption"}
    return pred


def prediction_calibration(predictions):
    scored = [p for p in predictions or []
              if p.get("status") == "scored"
              and p.get("score")]
    if not scored:
        return {"n": 0, "brier": None,
                "mean_confidence": None,
                "hit_rate": None, "bins": []}
    bins = []
    for lo in (0.0, 0.25, 0.5, 0.75):
        rows = [p for p in scored
                if lo <= p["confidence"] < lo + 0.25
                or (lo == 0.75
                    and p["confidence"] >= 0.75)]
        if rows:
            bins.append({
                "bin": [lo, lo + 0.25], "n": len(rows),
                "mean_confidence": round(sum(
                    p["confidence"] for p in rows)
                    / len(rows), 4),
                "hit_rate": round(sum(
                    p["score"]["outcome"] for p in rows)
                    / len(rows), 4)})
    return {
        "n": len(scored),
        "brier": round(sum(p["score"]["brier"]
                           for p in scored)
                       / len(scored), 4),
        "mean_confidence": round(sum(
            p["confidence"] for p in scored)
            / len(scored), 4),
        "hit_rate": round(sum(p["score"]["outcome"]
                              for p in scored)
                          / len(scored), 4),
        "bins": bins}


# ---- Stage 15 helpers: process evaluation + consolidation --------
# Process evaluation is computed from the loop's own records
# (scorecards, traces, stopping reason), not narrated. Its
# strategy bias is bounded to the existing method-bias scale
# (+-0.12 here, inside mind.method_bias bounds) and never
# rewrites core rules. Consolidation re-evaluates open
# hypotheses / stale predictions into research questions;
# bounded, interruptible by deadline, no ambient collection.

def evaluate_process(loop):
    loop = loop or {}
    evaluation = loop.get("evaluation") or {}
    cards = evaluation.get("scorecards") or []
    rejected = []
    for card in cards:
        if card.get("candidate_id") == evaluation.get(
                "winner"):
            continue
        reasons = []
        if card.get("veto"):
            reasons.append(card.get("veto_reason")
                           or "vetoed")
        sim = card.get("simulation") or {}
        if sim and sim.get("robustness") is not None \
                and sim["robustness"] < 0.5:
            reasons.append("simulated_robustness_low")
        if not reasons:
            reasons.append("lower_overall_score")
        rejected.append({
            "candidate_id": card.get("candidate_id"),
            "move": card.get("move"), "reasons": reasons,
            "overall": card.get("overall")})
    sim_block = loop.get("simulation") or {}
    unsupported = []
    for cand in loop.get("candidates") or []:
        for a in cand.get("assumptions") or []:
            if float(a.get("confidence") or 0) < 0.45:
                unsupported.append({
                    "candidate_id":
                        cand.get("candidate_id"),
                    "slot": a.get("slot")})
    failure_kinds = (sim_block.get("comparison") or {}).get(
        "failure_kinds") or []
    repeated = [k for k in failure_kinds
                if k in ("precondition_unmet",
                         "constraint_violated")]
    calibration = loop.get("prediction_calibration") or {}
    # bounded strategy bias: simulated failure pushes future
    # ranking toward simulation-checked candidates; it is a
    # number inside existing bounds, not a rule rewrite
    bias = {}
    if failure_kinds:
        bias["simulation_checked"] = 0.08
        bias["template_only"] = -0.08
    if rejected and all(
            "simulated_robustness_low" in r["reasons"]
            for r in rejected):
        bias["simulation_checked"] = 0.12
    return {
        "candidates_considered": len(cards),
        "winner": evaluation.get("winner"),
        "rejected": rejected[:6],
        "stopping_reason": (loop.get("discovery") or {})
        .get("stop_reason") or (
            "partial_budget" if loop.get("partial")
            else "plan_complete"),
        "unsupported_assumptions": unsupported[:8],
        "repeated_failure_kinds": repeated,
        "calibration_state": {
            "n": calibration.get("n", 0),
            "brier": calibration.get("brier")},
        "strategy_bias": bias,
        "bias_bounds": [-0.12, 0.12],
        "core_rules_rewritten": False}


def consolidation_pass(hypotheses=(), predictions=(),
                       now=None, stale_after_s=86400,
                       deadline=None, limit=20):
    """Re-evaluate open hypotheses + stale predictions.
    Emits research questions (gap-shaped records) for the
    gap queue. Bounded by limit/deadline; interruptible --
    a deadline hit returns what was done with partial=True."""
    import time as _time
    now = float(now if now is not None else _time.time())
    questions, partial = [], False
    for h in list(hypotheses or [])[:limit]:
        if deadline is not None \
                and _time.monotonic() > deadline:
            partial = True
            break
        if h.get("status") != "open":
            continue
        if h.get("confidence", 0.5) < 0.15:
            questions.append({
                "kind": "prune_or_test_hypothesis",
                "hypothesis_id": h.get("hypothesis_id"),
                "claim": h.get("claim"),
                "reason": "open_but_low_confidence"})
        elif h.get("expected_information_gain", 0) >= 0.3:
            questions.append({
                "kind": "investigate_hypothesis",
                "hypothesis_id": h.get("hypothesis_id"),
                "claim": h.get("claim"),
                "expected_information_gain":
                    h.get("expected_information_gain"),
                "required_investigation":
                    h.get("required_investigation")})
    stale = []
    for p in list(predictions or [])[:limit]:
        if deadline is not None \
                and _time.monotonic() > deadline:
            partial = True
            break
        if p.get("status") == "open" and p.get(
                "created_ts") is not None and now - float(
                p["created_ts"]) > stale_after_s:
            stale.append(p.get("prediction_id"))
            questions.append({
                "kind": "score_stale_prediction",
                "prediction_id": p.get("prediction_id"),
                "statement": p.get("statement")})
    return {"research_questions": questions[:limit],
            "stale_prediction_ids": stale,
            "partial": partial,
            "ambient_collection": False,
            "simulated": False}
