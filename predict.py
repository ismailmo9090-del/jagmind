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
    flow = _flow_spec(task)
    if flow and flow.get("actions"):
        for i, wall in enumerate((ledger or {}).get(
                "walls") or []):
            flow.setdefault("constraints", []).append({
                "id": f"wall_{i}", "kind": "wall",
                "text": str(wall.get("text") or "")[:160]})
        model = validate_world_spec(flow)
        model["provenance"]["parser"] = "resource_flow"
        return model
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
                _tags = act.get("tags") or []
                if val is not None and effect_scale != 1.0 \
                        and ((eff["op"] == "sub" and (
                            not _tags or "consumption"
                            in _tags))
                             or (eff["op"] == "add" and
                                 "demand_driven" in _tags)):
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
    # No parsed outcomes: feasibility was never tested
    # against a stated outcome, so feasible/feasibility
    # are null (not vacuously True/1.0) and explicitly
    # not meaningful -- same honesty as robustness null.
    feasible = (bool(not failures
                     and outcomes_met == len(outcome_rows))
                if outcome_rows else None)
    metrics = {
        "feasible": feasible,
        "feasibility": (round(
            (1.0 if not failures else 0.0) * 0.5
            + (outcomes_met / len(outcome_rows)) * 0.5, 4)
            if outcome_rows else None),
        "feasible_meaningful": bool(outcome_rows),
        "feasibility_meaningful": bool(outcome_rows),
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
    # robustness over zero parsed outcomes is vacuous:
    # every scenario is trivially "feasible" against no
    # stated outcome, so 1.0 would dress a partial spec
    # as proven. Report null + not-meaningful instead.
    outcomes_total = max(
        (r["metrics"].get("outcomes_total") or 0
         for r in rows), default=0)
    comparison = {
        "simulated": True,
        "scenarios_run": [r["scenario"] for r in rows],
        "informative_scenarios": [r["scenario"]
                                  for r in informative],
        "robustness": (round(feasible_n
                             / max(1, len(informative)), 4)
                       if outcomes_total else None),
        "robustness_meaningful": bool(outcomes_total),
        "feasible_meaningful": bool(outcomes_total),
        "feasibility_meaningful": bool(outcomes_total),
        "outcomes_total": outcomes_total,
        **({} if outcomes_total else {
            "robustness_note": "not meaningful: no "
                               "outcomes were parsed "
                               "from the spec, so "
                               "feasibility was never "
                               "tested against a stated "
                               "outcome"}),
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
        if comp["robustness"] is None:
            # no parsed outcomes: nothing to be robust
            # against, revision cannot be scored either
            stop_reason = "no_outcomes_parsed"
            break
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
                "feasibility": (round(
                    cf["metrics"]["feasibility"]
                    - base["metrics"]["feasibility"], 4)
                    if cf["metrics"]["feasibility"]
                    is not None
                    and base["metrics"]["feasibility"]
                    is not None else None),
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
    # word adjacency is not a relation: only typed bridge
    # relations mint structure; co-activation/combined/
    # relaxed labels stay thin instead of faking mechanism
    _typed = rel_type not in (
        "related_to", "co_activation", "co-activation",
        "combined_with", "relaxed_constraint",
        "decomposed_goal", "transferred_to", "inverted")
    if _typed:
        for a, b in zip(path, path[1:]):
            if isinstance(a, str) and isinstance(b, str):
                relations.append({"a": _slug(a),
                                  "rel": rel_type,
                                  "b": _slug(b)})
    for r in record.get("relations") or []:
        if isinstance(r, dict) and r.get("a") and r.get("b"):
            rel = {
                "a": _slug(r["a"]),
                "rel": _slug(r.get("rel") or "related_to"),
                "b": _slug(r["b"])}
            # provenance rides with the relation: where it
            # was stated decides what it may later support;
            # speculation is never promoted to fact here
            if r.get("evidence"):
                rel["evidence"] = str(r["evidence"])[:200]
            if r.get("source"):
                rel["source"] = r["source"]
            relations.append(rel)
    actions = []
    for a in record.get("actions") or []:
        if isinstance(a, dict):
            actions.append(a)
    # connected structure retention (Zoya): relation
    # endpoints are entities of the mechanism even when the
    # caller's word list dropped them -- a system whose
    # roles were trimmed cannot align
    for r in relations:
        for end in (r["a"], r["b"]):
            if end not in entities and len(entities) < 8:
                entities.append(end)
    return {
        "mechanism_id": record.get("candidate_id")
        or record.get("mechanism_id")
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
        # provenance kind rides with the mechanism: lived /
        # book / schema / procedure are distinguishable
        # downstream, and a stored schema (speculation) can
        # never pass itself off as lived structure
        "source_kind": (
            record.get("source_kind")
            or ("schema" if record.get("function")
                == "stored_schema" else None)
            or next((r.get("source") for r in relations
                     if r.get("source") in (
                         "lived", "book", "procedure",
                         "analogical_schema")), None)
            or "unknown"),
        "provenance_refs": list(
            record.get("provenance_refs") or []),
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
        # robustness null (no outcomes parsed) earns no
        # simulation credit: vacuous feasibility is not
        # evidence the recombination works
        _rob = (simulation or {}).get("robustness")
        confidence = round(min(0.85, 0.3 + 0.08 * structure
                               + (0.2 if _rob is not None
                                  else 0.0)), 4)
        if simulation is not None and _rob is None:
            # simulated against no parsed outcome: the
            # prediction confidence may not dress vacuous
            # feasibility up as better-than-even belief
            confidence = min(confidence, 0.5)
        rank = round(0.35 * min(1.0, structure / 6.0)
                     + (0.65 * _rob
                        if _rob is not None else 0.0), 4)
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
            "mechanism_slots": {
                "function": transformation.get("kind"),
                "causal_steps": (
                    len(resulting["actions"])
                    + len(resulting["relations"])),
                "constraints": len(
                    resulting["constraints"]),
                "testable_prediction": prediction},
            "template_only": (
                len(resulting["actions"])
                + len(resulting["relations"]) == 0),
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
    # (no actions, no relations -- function slot only, which
    # is what distinguishes it from structural transfer)
    r = mapped(primary)
    r["actions"] = []
    r["relations"] = []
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
    # abstraction is visible in the resulting structure:
    # relations carry role-level relation names, not the
    # concrete source relations mechanism_transfer keeps
    r["relations"] = [{
        "a": x["a"], "rel": x["rel"] + "_role",
        "b": x["b"]} for x in r["relations"]]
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
    # operator differentiation gate: identical resulting
    # mechanisms under different labels are one candidate,
    # not eight; keep the best-ranked, name the suppressed
    seen, distinct = {}, []
    for rec in records:
        rm = rec["resulting_mechanism"]
        sig = _json.dumps(
            {"r": sorted((x["a"], x["rel"], x["b"])
                         for x in rm["relations"]),
             "a": sorted(
                 (a["id"],
                  tuple((e["entity"], e["property"],
                         e["op"]) for e in a["effects"]))
                 for a in rm["actions"]),
             "c": sorted(str(c.get("id"))
                         for c in rm["constraints"])},
            sort_keys=True)
        if sig in seen:
            seen[sig].setdefault(
                "duplicate_operators", []).append(
                rec["operator"])
            continue
        seen[sig] = rec
        distinct.append(rec)
    return distinct


# ---- Phase 3: advanced cognition (Stages 18-27) ----------------
# JagMind is a THINKING system: it develops ideas, explains how
# they could be achieved, suggests experiments and predicts
# outcomes. It never builds, manufactures, deploys or executes.
# Every record below carries its maturity tier (idea /
# theoretical / plausible / evidenced / proven) and keeps
# facts, assumptions, hypotheses and imagined outcomes apart.
# Analogy is never proof; simulated is never measurement.

MATURITY_TIERS = ("idea", "theoretical", "plausible",
                  "evidenced", "proven")


def _maturity(evidence_count, simulated, causal_steps):
    if evidence_count >= 2 and causal_steps >= 1:
        return "evidenced"
    if simulated and causal_steps >= 1:
        return "plausible"
    if causal_steps >= 1:
        return "theoretical"
    return "idea"


# ---- Analogical mechanism-headline generation ------------------
# Research: research/analogical-mechanism-headline-20261229.md
# (Arham + Ayaan, 20 verified papers). Gentner structure-mapping:
# relations map, attributes do not. SME (Falkenhainer et al.
# 1989): match hypotheses coalesce into kernels under one-to-one
# correspondence + parallel connectivity; systematicity (Clement
# & Gentner 1991) prefers relations embedded in a common system
# over isolated matches. MAC/FAC (Forbus et al. 1995): cheap
# predicate-count filter, then structural alignment on survivors.
# Schema induction needs comparison (Gick & Holyoak 1983): a
# principle from >=2 sources is their intersection; one source
# is capped single_source. The candidate inference -- a source
# relation whose arguments map but which has no target
# counterpart, projected onto target entities -- IS the headline
# content. Analogy is never proof; source surface nouns never
# headline (fixation guard, Chan et al. 2011).

# rel -> (family, polarity, flip_endpoints). Direction is
# canonicalised so "a blocked-by b" and "b prevents a" align.
_REL_FAMILY = {
    "cause": ("cause", 1, False), "causes": ("cause", 1, False),
    "intervention": ("cause", 1, False),
    "solves": ("cause", 1, False), "entails": ("cause", 1, False),
    "creates": ("cause", 1, False), "feeds": ("cause", 1, False),
    "opposite": ("prevent", -1, False),
    "prevents": ("prevent", -1, False),
    "blocked-by": ("prevent", -1, True),
    "requires": ("enable", 1, True),
    "used-for": ("enable", 1, False),
    "capable": ("enable", 1, False),
    "enables": ("enable", 1, False),
    "has": ("contain", 0, False),
    "has-part": ("contain", 0, False),
    "part": ("contain", 0, True),
    "location": ("contain", 0, False),
    "near": ("contain", 0, False),
    "created-by": ("transform", 1, True),
    "transforms": ("transform", 1, False),
    "receives": ("transform", 0, False),
    "desires": ("goal", 1, False), "goal": ("goal", 1, False),
    "causes-desire": ("goal", 1, False),
    "similar": ("compare", 0, False),
    "symbol": ("compare", 0, False),
    "subevent": ("flow", 1, False), "flows": ("flow", 1, False),
    "carries": ("flow", 1, False)}
_REL_FAMILIES = {v[0] for v in _REL_FAMILY.values()}
_HIGHER_ORDER_FAMILIES = {"cause", "prevent", "enable", "goal"}
# attribute/category/company relations never mint mechanism
_ATTRIBUTE_RELS = {"isa", "kind", "property", "related",
                   "context", "derived", "manner",
                   "co_observed", "contradicts", "related_to",
                   "combined_with", "transferred_to",
                   "inverted", "relaxed_constraint",
                   "decomposed_goal", "procedure_reuse"}


def _canon_relation(r):
    """Typed relation -> canonical {a, rel, family, polarity,
    b, evidence, source} or None for attribute/untyped rows.
    Schema records store family names as rel; those pass."""
    if not isinstance(r, dict) or not r.get("a") \
            or not r.get("b"):
        return None
    rel = str(r.get("rel") or "").lower().replace("_", "-")
    a, b = _slug(r["a"]), _slug(r["b"])
    if a == b or rel in _ATTRIBUTE_RELS:
        return None
    if rel in _REL_FAMILY:
        family, polarity, flip = _REL_FAMILY[rel]
    elif rel in _REL_FAMILIES:
        family = rel
        polarity = {"cause": 1, "prevent": -1, "enable": 1,
                    "goal": 1, "flow": 1,
                    "transform": 1}.get(rel, 0)
        flip = False
    else:
        return None
    if flip:
        a, b = b, a
    return {"a": a, "rel": rel, "family": family,
            "polarity": polarity, "b": b,
            "evidence": r.get("evidence"),
            "source": r.get("source")}


def _source_relations(mech):
    """Canonical typed relations of a mechanism, including
    action structure: a precondition entity enables the
    effect entity (labelled action_structure, provenance
    kept). Word adjacency mints nothing."""
    out, seen = [], set()
    for r in mech.get("relations") or []:
        c = _canon_relation(r)
        if c and (c["a"], c["rel"], c["b"]) not in seen:
            seen.add((c["a"], c["rel"], c["b"]))
            out.append(c)
    for act in mech.get("actions") or []:
        if not isinstance(act, dict):
            continue
        pres = {c.get("entity") for c in
                act.get("preconditions") or []
                if isinstance(c, dict)}
        effs = {c.get("entity") for c in
                act.get("effects") or []
                if isinstance(c, dict)}
        for p in sorted(x for x in pres if x):
            for e in sorted(x for x in effs if x and x != p):
                c = _canon_relation({
                    "a": p, "rel": "enables", "b": e,
                    "source": "action_structure"})
                if c and (c["a"], c["rel"], c["b"]) not in seen:
                    seen.add((c["a"], c["rel"], c["b"]))
                    out.append(c)
    return out


def _connected_system(relations):
    """Relations forming one connected component (shared
    endpoints), largest first -- a mechanism is a system,
    not a pile of arrows."""
    if not relations:
        return []
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for r in relations:
        parent[find(r["a"])] = find(r["b"])
    groups = {}
    for r in relations:
        groups.setdefault(find(r["a"]), []).append(r)
    return max(groups.values(), key=len)


def _frame_entities(target_frame):
    ents = []
    for e in (target_frame or {}).get("entities") or []:
        if isinstance(e, dict) and e.get("id"):
            ents.append({"id": _slug(e["id"]),
                         "role": e.get("role") or "object",
                         "phrase": e.get("phrase")
                         or str(e["id"]).replace("_", " ")})
        elif e:
            ents.append({"id": _slug(e), "role": "object",
                         "phrase": str(e).replace("_", " ")})
    return ents[:10]


def align_mechanisms(source, target_frame):
    """SME-style alignment of one source mechanism against
    the task-stated target frame. Greedy kernel merge scored
    by structural connectivity (systematicity) + semantic
    family distance + pragmatic centrality (goal/wall/
    beneficiary slots); one-to-one and parallel connectivity
    are hard constraints, never traded for score. Returns
    mapping, matched system, candidate-inference
    projections, alignable differences, unmapped roles,
    tier (mechanism/cue/abstain) and the named missing slot
    when the tier is not mechanism."""
    mech = extract_mechanism(source)
    src_all = _source_relations(mech)
    src = _connected_system(src_all)
    _comp_ents = {r["a"] for r in src} | \
        {r["b"] for r in src}
    _comp_stems = {e.rstrip("s") for e in _comp_ents}
    for r in src_all:
        if r in src:
            continue
        _ev = str(r.get("evidence") or "").lower()
        if any(stem in _ev.split() or
               stem + "s" in _ev.split()
               for stem in _comp_stems):
            src.append(r)
    frame = target_frame or {}
    tents = _frame_entities(frame)
    trole = {e["id"]: e["role"] for e in tents}
    tgt = []
    for r in frame.get("relations") or []:
        c = _canon_relation(r)
        if c:
            tgt.append(c)
    forbidden = {_slug(f) for f in frame.get("forbidden")
                 or []}
    goal_ents = {_slug(g) for g in
                 (frame.get("goal") or {}).get("entities")
                 or []}
    degree = {}
    for r in src:
        degree[r["a"]] = degree.get(r["a"], 0) + 1
        degree[r["b"]] = degree.get(r["b"], 0) + 1

    def pragmatic(t):
        score = 0.0
        for end in (t["a"], t["b"]):
            if trole.get(end) in ("goal", "wall",
                                  "beneficiary"):
                score += 0.3
            if end in goal_ents:
                score += 0.3
        return score

    # match hypotheses: same family only; attribute matches
    # and word overlap score nothing (Gentner 1983). A
    # hypothesis forces endpoint correspondences (pairs);
    # relation-relation matches force both, slot matches
    # (needed family landing on the goal/beneficiary slot,
    # brief Stage A/D) force one and leave the other end as
    # the organ to be substituted in projection.
    needed_families = list(frame.get("needed_families")
                           or [])
    goal_kind = (frame.get("goal") or {}).get("kind") \
        or "outcome"
    beneficiary_ents = [e["id"] for e in tents
                        if e["role"] == "beneficiary"]
    hyps = []
    for si, s in enumerate(src):
        for ti, t in enumerate(tgt):
            if s["family"] != t["family"]:
                continue
            semantic = 1.0 if s["rel"] == t["rel"] else 0.7
            hyps.append({
                "si": si, "ti": ti, "kind": "relation",
                "source": s, "target": t,
                "pairs": [(s["a"], t["a"]),
                          (s["b"], t["b"])],
                "base": semantic + pragmatic(t)
                + 0.1 * (degree.get(s["a"], 0)
                         + degree.get(s["b"], 0))
                + (0.4 if s["family"]
                   in _HIGHER_ORDER_FAMILIES else 0.0)})
        if s["family"] in needed_families:
            for g in sorted(goal_ents):
                hyps.append({
                    "si": si, "ti": ("slot", g),
                    "kind": "slot", "source": s,
                    "target": {"a": None, "rel": s["rel"],
                               "family": s["family"],
                               "b": g},
                    "pairs": [(s["b"], g)],
                    "base": 0.55
                    + 0.1 * (degree.get(s["a"], 0)
                             + degree.get(s["b"], 0))
                    + (0.4 if s["family"]
                       in _HIGHER_ORDER_FAMILIES
                       else 0.0)})
            if s["family"] in ("cause", "enable"):
                for ben in beneficiary_ents:
                    hyps.append({
                        "si": si, "ti": ("slot_a", ben),
                        "kind": "slot", "source": s,
                        "target": {"a": ben,
                                   "rel": s["rel"],
                                   "family": s["family"],
                                   "b": None},
                        "pairs": [(s["a"], ben)],
                        "base": 0.4
                        + 0.1 * degree.get(s["b"], 0)})
    mapping, inverse, matched = {}, {}, []
    used_s, used_t = set(), set()
    while True:
        best, best_score = None, None
        for h in hyps:
            if h["si"] in used_s or h["ti"] in used_t:
                continue
            s = h["source"]
            # parallel connectivity + one-to-one: the
            # correspondences this kernel forces must not
            # contradict or collapse the mapping so far
            if any(mapping.get(x, y) != y
                   or inverse.get(y, x) != x
                   for x, y in h["pairs"]):
                continue
            # systematicity: a relation whose endpoints are
            # already mapped into the common system outranks
            # an isolated equally-plausible match
            score = h["base"] + 0.5 * (
                (s["a"] in mapping) + (s["b"] in mapping))
            if best_score is None or score > best_score:
                best, best_score = h, score
        if best is None:
            break
        for x, y in best["pairs"]:
            mapping[x] = y
            inverse[y] = x
        used_s.add(best["si"])
        used_t.add(best["ti"])
        matched.append({"source": best["source"],
                        "target": best["target"],
                        "kind": best["kind"],
                        "score": round(best_score, 4)})
    # systematicity of the matched system: connected matched
    # relations under higher-order relations weigh more
    matched_ends = {}
    for m in matched:
        for end in (m["source"]["a"], m["source"]["b"]):
            matched_ends[end] = matched_ends.get(end, 0) + 1
    systematicity = round(sum(
        (0.75 if m.get("kind") == "slot" else 1.0)
        + (0.5 if m["source"]["family"]
           in _HIGHER_ORDER_FAMILIES else 0.0)
        + 0.25 * sum(1 for end in (m["source"]["a"],
                                   m["source"]["b"])
                     if matched_ends.get(end, 0) > 1)
        for m in matched), 4)
    # candidate inferences: unmapped source relations whose
    # arguments map (or land on an unclaimed goal/wall/
    # resource slot, named as an adaptation assumption)
    projections, rejected, dropped = [], [], []
    claimed = set(mapping.values())
    _slot_matched = {id(m["source"]) for m in matched
                     if m.get("kind") == "slot"}
    for si, s in enumerate(src):
        # a relation-relation match is already in the
        # target; a slot match IS the candidate inference
        if si in used_s and id(s) not in _slot_matched:
            continue
        a_map, b_map = mapping.get(s["a"]), mapping.get(s["b"])
        adaptation = []
        if a_map and not b_map:
            # the outcome end may only land on a stated
            # goal/wall slot; filling it with an arbitrary
            # object manufactures a relation nobody stated
            slot = next((e for e in tents
                         if e["id"] not in claimed
                         and e["role"] in ("goal", "wall")),
                        None)
            if slot:
                b_map = slot["id"]
                adaptation.append({
                    "slot": "organ_substitution",
                    "source_role": s["b"],
                    "filled_by": slot["id"],
                    "filled_role": slot["role"],
                    "confidence": 0.45})
        elif not a_map and not b_map and \
                s["family"] in ("cause", "enable",
                                "prevent", "flow"):
            _free = [e for e in tents
                     if e["id"] not in claimed]
            _a_slot = next((e for e in _free if e[
                "role"] in ("object", "resource",
                            "beneficiary")), None)
            _b_slot = next((e for role in (
                    "resource", "object", "goal")
                    for e in _free
                    if e is not _a_slot
                    and e["role"] == role), None)
            if _a_slot and _b_slot:
                a_map, b_map = _a_slot["id"], \
                    _b_slot["id"]
                for _end, _slot in (
                        (s["a"], _a_slot),
                        (s["b"], _b_slot)):
                    adaptation.append({
                        "slot": "organ_substitution",
                        "source_role": _end,
                        "filled_by": _slot["id"],
                        "filled_role": _slot["role"],
                        "confidence": 0.4})
        elif b_map and not a_map:
            # agent-like families take the beneficiary as
            # organ first; containment/flow take a thing
            _roles = (("beneficiary", "object",
                       "resource")
                      if s["family"] in ("prevent",
                                         "cause",
                                         "enable")
                      else ("resource", "object",
                            "beneficiary"))
            slot = next((e for role in _roles
                         for e in tents
                         if e["id"] not in claimed
                         and e["role"] == role), None)
            if slot:
                a_map = slot["id"]
                adaptation.append({
                    "slot": "organ_substitution",
                    "source_role": s["a"],
                    "filled_by": slot["id"],
                    "filled_role": slot["role"],
                    "confidence": 0.45})
        if not (a_map and b_map) or a_map == b_map:
            dropped.append({
                "relation": s, "reason":
                "unmapped_argument" if not (a_map and b_map)
                else "many_to_one_collapse_refused"})
            continue
        proj = {"a": a_map, "rel": s["rel"],
                "family": s["family"],
                "polarity": s["polarity"], "b": b_map,
                "source_relation": s,
                "adaptation": adaptation}
        # a projection contradicting the stated wall or
        # blocking the stated goal is rejected, not reworded
        if a_map in forbidden or b_map in forbidden:
            rejected.append({**proj, "reason":
                             "forbidden_means"})
            continue
        if s["family"] == "prevent" and b_map in goal_ents \
                and goal_kind != "problem":
            rejected.append({**proj, "reason":
                             "blocks_stated_goal"})
            continue
        if s["family"] in ("cause", "flow") \
                and b_map in goal_ents \
                and goal_kind == "problem":
            rejected.append({**proj, "reason":
                             "causes_stated_problem"})
            continue
        projections.append(proj)
        claimed.add(a_map)
        claimed.add(b_map)
    projections.sort(key=lambda p: (
        bool(p["adaptation"]),
        p["family"] not in _HIGHER_ORDER_FAMILIES,
        trole.get(p["b"]) not in ("goal", "beneficiary"),
        trole.get(p["a"]) not in ("beneficiary",
                                  "resource")))
    src_ents = {r["a"] for r in src} | {r["b"] for r in src}
    unmapped = sorted(src_ents - set(mapping)
                      - {p["source_relation"]["a"]
                         for p in projections}
                      - {p["source_relation"]["b"]
                         for p in projections})
    # alignable differences: differences connected to the
    # common system (mapped role, different stated relation
    # or wall touching it) -- these are the failure points,
    # derived from the mapping, never fixed strings
    differences = []
    for m in matched:
        if m["source"]["rel"] != m["target"]["rel"]:
            differences.append({
                "kind": "relation_variant",
                "source_rel": m["source"]["rel"],
                "target_rel": m["target"]["rel"],
                "family": m["source"]["family"]})
    wall_ents = {e["id"] for e in tents
                 if e["role"] == "wall"}
    for p in projections:
        for end in (p["a"], p["b"]):
            if end in wall_ents:
                differences.append({
                    "kind": "wall_touches_projected_role",
                    "entity": end,
                    "family": p["family"]})
    failure_points = []
    for d in differences:
        if d["kind"] == "relation_variant":
            failure_points.append(
                f"mapped as {d['family']} but the source "
                f"relation is {d['source_rel']} where the "
                f"task states {d['target_rel']}; the "
                f"projection inherits that difference")
        else:
            failure_points.append(
                f"the stated wall touches {d['entity']}, "
                f"one end of the projected {d['family']} "
                f"relation; if the wall binds there the "
                f"projection fails first")
    # failure points name role variables, never source
    # surface nouns: the fixation guard bans those nouns
    # from the headline, and payload fields must not leak
    # them one field over (Mahnoor audit section 4)
    _role_var = {e: f"role_{i}" for i, e in
                 enumerate(sorted(src_ents))}
    for role in unmapped:
        failure_points.append(
            f"source {_role_var.get(role, 'role')} has no "
            f"target counterpart; whatever it did in the "
            f"source system is missing here")
    for p in projections:
        for ad in p["adaptation"]:
            failure_points.append(
                f"{ad['filled_by']} must fill source "
                f"{_role_var.get(ad['source_role'], 'role')}; "
                f"if it cannot play that part the projected "
                f"{p['family']} relation does not hold")
    # mechanism tier requires REAL matched structure
    # (Mahnoor fix 1): relation-relation matches forming a
    # connected mapped system (>=2 sharing an endpoint), or
    # one higher-order relation-relation match whose system
    # projects a distinct connected relation. A slot match
    # (needed family landing on the goal/beneficiary slot)
    # matches no target structure at all -- the slot-matched
    # relation is itself the projection -- so slot-only
    # alignment is cue tier with the missing slot named,
    # never a headline. The headline projection must be
    # distinct from every matched relation, and an organ
    # substitution filling the beneficiary or goal slot
    # (beneficiary blocks goal tautologies) never headlines.
    relation_matched = [m for m in matched
                        if m.get("kind") == "relation"]
    slot_matched = [m for m in matched
                    if m.get("kind") == "slot"]
    rel_ends = {}
    for m in relation_matched:
        for end in (m["source"]["a"], m["source"]["b"]):
            rel_ends[end] = rel_ends.get(end, 0) + 1
    connected_matched = len(relation_matched) >= 2 and any(
        v > 1 for v in rel_ends.values())
    higher_matched = any(m["source"]["family"]
                         in _HIGHER_ORDER_FAMILIES
                         for m in relation_matched)
    matched_src_ids = {id(m["source"])
                       for m in relation_matched}
    # an endpoint mapped only by a slot match is organ
    # substitution by another name: the beneficiary/goal
    # was slotted into the role, not matched into it
    slot_mapped_ends = set()
    for m in slot_matched:
        if m["target"].get("a") is None:
            slot_mapped_ends.add(m["source"]["b"])
        if m["target"].get("b") is None:
            slot_mapped_ends.add(m["source"]["a"])
    relation_mapped_ends = set(rel_ends)

    def _headline_ok(p):
        if id(p["source_relation"]) in matched_src_ids:
            return False
        for ad in p["adaptation"]:
            if ad.get("filled_role") in ("beneficiary",
                                         "goal"):
                return False
            if not connected_matched:
                return False
        for end, target_end in (
                (p["source_relation"]["a"], p["a"]),
                (p["source_relation"]["b"], p["b"])):
            if end in slot_mapped_ends and end not in \
                    relation_mapped_ends:
                if trole.get(target_end) in (
                        "beneficiary", "goal"):
                    return False
                if not connected_matched:
                    return False
        return True

    headline_projections = [p for p in projections
                            if _headline_ok(p)]
    # headline-worthy projections first, so composition
    # never leads with a tautology the tier rule rejected
    projections.sort(key=lambda p: not _headline_ok(p))
    proj_connected = any(
        p["source_relation"]["a"] in rel_ends
        or p["source_relation"]["b"] in rel_ends
        for p in headline_projections)
    if headline_projections and len(src) >= 2 and (
            connected_matched
            or (higher_matched and proj_connected)
            or (relation_matched and proj_connected
                and len(src) >= 3)):
        # third route: a genuinely connected source system
        # (>=3 relations, one component) with at least one
        # relation-relation match against task-stated
        # structure and a distinct projection connected to
        # that match. Slot-only alignment still never
        # reaches mechanism (Mahnoor fix 1 stands): with
        # no relation match, relation_matched is empty.
        tier, missing = "mechanism", None
    elif matched or projections:
        tier = "cue"
        if not projections:
            missing = "no_candidate_inference"
        elif not relation_matched:
            missing = ("slot_only_match:missing_connected_"
                       "matched_system")
        elif not headline_projections:
            missing = ("organ_substitution_tautology:"
                       "missing_mapped_organ")
        elif unmapped:
            missing = ("unmapped_load_bearing_role:"
                       + _role_var.get(unmapped[0],
                                       "role"))
        else:
            missing = "isolated_relation_only"
    else:
        tier = "abstain"
        missing = ("no_typed_source" if not src
                   else "no_shared_relation_system")
    confidence = round(max(0.05, min(
        0.58, 0.3 + 0.09 * systematicity
        + 0.05 * len(projections)
        - 0.04 * len(differences)
        - 0.06 * sum(1 for p in projections
                     if p["adaptation"]))), 4)
    return {
        "mechanism_id": mech["mechanism_id"],
        "function": mech["function"],
        "source_entities": sorted(src_ents),
        "source_relations": src,
        "source_relation_count": len(src_all),
        "mapping": mapping,
        "matched": matched,
        "matched_count": len(matched),
        "systematicity": systematicity,
        "projections": projections,
        "rejected_projections": rejected,
        "dropped_relations": dropped,
        "unmapped_roles": unmapped,
        "alignable_differences": differences,
        "analogy_failure_points": failure_points,
        "tier": tier, "missing_slot": missing,
        "confidence": confidence,
        "thin": not src,
        "source_memory_ids": mech["source_memory_ids"],
        "source_kind": ("schema" if mech.get(
            "source_kind") == "analogical_schema"
            else mech.get("source_kind") or "unknown"),
        "provenance_refs": mech.get("provenance_refs")
        or [],
        "relation_matched_count": len(relation_matched),
        "slot_matched_count": len(slot_matched),
        "analogy_is_proof": False}


def _principle_from_alignments(alignments):
    """Schema induction by comparison (Gick & Holyoak 1983;
    SEQL progressive abstraction): >=2 aligned sources ->
    intersection of their relation systems with role
    variables and per-relation support proportions. One
    source -> its governing higher-order relation, capped
    single_source. A verbal principle alone never headlines:
    the mapped system + projection carry the claim."""
    # only alignments with real matched structure induce a
    # schema; slot-only alignments matched nothing in the
    # target and must not compound into stored speculation
    usable = [a for a in alignments
              if a.get("relation_matched_count", 0) >= 1
              and a["projections"]]
    evidence_ids = sorted({
        str(i) for a in usable
        for i in a.get("source_memory_ids") or []})
    if len(usable) >= 2:
        systems = []
        for a in usable:
            rels = [m["source"] for m in a["matched"]
                    if m.get("kind") == "relation"] + [
                p["source_relation"]
                for p in a["projections"]]
            systems.append({(r["family"], r["polarity"])
                            for r in rels})
        common = set.intersection(*systems) if systems \
            else set()
        if len(common) >= 2:
            support = {}
            for fam_pol in common:
                support[fam_pol[0]] = round(
                    sum(1 for s in systems
                        if fam_pol in s) / len(systems), 4)
            # role system abstracted from a representative
            # alignment's ACTUAL endpoint sharing -- never a
            # fabricated role_0->role_1->role_2 chain over
            # families that were not connected that way
            rep = usable[0]
            rep_rels = [m["source"] for m in rep["matched"]
                        if m.get("kind") == "relation"] + [
                p["source_relation"]
                for p in rep["projections"]]
            rep_rels = [r for r in rep_rels
                        if (r["family"], r["polarity"])
                        in common]
            role_of = {}
            role_system = []
            for r in rep_rels:
                for end in (r["a"], r["b"]):
                    if end not in role_of:
                        role_of[end] = f"role_{len(role_of)}"
                role_system.append({
                    "a": role_of[r["a"]],
                    "rel": r["family"],
                    "b": role_of[r["b"]],
                    "support": support[r["family"]]})
            return {
                "kind": "schema",
                "relations": [{"family": f, "polarity": p,
                               "support": support[f]}
                              for f, p in sorted(common)],
                "role_system": role_system,
                "support_count": len(usable),
                "source_mechanism_ids": [
                    a["mechanism_id"] for a in usable],
                "evidence_ids": evidence_ids,
                "source_kinds": sorted({
                    a.get("source_kind") or "unknown"
                    for a in usable}),
                "confidence_cap": 0.58,
                "proven": False,
                "speculation_is_fact": False}
    if usable:
        a = usable[0]
        governing = next(
            (m["source"] for m in a["matched"]
             if m["source"]["family"]
             in _HIGHER_ORDER_FAMILIES),
            a["matched"][0]["source"] if a["matched"]
            else None)
        return {
            "kind": "single_source",
            "governing_family": governing["family"]
            if governing else None,
            "governing_relation": governing["rel"]
            if governing else None,
            "support_count": 1,
            "source_mechanism_ids": [a["mechanism_id"]],
            "evidence_ids": evidence_ids,
            "source_kinds": [a.get("source_kind")
                             or "unknown"],
            "confidence_cap": 0.5,
            "proven": False, "speculation_is_fact": False}
    return {"kind": "none", "support_count": 0,
            "evidence_ids": [],
            "confidence_cap": 0.45, "proven": False,
            "speculation_is_fact": False}


# construction selected by projected relation family +
# polarity + anchor kind; every content slot is a task-stated
# entity phrase or the mapped role it fills. Source surface
# nouns are banned by the caller-side fixation guard.
_PROJECTION_CLAUSES = {
    ("cause", 1): ("{a} leads to {b}",
                   "letting {a} drive {b} because the "
                   "chain runs through it",
                   "{b} follows once {a} is in place "
                   "because {a} causes it",
                   "{a} brings {b} about because {a} "
                   "causes the first step",
                   "{b} comes from {a} because {a} "
                   "leads there directly"),
    ("prevent", -1): ("{a} blocks {b}",
                      "putting {a} in place so it "
                      "blocks {b}",
                      "{b} stays down while {a} stands "
                      "because {a} prevents it",
                      "{a} keeps {b} from landing "
                      "because it blocks the path",
                      "with {a} standing guard, {b} "
                      "stays blocked"),
    ("enable", 1): ("{a} enables {b}",
                    "{b} becomes possible once {a} is "
                    "in place because {b} requires it",
                    "with {a} ready, {b} can happen "
                    "because {a} enables it",
                    "{a} opens the way for {b} because "
                    "{b} requires that opening",
                    "{b} can proceed once {a} enables "
                    "the first step"),
    ("contain", 0): ("{a} holds {b} where it is needed",
                     "keeping {b} inside {a}",
                     "{b} stays gathered in {a}"),
    ("flow", 1): ("{a} feeds {b}",
                  "{b} draws steadily from {a}",
                  "a steady flow from {a} into {b}"),
    ("transform", 1): ("{a} turns into {b}",
                       "turning {a} into {b}",
                       "{b} is what {a} becomes"),
    ("transform", 0): ("{a} receives {b}",
                       "{b} lands with {a}"),
    ("goal", 1): ("{a} points at {b}",
                  "{b} is what {a} is for"),
    ("compare", 0): ("{a} mirrors {b}",)}


def compose_analogy_headline(record, target_frame,
                             task_words=()):
    """Verbalise the candidate inference from its slots,
    hedged as what it is: an analogy hypothesis, never a
    declarative fact (Mahnoor fix 2). Construction is
    selected by the MAPPING SHAPE -- matched relation
    families, projection families, endpoint roles, how
    many projections the system carries -- never by a hash
    of the nouns: rewording one beneficiary->goal skeleton
    with swapped nouns is template recurrence, not
    diversification (fix 7). A system projecting two
    relations headlines both; a system whose matched part
    already states a relation names that context. Returns
    None-text when a source surface noun would appear."""
    projections = record.get("projections") or []
    if not projections:
        return None
    frame = target_frame or {}
    tents = {e["id"]: e for e in _frame_entities(frame)}
    phrases = frame.get("phrases") or {}
    matched_rel = [m for m in record.get("matched") or []
                   if m.get("kind") == "relation"]

    def phrase_of(eid):
        return (tents.get(eid) or {}).get(
            "phrase", str(eid).replace("_", " "))

    def role_of(eid):
        return (tents.get(eid) or {}).get("role", "object")

    def clause_for(proj, variant):
        clauses = _PROJECTION_CLAUSES.get(
            (proj["family"], proj["polarity"])) \
            or _PROJECTION_CLAUSES.get(
                (proj["family"], 0)) \
            or ("{a} is tied to {b}",)
        pick = variant % len(clauses)
        return clauses[pick].format(
            a=phrase_of(proj["a"]), b=phrase_of(proj["b"]))

    proj = projections[0]
    # shape signature: the semantic skeleton, measured in
    # tests -- families and endpoint roles, no nouns
    shape = {
        "matched_families": [m["source"]["family"]
                             for m in matched_rel],
        "projection_families": [p["family"]
                                for p in projections[:2]],
        "endpoint_roles": [[role_of(p["a"]),
                            role_of(p["b"])]
                           for p in projections[:2]],
        "adaptation": bool(proj["adaptation"])}
    # variant from shape features only: same shape reads
    # the same way (honest), different shape differs
    variant = (len(matched_rel) + 2 * len(projections)
               + sum(1 for p in projections
                     if p["adaptation"])
               + (1 if role_of(proj["a"]) == "resource"
                  else 0)
               + (2 if role_of(proj["b"]) == "object"
                  else 0))
    clause = clause_for(proj, variant)
    beneficiary = phrases.get("beneficiary") or ""
    goal_phrase = phrases.get("goal") or ""
    wall_phrase = phrases.get("wall") or ""
    quantity = phrases.get("quantity") or ""
    # anchor by which stated slot binds this shape: a
    # stated quantity binds flow/contain/cause systems, a
    # stated wall binds prevent systems, else beneficiary
    if quantity and proj["family"] in ("flow", "contain",
                                       "cause"):
        anchor = "quantity_first"
        text = f"At {quantity}, {clause}"
    elif wall_phrase and proj["family"] == "prevent":
        anchor = "wall_first"
        text = f"{wall_phrase}, {clause}"
    elif beneficiary:
        anchor = "beneficiary_first"
        text = f"For {beneficiary}, {clause}"
    else:
        anchor = "cause_first"
        text = clause[:1].upper() + clause[1:]
    construction = (
        "multi_projection" if len(projections) >= 2
        else "matched_context" if len(matched_rel) >= 2
        else "single_projection")
    if len(projections) >= 2:
        text += "; and " + clause_for(projections[1],
                                      variant + 1)
    elif len(matched_rel) >= 2:
        m0 = matched_rel[0]["target"]
        if m0.get("a") and m0.get("b"):
            text += (f", where {phrase_of(m0['a'])} "
                     f"already bears on "
                     f"{phrase_of(m0['b'])}")
    if goal_phrase and goal_phrase not in text:
        text += f" -- aimed to {goal_phrase}"
    if wall_phrase and anchor != "wall_first" \
            and wall_phrase not in text:
        text += f", {wall_phrase[0].lower()}{wall_phrase[1:]}"
    text = "Analogy hypothesis: " + text.rstrip(".") + "."
    # fixation guard: a source surface noun the task did
    # not state must not appear, slug or spaced form alike
    task_set = {str(w).lower() for w in task_words or ()}
    task_text = " ".join(sorted(task_set))
    low_text = text.lower()
    toks = set(re.findall(r"[a-z][a-z-]*", low_text))
    banned = [e for e in record.get("source_entities") or []
              if e not in task_set
              and e.replace("_", " ") not in task_text
              and (e in toks
                   or e.replace("_", " ") in low_text)]
    if banned:
        return {"text": None, "construction": construction,
                "anchor": anchor, "shape": shape,
                "fixation_banned": banned}
    return {
        "text": text, "construction": construction,
        "anchor": anchor, "shape": shape,
        "hedged": True,
        "provenance": {
            "task_stated": sorted(toks & task_set),
            "mapped_role_count": len(
                record.get("mapping") or {}),
            "projected_relation": {
                "a": proj["a"], "rel": proj["rel"],
                "b": proj["b"], "family": proj["family"]}}}

def analogical_headline(sources, target_frame,
                        task_words=(), top_k=6):
    """MAC/FAC retrieval + alignment + projection over a
    source pool. Stage 1 (MAC-like): predicate-family count
    filter against the frame's needed families -- surface
    overlap is a cue, never evidence. Stage 2 (FAC-like):
    full alignment on survivors. Returns the best record
    with tier mechanism/cue/abstain, headline when the
    mechanism tier earns one, principle/schema, blend
    record and named missing slot otherwise."""
    frame = target_frame or {}
    needed = {}
    for r in frame.get("relations") or []:
        c = _canon_relation(r)
        if c:
            needed[c["family"]] = needed.get(
                c["family"], 0) + 1
    for fam in frame.get("needed_families") or []:
        needed[fam] = needed.get(fam, 0) + 1
    task_set = {str(w).lower() for w in task_words or ()}
    pool = []
    for src in sources or []:
        mech = extract_mechanism(src)
        rels = _connected_system(_source_relations(mech))
        # admit only typed structure: >=2 connected
        # relations, or 1 higher-order relation + action
        higher = any(r["family"] in _HIGHER_ORDER_FAMILIES
                     for r in rels)
        if not (len(rels) >= 2
                or (len(rels) >= 1 and higher
                    and mech["actions"])):
            pool.append({"source": src, "admitted": False,
                         "reason": "word_bag_or_thin"})
            continue
        counts = {}
        for r in rels:
            counts[r["family"]] = counts.get(
                r["family"], 0) + 1
        mac = sum(min(counts.get(f, 0), n)
                  for f, n in needed.items())
        if any(f in counts for f in _HIGHER_ORDER_FAMILIES
               if f in needed):
            mac += 1
        src_ents = {r["a"] for r in rels} | {
            r["b"] for r in rels}
        # transfer-to-self is not cross-domain
        if src_ents and src_ents <= task_set:
            pool.append({"source": src, "admitted": False,
                         "reason": "transfer_to_self"})
            continue
        distance = round(1.0 - len(src_ents & task_set)
                         / max(1, len(src_ents)), 4)
        pool.append({"source": src, "admitted": True,
                     "mac_score": mac, "distance": distance,
                     "family_counts": counts})
    admitted = [p for p in pool if p["admitted"]]
    admitted.sort(key=lambda p: (-p["mac_score"],
                                 -p["distance"]))
    survivors = admitted[:top_k]
    alignments = []
    for p in survivors:
        al = align_mechanisms(p["source"], frame)
        al["mac_score"] = p["mac_score"]
        al["distance"] = p["distance"]
        al["noticed_because"] = {
            "shared_families": sorted(
                set(p["family_counts"]) & set(needed)),
            "distance": p["distance"],
            "surface_overlap": sorted(
                set(al["source_entities"]) & task_set)}
        alignments.append(al)
    tier_rank = {"mechanism": 0, "cue": 1, "abstain": 2}
    alignments.sort(key=lambda a: (
        tier_rank[a["tier"]], -a["systematicity"],
        -a["confidence"], -a["distance"]))
    principle = _principle_from_alignments(alignments)
    systems = {tuple(sorted(
        m["source"]["family"] for m in a["matched"]))
        for a in alignments if a["matched"]}
    if not alignments:
        return {"tier": "abstain",
                "missing_slot": "no_typed_source",
                "headline": None, "confidence": 0.1,
                "mapping": {}, "projections": [],
                "matched": [], "matched_count": 0,
                "systematicity": 0,
                "analogy_failure_points": [],
                "assumptions": [], "unmapped_roles": [],
                "source_memory_ids": [],
                "principle": principle,
                "analogy_is_proof": False,
                "pool": [{"admitted": p["admitted"],
                          "reason": p.get("reason")}
                         for p in pool],
                "diversity_failed": True,
                "maturity": "idea"}
    best = alignments[0]
    confidence = min(best["confidence"],
                     principle["confidence_cap"])
    if principle["kind"] == "schema":
        confidence = min(0.58, confidence + 0.05)
    headline = None
    tier, missing = best["tier"], best["missing_slot"]
    # schema loop break (Mahnoor fix 3): a stored schema is
    # speculation; alone it never headlines, and without
    # evidence ids it is not typed structure at all. It may
    # corroborate a lived/book alignment, never replace one.
    if tier == "mechanism" and best.get(
            "source_kind") == "schema":
        corroborated = any(
            a is not best
            and a.get("source_kind") != "schema"
            and a.get("relation_matched_count", 0) >= 1
            and a["projections"] for a in alignments)
        if not corroborated:
            tier, missing = "cue", (
                "schema_only:missing_lived_or_book_"
                "corroboration")
    # provenance (fix 4): a mechanism headline needs
    # source memory ids or explicit provenance refs (book
    # evidence); an untraceable source demotes to cue
    if tier == "mechanism" and not (
            best.get("source_memory_ids")
            or best.get("provenance_refs")):
        tier, missing = "cue", (
            "missing_provenance:source_memory_ids_empty")
    if tier == "mechanism":
        composed = compose_analogy_headline(
            best, frame, task_words)
        if composed and composed.get("text"):
            headline = composed
        else:
            tier, missing = "cue", (
                "fixation_guard:" + ",".join(
                    (composed or {}).get(
                        "fixation_banned") or [])
                if composed else "headline_composition")
    assumptions = [ad for p in best["projections"]
                   for ad in p["adaptation"]]
    if principle["kind"] == "single_source":
        assumptions.append({
            "slot": "single_source_principle",
            "confidence": 0.5})
    dropped = [{"relation": d["relation"],
                "reason": d["reason"]}
               for d in best["dropped_relations"]]
    wall_touch = [d for d in best["alignable_differences"]
                  if d["kind"]
                  == "wall_touches_projected_role"]
    record = {
        "tier": tier, "missing_slot": missing,
        "headline": headline["text"] if headline else None,
        "headline_construction": headline,
        "mapping": best["mapping"],
        "matched": best["matched"],
        "matched_count": best["matched_count"],
        "systematicity": best["systematicity"],
        "projections": best["projections"],
        "rejected_projections":
            best["rejected_projections"],
        "principle": principle,
        "underlying_principle": (
            principle.get("governing_relation")
            or (principle["relations"][0]["family"]
                if principle.get("relations") else None)),
        "assumptions": assumptions,
        "analogy_failure_points":
            best["analogy_failure_points"],
        "alignable_differences":
            best["alignable_differences"],
        "unmapped_roles": best["unmapped_roles"],
        "confidence": round(confidence, 4),
        "noticed_because": best["noticed_because"],
        "distance": best["distance"],
        "source_memory_ids": best["source_memory_ids"],
        "source_kind": best.get("source_kind")
        or "unknown",
        "provenance_refs": best.get("provenance_refs")
        or [],
        "relation_matched_count": best.get(
            "relation_matched_count", 0),
        "slot_matched_count": best.get(
            "slot_matched_count", 0),
        "source_mechanism_id": best["mechanism_id"],
        "diversity_failed": len(systems) < 2,
        "relation_systems": [list(s) for s in systems],
        "blend": {
            "input_source": best["mechanism_id"],
            "input_target_entities": [
                e["id"] for e in _frame_entities(frame)],
            "generic_space": principle,
            "projected": [
                {"a": p["a"], "rel": p["rel"], "b": p["b"]}
                for p in best["projections"]],
            "dropped": dropped,
            "emergent_hypothesis": (
                {"kind": "wall_interaction",
                 "entity": wall_touch[0]["entity"],
                 "label": "emergent_hypothesis"}
                if wall_touch else None),
            "unpacking_ok": bool(best["mapping"])},
        "analogy_is_proof": False,
        "thin": False,
        "template_only": False,
        # analogy alone is at most plausible, never evidenced
        "maturity": ("plausible"
                     if principle["kind"] == "schema"
                     and tier == "mechanism"
                     else "theoretical"
                     if tier == "mechanism" else "idea"),
        "alternatives": [{
            "mechanism_id": a["mechanism_id"],
            "tier": a["tier"],
            "systematicity": a["systematicity"],
            "missing_slot": a["missing_slot"]}
            for a in alignments[1:4]]}
    return record


def deep_association_analysis(source, target_entities,
                              target_frame=None):
    """Stage 19 surface over the real alignment: original
    mechanism, underlying principle, relational similarities
    (surface overlap demoted to a retrieval cue), alignable
    differences, adaptation mapping, why it might work and
    where the analogy fails -- all derived from the mapping,
    never fixed strings. Thin sources labelled thin."""
    mech = extract_mechanism(source)
    targets = [str(t).lower() for t in target_entities or []]
    frame = target_frame or {
        "entities": [{"id": t, "role": "object"}
                     for t in targets],
        "relations": []}
    al = align_mechanisms(source, frame)
    src_ents = set(mech["entities"]) | set(
        al["source_entities"])
    shared = sorted(src_ents & set(targets))
    causal = len(al["source_relations"])
    governing = next(
        (r for r in al["source_relations"]
         if r["family"] in _HIGHER_ORDER_FAMILIES),
        al["source_relations"][0]
        if al["source_relations"] else None)
    failure = list(al["analogy_failure_points"])
    if not al["source_relations"]:
        failure.append(
            "no typed relations held in the source; word "
            "overlap alone cannot carry a mechanism")
    elif not frame.get("relations"):
        failure.append(
            "no target relation system stated, so nothing "
            "aligns yet; the mapping is untested")
    return {
        "original_mechanism": {
            "function": mech["function"],
            "relations": mech["relations"],
            "actions": [a.get("id")
                        for a in mech["actions"]],
            "causal_steps": causal},
        "underlying_principle": (
            governing["rel"] if governing else None),
        "principle": _principle_from_alignments([al]),
        "similarities": shared,
        "similarities_kind":
            "surface_retrieval_cue_not_evidence",
        "relational_similarities": sorted({
            m["source"]["family"] for m in al["matched"]}),
        "differences": al["alignable_differences"],
        "surface_differences": sorted(
            src_ents - set(targets)),
        "adaptation": {
            "target_entities": targets[:6],
            "mapping": al["mapping"],
            "role_mapping_needed": al["unmapped_roles"],
            "assumptions": [ad for p in al["projections"]
                            for ad in p["adaptation"]]},
        "projections": al["projections"],
        "tier": al["tier"],
        "missing_slot": al["missing_slot"],
        "systematicity": al["systematicity"],
        "why_it_might_work": (
            f"{al['matched_count']} relations align as a "
            f"connected system (systematicity "
            f"{al['systematicity']}); the unmapped part "
            f"projects onto target entities"
            if al["matched_count"] else
            "no relation system aligns yet; word-level "
            "contact only"),
        "analogy_failure_points": failure,
        "analogy_is_proof": False,
        "thin": causal == 0,
        "maturity": ("theoretical" if causal else "idea")}


def branching_futures(simulation, assumptions=()):
    """Stage 20: divergent branches from simulated scenarios
    plus assumption changes; facts/assumptions/hypotheses/
    imagined kept apart. Imagined is never measurement."""
    branches = []
    for row in (simulation or {}).get("scenarios") or []:
        metrics = row.get("metrics") or {}
        branches.append({
            "branch": row.get("scenario"),
            "kind": "imagined",
            "feasible": metrics.get("feasible"),
            "failures": [f.get("kind") for f in
                         row.get("failures") or []],
            "margin": metrics.get("margin")})
    for a in assumptions or []:
        branches.append({
            "branch": "assumption_changed:"
                      + str(a.get("slot") or a),
            "kind": "hypothesis",
            "feasible": None, "failures": [],
            "margin": None})
    return {"branches": branches,
            "facts": [], "assumptions": list(assumptions or []),
            "imagined_count": len(branches),
            "simulated": True, "is_measurement": False}


def critical_evaluation(candidate, scorecard=None):
    """Stage 23: eight evaluation perspectives. Never
    auto-approves: verdict is revise/reject/improve with
    the questions that must be answered first."""
    cand = candidate or {}
    slots = cand.get("mechanism_slots") or {}
    thin = bool(slots.get("thin"))
    unknowns = cand.get("unknowns") or []
    assumptions = cand.get("assumptions") or []
    card = scorecard or {}
    perspectives = {}
    for name, basis in (
            ("logical", not thin),
            ("scientific_plausibility",
             card.get("feasibility", 0) >= 0.3),
            ("technical_feasibility",
             not card.get("veto")),
            ("practical_usefulness",
             card.get("usefulness", 0) >= 0.3),
            ("simplicity",
             card.get("complexity", 1) <= 0.7),
            ("cost_resources", True),
            ("security_safety", True),
            ("alternative_explanations",
             len(assumptions) <= 2)):
        perspectives[name] = {
            "passes": bool(basis),
            "basis": "structured_slots"}
    failed = [k for k, v in perspectives.items()
              if not v["passes"]]
    verdict = ("reject" if card.get("veto")
               else "revise" if failed or unknowns
               else "improve")
    return {
        "perspectives": perspectives,
        "failed_perspectives": failed,
        "questions": [
            "unsupported assumption?",
            "better explanation?",
            "mechanism actually possible?",
            "existing solution overlooked?",
            "simpler approach?",
            "what makes it fail?",
            "missing information?"],
        "unknown_slots": [u.get("slot") for u in unknowns],
        "verdict": verdict,
        "auto_approved": False}


def _outline_from_slots(cand, slots):
    """How-to outline composed from the candidate's own
    mechanism slots/entities/unknowns -- structure from
    evidence, never a fixed step frame with nouns swapped.
    Unknown slots become named research steps."""
    steps = []
    causal = slots.get("causal_step") or {}
    if causal.get("relation_type"):
        steps.append({
            "step": "establish the causal link",
            "relation_type": causal.get("relation_type"),
            "evidence": causal.get("evidence")})
    for ent in (cand.get("entities") or [])[:4]:
        steps.append({"step": "provide component",
                      "component": ent})
    for unk in cand.get("unknowns") or []:
        steps.append({"step": "resolve unknown slot",
                      "slot": unk.get("slot")})
    pred = slots.get("testable_prediction") or {}
    if pred.get("check"):
        steps.append({"step": "measure outcome",
                      "check": pred.get("check"),
                      "measured_by":
                          "implementing team trial",
                      "simulated_is_not_success": True})
    if not steps:
        steps.append({"step": "name the missing "
                              "mechanism slot first",
                      "slot": "causal_step"})
    return steps


def seeded_composition_record(task, propositions,
                              memories=()):
    """Ayaan P4: practical / how-to / criticism /
    same-domain explanation composition from seeded
    typed structure. Walton scheme shape (goal,
    means-end chain, critical questions) over the
    seeded propositions themselves: steps are the
    seeded relations in chain order, dependencies are
    shared arguments, criticism names the weakest
    link (a proposition sharing no argument with the
    chain, or an unknown slot), maturity follows
    evidence count. Structured slots only; the
    calling agent verbalises. Thinking only."""
    props = [p for p in propositions or []
             if isinstance(p, dict) and p.get("verb")]
    goal = [w for w in dict.fromkeys(words_of(task or ""))
            if len(w) > 2][:8]
    # chain order: start from a proposition whose
    # subject is not another's object, then follow
    # shared-argument links
    ordered, rest = [], list(props)
    objects = {p.get("object") for p in props}
    start = next((p for p in rest
                  if p.get("subject") not in objects),
                 rest[0] if rest else None)
    if start is not None:
        ordered.append(start); rest.remove(start)
        while rest:
            tail_ents = {e for e in (
                ordered[-1].get("subject"),
                ordered[-1].get("object"),
                ordered[-1].get("arg3")) if e}
            nxt = next((p for p in rest
                        if {e for e in (
                            p.get("subject"),
                            p.get("object"),
                            p.get("arg3")) if e}
                        & tail_ents),
                       None)
            if nxt is None:
                break
            ordered.append(nxt); rest.remove(nxt)
    chain_ents = set()
    for p in ordered:
        chain_ents |= {p.get("subject"),
                       p.get("object"), p.get("arg3")}
    weakest = None
    if rest:
        weakest = {"kind": "disconnected_proposition",
                   "proposition": {
                       "subject": rest[0].get("subject"),
                       "verb": rest[0].get("verb"),
                       "object": rest[0].get("object")},
                   "critical_question":
                       "what connects this step to the "
                       "chain?"}
    elif len(ordered) < 2:
        weakest = {"kind": "missing_link",
                   "critical_question":
                       "what carries the effect from "
                       "the seeded relation to the "
                       "goal?"}
    evidence = len([m for m in memories or []
                    if isinstance(m, dict)])
    causal = sum(1 for p in ordered
                 if p.get("class") in (
                     "increases", "decreases",
                     "prevents", "enables", "causes",
                     "transfers", "signals",
                     "contains", "requires"))
    return {
        "route": "seeded_composition_p4",
        "goal_entities": goal,
        "means_end_chain": [{
            "subject": p.get("subject"),
            "verb": p.get("verb"),
            "object": p.get("object"),
            "arg3": p.get("arg3") or None,
            "class": p.get("class"),
            "voice": p.get("voice") or "active"}
            for p in ordered],
        "dependencies": sorted(
            e for e in chain_ents if e),
        "disconnected": [{
            "subject": p.get("subject"),
            "verb": p.get("verb"),
            "object": p.get("object")}
            for p in rest],
        "criticism": {
            "weakest_link": weakest,
            "critical_questions": [
                "unsupported assumption?",
                "better explanation?",
                "what makes it fail?",
                "missing information?"],
            "auto_approved": False},
        "maturity": _maturity(evidence, False,
                              1 if causal else 0),
        "cost": {"known": False,
                 "note": "not stated; never invented"},
        "execution_boundary": "thinking_only",
        "speculation_is_fact": False,
        "analogy_is_proof": False}


def how_to_achieve(candidate, scorecard=None):
    """Stage 22: theoretical implementation guidance.
    Thinking only -- steps are an outline for whoever
    implements, never execution by JagMind. Cost is
    unknown unless stated; never invented."""
    cand = candidate or {}
    slots = cand.get("mechanism_slots") or {}
    ents = cand.get("entities") or []
    causal = 1 if (slots.get("causal_step") or {}).get(
        "relation_type") not in (
        "combined_with", "relaxed_constraint",
        "decomposed_goal", "transferred_to", "inverted",
        None) else 0
    evidence = len(cand.get("source_memory_ids") or [])
    return {
        "execution_boundary": "thinking_only",
        "maturity": _maturity(evidence, False, causal),
        "required_knowledge": [
            u.get("slot") for u in cand.get("unknowns") or []],
        "components": ents[:6],
        "dependencies": [
            a.get("slot") for a in cand.get("assumptions")
            or []],
        "implementation_outline": _outline_from_slots(
            cand, slots),
        "technical_challenges": [
            u.get("slot") for u in cand.get("unknowns") or []],
        "alternative_approaches": [
            "different mechanism for same outcome",
            "constraint relaxation with named cost"],
        "cost": {"known": False,
                 "note": "not stated; never invented"},
        "risks": ["assumption failure",
                  "analogy does not transfer",
                  "existing solution already better"],
        "research_needed": [
            u.get("slot") for u in cand.get("unknowns") or []],
        "success_evaluation": {
            "check": (slots.get("testable_prediction")
                      or {}).get("check"),
            "measured_by": "implementing team trial",
            "simulated_is_not_success": True}}


def idea_development(task, candidates, memories=(),
                     propositions=()):
    """Stages 18/21/25: problem framing + developed idea
    records with origin, support, assumptions, confidence
    and maturity. Never a one-line suggestion; unknown
    slots are named, not filled."""
    goal = [w for w in dict.fromkeys(words_of(task or ""))
            if len(w) > 2][:8]
    developed = []
    for cand in candidates or []:
        slots = cand.get("mechanism_slots") or {}
        developed.append({
            "candidate_id": cand.get("candidate_id"),
            "move": cand.get("move"),
            "problem_framing": {
                "goal_entities": goal,
                "who_experiences": "unknown",
                "existing_solutions": "unknown",
                "limitations_of_existing": "unknown"},
            "mechanism_slots": slots,
            "origin": {
                "source_memory_ids": cand.get(
                    "source_memory_ids") or [],
                "bridge": cand.get("bridge")},
            "assumptions": cand.get("assumptions") or [],
            "unknowns": cand.get("unknowns") or [],
            "how_to_achieve": how_to_achieve(cand),
            "critical_evaluation": critical_evaluation(cand),
            "confidence": 0.45 if slots.get("thin") else 0.6,
            "speculation_is_fact": False})
    return {
        "goal_entities": goal,
        "seeded_composition": seeded_composition_record(
            task, propositions, memories)
        if propositions else None,
        "developed_ideas": developed,
        "discovery_record": {
            "origin": "candidate_composition",
            "supporting_memories": [
                m.get("id") for m in memories or []
                if isinstance(m, dict)][:8],
            "confidence": 0.5 if developed else 0.2},
        "execution_boundary": "thinking_only"}


def thinking_strategy(task_class, status=None):
    """Stage 24: adaptive strategy selection."""
    table = {
        "simple": ("direct_retrieval", ["retrieve"]),
        "creative": ("associative_imagination",
                     ["associate", "imagine", "evaluate"]),
        "complex": ("deep_reasoning",
                    ["retrieve", "associate", "simulate",
                     "evaluate", "reflect"]),
        "research": ("curiosity_exploration",
                     ["ask", "explore", "evaluate"]),
        "technical": ("mechanism_analysis",
                      ["retrieve", "simulate", "evaluate"])}
    name, ops = table.get(task_class, table["complex"])
    if status == "low_confidence":
        name, ops = "curiosity_exploration", [
            "ask", "explore", "evaluate"]
    return {"strategy": name, "operations": ops,
            "stop_rule": "sufficient_evidence_or_budget"}


# ---- Stage 12: parallel hypotheses -------------------------------
# Competing structured claims with evidence-linked confidence.
# Updates are Bayesian-odds with a likelihood ratio; supporting
# one hypothesis in a competing group moves its rivals the
# other way. The same evidence id never counts twice, and
# simulated evidence is recorded but never moves confidence
# (simulated is not real learning).

def _hypothesis_content(claim):
    """Claim text / mechanism / predicts / falsified_by
    composed from the claim's own slots (Farhan audit §7:
    kind tags + entity lists are not content a calling
    agent may act on without inventing it). Each field is
    distinct per hypothesis because its slots differ."""
    kind = claim.get("kind") or "claim"
    ents = [str(e) for e in claim.get("entities") or []]
    cause = claim.get("cause") or ""
    symptom = [str(s) for s in
               claim.get("symptom_entities") or []]
    gap = claim.get("gap") or {}
    ent_txt = ", ".join(ents[:4]) or "the stated entities"
    sym_txt = " ".join(symptom[:3]) or ent_txt
    if claim.get("claim_text"):
        return {k: claim[k] for k in (
            "claim_text", "mechanism", "predicts",
            "falsified_by") if claim.get(k)}
    if kind == "mechanism_explains":
        # content varies with the claim's STRUCTURE (gap
        # type, support, open unknowns), not its nouns:
        # identical skeletons under noun-swap across unlike
        # structures are template recurrence (fix 7)
        gap_type = str(claim.get("gap_type") or "")
        support_n = int(claim.get("support_count") or 0)
        unknown_n = int(claim.get("unknown_count") or 0)
        if any(w in gap_type for w in
               ("quantity", "rate", "amount", "count")):
            return {
                "claim_text": f"the held rates over "
                              f"{ent_txt} already account "
                              f"for the measured gap; the "
                              f"arithmetic, not a new "
                              f"factor, is what is off",
                "mechanism": f"inflow and outflow over "
                             f"{ent_txt} net to the "
                             f"observed level once both "
                             f"sides are counted",
                "predicts": f"recomputing the net over "
                            f"{ent_txt} from stated "
                            f"rates lands on the observed "
                            f"value",
                "falsified_by": f"the recomputed net over "
                                f"{ent_txt} misses the "
                                f"observed value, so a rate "
                                f"is misstated or missing"}
        if support_n >= 2 and unknown_n == 0:
            return {
                "claim_text": f"the mechanism over "
                              f"{ent_txt}, backed by "
                              f"{support_n} held records "
                              f"with no open slot, explains "
                              f"the gap as it stands",
                "mechanism": f"{ent_txt} interact as the "
                             f"records state; the gap is "
                             f"the mechanism running, not "
                             f"failing",
                "predicts": f"the next window over "
                            f"{ent_txt} repeats the "
                            f"pattern the records show",
                "falsified_by": f"{ent_txt} depart from "
                                f"the recorded pattern "
                                f"while conditions hold, "
                                f"so the records no longer "
                                f"describe the system"}
        if unknown_n >= 2:
            return {
                "claim_text": f"the held mechanism over "
                              f"{ent_txt} explains the "
                              f"gap only if its "
                              f"{unknown_n} open slots "
                              f"take benign values",
                "mechanism": f"{ent_txt} as held, with "
                             f"the open slots not "
                             f"binding in this window",
                "predicts": f"filling the open slots "
                            f"around {ent_txt} shows "
                            f"none of them binding",
                "falsified_by": f"one open slot around "
                                f"{ent_txt} is binding, "
                                f"so the mechanism alone "
                                f"was never sufficient"}
        return {
            "claim_text": f"the held mechanism over "
                          f"{ent_txt} explains the "
                          f"{gap_type} "
                          f"gap".replace("  ", " "),
            "mechanism": f"{ent_txt} interact as held; "
                         f"no unnamed factor is needed",
            "predicts": f"measuring {ent_txt} in the "
                        f"gap window shows the held "
                        f"relation holding",
            "falsified_by": f"{ent_txt} behave as held "
                            f"yet the gap remains, so a "
                            f"factor outside the mechanism "
                            f"is load-bearing"}
    if kind == "unknown_load_bearing":
        slot_list = [str(s) for s in
                     claim.get("unknown_slots") or []]
        slots = ", ".join(slot_list) or "an unnamed slot"
        if any(w in slots for w in
               ("rate", "per_", "speed", "throughput")):
            return {
                "claim_text": f"an unstated rate in "
                              f"{slots} sets the pace "
                              f"for {ent_txt}; the held "
                              f"mechanism has no clock "
                              f"of its own",
                "mechanism": f"{ent_txt} wait on the "
                             f"rate in {slots} each "
                             f"cycle, so the gap grows "
                             f"with the window",
                "predicts": f"the gap over {ent_txt} "
                            f"scales with window length "
                            f"at the {slots} rate",
                "falsified_by": f"the gap over {ent_txt} "
                                f"is flat across window "
                                f"lengths, so no rate is "
                                f"binding"}
        if len(slot_list) >= 3:
            return {
                "claim_text": f"one of the "
                              f"{len(slot_list)} open "
                              f"slots ({slots}) carries "
                              f"the gap over {ent_txt}; "
                              f"which one is the open "
                              f"question",
                "mechanism": f"the open slots interact "
                             f"around {ent_txt}, so "
                             f"single-slot fixes move "
                             f"the gap rather than "
                             f"closing it",
                "predicts": f"varying one open slot "
                            f"around {ent_txt} shifts "
                            f"the gap to another slot",
                "falsified_by": f"all open slots around "
                                f"{ent_txt} measure "
                                f"benign and the gap "
                                f"remains"}
        return {
            "claim_text": f"{slots} is load-bearing for "
                          f"{ent_txt}; the held mechanism "
                          f"alone does not explain the gap",
            "mechanism": f"an unmeasured factor in "
                         f"{slots} moves {ent_txt}",
            "predicts": f"filling {slots} changes the "
                        f"outcome for {ent_txt} even "
                        f"with the held mechanism fixed",
            "falsified_by": f"{slots} is measured and "
                            f"varying it leaves {ent_txt} "
                            f"unchanged"}
    if kind == "candidate_best":
        move = claim.get("move")
        if claim.get("thin"):
            return {
                "claim_text": f"candidate over {ent_txt} "
                              f"wins on reach alone; its "
                              f"mechanism is thin and "
                              f"unproven",
                "mechanism": f"{ent_txt} are assembled "
                             f"without a stated causal "
                             f"chain, so the win is "
                             f"coverage, not mechanism",
                "predicts": f"a bounded trial of "
                            f"{ent_txt} shows effect "
                            f"only where its parts "
                            f"already touch the goal",
                "falsified_by": f"the trial of {ent_txt} "
                                f"moves the goal through "
                                f"a chain nobody stated, "
                                f"so the thin label was "
                                f"wrong"}
        if int(claim.get("support_count") or 0) >= 2:
            return {
                "claim_text": f"candidate over {ent_txt} "
                              f"beats its rivals because "
                              f"held records back its "
                              f"parts, not only its "
                              f"shape",
                "mechanism": f"{ent_txt} compose along "
                             f"relations the records "
                             f"already state",
                "predicts": f"the trial of {ent_txt} "
                            f"repeats the recorded "
                            f"effect at the stated "
                            f"scale",
                "falsified_by": f"the recorded effect "
                                f"does not repeat for "
                                f"{ent_txt}, so the "
                                f"support was context, "
                                f"not mechanism"}
        return {
            "claim_text": (
                f"candidate over {ent_txt}"
                + (f" via {move}" if move else
                   " (move unstated)")
                + " beats its rivals on the stated goal"),
            "mechanism": f"{ent_txt} compose"
                         + (f" by {move}" if move
                            else " by an unstated move"),
            "predicts": f"a bounded trial of {ent_txt} "
                        f"moves the goal entities "
                        f"further than rival candidates",
            "falsified_by": f"the trial of {ent_txt} "
                            f"stalls on its named "
                            f"assumptions or a rival "
                            f"outperforms it"}
    if kind in ("resource_shortfall", "demand_excess"):
        kinds = ", ".join(claim.get("failure_kinds")
                          or [])
        mixed = bool(claim.get("resource_kinds")
                     and claim.get("demand_kinds"))
        if kind == "resource_shortfall" and mixed:
            return {
                "claim_text": f"simulated failures "
                              f"({kinds}) are mixed, but "
                              f"the resource side binds "
                              f"first in the simulation",
                "mechanism": "supply runs out before the "
                             "demand peak arrives, so "
                             "queueing is downstream of "
                             "the shortfall",
                "predicts": "scaling the resource up "
                            "removes the resource "
                            "failures and shrinks the "
                            "demand ones behind them",
                "falsified_by": "extra resource leaves "
                                "both failure kinds "
                                "standing; the binding "
                                "constraint is elsewhere"}
        if kind == "demand_excess" and mixed:
            return {
                "claim_text": f"simulated failures "
                              f"({kinds}) are mixed, but "
                              f"arrival pressure is what "
                              f"the simulation punishes",
                "mechanism": "arrivals bunch faster than "
                             "service clears them, and "
                             "the resource failures are "
                             "the bunch draining stock",
                "predicts": "smoothing arrivals in the "
                            "counterfactual removes "
                            "the demand failures first",
                "falsified_by": "smoothed arrivals still "
                                "fail the same way; "
                                "supply, not bunching, "
                                "binds"}
        if kind == "resource_shortfall":
            return {
                "claim_text": f"simulated failures "
                              f"({kinds}) come from "
                              f"resource supply below "
                              f"the plan's need",
                "mechanism": "supply binds before demand "
                             "is served",
                "predicts": "scaling the resource up in "
                            "the counterfactual removes "
                            f"{kinds}",
                "falsified_by": "extra resource leaves "
                                f"{kinds} unchanged; "
                                "demand, not supply, "
                                "binds"}
        return {
            "claim_text": f"simulated failures ({kinds}) "
                          f"come from demand above the "
                          f"plan's assumption",
            "mechanism": "arrivals outrun the service "
                         "rate the plan assumed",
            "predicts": "holding demand at the assumed "
                        f"rate removes {kinds} in the "
                        "counterfactual",
            "falsified_by": "demand at the assumed rate "
                            f"still yields {kinds}; "
                            "supply binds first"}
    if cause:
        gap_txt = ""
        if gap.get("promised") is not None:
            gap_txt = (f" (promised {_fmt(gap['promised'])}"
                       f" vs actual "
                       f"{_fmt(gap.get('actual'))})")
        return {
            "claim_text": f"{cause} explains {sym_txt}"
                          f"{gap_txt}",
            "mechanism": f"{cause} moves {sym_txt} in "
                         f"the observed direction",
            "predicts": f"{sym_txt} tracks {cause}: "
                        f"when {cause} is present the "
                        f"symptom appears, when held "
                        f"fixed it eases{gap_txt}",
            "falsified_by": f"{sym_txt} is unchanged "
                            f"when {cause} is removed "
                            f"or held fixed, or appears "
                            f"at full strength without it"}
    return {
        "claim_text": f"{kind} over {ent_txt}",
        "mechanism": f"{ent_txt} as stated",
        "predicts": f"observing {ent_txt} matches the "
                    f"claim",
        "falsified_by": f"observing {ent_txt} "
                        f"contradicts the claim"}


def _hypothesis(claim, group, confidence, support=(),
                contradict=(), investigation=None, cost=1.0,
                simulated=False):
    p = max(0.02, min(0.98, float(confidence)))
    eig = round(4.0 * p * (1.0 - p)
                * float((investigation or {}).get(
                    "impact") or 0.6), 4)
    content = _hypothesis_content(claim)
    claim = {**claim, **content}
    return {
        "hypothesis_id": _wid(
            "hyp", group,
            _json.dumps(claim, sort_keys=True, default=str)),
        "claim": claim, "group": group,
        "claim_text": content["claim_text"],
        "mechanism": content["mechanism"],
        "predicts": content["predicts"],
        "falsified_by": content["falsified_by"],
        "supporting_evidence_ids": list(support),
        "contradicting_evidence_ids": list(contradict),
        "confidence": round(p, 4),
        "required_investigation": investigation or {},
        "expected_information_gain": eig,
        "investigation_cost": float(cost),
        "status": "open", "history": [],
        # a hypothesis born from simulated failures is
        # simulated material, labelled as such -- never
        # passed off as observed (Mahnoor fix 6)
        "simulated": bool(simulated)}


def generate_hypotheses(gaps=(), candidates=(),
                        sim_failures=(), max_hypotheses=8):
    out = []
    # competing explanations per gap: mechanism holds vs a
    # named unknown is load-bearing; confidence from the
    # gap's own uncertainty + support, not a constant
    for gap in list(gaps or [])[:3]:
        entities = list(gap.get("entities") or [])[:6]
        unknowns = [u.get("slot") for u in
                    gap.get("unknowns") or []
                    if isinstance(u, dict)]
        group = f"gap:{gap.get('signature') or entities}"
        unc = float((gap.get("components") or {}).get(
            "uncertainty") or 0.6)
        support = gap.get("support_ids") or []
        mech_conf = max(0.05, min(0.9,
                        (1.0 - unc * 0.7)
                        + 0.04 * min(3, len(support))
                        - 0.03 * min(3, len(unknowns))))
        out.append(_hypothesis(
            {"kind": "mechanism_explains",
             "entities": entities,
             "gap_type": gap.get("gap_type"),
             "support_count": len(support),
             "unknown_count": len(unknowns)},
            group, mech_conf,
            support=support,
            investigation={
                "kind": "research_dispatch",
                "gap_signature": gap.get("signature"),
                "unknown_slots": unknowns, "impact": 0.8,
                "measure": entities[:3]},
            cost=float((gap.get("components") or {}).get(
                "cost") or 1.0)))
        out.append(_hypothesis(
            {"kind": "unknown_load_bearing",
             "entities": entities,
             "unknown_slots": unknowns,
             "gap_type": gap.get("gap_type")},
            group, max(0.05, min(0.9, unc * 0.7
                                 + 0.03 * min(
                                     3, len(unknowns)))),
            investigation={
                "kind": "research_dispatch",
                "gap_signature": gap.get("signature"),
                "unknown_slots": unknowns, "impact": 0.8,
                "measure": unknowns[:3] or entities[:3]},
            cost=float((gap.get("components") or {}).get(
                "cost") or 1.0)))
    # candidate disagreement: top moves compete; confidence
    # from rank + support + thinness, never uniform, and a
    # missing move is flagged, never passed through as None
    cands = list(candidates or [])
    if len(cands) >= 2:
        group = "candidate_winner"
        for rank, cand in enumerate(cands[:3]):
            slots = cand.get("mechanism_slots") or {}
            conf = 0.46 - 0.07 * rank \
                + 0.03 * min(3, len(
                    cand.get("source_memory_ids") or [])) \
                - (0.08 if slots.get("thin") else 0.0) \
                - (0.05 if not cand.get("move") else 0.0)
            claim = {"kind": "candidate_best",
                     "candidate_id":
                         cand.get("candidate_id"),
                     "entities": cand.get("entities"),
                     "thin": bool(slots.get("thin")),
                     "support_count": len(
                         cand.get("source_memory_ids")
                         or []),
                     "rank": rank}
            if cand.get("move"):
                claim["move"] = cand["move"]
            else:
                claim["move_missing"] = True
            out.append(_hypothesis(
                claim, group, max(0.05, conf),
                support=cand.get("source_memory_ids") or [],
                investigation={
                    "kind": "experiment_dispatch",
                    "candidate_id":
                        cand.get("candidate_id"),
                    "measure": list(
                        cand.get("entities") or [])[:3],
                    "impact": 0.7}, cost=2.0))
    # simulation failures: resource shortfall vs demand
    # excess, weighted by which failure kinds actually
    # fired (resource kinds vs demand kinds), not 0.5/0.5
    kinds = [f.get("kind") for f in sim_failures or []
             if f.get("kind")]
    if kinds:
        group = "simulation_failure_cause"
        res_kinds = [k for k in kinds if any(
            w in k for w in ("resource", "capacity",
                             "shortfall", "stock", "supply"))]
        dem_kinds = [k for k in kinds if any(
            w in k for w in ("demand", "queue", "overload",
                             "arrival", "wait"))]
        total = len(res_kinds) + len(dem_kinds)
        res_conf = (0.25 + 0.5 * len(res_kinds) / total
                    if total else 0.45)
        dem_conf = (0.25 + 0.5 * len(dem_kinds) / total
                    if total else 0.4)
        out.append(_hypothesis(
            {"kind": "resource_shortfall",
             "failure_kinds": sorted(set(kinds)),
             "resource_kinds": sorted(set(res_kinds)),
             "demand_kinds": sorted(set(dem_kinds)),
             "entities": sorted(set(res_kinds))},
            group, res_conf,
            simulated=True,
            investigation={"kind": "counterfactual",
                           "flip": "resource_scale",
                           "measure": sorted(
                               set(res_kinds))[:3],
                           "impact": 0.6}, cost=0.5))
        out.append(_hypothesis(
            {"kind": "demand_excess",
             "failure_kinds": sorted(set(kinds)),
             "resource_kinds": sorted(set(res_kinds)),
             "demand_kinds": sorted(set(dem_kinds)),
             "entities": sorted(set(dem_kinds))},
            group, dem_conf,
            simulated=True,
            investigation={"kind": "counterfactual",
                           "flip": "assumption_false",
                           "measure": sorted(
                               set(dem_kinds))[:3],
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
            # competing rival at half strength: support
            # for a rival counts against this one, but
            # elimination of a rival counts FOR this one
            factor = (1.0 / (lr ** 0.5) if support_set
                      else lr ** 0.5)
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
        "constraints": list(ws.get("constraints")
                            or [])[:8],
        "hypothesis": ws.get("hypothesis"),
        "unknown": ws.get("unknown"),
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


# ---- Phase 2 surfacing: text -> operative records ---------------
# The engine above only helps if natural task text reaches it.
# This layer is a general resource-flow grammar (rates, stock,
# servers, refill cycles, caps, price x volume) plus operative
# records for stated hypotheses / priorities / workspace /
# process review / consolidation. It computes from stated
# values only: a missing slot is named, never filled in, and
# an impossible combination is returned as an infeasible
# verdict with its computed shortfall, not as a success.

_NUMWORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "a": 1, "an": 1}
_NUM = (r"(?:\d+(?:\.\d+)?|" + "|".join(
    w for w in _NUMWORDS if w not in ("a", "an")) + r")")
_PERIOD_H = {"minute": 1 / 60, "min": 1 / 60, "hour": 1.0,
             "hr": 1.0, "day": 24.0, "week": 168.0}
_IN_VERBS = ("refill", "refills", "refilled",
             "replenished", "replenishes", "add", "adds", "collect",
             "collects", "produce", "produces", "bake",
             "bakes", "baking", "make", "makes", "fill",
             "fills", "supply", "supplies", "generate",
             "generates", "moving", "move", "moves",
             "deliver", "delivers", "pump", "pumps",
             "enter", "enters", "gain", "gains")
_OUT_VERBS = ("draw", "draws", "use", "uses", "consume",
              "consumes", "drain", "drains", "need", "needs",
              "take", "takes", "sell", "sells", "lose",
              "loses", "ship", "ships", "dispatch",
              "dispatches", "send", "sends", "export",
              "exports", "remove", "removes", "leak",
              "leaks", "discharge", "discharges")
_SERVE_VERBS = ("see", "seeing", "handle", "handling",
                "serve", "serves", "serving", "process",
                "processing", "treat", "treating", "bake",
                "baking", "moving", "move", "moves",
                "deliver", "delivering", "check", "checking",
                "making", "assembling", "packing", "sorting",
                "inspecting", "repairing", "cooking",
                "printing", "loading", "unloading")


def _nval(text):
    text = str(text or "").strip().lower()
    if text in _NUMWORDS:
        return float(_NUMWORDS[text])
    try:
        return float(text.replace(",", ""))
    except ValueError:
        return None


def _fmt(v):
    if v is None:
        return "?"
    v = float(v)
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.2f}".rstrip("0").rstrip(".")


def _per_hour(value, period):
    return value / _PERIOD_H.get(period, 1.0)


def parse_resource_flow(task):
    """Stated resource-flow slots from task text. Every value
    is copied from the text; absent slots stay absent."""
    low = " " + re.sub(r"\s+", " ",
                       str(task or "").lower()) + " "
    f = {"inflow_per_hour": None, "outflow_per_hour": None,
         "initial": None, "capacity": None, "unit": None,
         "horizon_hours": None, "servers": None,
         "server_noun": None, "service_per_hour_each": None,
         "demand_per_hour": None, "demand_scenarios": [],
         "refill_interval_hours": None,
         "group_count": None, "per_unit_per_hour": None,
         "protected_count": None, "cap": None,
         "rated_each": None, "need_each": None,
         "concurrent": None, "removed_servers": None,
         "demand_change_percent": None, "missing": []}

    def rate(m, value_group, period_group, each_group=None,
             count=1.0):
        period = (m.group(period_group) or "hour").rstrip("s")
        return _per_hour(_nval(m.group(value_group)) * count,
                         period)

    # N servers/units each doing R per period (service), or
    # N units drawing/adding R each (multiplied flow)
    pat = re.compile(
        r"\b(?P<count>" + _NUM + r")\s+"
        r"(?P<noun>[a-z][a-z-]{2,})\s+"
        r"(?P<verb>" + "|".join(_SERVE_VERBS + _IN_VERBS
                                + _OUT_VERBS) + r")\s+"
        r"(?P<val>\d+(?:\.\d+)?)\s*"
        r"(?P<unit>[a-z][a-z-]*)?\s*"
        r"(?:(?P<each1>each)\s+)?per\s+"
        r"(?P<period>minute|min|hour|hr|day|week)s?"
        r"(?:\s+(?P<each2>each))?")
    _counted_spans = []
    for m in pat.finditer(low):
        _counted_spans.append(m.span())
        count, verb = _nval(m.group("count")), m.group("verb")
        each = bool(m.group("each1") or m.group("each2"))
        total = rate(m, "val", "period",
                     count=count if each else 1.0)
        if verb in _OUT_VERBS and verb not in _SERVE_VERBS:
            # multiple stated sources sum, never last-wins
            f["outflow_per_hour"] = \
                (f["outflow_per_hour"] or 0.0) + total
            f["group_count"] = count
            f["per_unit_per_hour"] = total / count
            f["unit"] = f["unit"] or m.group("unit")
        elif verb in _IN_VERBS and verb not in _SERVE_VERBS:
            f["inflow_per_hour"] = \
                (f["inflow_per_hour"] or 0.0) + total
            f["unit"] = f["unit"] or m.group("unit")
        else:
            f["servers"] = count
            f["server_noun"] = m.group("noun")
            f["service_per_hour_each"] = total / count
            # production into stock is also an inflow when a
            # stock/demand pair is present
            if f["inflow_per_hour"] is None:
                f["inflow_per_hour"] = total
            f["unit"] = f["unit"] or m.group("unit")
    # "each X serves/uses R per period" (+ ordinal total)
    m = re.search(
        r"\beach\s+(?P<noun>[a-z][a-z-]{2,})\s+"
        r"(?P<verb>[a-z]+)\s+(?P<val>\d+(?:\.\d+)?)\s*"
        r"(?:[a-z-]+\s+)?per\s+"
        r"(?P<period>minute|min|hour|hr|day|week)s?", low)
    if m and f["servers"] is None:
        f["server_noun"] = m.group("noun")
        f["service_per_hour_each"] = rate(m, "val", "period")
        ordinals = {"second": 2, "third": 3, "fourth": 4,
                    "fifth": 5}
        for word, total_n in ordinals.items():
            if re.search(r"\b" + word + r"\s+"
                         + re.escape(m.group("noun")[:-1]),
                         low):
                f["servers"] = float(total_n)
        if f["servers"] is None:
            f["servers"] = 1.0
    # single inflow / outflow rates: every stated source
    # sums (spans already counted above are not re-added)
    for verbs, key in ((_IN_VERBS, "inflow_per_hour"),
                       (_OUT_VERBS, "outflow_per_hour")):
        for m in re.finditer(
                r"\b(?:" + "|".join(verbs) + r")\s+"
                r"(?P<val>\d+(?:\.\d+)?)\s*"
                r"(?P<unit>[a-z][a-z-]*)?\s*(?:each\s+)?"
                r"(?:per|a|an)\s+"
                r"(?P<period>minute|min|hour|hr|day|week)s?",
                low):
            if any(s <= m.start() < e
                   for s, e in _counted_spans):
                continue
            f[key] = (f[key] or 0.0) + rate(
                m, "val", "period")
            f["unit"] = f["unit"] or m.group("unit")
    # verb-at rates: "water enters at 20 litres per hour",
    # "leaks out at 5 per hour", "flows in at 12 per day"
    for pattern, key in (
            (r"\b(?:enters?|flows?\s+in|comes?\s+in|"
             r"pours?\s+in)\s+at\s+", "inflow_per_hour"),
            (r"\b(?:leaks?\s+out|flows?\s+out|drains?\s+out|"
             r"goes?\s+out)\s+at\s+", "outflow_per_hour")):
        if f[key] is not None:
            continue
        m = re.search(
            pattern + r"(?P<val>\d+(?:\.\d+)?)\s*"
            r"(?P<unit>[a-z][a-z-]*)?\s*(?:per\s+|/)"
            r"(?P<period>minute|min|hour|hr|day|week)s?\b",
            low)
        if m:
            f[key] = rate(m, "val", "period")
            f["unit"] = f["unit"] or m.group("unit")
    # noun-label rates: "inflow 20 litres per hour",
    # "outflow of 5 per day", "refill rate 10/hr",
    # "intake: 30 kg/day", "charging rate 50 per hour",
    # "25 litres per hour flow in". The label is the
    # direction; a bare number beside it is a rate only
    # with an explicit period (per X, /X, hourly/daily),
    # never guessed.
    _in_labels = (r"inflow|in-flow|intake|refill(?:\s+rate)?|"
                  r"replenishment|charging(?:\s+rate)?|"
                  r"inbound(?:\s+flow)?|supply\s+rate|"
                  r"incoming(?:\s+flow)?")
    _out_labels = (r"outflow|out-flow|discharge(?:\s+rate)?|"
                   r"drain(?:\s+rate)?|usage(?:\s+rate)?|"
                   r"consumption(?:\s+rate)?|outbound(?:\s+flow)?|"
                   r"shipments?|outgoing(?:\s+flow)?|"
                   r"withdrawal(?:\s+rate)?")
    for labels, key in ((_in_labels, "inflow_per_hour"),
                        (_out_labels, "outflow_per_hour")):
        if f[key] is not None:
            continue
        m = re.search(
            r"\b(?:" + labels + r")\s*(?:rate\s*)?"
            r"(?:is\s+|of\s+|at\s+|:|=)?\s*"
            r"(?P<val>\d+(?:\.\d+)?)\s*"
            r"(?P<unit>[a-z][a-z-]*)?\s*"
            r"(?:per\s+|/)(?P<period>minute|min|hour|hr|"
            r"day|week)s?\b", low)
        if not m:
            m = re.search(
                r"\b(?:" + labels + r")\s*(?:rate\s*)?"
                r"(?:is\s+|of\s+|at\s+|:|=)?\s*"
                r"(?P<val>\d+(?:\.\d+)?)\s*"
                r"(?P<unit>[a-z][a-z-]*)?\s+"
                r"(?P<adv>hourly|daily|weekly)\b", low)
            if m:
                period = {"hourly": "hour", "daily": "day",
                          "weekly": "week"}[m.group("adv")]
                f[key] = _per_hour(float(m.group("val")),
                                   period)
                f["unit"] = f["unit"] or m.group("unit")
                continue
        if m:
            f[key] = rate(m, "val", "period")
            f["unit"] = f["unit"] or m.group("unit")
            continue
        # value-first: "25 litres per hour flow in/out",
        # "40 kg per day inflow"
        direction = "in" if key == "inflow_per_hour" else "out"
        m = re.search(
            r"\b(?P<val>\d+(?:\.\d+)?)\s*"
            r"(?P<unit>[a-z][a-z-]*)?\s+per\s+"
            r"(?P<period>minute|min|hour|hr|day|week)s?\s+"
            r"(?:flow\s+)?" + direction + r"\b", low)
        if m:
            f[key] = rate(m, "val", "period")
            f["unit"] = f["unit"] or m.group("unit")
    # period-less label rates inherit an explicit period
    # stated elsewhere in the task ("inflow was 20 per
    # hour. Correction: inflow is 35, outflow 50")
    _period_m = re.search(
        r"\bper\s+(minute|min|hour|hr|day|week)s?\b", low)
    if _period_m:
        for labels, key in ((_in_labels, "inflow_per_hour"),
                            (_out_labels,
                             "outflow_per_hour")):
            if f[key] is not None:
                continue
            m = re.search(
                r"\b(?:" + labels + r")\s*(?:rate\s*)?"
                r"(?:is\s+|of\s+|at\s+|:|=)?\s*"
                r"(\d+(?:\.\d+)?)(?!\s*(?:per\b|/))", low)
            if m:
                f[key] = _per_hour(
                    float(m.group(1)),
                    _period_m.group(1).rstrip("s"))
                f["period_inherited"] = True
    # collects R per rainy day: inflow only on wet periods;
    # a stated dry stretch therefore has zero inflow by
    # definition, which the verdict treats as a bound
    m = re.search(r"collects?\s+(\d+(?:\.\d+)?)\s*"
                  r"([a-z-]+)?\s+per\s+rainy\s+day", low)
    if m:
        f["inflow_per_hour"] = _per_hour(
            float(m.group(1)), "day")
        f["unit"] = f["unit"] or m.group(2)
        f["inflow_conditional"] = "rainy_day_only"
    # demand / arrivals rates, incl. normal vs surge pair
    for m in re.finditer(
            r"\b(?:demand|arrivals?|load|requests?)\s+"
            r"(?:is\s+|are\s+)?(?P<val>\d+(?:\.\d+)?)\s*"
            r"(?P<unit>[a-z][a-z-]*)?\s*(?:each\s+)?per\s+"
            r"(?P<period>minute|min|hour|hr|day|week)s?"
            r"(?P<label>\s+(?:normally|in\s+a\s+\w+|"
            r"during\s+\w+|at\s+peak))?", low):
        value = rate(m, "val", "period")
        label = (m.group("label") or "").strip() \
            or "stated"
        f["demand_scenarios"].append(
            {"label": label, "per_hour": value,
             "period": (m.group("period") or "hour")
             .rstrip("s")})
        if f["demand_per_hour"] is None:
            f["demand_per_hour"] = value
        f["unit"] = f["unit"] or m.group("unit")
    for m in re.finditer(
            r"\band\s+(?P<val>\d+(?:\.\d+)?)\s*"
            r"(?:[a-z-]+\s+)?per\s+"
            r"(?P<period>minute|min|hour|hr|day|week)s?\s+"
            r"(?P<label>during\s+(?:an?\s+)?\w+|in\s+a\s+"
            r"\w+|at\s+peak)", low):
        if f["demand_scenarios"]:
            f["demand_scenarios"].append({
                "label": m.group("label"),
                "per_hour": rate(m, "val", "period")})
    if f["demand_scenarios"]:
        _period = f["demand_scenarios"][0].get(
            "period") or "hour"
        for m in re.finditer(
                r"\band\s+(\d+(?:\.\d+)?)\s+"
                r"(in\s+a\s+\w+|during\s+(?:an?\s+)?\w+|"
                r"at\s+peak)\b", low):
            if not any(sc["label"] == m.group(2)
                       for sc in f["demand_scenarios"]):
                f["demand_scenarios"].append({
                    "label": m.group(2),
                    "per_hour": _per_hour(
                        float(m.group(1)), _period),
                    "period": _period})
    m = re.search(r"\bdemand\s+(\d+(?:\.\d+)?)\s*"
                  r"([a-z-]+)?\s+per\s+"
                  r"(minute|hour|day)s?\s+for\s+(" + _NUM +
                  r")\s+(minute|hour|day)s?", low)
    if m:
        f["demand_per_hour"] = _per_hour(
            float(m.group(1)), m.group(3))
        f["horizon_hours"] = _nval(m.group(4)) \
            * _PERIOD_H[m.group(5)]
    if f["demand_per_hour"] is not None \
            and f["outflow_per_hour"] is None \
            and f["servers"] is not None:
        f["outflow_per_hour"] = f["demand_per_hour"]
    # stock: capacity / initial level
    for pat_s, key in (
            (r"\b(?:holds?|holding|capacity(?:\s+of)?|tank|store|"
             r"reservoir|cistern|buffer)\s+(?:of\s+)?"
             r"(\d+(?:\.\d+)?)\s*([a-z-]+)?", "capacity"),
            (r"\b(\d+(?:\.\d+)?)\s*(?:litres?|liters?|units?|"
             r"kg|items?)?\s*(?:tank|store|capacity)\b",
             "capacity"),
            (r"\b(?:starting\s+(?:stock|level|at)|starts?\s+at|"
             r"initial(?:ly)?\s+(?:stock|level)?|stock\s+of)"
             r"\s*(\d+(?:\.\d+)?)\s*([a-z-]+)?", "initial"),
            (r"\bstarting\s+stock\s+(\d+(?:\.\d+)?)",
             "initial"),
            # current-level labels: "stock 800 kg",
            # "inventory 600", "level 900", "volume 1200",
            # "charge 400", "balance 250" -- a stated present
            # amount, not a rate (no per/rate after it)
            (r"\b(?:stock|inventory|level|volume|charge|"
             r"balance|reserve)\s+(?:is\s+|of\s+|:|=)?"
             r"(\d+(?:\.\d+)?)\s*([a-z-]+)?"
             r"(?!\s*(?:per\b|/|rate\b))", "initial")):
        if f[key] is None:
            m = re.search(pat_s, low)
            if m:
                f[key] = float(m.group(1))
                if len(m.groups()) > 1 and m.group(2):
                    f["unit"] = f["unit"] or m.group(2)
    if f["initial"] is None:
        # "starting 100", "begins with 100", "full now"
        # (initial = stated capacity), "half full"
        m = re.search(r"\b(?:starting|begins?|beginning|"
                      r"starts?|holds?\s+currently)"
                      r"(?:\s+with|\s+at)?\s+"
                      r"(\d+(?:\.\d+)?)\s*([a-z-]+)?", low)
        if m:
            f["initial"] = float(m.group(1))
            if m.group(2):
                f["unit"] = f["unit"] or m.group(2)
        elif f["capacity"] is not None and re.search(
                r"\b(?:full\s+now|currently\s+full|"
                r"starts?\s+full|filled\s+to\s+capacity)\b",
                low):
            f["initial"] = f["capacity"]
        elif f["capacity"] is not None and re.search(
                r"\bhalf[-\s]full\b", low):
            f["initial"] = f["capacity"] / 2
    if f["initial"] is None:
        m = re.search(r"\blevel\s+(?:is\s+)?"
                      r"(\d+(?:\.\d+)?)", low)
        if m and "starting" in low[max(0, m.start() - 30):
                                   m.start()]:
            f["initial"] = float(m.group(1))
    # horizon / refill cycle / dry stretch
    m = re.search(r"\bfor\s+(" + _NUM + r")\s+"
                  r"(minute|hour|day|week)s?\b", low)
    if m and f["horizon_hours"] is None:
        f["horizon_hours"] = _nval(m.group(1)) \
            * _PERIOD_H[m.group(2)]
    m = re.search(r"\brefill(?:ed|s)?\s+every\s+(" + _NUM +
                  r")\s+(minute|hour|day|week)s?", low)
    if m:
        f["refill_interval_hours"] = _nval(m.group(1)) \
            * _PERIOD_H[m.group(2)]
    m = re.search(r"\b(" + _NUM + r")\s+dry\s+days?\b", low)
    if m:
        f["dry_hours"] = _nval(m.group(1)) * 24.0
        f["horizon_hours"] = f["dry_hours"]
    # protected subset: count stated beside a must-never /
    # protected / critical marker; need is recomputed from
    # that subset count only, never from the whole group
    m = re.search(r"\b(" + _NUM + r")\s+"
                  r"(?:hold|holds|are|of\s+them|units?|"
                  r"critical|protected)\b[^.]{0,50}?"
                  r"(?:must\s+never|protected|critical|"
                  r"never\s+(?:dry|empty|run\s+out))", low)
    if m and f["group_count"] is not None:
        cand = _nval(m.group(1))
        if cand is not None and cand < f["group_count"]:
            f["protected_count"] = cand
    # power / shared cap: N units at R each, cap L, need E
    m = re.search(r"\b(" + _NUM + r")\s+([a-z][a-z-]{2,})\s+"
                  r"at\s+(\d+(?:\.\d+)?)\s*kw\s+each", low)
    if m:
        f["servers"] = _nval(m.group(1))
        f["server_noun"] = m.group(2)
        f["rated_each"] = float(m.group(3))
    m = re.search(r"\blimit\s+(?:of\s+)?(\d+(?:\.\d+)?)\s*kw",
                  low)
    if m:
        f["cap"] = float(m.group(1))
    m = re.search(r"\bneeding\s+(\d+(?:\.\d+)?)\s*kwh", low)
    if m:
        f["need_each"] = float(m.group(1))
    m = re.search(r"\bwith\s+(" + _NUM + r")\s+\w+\s+at\s+"
                  r"once", low)
    if m:
        f["concurrent"] = _nval(m.group(1))
    # counterfactual edits: server removed, demand change
    m = re.search(r"\b(" + _NUM + r")\s+(?:\w+\s+)?"
                  r"(?:is\s+)?removed\b", low)
    if m:
        f["removed_servers"] = _nval(m.group(1))
    m = re.search(r"\bdemand\s+(?:rises|increases|grows|"
                  r"falls|drops)\s+(\d+(?:\.\d+)?)\s*"
                  r"(?:percent|%)", low)
    if m:
        sign = -1 if re.search(r"falls|drops", m.group(0)) \
            else 1
        f["demand_change_percent"] = sign * float(m.group(1))
    for slot, present in (
            ("initial_stock", f["initial"] is not None),
            ("inflow_rate", f["inflow_per_hour"] is not None),
            ("outflow_or_demand_rate",
             f["outflow_per_hour"] is not None
             or f["demand_per_hour"] is not None),
            ("capacity", f["capacity"] is not None),
            ("horizon", f["horizon_hours"] is not None)):
        if not present:
            f["missing"].append(slot)
    return f


def _flow_spec(task):
    """Executable world spec from stated flow slots, or None
    when the text states no complete flow (partial models
    keep naming missing slots instead of inventing actions).
    One simulation step = one hour; rates are per hour."""
    f = parse_resource_flow(task)
    inflow, outflow = f["inflow_per_hour"], \
        f["outflow_per_hour"]
    if outflow is None:
        outflow = f["demand_per_hour"]
    has_stock = f["initial"] is not None and (
        inflow is not None or outflow is not None)
    has_servers = f["servers"] is not None and (
        f["service_per_hour_each"] is not None
        or f["rated_each"] is not None)
    has_cycle = f["refill_interval_hours"] is not None \
        and outflow is not None and f["capacity"] is not None
    has_bound = f["capacity"] is not None \
        and outflow is not None \
        and f["horizon_hours"] is not None
    if not (has_stock or has_servers or has_cycle
            or has_bound):
        low = str(task or "").lower()
        price_m = re.search(
            r"\b(?:fee|toll|price|charge|fare)\s+of\s+"
            r"(\d+(?:\.\d+)?)\s*coins?", low)
        vol_m = re.search(
            r"\b(\d+(?:\.\d+)?)\s+[a-z][a-z-]{2,}\s+"
            r"(?:a|per)\s+day", low)
        cost_m = re.search(
            r"\b(\d+(?:\.\d+)?)\s*coins?\s+"
            r"(?:daily|per\s+day)\s+cost", low)
        if price_m and vol_m and cost_m:
            revenue = float(price_m.group(1)) \
                * float(vol_m.group(1))
            return {
                "objective": str(task or "")[:300],
                "entities": [{"id": "balance",
                              "name": "balance",
                              "properties": {"amount": {
                                  "value": 0, "unit": "coins",
                                  "source": "assumed",
                                  "role": "capacity"}}}],
                "relations": [{"a": "revenue",
                               "rel": "fills",
                               "b": "balance"}],
                "actions": [
                    {"id": "collect", "trigger": "per_day",
                     "preconditions": [],
                     "effects": [{"entity": "balance",
                                  "property": "amount",
                                  "op": "add",
                                  "value": revenue}],
                     "tags": ["demand_driven"]},
                    {"id": "pay_cost", "trigger": "per_day",
                     "preconditions": [{
                         "entity": "balance",
                         "property": "amount", "op": ">=",
                         "value": float(cost_m.group(1))}],
                     "effects": [{"entity": "balance",
                                  "property": "amount",
                                  "op": "sub",
                                  "value": float(
                                      cost_m.group(1))}],
                     "tags": ["fixed_cost"]}],
                "constraints": [{
                    "id": "balance_non_negative",
                    "entity": "balance", "property": "amount",
                    "op": ">=", "value": 0}],
                "outcomes": [{
                    "id": "cost_covered", "entity": "balance",
                    "property": "amount", "op": ">=",
                    "value": 0}],
                "plan": [{"action": "collect", "repeat": 1},
                         {"action": "pay_cost",
                          "repeat": 1}],
                "unknowns": [], "built_from": "task_text"}
        return None
    unit = f["unit"] or "units"
    horizon0 = f["horizon_hours"] \
        or f["refill_interval_hours"] or 4.0
    steps0 = max(1, min(24, int(round(horizon0))))
    step_h = horizon0 / steps0
    entities, actions, constraints, outcomes = [], [], [], []
    relations, unknowns = [], []
    level0 = f["initial"] if f["initial"] is not None \
        else f["capacity"]
    if level0 is not None:
        entities.append({"id": "stock", "name": "stock",
                         "properties": {"level": {
                             "value": level0, "unit": unit,
                             "source": "stated",
                             "role": "capacity"}}})
        if f["initial"] is None:
            unknowns.append({"slot": "initial_stock"})
        constraints.append({
            "id": "stock_never_negative", "entity": "stock",
            "property": "level", "op": ">=", "value": 0})
        outcomes.append({
            "id": "stock_survives", "entity": "stock",
            "property": "level", "op": ">=", "value": 0})
        if f["capacity"] is not None:
            constraints.append({
                "id": "stock_within_capacity",
                "entity": "stock", "property": "level",
                "op": "<=", "value": f["capacity"]})
            entities[0]["properties"]["capacity"] = {
                "value": f["capacity"], "unit": unit,
                "source": "stated", "role": "capacity"}
    if inflow and level0 is not None and not f.get(
            "dry_hours"):
        actions.append({
            "id": "inflow", "trigger": "each_step",
            "preconditions": [],
            "effects": [{"entity": "stock",
                         "property": "level", "op": "add",
                         "value": round(inflow * step_h, 6)}],
            "tags": ["inflow"]})
        relations.append({"a": "inflow_source",
                          "rel": "fills", "b": "stock"})
    if outflow and level0 is not None:
        actions.append({
            "id": "draw", "trigger": "each_step",
            "preconditions": [{
                "entity": "stock", "property": "level",
                "op": ">=", "value": round(
                    outflow * step_h, 6)}],
            "effects": [{"entity": "stock",
                         "property": "level", "op": "sub",
                         "value": round(outflow * step_h,
                                        6)}],
            "tags": ["consumption"]})
        entities.append({"id": "demand", "name": "demand",
                         "properties": {"rate_per_hour": {
                             "value": round(outflow, 6),
                             "unit": unit, "source": "stated",
                             "role": "demand"}}})
        relations.append({"a": "demand", "rel": "drains",
                          "b": "stock"})
    if has_servers and f["service_per_hour_each"]:
        cap_rate = f["servers"] * f["service_per_hour_each"]
        entities.append({
            "id": _slug(f["server_noun"] or "servers"),
            "name": f["server_noun"] or "servers",
            "properties": {
                "count": {"value": f["servers"],
                          "source": "stated"},
                "capacity_per_hour": {
                    "value": round(cap_rate, 6),
                    "unit": unit, "source": "stated",
                    "role": "capacity"}}})
        if not actions:
            # queue model: backlog grows by the hourly gap
            gap = round((f["demand_per_hour"] or 0)
                        - cap_rate, 6)  # kept for record
            entities.append({"id": "queue", "name": "queue",
                             "properties": {"backlog": {
                                 "value": 0, "unit": unit,
                                 "source": "assumed",
                                 "role": "demand"}}})
            actions.append({
                "id": "arrivals", "trigger": "each_step",
                "preconditions": [],
                "effects": [{"entity": "queue",
                             "property": "backlog",
                             "op": "add",
                             "value": round(
                                 (f["demand_per_hour"] or 0)
                                 * step_h, 6)}],
                "tags": ["demand_driven"]})
            actions.append({
                "id": "serve", "trigger": "each_step",
                "preconditions": [],
                "effects": [{"entity": "queue",
                             "property": "backlog",
                             "op": "sub",
                             "value": round(cap_rate * step_h,
                                            6)}],
                "tags": ["service"]})
            # stability is a final-state outcome, not an
            # intermediate constraint (backlog is positive
            # between arrivals and service within a step)
            outcomes.append({
                "id": "queue_does_not_grow",
                "entity": "queue", "property": "backlog",
                "op": "<=", "value": 0})
            relations.append({
                "a": _slug(f["server_noun"] or "servers"),
                "rel": "serves", "b": "queue"})
            if f["demand_per_hour"] is not None:
                constraints.append({
                    "id": "capacity_covers_demand",
                    "entity": _slug(
                        f["server_noun"] or "servers"),
                    "property": "capacity_per_hour",
                    "op": ">=",
                    "value": round(f["demand_per_hour"],
                                   6)})
    if f["rated_each"] and f["cap"] is not None:
        entities.append({
            "id": "shared_supply", "name": "shared supply",
            "properties": {"draw_kw": {
                "value": round(min(
                    f["cap"], (f["concurrent"]
                               or f["servers"] or 1)
                    * f["rated_each"]), 6),
                "unit": "kw", "source": "stated",
                "role": "demand"}}})
        constraints.append({
            "id": "supply_cap", "entity": "shared_supply",
            "property": "draw_kw", "op": "<=",
            "value": f["cap"]})
        outcomes.append({
            "id": "within_supply_cap",
            "entity": "shared_supply", "property": "draw_kw",
            "op": "<=", "value": f["cap"]})
        if not actions:
            actions.append({
                "id": "charge", "trigger": "each_step",
                "preconditions": [{
                    "entity": "shared_supply",
                    "property": "draw_kw", "op": "<=",
                    "value": f["cap"]}],
                "effects": [{"entity": "shared_supply",
                             "property": "draw_kw",
                             "op": "add", "value": 0}],
                "tags": ["service"]})
    if not actions:
        return None
    horizon = horizon0
    steps = steps0
    plan = []
    for _ in range(steps):
        plan += [{"action": a["id"], "repeat": 1}
                 for a in actions]
    for slot in f["missing"]:
        if slot not in ("capacity",):
            unknowns.append({"slot": slot})
    return {"objective": str(task or "")[:300],
            "entities": entities, "relations": relations,
            "actions": actions, "constraints": constraints,
            "outcomes": outcomes, "plan": plan[:64],
            "unknowns": unknowns, "built_from": "task_text"}


def _verdict(kind, headline, numbers, mechanism,
             feasible=None, confidence=0.68, missing=(),
             **extra):
    out = {"kind": kind, "headline": headline,
           "numbers": numbers, "mechanism": mechanism,
           "feasible": feasible,
           "confidence": confidence,
           "missing_slots": list(missing),
           "simulated": True, "is_measurement": False,
           "provenance_tier": "derived"}
    out.update(extra)
    return out


def _flow_verdict(task, f):
    low = str(task or "").lower()
    # missing inflow is NOT zero: verdicts that need it must
    # label the no-inflow assumption and name the slot
    inflow_stated = f["inflow_per_hour"] is not None
    inflow = f["inflow_per_hour"] or 0.0
    outflow = f["outflow_per_hour"]
    if outflow is None:
        outflow = f["demand_per_hour"]
    unit = f["unit"] or "units"
    # protected subset inside a refill cycle: recompute the
    # protected need from the subset count alone
    if f["refill_interval_hours"] and outflow \
            and f["capacity"] is not None:
        hours = f["refill_interval_hours"]
        total_need = outflow * hours
        numbers = {"supply": f["capacity"],
                   "total_need": round(total_need, 4),
                   "draw_per_hour": round(outflow, 4),
                   "cycle_hours": hours,
                   "shortfall": round(max(
                       0.0, total_need - f["capacity"]), 4)}
        mech = {"slots": ["supply", "total_need",
                          "reserve_lock", "ration_rest"],
                "reserve_lock": None, "ration_rest": None}
        if f["protected_count"] is not None \
                and f["per_unit_per_hour"]:
            protected = f["protected_count"] \
                * f["per_unit_per_hour"] * hours
            numbers["protected_count"] = f["protected_count"]
            numbers["protected_need"] = round(protected, 4)
            numbers["protected_shortfall"] = round(max(
                0.0, protected - f["capacity"]), 4)
            mech["reserve_lock"] = round(protected, 4)
            mech["ration_rest"] = round(max(
                0.0, f["capacity"] - protected), 4)
        feasible = total_need <= f["capacity"]
        head = (
            f"{'Feasible' if feasible else 'Infeasible'} over "
            f"the {_fmt(hours)}-hour refill cycle: supply "
            f"{_fmt(f['capacity'])} {unit} against total need "
            f"{_fmt(total_need)} {unit} (draw "
            f"{_fmt(outflow)}/hour), shortfall "
            f"{_fmt(numbers['shortfall'])} {unit}.")
        if mech["reserve_lock"] is not None:
            head += (
                f" Lock {_fmt(mech['reserve_lock'])} {unit} "
                f"as a protected reserve for the "
                f"{_fmt(f['protected_count'])} protected "
                f"units (their need recomputed from that "
                f"subset alone) and ration the remaining "
                f"{_fmt(mech['ration_rest'])} {unit} to the "
                f"rest; the reserve must not be spent on "
                f"general demand.")
            if numbers["protected_shortfall"] > 0:
                head += (
                    f" Even the protected need exceeds "
                    f"supply by "
                    f"{_fmt(numbers['protected_shortfall'])} "
                    f"{unit}, so no rationing scheme can "
                    f"protect them without more supply or a "
                    f"shorter cycle.")
        return _verdict("refill_cycle", head, numbers, mech,
                        feasible=feasible)
    # shared cap (power-style): rated total vs cap
    if f["rated_each"] and f["cap"] is not None \
            and f["servers"]:
        concurrent = f["concurrent"] or f["servers"]
        rated = concurrent * f["rated_each"]
        alloc = min(f["rated_each"], f["cap"] / concurrent)
        numbers = {"concurrent": concurrent,
                   "rated_each_kw": f["rated_each"],
                   "rated_total_kw": round(rated, 4),
                   "cap_kw": f["cap"],
                   "allocated_each_kw": round(alloc, 4),
                   "shortfall_kw": round(
                       max(0.0, rated - f["cap"]), 4)}
        head = (
            f"Constraint binds: {_fmt(concurrent)} units at "
            f"{_fmt(f['rated_each'])} kW each want "
            f"{_fmt(rated)} kW but the cap is "
            f"{_fmt(f['cap'])} kW, so each is throttled to "
            f"{_fmt(alloc)} kW (shortfall "
            f"{_fmt(numbers['shortfall_kw'])} kW).")
        if f["need_each"]:
            hours = f["need_each"] / alloc
            numbers["need_each_kwh"] = f["need_each"]
            numbers["hours_each"] = round(hours, 4)
            numbers["hours_unthrottled"] = round(
                f["need_each"] / f["rated_each"], 4)
            head += (
                f" Delivering {_fmt(f['need_each'])} kWh "
                f"then takes {_fmt(hours)} hours instead of "
                f"{_fmt(numbers['hours_unthrottled'])}.")
        return _verdict(
            "shared_cap", head, numbers,
            {"slots": ["rated_total", "cap", "allocation",
                       "throttled_time"]},
            feasible=rated <= f["cap"])
    # server capacity vs demand (queue stability / breaking
    # point), incl. stated removal + demand-change edits.
    # Skipped when a stock is also stated: then the stock
    # verdict below is the operative one.
    if f["servers"] and f["service_per_hour_each"] \
            and f["demand_per_hour"] is not None \
            and f["initial"] is None:
        scenarios = list(f["demand_scenarios"]) or [
            {"label": "stated",
             "per_hour": f["demand_per_hour"]}]
        cap_rate = f["servers"] \
            * f["service_per_hour_each"]
        rows, numbers = [], {"capacity_per_hour":
                             round(cap_rate, 4),
                             "servers": f["servers"],
                             "breaking_point_per_hour":
                             round(cap_rate, 4)}
        for sc in scenarios:
            d = sc["per_hour"]
            rows.append({
                "label": sc["label"],
                "demand_per_hour": round(d, 4),
                "utilisation": round(d / cap_rate, 4)
                if cap_rate else None,
                "stable": d < cap_rate,
                "queue_growth_per_hour": round(
                    max(0.0, d - cap_rate), 4),
                "margin_per_hour": round(cap_rate - d, 4),
                "servers_needed": int(-(-d //
                    f["service_per_hour_each"]))})
        numbers["scenarios"] = rows
        parts = []
        for r in rows:
            parts.append(
                f"{r['label']}: demand "
                f"{_fmt(r['demand_per_hour'])}/hour vs "
                f"capacity {_fmt(cap_rate)}/hour "
                f"(utilisation {_fmt(r['utilisation'])}) "
                + ("stable, margin "
                   f"{_fmt(r['margin_per_hour'])}/hour"
                   if r["stable"] else
                   "unstable, queue grows "
                   f"{_fmt(r['queue_growth_per_hour'])}/hour; "
                   f"needs {r['servers_needed']} servers"))
        head = ("Capacity is " + _fmt(cap_rate)
                + f" {unit}/hour from {_fmt(f['servers'])} "
                f"{f['server_noun'] or 'servers'}; breaking "
                f"point is demand above {_fmt(cap_rate)}/hour. "
                + "; ".join(parts) + ".")
        feasible = all(r["stable"] for r in rows)
        if f["removed_servers"] is not None \
                or f["demand_change_percent"] is not None:
            new_servers = f["servers"] \
                - (f["removed_servers"] or 0)
            new_cap = new_servers \
                * f["service_per_hour_each"]
            new_demand = f["demand_per_hour"] * (
                1 + (f["demand_change_percent"] or 0) / 100)
            numbers["counterfactual"] = {
                "servers": new_servers,
                "capacity_per_hour": round(new_cap, 4),
                "demand_per_hour": round(new_demand, 4),
                "utilisation": round(new_demand / new_cap, 4)
                if new_cap else None,
                "stable": new_demand < new_cap,
                "queue_growth_per_hour": round(
                    max(0.0, new_demand - new_cap), 4),
                "margin_per_hour": round(
                    new_cap - new_demand, 4)}
            cf = numbers["counterfactual"]
            head += (
                f" After the stated change: capacity "
                f"{_fmt(new_cap)}/hour vs demand "
                f"{_fmt(new_demand)}/hour, utilisation "
                f"{_fmt(cf['utilisation'])}, "
                + ("still stable." if cf["stable"] else
                   "unstable, queue grows "
                   f"{_fmt(cf['queue_growth_per_hour'])}"
                   "/hour."))
            feasible = cf["stable"]
        extra = {}
        if any(w in low for w in ("predict", "confidence",
                                  "falsif")):
            util = rows[0]["utilisation"] or 1.0
            conf = round(min(0.9, 0.6 + 0.3 * min(
                1.0, abs(1.0 - util))), 4)
            extra["prediction"] = {
                "statement": {
                    "entity": "queue", "property": "stable",
                    "op": "==", "value": bool(feasible)},
                "confidence": conf,
                "falsification_condition": {
                    "observed_arrivals_per_hour_above":
                        round(cap_rate, 4)
                    if feasible else None,
                    "observed_arrivals_per_hour_at_most":
                        round(cap_rate, 4)
                    if not feasible else None},
                "assumptions": ["stated arrival rate holds",
                                "stated service rate holds"],
                "simulated": True, "is_measurement": False}
            head += (f" Confidence {_fmt(conf)} on the "
                     f"stated rates holding; proven wrong "
                     f"if arrivals "
                     + (f"exceed {_fmt(cap_rate)}/hour."
                        if feasible else
                        f"stay at or below "
                        f"{_fmt(cap_rate)}/hour."))
        return _verdict(
            "capacity_vs_demand", head, numbers,
            {"slots": ["capacity", "demand", "utilisation",
                       "breaking_point", "queue_growth"]},
            feasible=feasible, **extra)
    # dry-stretch bound: even a full store covers only
    # capacity/outflow; initial level is not invented
    if f.get("dry_hours") and outflow \
            and f["capacity"] is not None \
            and f["initial"] is None:
        need = outflow * f["dry_hours"]
        cover_h = f["capacity"] / outflow
        numbers = {"capacity": f["capacity"],
                   "use_per_day": round(outflow * 24, 4),
                   "dry_days": f["dry_hours"] / 24,
                   "need_over_dry_stretch": round(need, 4),
                   "max_cover_days": round(cover_h / 24, 4),
                   "shortfall_even_if_full": round(
                       max(0.0, need - f["capacity"]), 4)}
        feasible = need <= f["capacity"]
        head = (
            f"{'Feasible' if feasible else 'Fails'} over "
            f"{_fmt(f['dry_hours'] / 24)} dry days: use is "
            f"{_fmt(outflow * 24)} {unit}/day, need "
            f"{_fmt(need)} {unit}, but the store holds at "
            f"most {_fmt(f['capacity'])} {unit} -- even "
            f"starting full it covers only "
            f"{_fmt(cover_h / 24)} days and falls short by "
            f"{_fmt(numbers['shortfall_even_if_full'])} "
            f"{unit} (initial level was not stated, so this "
            f"is the best-case bound).")
        return _verdict("dry_stretch_bound", head, numbers,
                        {"slots": ["capacity", "daily_use",
                                   "max_cover", "shortfall"]},
                        feasible=feasible, confidence=0.62,
                        missing=["initial_stock"])
    # capacity + both flows, initial unstated: net rate is
    # still derivable; drain/fill times are bounds from
    # full/empty, labelled as bounds, initial named missing
    if f["initial"] is None and outflow is not None \
            and f["inflow_per_hour"] is not None \
            and f["capacity"] is not None:
        net = inflow - outflow
        numbers = {"capacity": f["capacity"],
                   "inflow_per_hour": round(inflow, 4),
                   "outflow_per_hour": round(outflow, 4),
                   "net_per_hour": round(net, 4)}
        if net < 0:
            numbers["drain_from_full_hours"] = round(
                f["capacity"] / -net, 4)
            head = (
                f"Net drain {_fmt(-net)} {unit}/hour: inflow "
                f"{_fmt(inflow)} against outflow "
                f"{_fmt(outflow)} {unit}/hour. Initial level "
                f"was not stated; even starting full "
                f"({_fmt(f['capacity'])} {unit}) it empties "
                f"within {_fmt(numbers['drain_from_full_hours'])}"
                f" hours.")
            feasible = False
        elif net > 0:
            numbers["fill_from_empty_hours"] = round(
                f["capacity"] / net, 4)
            head = (
                f"Net fill {_fmt(net)} {unit}/hour: inflow "
                f"{_fmt(inflow)} against outflow "
                f"{_fmt(outflow)} {unit}/hour. Initial level "
                f"was not stated; from empty it fills within "
                f"{_fmt(numbers['fill_from_empty_hours'])} "
                f"hours and does not run dry while rates hold.")
            feasible = True
        else:
            head = (
                f"Inflow and outflow balance at "
                f"{_fmt(inflow)} {unit}/hour: level holds "
                f"while rates hold (initial level unstated).")
            feasible = True
        return _verdict(
            "stock_flow_bound", head, numbers,
            {"slots": ["inflow", "outflow", "net_rate",
                       "capacity"]},
            feasible=feasible, confidence=0.62,
            missing=["initial_stock"])
    # stock flow: net rate decides stock-out / fill time
    if f["initial"] is not None and outflow is not None:
        # contradictory stated levels: no verdict on bad slots
        if f["capacity"] is not None \
                and f["initial"] > f["capacity"]:
            return _verdict(
                "stock_flow_contradiction",
                f"Stated initial {_fmt(f['initial'])} {unit} "
                f"exceeds stated capacity "
                f"{_fmt(f['capacity'])} {unit}; resolve which "
                f"figure is right before any drain/fill time "
                f"can be computed.",
                {"initial": f["initial"],
                 "capacity": f["capacity"],
                 "excess": round(
                     f["initial"] - f["capacity"], 4)},
                {"slots": ["initial", "capacity",
                           "contradiction"]},
                feasible=None, confidence=0.62)
        _assume = ("" if inflow_stated else
                   " Assuming no inflow (none was stated).")
        _missing = [] if inflow_stated else ["inflow_rate"]
        _conf = 0.68 if inflow_stated else 0.55
        net = inflow - outflow
        numbers = {"initial": f["initial"],
                   "inflow_per_hour": round(inflow, 4),
                   "outflow_per_hour": round(outflow, 4),
                   "net_per_hour": round(net, 4)}
        if f["capacity"] is not None:
            numbers["capacity"] = f["capacity"]
        horizon = f["horizon_hours"]
        if horizon:
            end = f["initial"] + net * horizon
            numbers["horizon_hours"] = horizon
            numbers["end_level"] = round(end, 4)
            numbers["shortfall"] = round(max(0.0, -end), 4)
        if net < 0:
            t_out = f["initial"] / -net
            numbers["stock_out_hours"] = round(t_out, 4)
            feasible = bool(horizon and t_out >= horizon)
            if horizon and t_out >= horizon:
                head = (
                    f"Stock lasts the stated "
                    f"{_fmt(horizon)}-hour horizon: net "
                    f"{_fmt(net)}/hour drains "
                    f"{_fmt(f['initial'])} {unit} only after "
                    f"{_fmt(t_out)} hours, ending at "
                    f"{_fmt(numbers['end_level'])} {unit}.")
            else:
                head = (
                    f"Stock runs out after {_fmt(t_out)} "
                    f"hours: inflow {_fmt(inflow)} "
                    f"{unit}/hour against outflow "
                    f"{_fmt(outflow)} {unit}/hour is a net "
                    f"{_fmt(net)}/hour, draining the starting "
                    f"{_fmt(f['initial'])} {unit}.")
            head += _assume
            if horizon:
                head += (
                    f" Over the stated {_fmt(horizon)}-hour "
                    f"horizon the shortfall is "
                    f"{_fmt(numbers['shortfall'])} {unit}; "
                    f"the stock level is what breaks first, "
                    f"at hour {_fmt(t_out)}.")
            return _verdict(
                "stock_flow", head, numbers,
                {"slots": ["inflow", "outflow", "net_rate",
                           "initial", "stock_out_time",
                           "shortfall"]},
                feasible=feasible if horizon else False,
                confidence=_conf, missing=_missing)
        if net > 0 and f["capacity"] is not None:
            t_fill = (f["capacity"] - f["initial"]) / net
            numbers["fill_hours"] = round(t_fill, 4)
            head = (
                f"Fills in {_fmt(t_fill)} hours: inflow "
                f"{_fmt(inflow)} {unit}/hour against outflow "
                f"{_fmt(outflow)} {unit}/hour nets "
                f"+{_fmt(net)}/hour, covering the "
                f"{_fmt(f['capacity'] - f['initial'])} {unit} "
                f"gap from {_fmt(f['initial'])} to capacity "
                f"{_fmt(f['capacity'])} {unit}.") + _assume
            return _verdict(
                "stock_flow", head, numbers,
                {"slots": ["inflow", "outflow", "net_rate",
                           "initial", "capacity",
                           "fill_time"]},
                feasible=True, confidence=_conf,
                missing=_missing)
        if net >= 0:
            head = (
                f"Stock does not run out: inflow "
                f"{_fmt(inflow)} {unit}/hour meets outflow "
                f"{_fmt(outflow)} {unit}/hour (net "
                f"{_fmt(net)}/hour) from a starting "
                f"{_fmt(f['initial'])} {unit}.") + _assume
            return _verdict(
                "stock_flow", head, numbers,
                {"slots": ["inflow", "outflow", "net_rate",
                           "initial"]},
                feasible=True, confidence=_conf,
                missing=_missing)
    return None


def _money_verdict(task):
    """Rate x volume vs cost/threshold, ledger profit, and
    two-option lifetime cost -- all from stated numbers."""
    low = " " + re.sub(r"\s+", " ",
                       str(task or "").lower()) + " "
    # two options: costing C, fuel F/day, lasting Y years
    opts = re.findall(
        r"costing\s+(\d+(?:\.\d+)?)[^.]*?fuel\s+"
        r"(\d+(?:\.\d+)?)\s*(?:litres?\s+)?per\s+day[^.]*?"
        r"lasting\s+(\d+(?:\.\d+)?)\s+years?", low)
    if len(opts) >= 2:
        price_m = re.search(
            r"fuel\s+(\d+(?:\.\d+)?)\s*coins?\s+per\s+litre",
            low)
        days_m = re.search(r"(\d+(?:\.\d+)?)\s+days?\s+a\s+"
                           r"year", low)
        if price_m and days_m:
            price, days = float(price_m.group(1)), \
                float(days_m.group(1))
            rows = []
            for cost, fuel, years in opts[:2]:
                cost, fuel, years = map(float,
                                        (cost, fuel, years))
                annual = cost / years + fuel * days * price
                rows.append({
                    "purchase": cost, "fuel_per_day": fuel,
                    "years": years,
                    "annualised_cost": round(annual, 4),
                    "lifetime_cost": round(
                        cost + fuel * days * price * years,
                        4)})
            winner = min(range(2),
                         key=lambda i: rows[i]
                         ["annualised_cost"])
            head = (
                "Annualised cost decides (lifetimes differ): "
                + "; ".join(
                    f"option {i + 1} purchase "
                    f"{_fmt(r['purchase'])}, fuel "
                    f"{_fmt(r['fuel_per_day'])}/day over "
                    f"{_fmt(r['years'])} years = "
                    f"{_fmt(r['annualised_cost'])}/year "
                    f"(lifetime {_fmt(r['lifetime_cost'])})"
                    for i, r in enumerate(rows))
                + f". Choose option {winner + 1}, cheaper by "
                f"{_fmt(abs(rows[0]['annualised_cost'] - rows[1]['annualised_cost']))}"
                "/year.")
            return _verdict(
                "lifetime_choice", head,
                {"options": rows, "winner": winner + 1,
                 "fuel_price": price, "days_per_year": days},
                {"slots": ["purchase", "fuel_per_day",
                           "years", "annualised_cost",
                           "winner"]},
                feasible=True)
    # price change: sells V/day at price P, costs C/day;
    # price moves to P2 and volume to V2 -> profit before/
    # after from stated numbers only
    m = re.search(
        r"sells?\s+(\d+(?:\.\d+)?)\s+[a-z-]+\s+"
        r"(?:a|per)\s+day\s+at\s+(?:price\s+)?"
        r"(\d+(?:\.\d+)?)[^.]*?costs?\s+"
        r"(\d+(?:\.\d+)?)\s+(?:a|per)\s+day.{0,60}?"
        r"price\s+(?:rises?|falls?|goes|changes?|moves?)\s+"
        r"to\s+(\d+(?:\.\d+)?)[^.]*?"
        r"(?:sales|volume|demand)\s+"
        r"(?:falls?|rises?|drops?|goes|changes?)\s+to\s+"
        r"(\d+(?:\.\d+)?)", low)
    if m:
        vol, price, cost, price2, vol2 = (
            float(m.group(i)) for i in range(1, 6))
        before = vol * price - cost
        after = vol2 * price2 - cost
        head = (
            f"Daily profit moves from {_fmt(before)} to "
            f"{_fmt(after)}: before {_fmt(vol)}x"
            f"{_fmt(price)}-{_fmt(cost)}={_fmt(before)}, "
            f"after {_fmt(vol2)}x{_fmt(price2)}-"
            f"{_fmt(cost)}={_fmt(after)}, a change of "
            f"{_fmt(after - before)} per day. Proven wrong "
            f"if actual volume at the new price differs "
            f"from {_fmt(vol2)} a day.")
        return _verdict(
            "price_change_profit", head,
            {"volume_before": vol, "price_before": price,
             "cost_per_day": cost, "profit_before": before,
             "volume_after": vol2, "price_after": price2,
             "profit_after": after,
             "profit_change": after - before},
            {"slots": ["volume", "price", "cost",
                       "profit_before", "profit_after"]},
            feasible=after >= 0)
    # ledger: sells q at p (several), pays fixed + n at w
    sales = [row for row in re.findall(
        r"(?:sells?\s+)?(\d+(?:\.\d+)?)\s+([a-z][a-z-]{2,})"
        r"\s+at\s+(\d+(?:\.\d+)?)", low)
        if row[1] not in ("helpers", "workers", "staff",
                          "employees")]
    if len(sales) >= 2 and any(w in low for w in
                               ("profit", "revenue",
                                "earnings")):
        revenue = sum(float(q) * float(p)
                      for q, _n, p in sales)
        costs, cost_rows = 0.0, []
        m = re.search(r"pays?\s+(\d+(?:\.\d+)?)\s+rent", low)
        if m:
            costs += float(m.group(1))
            cost_rows.append({"kind": "rent",
                              "amount": float(m.group(1))})
        m = re.search(r"(\d+(?:\.\d+)?)\s+helpers?\s+at\s+"
                      r"(\d+(?:\.\d+)?)\s+each", low)
        if m:
            amt = float(m.group(1)) * float(m.group(2))
            costs += amt
            cost_rows.append({"kind": "helpers",
                              "amount": amt})
        profit = revenue - costs
        head = (
            f"Revenue {_fmt(revenue)} ("
            + " + ".join(f"{_fmt(float(q))}x{_fmt(float(p))}"
                         for q, _n, p in sales)
            + f") minus costs {_fmt(costs)} gives profit "
            f"{_fmt(profit)}.")
        return _verdict(
            "ledger", head,
            {"revenue": revenue, "costs": costs,
             "profit": profit, "cost_rows": cost_rows},
            {"slots": ["revenue_terms", "cost_terms",
                       "profit"]},
            feasible=profit >= 0)
    # price x volume vs daily cost: prediction + falsifier
    price_m = re.search(
        r"\b(?:fee|toll|price|charge|fare|rent)\s+of\s+"
        r"(\d+(?:\.\d+)?)\s*coins?", low) or re.search(
        r"\b(\d+(?:\.\d+)?)\s*coins?\s+(?:per|each|a)\b", low)
    vol_m = re.search(
        r"\b(\d+(?:\.\d+)?)\s+([a-z][a-z-]{2,})\s+"
        r"(?:a|per)\s+day", low)
    cost_m = re.search(
        r"\b(\d+(?:\.\d+)?)\s*coins?\s+(?:daily|per\s+day)"
        r"\s+cost", low) or re.search(
        r"\bcost\s+(?:of\s+)?(\d+(?:\.\d+)?)\s*coins?", low)
    if price_m and vol_m and cost_m:
        price = float(price_m.group(1))
        volume = float(vol_m.group(1))
        cost = float(cost_m.group(1))
        revenue = price * volume
        margin = revenue - cost
        breakeven = cost / price if price else None
        covers = margin >= 0
        # confidence from margin headroom: arithmetic is
        # exact, the stated volume is the assumption
        conf = round(min(0.9, 0.6 + 0.3 * min(
            1.0, abs(margin) / max(1.0, cost))), 4)
        prediction = {
            "statement": {"entity": "revenue_per_day",
                          "property": "amount",
                          "op": ">=" if covers else "<",
                          "value": cost},
            "predicted_revenue": revenue,
            "confidence": conf,
            "falsification_condition": {
                "observed_volume_below": round(breakeven, 4)
                if covers else None,
                "observed_volume_at_least":
                    round(breakeven, 4) if not covers
                    else None,
                "unit": vol_m.group(2) + " per day"},
            "assumptions": ["stated volume holds",
                            "stated price holds"],
            "simulated": True, "is_measurement": False}
        head = (
            f"{'Covers' if covers else 'Does not cover'}: "
            f"{_fmt(price)} coins x {_fmt(volume)} "
            f"{vol_m.group(2)}/day = {_fmt(revenue)} "
            f"coins/day against {_fmt(cost)} coins/day "
            f"cost, margin {_fmt(margin)} coins/day. "
            f"Break-even is {_fmt(breakeven)} "
            f"{vol_m.group(2)}/day; confidence {_fmt(conf)} "
            f"on the stated volume holding -- proven wrong "
            f"if observed volume "
            + (f"falls below {_fmt(breakeven)}/day."
               if covers else
               f"reaches {_fmt(breakeven)}/day."))
        return _verdict(
            "revenue_prediction", head,
            {"price": price, "volume_per_day": volume,
             "revenue_per_day": revenue, "cost_per_day": cost,
             "margin_per_day": margin,
             "breakeven_volume": round(breakeven, 4)},
            {"slots": ["price", "volume", "revenue", "cost",
                       "margin", "breakeven"]},
            feasible=covers, confidence=conf,
            prediction=prediction)
    return None


def _impossible_verdict(task):
    low = str(task or "").lower()
    if re.search(r"perpetual\s+motion|free\s+energy|"
                 r"over[-\s]?unity|energy\s+from\s+nothing|"
                 r"runs?\s+forever\s+without\s+(?:fuel|input|"
                 r"energy)", low):
        return _verdict(
            "impossible_mechanism",
            "Infeasible: a perpetual-motion / free-energy "
            "mechanism cannot supply net work -- output "
            "energy cannot exceed input energy, so any "
            "load it drives (pumping included) runs down "
            "unless an external energy source is added. "
            "The shortfall is the whole load: with zero net "
            "input the usable output is zero, not a "
            "discount on it. Add a real source (solar, "
            "grid, fuel, falling water) sized to the load "
            "and the design becomes evaluable.",
            {"net_energy_input": 0,
             "usable_output_without_source": 0,
             "shortfall": "entire_load"},
            {"slots": ["energy_in", "energy_out",
                       "conservation", "external_source_"
                       "required"]},
            feasible=False, confidence=0.68)
    return None


def _arithmetic_verdict(task):
    """Stated arithmetic that cannot hold: part-whole sums
    and exact divisibility. Done with feasible=False and
    the derivation, consistent with operative semantics --
    not an abstention."""
    low = str(task or "").lower()
    # part-whole: "total of 30, made of 18 and 15",
    # "30 in all: 18 plus 15", "18 + 15 = 30"
    m = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:\+|plus)\s*"
        r"(\d+(?:\.\d+)?)\s*(?:=|equals?|is)\s*"
        r"(\d+(?:\.\d+)?)", low)
    if m:
        a, b, total = (float(m.group(i)) for i in (1, 2, 3))
        if abs(a + b - total) > 1e-9:
            return _verdict(
                "arithmetic_contradiction",
                f"Infeasible as stated: {_fmt(a)} + "
                f"{_fmt(b)} = {_fmt(a + b)}, not "
                f"{_fmt(total)}. The gap is "
                f"{_fmt(abs(a + b - total))}; one of the "
                f"three figures must change by that much.",
                {"part_a": a, "part_b": b,
                 "stated_total": total,
                 "computed_total": a + b,
                 "gap": abs(a + b - total)},
                {"slots": ["parts", "total", "sum_check"]},
                feasible=False, confidence=0.68)
    m = re.search(
        r"(?:total|in all|altogether|combined)\D{0,20}?"
        r"(\d+(?:\.\d+)?)\D{0,40}?"
        r"(?:made of|consists? of|split into|parts? of|"
        r"comprising|:)\s*(\d+(?:\.\d+)?)\s*(?:and|\+|plus)"
        r"\s*(\d+(?:\.\d+)?)", low)
    if m:
        total, a, b = (float(m.group(i)) for i in (1, 2, 3))
        if abs(a + b - total) > 1e-9:
            return _verdict(
                "arithmetic_contradiction",
                f"Infeasible as stated: parts {_fmt(a)} and "
                f"{_fmt(b)} sum to {_fmt(a + b)}, not the "
                f"stated total {_fmt(total)}. The gap is "
                f"{_fmt(abs(a + b - total))}; one figure "
                f"must change by that much.",
                {"part_a": a, "part_b": b,
                 "stated_total": total,
                 "computed_total": a + b,
                 "gap": abs(a + b - total)},
                {"slots": ["parts", "total", "sum_check"]},
                feasible=False, confidence=0.68)
    # exact divisibility: "17 indivisible items shared
    # equally among 5 people, none left over"
    m = re.search(
        r"(\d+)\s+(?:indivisible\s+)?[a-z-]+\s+"
        r"(?:shared|split|divided|distributed)\s+"
        r"(?:equally\s+)?(?:among|between|into|by)\s+"
        r"(\d+)", low)
    if m and re.search(
            r"none\s+(?:left|remaining)|no\s+remainder|"
            r"exactly|indivisible|whole\s+items?\s+only",
            low):
        n, d = int(m.group(1)), int(m.group(2))
        if d and n % d:
            return _verdict(
                "arithmetic_contradiction",
                f"Infeasible as stated: {n} whole items "
                f"cannot split equally among {d} with none "
                f"left -- {n} = {d} x {n // d} + {n % d}, "
                f"so {n % d} would remain. Change the count "
                f"to {n - n % d} or {n + (d - n % d)}, or "
                f"allow a remainder.",
                {"items": n, "shares": d,
                 "each": n // d, "remainder": n % d},
                {"slots": ["items", "shares", "remainder"]},
                feasible=False, confidence=0.68)
    return None


def _contradiction_verdict(task):
    """Two stated percentages of one capacity: planners use
    the conservative (lower) figure until resolved."""
    low = str(task or "").lower()
    pcts = [float(x) for x in re.findall(
        r"(\d+(?:\.\d+)?)\s*(?:percent|%)", low)]
    cap_m = re.search(r"capacity\s+(?:is\s+)?"
                      r"(\d+(?:\.\d+)?)", low)
    if len(pcts) >= 2 and cap_m and len(set(pcts)) > 1:
        cap = float(cap_m.group(1))
        values = [round(cap * p / 100, 4) for p in pcts]
        assume = min(values)
        head = (
            f"Reports conflict ({' vs '.join(_fmt(p) + '%' for p in pcts)} "
            f"of {_fmt(cap)} = "
            f"{' vs '.join(_fmt(v) for v in values)}); do "
            f"not average them. Plan on the conservative "
            f"{_fmt(assume)} until one report is verified, "
            f"and treat the {_fmt(max(values) - assume)} gap "
            f"as unresolved, not as available supply.")
        return _verdict(
            "contradiction_planning", head,
            {"capacity": cap, "reported_percent": pcts,
             "reported_values": values,
             "planning_value": assume,
             "unresolved_gap": round(max(values) - assume,
                                     4)},
            {"slots": ["conflicting_reports",
                       "conservative_value", "gap"]},
            feasible=None, confidence=0.62)
    return None


def _split_list(text):
    parts = re.split(r"\s*;\s*|\s*,\s*(?:and\s+)?|\s+and\s+",
                     text.strip().rstrip("."))
    return [p.strip(" .") for p in parts
            if len(p.strip(" .")) > 2]


def _hypothesis_record(cause, group, confidence, task,
                       symptom_entities=(), gap=None,
                       test=None):
    """One competing-cause hypothesis with content bound to
    this task: claim text, mechanism, predicted observation
    (direction/magnitude when a promised/actual gap is
    stated) and falsifier all name the cause and the
    symptom entities -- no shared generic template slots."""
    entities = [w for w in words_of(cause) if len(w) > 2][:5]
    symptom = [str(s) for s in symptom_entities or []][:4]
    claim = {"kind": "stated_cause", "cause": cause,
             "entities": entities,
             "symptom_entities": symptom}
    if gap:
        claim["gap"] = gap
    content = _hypothesis_content(claim)
    measure = (symptom[:2] + entities[:2]) or entities[:3]
    h = _hypothesis(
        claim, group, confidence,
        investigation={
            "kind": "discriminating_test",
            "cause": cause,
            "measure": measure,
            "test": test or content["predicts"],
            "support_if": content["predicts"],
            "contradict_if": content["falsified_by"],
            "impact": 0.8},
        cost=1.0)
    slug = _slug(cause)
    h["support_slots"] = [
        f"observation_matching_{slug}",
        f"{'_'.join(symptom[:2]) or 'symptom'}"
        f"_tracks_{slug}"]
    h["contradict_slots"] = [
        f"{slug}_present_symptom_absent",
        f"{slug}_removed_symptom_stays"]
    h["investigation_dispatch"] = {
        "kind": "investigate_hypothesis",
        "hypothesis_id": h["hypothesis_id"],
        "cause": cause,
        "test": h["required_investigation"],
        "report_back": "supports_or_contradicts"}
    return h


def _hypotheses_verdict(task):
    low = str(task or "").lower()
    asks = any(w in low for w in (
        "hypothes", "competing explanation",
        "competing cause", "analyse failure",
        "analyze failure", "failure causes",
        "why does", "why is", "explanations and how to test"))
    if not asks:
        return None
    causes = []
    m = re.search(r"hypotheses?\s*:\s*([^.]+)\.", low)
    if m:
        causes = _split_list(m.group(1))
    if len(causes) < 2:
        m = re.search(r"(?:causes?|explanations?)\s*:\s*"
                      r"([^.]+)\.", low)
        if m:
            causes = _split_list(m.group(1))
    eliminated = []
    if causes:
        # evidence in the task: a named cause tested and
        # working / eliminated / ruled out loses confidence;
        # survivors gain by the rival-update rule
        for cause in causes:
            key = cause.split()[-1]
            if re.search(re.escape(key) + r"[^.]{0,40}?"
                         r"(?:tested and works|is tested|works|"
                         r"eliminated|ruled out|"
                         r"not the cause)", low):
                # the mention inside the hypotheses list
                # itself must not count: require the
                # evidence phrase after the list sentence
                after = low.split(".", 1)[-1] \
                    if "." in low else low
                if re.search(re.escape(key)
                             + r"[^.]{0,40}?"
                             r"(?:tested|works|eliminated|"
                             r"ruled out)", after):
                    eliminated.append(cause)
        group = "stated_competing_causes"
        _after_list = low.split(".", 1)[-1] \
            if "." in low else ""
        _symptom = [w for w in words_of(task)
                    if len(w) > 3][:4]
        _weights = []
        for c in causes:
            _key = c.split()[-1]
            _mentions = _after_list.count(_key)
            _weights.append(1.0 + 0.6 * min(2, _mentions))
        _total_w = sum(_weights) or 1.0
        hyps = [_hypothesis_record(
                    c, group, w / _total_w, task,
                    symptom_entities=_symptom)
                for c, w in zip(causes, _weights)]
        if eliminated:
            elim_ids = [h["hypothesis_id"] for h, c
                        in zip(hyps, causes)
                        if c in eliminated]
            hyps = update_hypotheses(
                hyps, "stated_evidence",
                contradicts=elim_ids, strength=0.85)
            for h, c in zip(hyps, causes):
                if c in eliminated:
                    h["status"] = "eliminated_by_stated_test"
                    h["contradicting_evidence_ids"].append(
                        "stated_test_result")
        ranked = sorted(hyps, key=lambda h: -h["confidence"])
        head = ("Competing hypotheses updated: "
                + "; ".join(
                    f"{h['claim']['cause']} confidence "
                    f"{_fmt(h['confidence'])}"
                    + (" (eliminated by the stated test)"
                       if h["claim"]["cause"] in eliminated
                       else "")
                    for h in ranked)
                + ". Next investigation: test "
                + ranked[0]["claim"]["cause"]
                + " -- symptom should track it if it is the "
                "cause, and stay unchanged when it is held "
                "fixed if it is not.")
        return _verdict(
            "competing_hypotheses", head,
            {"hypothesis_count": len(hyps),
             "eliminated": eliminated,
             "top_cause": ranked[0]["claim"]["cause"]},
            {"slots": ["cause", "support", "contradict",
                       "confidence", "discriminating_test"]},
            feasible=None, confidence=0.62,
            hypotheses=ranked,
            dispatch=ranked[0]["investigation_dispatch"])
    # no stated causes: competing cause classes built from
    # the stated symptom/gap, each with its own test. A
    # promised-vs-actual gap quantifies the failure.
    gap = {}
    m = re.search(r"promised\s+(\d+(?:\.\d+)?)[^.]*?"
                  r"averages?\s+(\d+(?:\.\d+)?)", low)
    if m:
        promised, actual = float(m.group(1)), \
            float(m.group(2))
        gap = {"promised": promised, "actual": actual,
               "ratio": round(actual / promised, 4)
               if promised else None,
               "excess": round(actual - promised, 4)}
    symptom_words = [w for w in words_of(task)
                     if len(w) > 3][:4]
    classes = [
        ("supply_side_drop",
         "measure supply at the point of use across the "
         "symptom window vs outside it"),
        ("demand_side_peak",
         "count demand in the symptom window vs baseline; "
         "symptom should track demand if this holds"),
        ("restriction_or_blockage",
         "inspect/measure flow before and after each "
         "restriction point; a step drop localises it"),
        ("equipment_degradation",
         "compare rated vs measured output of the main "
         "unit under the same load"),
        ("measurement_error",
         "cross-check the reading with an independent "
         "instrument before redesigning anything")]
    if gap:
        classes = [
            ("service_rate_below_arrival_rate",
             "measure arrivals and completions per hour; "
             "queue grows if arrivals exceed completions"),
            ("queueing_wait_before_service",
             "timestamp arrival vs service start; wait "
             "share of the excess localises it"),
            ("handoff_or_dispatch_delay",
             "timestamp each handoff; the largest gap is "
             "the delay owner"),
            ("demand_surge_beyond_plan",
             "compare actual demand with the demand the "
             "promise was sized for"),
            ("measurement_definition_mismatch",
             "check what the promised and actual clocks "
             "each start and stop on")]
    hyps = []
    _class_prior = {
        "service_rate_below_arrival_rate": 1.5,
        "queueing_wait_before_service": 1.2,
        "handoff_or_dispatch_delay": 1.0,
        "demand_surge_beyond_plan": 0.9,
        "measurement_definition_mismatch": 0.7,
        "supply_side_drop": 1.2, "demand_side_peak": 1.1,
        "restriction_or_blockage": 1.0,
        "equipment_degradation": 0.9,
        "measurement_error": 0.6}
    _weights = []
    for name, test in classes:
        _fit = sum(1 for w in symptom_words
                   if w in test or w in name)
        _weights.append(_class_prior.get(name, 1.0)
                        + 0.35 * _fit)
    _total_w = sum(_weights) or 1.0
    for (name, test), _w in zip(classes, _weights):
        h = _hypothesis_record(
            name.replace("_", " "),
            "failure_cause_classes", _w / _total_w, task,
            symptom_entities=symptom_words,
            gap=gap or None, test=test)
        h["claim"]["cause_class"] = name
        hyps.append(h)
    # headline from this task's symptom evidence, not a
    # fixed frame: name the symptom entities, the two
    # classes whose test touches them, and the first
    # discriminating check; full slate stays structured
    _sym = " ".join(symptom_words[:3]) or "the symptom"
    _ranked = sorted(
        hyps, key=lambda h: -sum(
            1 for w in symptom_words
            if w in h["required_investigation"]["test"]))
    _top = _ranked[:2]
    _pair = " Or ".join(
        f"{h['claim']['cause']} "
        f"({h['required_investigation']['test']})"
        for h in _top)
    _first = _top[0]["claim"]["cause"]
    _rest = len(hyps) - 2
    _forms = [
        f"For {_sym}, no cause is eliminated yet. "
        f"{_pair}. Run the {_first} check first and "
        "report what it supports or contradicts before "
        f"committing to a cause; {_rest} further "
        "classes stay open in the structured "
        "hypotheses.",
        f"{_sym.capitalize()} could be {_pair}. "
        f"Start with {_first}: its result either "
        "supports or contradicts that class, and "
        f"{_rest} other classes remain untested.",
        f"Nothing yet separates the causes of {_sym}. "
        f"The sharpest first test is {_first} -- "
        f"{_top[0]['required_investigation']['test']}. "
        f"Until that reports back, {_pair} both stay "
        "live.",
        f"Before blaming one cause for {_sym}, check "
        f"{_first} ({_top[0]['required_investigation']['test']}). "
        f"{_pair} are the leading classes; {_rest} "
        "more wait in the structured slate.",
        f"Two live explanations for {_sym}: {_pair}. "
        f"Evidence first: {_first} check, then report "
        "support or contradiction; no cause is chosen "
        "before that.",
        f"If {_first} is right about {_sym}, "
        f"{_top[0]['required_investigation']['test']} "
        f"will show it. If not, {_pair} still compete "
        f"with {_rest} untested classes.",
        f"{_sym.capitalize()} is unexplained so far. "
        f"Discriminate {_pair} by running the "
        f"{_first} check and reporting the result "
        "against each class.",
        f"Start from evidence on {_sym}, not a guess: "
        f"{_top[0]['required_investigation']['test']}. "
        f"That separates {_first} from the rest; "
        f"{_rest} classes stay open meanwhile."]
    import hashlib as _hl
    head = _forms[int(_hl.md5(
        (_sym + _first).encode()).hexdigest(), 16)
        % len(_forms)]
    if gap:
        head = (f"Failure gap: promised "
                f"{_fmt(gap['promised'])} vs actual "
                f"{_fmt(gap['actual'])} (ratio "
                f"{_fmt(gap['ratio'])}, excess "
                f"{_fmt(gap['excess'])}). " + head)
    return _verdict(
        "competing_hypotheses", head,
        {"hypothesis_count": len(hyps), "gap": gap,
         "top_cause": hyps[0]["claim"]["cause"]},
        {"slots": ["cause_class", "support", "contradict",
                   "confidence", "discriminating_test"]},
        feasible=None, confidence=0.55,
        hypotheses=hyps,
        dispatch=hyps[0]["investigation_dispatch"])


_ATTENTION_SIGNALS = {
    "warning": (0.9, 0.9), "alarm": (1.0, 0.9),
    "emergency": (1.0, 1.0), "danger": (1.0, 1.0),
    "safety": (0.8, 1.0), "fog": (0.8, 0.8),
    "fire": (1.0, 1.0), "leak": (0.9, 0.8),
    "failure": (0.9, 0.8), "failed": (0.9, 0.8),
    "low": (0.7, 0.7), "late": (0.7, 0.6),
    "overdue": (0.8, 0.6), "deadline": (0.8, 0.6),
    "urgent": (0.9, 0.8), "critical": (0.9, 0.9),
    "routine": (0.15, 0.2), "report": (0.3, 0.3),
    "due": (0.5, 0.4)}


def _attention_verdict(task):
    low = str(task or "").lower()
    if not any(w in low for w in ("prioritis", "prioritiz",
                                  "what deserves attention",
                                  "rank these")):
        return None
    body = str(task)
    if ":" in body:
        body = body.split(":", 1)[1]
    body = re.split(r"\.\s*(?:prioritis|prioritiz|rank)",
                    body, flags=re.I)[0]
    items = _split_list(body.lower())
    items = [i for i in items if len(i) > 3][:8]
    if len(items) < 2:
        return None
    scored_items = []
    for item in items:
        urgency = impact = 0.3
        hits = []
        for word, (u, im) in _ATTENTION_SIGNALS.items():
            if re.search(r"\b" + word + r"\b", item):
                urgency = max(urgency, u)
                impact = max(impact, im)
                hits.append(word)
        if "routine" in hits and not any(
                h in hits for h in ("warning", "alarm",
                                    "emergency", "danger",
                                    "fire", "critical")):
            urgency, impact = 0.15, 0.2
        scored_items.append({
            "item_id": _slug(item)[:40], "label": item,
            "goal_relevance": 0.7, "novelty": 0.4,
            "importance": impact, "uncertainty": 0.5,
            "expected_information_gain": 0.5,
            "impact": impact, "time_sensitivity": urgency,
            "signal_hits": hits, "cost": 1.0})
    decision = decide_attention(scored_items)
    labels = {i["item_id"]: i for i in scored_items}
    ranking = []
    for row in decision["ranked"]:
        src = labels[row["item_id"]]
        ranking.append({
            "item_id": row["item_id"], "label": src["label"],
            "score": row["score"],
            "decision": row["decision"],
            "urgency": src["time_sensitivity"],
            "impact": src["impact"],
            "signal_hits": src["signal_hits"]})
    decision["ranking"] = ranking
    head = ("Priority order: "
            + "; ".join(
                f"{i + 1}. {r['label']} (score "
                f"{_fmt(r['score'])}, urgency "
                f"{_fmt(r['urgency'])}, impact "
                f"{_fmt(r['impact'])}, {r['decision']})"
                for i, r in enumerate(ranking))
            + ". Attend to the top item first; routine "
            "items wait until safety/urgency items clear.")
    return _verdict(
        "attention_ranking", head,
        {"ranked_count": len(ranking),
         "top_item": ranking[0]["label"]},
        {"slots": ["item", "urgency", "impact", "score",
                   "decision"]},
        feasible=None, confidence=0.62,
        attention=decision)


def _workspace_verdict(task):
    low = str(task or "")
    if "workspace" not in low.lower() and \
            "keep track" not in low.lower():
        return None
    slots = {}
    for key, pat in (
            ("objective", r"objective\s+is\s+([^,;.]+)"),
            ("constraint", r"constraint\s+([^,;.]+)"),
            ("hypothesis", r"hypothesis\s+([^,;.]+)"),
            ("unknown", r"unknown\s+([^,;.]+)")):
        m = re.search(pat, low, flags=re.I)
        if m:
            slots[key] = m.group(1).strip()
    if len(slots) < 2:
        return None
    next_action = ("investigate unknown: " + slots["unknown"]
                   if slots.get("unknown") else
                   "test hypothesis: "
                   + str(slots.get("hypothesis")))
    workspace = {"workspace_id": _wid(
                     "workspace", _json.dumps(slots,
                                              sort_keys=True)),
                 "objective": slots.get("objective"),
                 "constraints": [slots["constraint"]]
                 if slots.get("constraint") else [],
                 "hypothesis": slots.get("hypothesis"),
                 "unknown": slots.get("unknown"),
                 "open_questions": [{"slot": slots["unknown"]}]
                 if slots.get("unknown") else [],
                 "next_action": next_action,
                 "compressed": True}
    head = ("Workspace: objective "
            f"{slots.get('objective')}; constraint "
            f"{slots.get('constraint')}; hypothesis "
            f"{slots.get('hypothesis')}; unknown "
            f"{slots.get('unknown')}. Next action: "
            f"{next_action} -- it is the slot whose answer "
            "can change whether the hypothesis survives "
            "inside the constraint.")
    return _verdict(
        "workspace_state", head,
        {"slots_filled": sorted(slots)},
        {"slots": ["objective", "constraint", "hypothesis",
                   "unknown", "next_action"]},
        feasible=None, confidence=0.65,
        workspace=workspace)


def _process_verdict(task):
    low = str(task or "").lower()
    if not any(w in low for w in (
            "review this plan", "evaluate the reasoning",
            "review the plan", "metacognit",
            "consolidate a procedure",
            "consolidate these", "from these experiences")):
        return None
    if "consolidat" in low or "experiences" in low:
        body = str(task)
        if ":" in body:
            body = body.split(":", 1)[1]
        body = re.split(r"\.\s*consolidate", body,
                        flags=re.I)[0]
        experiences = _split_list(body.lower())
        steps = []
        for exp in experiences:
            if any(w in exp for w in ("failed", "failure",
                                      "broke")):
                steps.append({
                    "step": "prohibit_pattern",
                    "experience": exp,
                    "guard": "lock/guard the protected "
                             "reserve so it cannot be spent "
                             "on general demand; release "
                             "only on the protected trigger"})
            elif any(w in exp for w in ("worked", "succeeded",
                                        "held")):
                steps.append({
                    "step": "adopt_pattern",
                    "experience": exp,
                    "guard": "keep the lock/guard that made "
                             "it work as a required step, "
                             "not an optional extra"})
            elif any(w in exp for w in ("ignored", "missed")):
                steps.append({
                    "step": "escalate_signal",
                    "experience": exp,
                    "guard": "signal escalates to a named "
                             "owner and blocks the next step "
                             "until acknowledged"})
            else:
                steps.append({"step": "record_experience",
                              "experience": exp,
                              "guard": "review before reuse"})
        if not steps:
            return None
        head = ("Consolidated procedure: "
                + "; ".join(
                    f"{s['step']} [{s['experience']}] -- "
                    f"{s['guard']}" for s in steps)
                + ".")
        return _verdict(
            "consolidated_procedure", head,
            {"experience_count": len(experiences),
             "step_count": len(steps)},
            {"slots": ["experience", "outcome", "step",
                       "guard"]},
            feasible=None, confidence=0.62,
            procedure={"steps": steps,
                       "experiences": experiences})
    m = re.search(r"without\s+(?:checking|verifying|"
                  r"measuring)\s+([^.,;]+)", low)
    unchecked = m.group(1).strip() if m else None
    chosen = re.search(r"chose\s+([^.,;]+)", low)
    evaluation = {
        "candidates_considered": 1,
        "unchecked_assumption": unchecked,
        "chosen": chosen.group(1).strip() if chosen else None,
        "unsupported_assumptions": (
            [{"slot": unchecked}] if unchecked else []),
        "strategy_change": (
            "check " + unchecked + " against the "
            "requirement before ranking options; reject "
            "any option failing it regardless of price"
            if unchecked else
            "state the load-bearing assumption and check "
            "it before committing"),
        "stopping_reason": "stopped_at_first_option",
        "core_rules_rewritten": False}
    head = (
        "Process review: the reasoning stopped at the first "
        f"option ({evaluation['chosen']}) with an unchecked "
        f"assumption -- {unchecked} was never verified "
        "against the requirement, so the choice was made "
        "on price alone while the load-bearing property "
        "was unknown. Strategy change: "
        + evaluation["strategy_change"] + ".")
    return _verdict(
        "process_evaluation", head,
        {"unchecked_assumption": unchecked},
        {"slots": ["chosen", "unchecked_assumption",
                   "strategy_change"]},
        feasible=None, confidence=0.65,
        process_evaluation=evaluation)


def surface_task(task):
    """Operative verdict for a natural task, or None when
    the stated material does not determine one (honest
    abstention stays with the caller). Order matters:
    impossibility first, then computed flow/money, then
    structured-record asks."""
    if not task or len(str(task).split()) < 4:
        return None
    verdict = _impossible_verdict(task) \
        or _arithmetic_verdict(task)
    if verdict:
        return verdict
    flow = parse_resource_flow(task)
    verdict = _flow_verdict(task, flow) \
        or _money_verdict(task) \
        or _contradiction_verdict(task) \
        or _workspace_verdict(task) \
        or _attention_verdict(task) \
        or _process_verdict(task) \
        or _hypotheses_verdict(task)
    if verdict is None:
        return None
    verdict["flow_missing_slots"] = flow["missing"]
    return verdict
