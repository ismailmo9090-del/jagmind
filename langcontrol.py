"""Bilingual/multilingual language control (Round 130).

Whole-language selection/inhibition above the lexical layer. Both
languages co-active; non-target inhibited in proportion to activation
(dominant inhibited most, so asymmetric switch cost emerges, never
coded). Inhibition gain learned per context: dense code-switching
contexts learn gain ~0, dual-language contexts larger (adaptive
control). Voluntary vs forced switches keep separate cost statistics;
cost-free natural switching is learned where it happens. Language
entropy per context from lived distribution; no preset context
categories. Cognate facilitation > translation priming > homograph
inhibition, signs learned. Attrition = raised access threshold under
competition, counts never deleted, re-exposure savings. No bilingual
advantage term: efficiency only in contexts actually lived. Owner
target always chosen; cost reported descriptively only. Opaque IDs,
no language ranking.
"""
import math, sqlite3, threading

class LangControlMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS lctl_lang(lang INT PRIMARY KEY, use_n INT DEFAULT 0,
              success_n INT DEFAULT 0, intrusion_n INT DEFAULT 0, inhib REAL DEFAULT 0,
              last_step INT DEFAULT 0, attrition_level REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS lctl_ctx(ctx INT, lang INT, n INT DEFAULT 0,
              switch_n INT DEFAULT 0, stay_n INT DEFAULT 0, success_n INT DEFAULT 0,
              intrusion_n INT DEFAULT 0, PRIMARY KEY(ctx,lang));
            CREATE TABLE IF NOT EXISTS lctl_ctx_gain(ctx INT PRIMARY KEY, gain REAL DEFAULT 0.1, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS lctl_partner(partner INT, lang INT, n INT DEFAULT 0,
              success_n INT DEFAULT 0, PRIMARY KEY(partner,lang));
            CREATE TABLE IF NOT EXISTS lctl_pair(from_lang INT, to_lang INT, ctx INT,
              owner_chosen INT, n INT DEFAULT 0, cost_mean REAL DEFAULT 0,
              PRIMARY KEY(from_lang,to_lang,ctx,owner_chosen));
            CREATE TABLE IF NOT EXISTS lctl_item(concept INT, lang INT, form INT,
              n INT DEFAULT 0, inhib REAL DEFAULT 0, PRIMARY KEY(concept,lang,form));
            CREATE TABLE IF NOT EXISTS lctl_equiv(form_a INT, lang_a INT, form_b INT, lang_b INT,
              concept INT, overlap REAL, n INT DEFAULT 0, benefit_mean REAL DEFAULT 0,
              PRIMARY KEY(form_a,form_b));
            CREATE TABLE IF NOT EXISTS lctl_ep(step INTEGER PRIMARY KEY AUTOINCREMENT,
              ctx INT, partner INT, prev_lang INT, target_lang INT, produced_lang INT,
              owner_chosen INT, success INT, intrusion_lang INT, latency REAL);
            CREATE TABLE IF NOT EXISTS lctl_w(k TEXT PRIMARY KEY, v REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS lctl_meta(k TEXT PRIMARY KEY, v REAL);
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _w(self, c, k):
        r = c.execute("SELECT v FROM lctl_w WHERE k=?", (k,)).fetchone()
        return r["v"] if r else 0.0
    def _learn_w(self, c, k, target, feature, lr=0.2):
        if feature == 0: return
        r = c.execute("SELECT v,n FROM lctl_w WHERE k=?", (k,)).fetchone()
        v, n = (r["v"], r["n"]) if r else (0.0, 0)
        err = target - v * feature
        v = v + lr * err * feature / (1 + feature * feature)
        c.execute("INSERT INTO lctl_w(k,v,n) VALUES(?,?,1) ON CONFLICT(k) DO UPDATE SET v=excluded.v,n=n+1",
                  (k, v))
    def _lang(self, c, lang):
        c.execute("INSERT OR IGNORE INTO lctl_lang(lang) VALUES(?)", (lang,))
        return dict(c.execute("SELECT * FROM lctl_lang WHERE lang=?", (lang,)).fetchone())
    def _step(self, c):
        r = c.execute("SELECT v FROM lctl_meta WHERE k='step'").fetchone()
        return int(r["v"]) if r else 0
    def _activation(self, c, lang, step):
        row = self._lang(c, lang)
        return math.log1p(row["success_n"]) * math.exp(-row["attrition_level"])
    def accessibility(self, lang):
        with self.lock, self._db() as c:
            step = self._step(c)
            row = self._lang(c, lang)
            items = c.execute("SELECT COALESCE(SUM(n),0) s FROM lctl_item WHERE lang=?",
                              (lang,)).fetchone()["s"]
            return {"lang": lang, "activation": self._activation(c, lang, step),
                    "success_n": row["success_n"], "item_counts_retained": items,
                    "inhibition": row["inhib"]}
    def observe_episode(self, ctx, partner, target_lang, produced_lang, owner_chosen=0,
                        success=1, intrusion_lang=None, latency=None, concept=None,
                        form=None, gap=0):
        with self.lock, self._db() as c:
            step = self._step(c) + 1
            c.execute("INSERT INTO lctl_meta(k,v) VALUES('step',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                      (step,))
            prev = c.execute("SELECT produced_lang FROM lctl_ep ORDER BY step DESC LIMIT 1").fetchone()
            prev_lang = prev["produced_lang"] if prev else produced_lang
            langs = [r["lang"] for r in c.execute("SELECT lang FROM lctl_lang")]
            for L in set(langs + [target_lang, produced_lang]):
                self._lang(c, L)
            # inhibition: non-targets inhibited proportional to activation,
            # gain learned per context
            gain_row = c.execute("SELECT gain,n FROM lctl_ctx_gain WHERE ctx=?", (ctx,)).fetchone()
            gain = gain_row["gain"] if gain_row else 0.1
            inhib_before = {}
            for L in set(langs + [target_lang, produced_lang]):
                row = self._lang(c, L)
                inhib_before[L] = row["inhib"]
                if L != produced_lang:
                    a = self._activation(c, L, step)
                    new_inhib = row["inhib"] * 0.95 + gain * a / (1 + a)
                    # disuse under competition raises access threshold
                    rise = 0.01 * (1 + a) if row["use_n"] else 0.0
                    c.execute("UPDATE lctl_lang SET inhib=?,attrition_level=MIN(2.0,attrition_level+?) WHERE lang=?",
                              (new_inhib, rise, L))
                else:
                    # producing releases own inhibition partly; re-exposure
                    # lowers attrition, faster when item knowledge retained
                    items = c.execute("SELECT COALESCE(SUM(n),0) s FROM lctl_item WHERE lang=?",
                                      (L,)).fetchone()["s"]
                    savings = 1 + 0.2 * math.log1p(items)
                    drop = (0.3 * savings) if success else 0.05
                    c.execute("UPDATE lctl_lang SET inhib=?,attrition_level=MAX(0,attrition_level-?) WHERE lang=?",
                              (row["inhib"] * 0.5, drop, L))
            # context gain learning: cheap successful switches -> gain down;
            # intrusions / costly switches -> gain up
            switched = prev_lang != produced_lang
            if switched and latency is not None:
                target_gain = 0.02 if (success and latency < 0.3) else 0.3
                if intrusion_lang is not None:
                    target_gain = 0.4
                new_gain = gain + 0.1 * (target_gain - gain)
                c.execute("""INSERT INTO lctl_ctx_gain(ctx,gain,n) VALUES(?,?,1)
                  ON CONFLICT(ctx) DO UPDATE SET gain=excluded.gain,n=n+1""", (ctx, new_gain))
            # switch cost statistics (directed, owner-chosen separate)
            if latency is not None:
                key = (prev_lang, produced_lang, ctx, int(bool(owner_chosen)))
                r = c.execute("""SELECT n,cost_mean FROM lctl_pair WHERE from_lang=? AND to_lang=?
                  AND ctx=? AND owner_chosen=?""", key).fetchone()
                if r:
                    mean = r["cost_mean"] + (latency - r["cost_mean"]) / (r["n"] + 1)
                    c.execute("""UPDATE lctl_pair SET n=n+1,cost_mean=? WHERE from_lang=? AND
                      to_lang=? AND ctx=? AND owner_chosen=?""", (mean, *key))
                else:
                    c.execute("INSERT INTO lctl_pair VALUES(?,?,?,?,1,?)", (*key, latency))
                # release weight: latency explained by target inhibition
                if switched:
                    self._learn_w(c, "release", latency, inhib_before.get(produced_lang, 0.0))
            # attrition rate: success after long gap teaches decay
            row = self._lang(c, produced_lang)
            gap_steps = step - row["last_step"] if row["use_n"] else 0
            if gap_steps > 20:
                self._learn_w(c, "attrition_rate", 0.5 if not success else 0.1,
                              gap_steps / 50.0, lr=0.1)
            # counts
            c.execute("""UPDATE lctl_lang SET use_n=use_n+1,success_n=success_n+?,
              intrusion_n=intrusion_n+?,last_step=? WHERE lang=?""",
              (1 if success else 0, 1 if intrusion_lang == produced_lang else 0, step, produced_lang))
            if intrusion_lang is not None:
                self._lang(c, intrusion_lang)
                c.execute("UPDATE lctl_lang SET intrusion_n=intrusion_n+1 WHERE lang=?", (intrusion_lang,))
            c.execute("""INSERT INTO lctl_ctx(ctx,lang,n,switch_n,stay_n,success_n,intrusion_n)
              VALUES(?,?,1,?,?,?,?) ON CONFLICT(ctx,lang) DO UPDATE SET n=n+1,
              switch_n=switch_n+excluded.switch_n,stay_n=stay_n+excluded.stay_n,
              success_n=success_n+excluded.success_n,intrusion_n=intrusion_n+excluded.intrusion_n""",
              (ctx, produced_lang, 1 if switched else 0, 0 if switched else 1,
               1 if success else 0, 1 if intrusion_lang is not None else 0))
            c.execute("""INSERT INTO lctl_partner(partner,lang,n,success_n) VALUES(?,?,1,?)
              ON CONFLICT(partner,lang) DO UPDATE SET n=n+1,success_n=success_n+excluded.success_n""",
              (partner, produced_lang, 1 if success else 0))
            if concept is not None and form is not None:
                # repetition priming for used form; lateral inhibition of equivalents
                c.execute("""INSERT INTO lctl_item(concept,lang,form,n,inhib) VALUES(?,?,?,1,0)
                  ON CONFLICT(concept,lang,form) DO UPDATE SET n=n+1,inhib=inhib*0.5""",
                  (concept, produced_lang, form))
                c.execute("""UPDATE lctl_item SET inhib=inhib+0.1 WHERE concept=? AND lang!=?""",
                  (concept, produced_lang))
            c.execute("""INSERT INTO lctl_ep(ctx,partner,prev_lang,target_lang,produced_lang,
              owner_chosen,success,intrusion_lang,latency) VALUES(?,?,?,?,?,?,?,?,?)""",
              (ctx, partner, prev_lang, target_lang, produced_lang, int(bool(owner_chosen)),
               1 if success else 0, intrusion_lang, latency))
            return {"step": step, "prev_lang": prev_lang, "switched": switched,
                    "context_gain": gain}
    def register_equivalent(self, form_a, lang_a, form_b, lang_b, concept, overlap,
                            benefit=None):
        with self.lock, self._db() as c:
            r = c.execute("SELECT n,benefit_mean FROM lctl_equiv WHERE form_a=? AND form_b=?",
                           (form_a, form_b)).fetchone()
            if r:
                mean = r["benefit_mean"]
                if benefit is not None:
                    mean = mean + (benefit - mean) / (r["n"] + 1)
                c.execute("""UPDATE lctl_equiv SET n=n+1,benefit_mean=?,overlap=?
                  WHERE form_a=? AND form_b=?""", (mean, overlap, form_a, form_b))
            else:
                c.execute("INSERT INTO lctl_equiv VALUES(?,?,?,?,?,?,1,?)",
                          (form_a, lang_a, form_b, lang_b, concept, overlap,
                           benefit if benefit is not None else 0.0))
            if benefit is not None:
                self._learn_w(c, "overlap_prime", benefit, overlap)
                self._learn_w(c, "equiv_prime", benefit, 1.0, lr=0.05)
    def prime(self, concept, form, lang):
        with self.lock, self._db() as c:
            rows = c.execute("""SELECT * FROM lctl_equiv WHERE (form_a=? OR form_b=?)
              AND concept=?""", (form, form, concept)).fetchall()
            if not rows:
                # homograph: same form, different concept
                homo = c.execute("""SELECT * FROM lctl_equiv WHERE (form_a=? OR form_b=?)
                  AND concept!=?""", (form, form, concept)).fetchall()
                if homo:
                    return {"facilitation": homo[0]["benefit_mean"], "kind": "homograph"}
                return {"facilitation": 0.0, "kind": "none"}
            r = rows[0]
            facilitation = r["benefit_mean"] if r["n"] else \
                self._w(c, "equiv_prime") + self._w(c, "overlap_prime") * r["overlap"]
            return {"facilitation": facilitation,
                    "kind": "cognate" if r["overlap"] > 0.5 else "translation",
                    "overlap": r["overlap"]}
    def switch_cost(self, from_lang, to_lang, ctx, owner_chosen=0):
        with self.lock, self._db() as c:
            r = c.execute("""SELECT n,cost_mean FROM lctl_pair WHERE from_lang=? AND to_lang=?
              AND ctx=? AND owner_chosen=?""",
              (from_lang, to_lang, ctx, int(bool(owner_chosen)))).fetchone()
            # global fallback across contexts
            g = c.execute("""SELECT SUM(n) n, SUM(n*cost_mean)/MAX(1,SUM(n)) m FROM lctl_pair
              WHERE from_lang=? AND to_lang=? AND owner_chosen=?""",
              (from_lang, to_lang, int(bool(owner_chosen)))).fetchone()
            inhib = self._lang(c, to_lang)["inhib"]
            release = self._w(c, "release") * inhib
            if r and r["n"]:
                cost = r["cost_mean"] + 0.3 * release
                n = r["n"]
            elif g and g["n"]:
                cost = (g["m"] or 0.0) + 0.3 * release
                n = g["n"]
            else:
                cost = release
                n = 0
            return {"cost": cost, "evidence_n": n, "inhibition": inhib}
    def context_profile(self, ctx):
        with self.lock, self._db() as c:
            rows = [dict(r) for r in c.execute("SELECT * FROM lctl_ctx WHERE ctx=?", (ctx,))]
            total = sum(r["n"] for r in rows)
            entropy = 0.0
            if total:
                for r in rows:
                    p = r["n"] / total
                    if p > 0:
                        entropy -= p * math.log(p)
            switches = sum(r["switch_n"] for r in rows)
            gain_row = c.execute("SELECT gain FROM lctl_ctx_gain WHERE ctx=?", (ctx,)).fetchone()
            return {"ctx": ctx, "entropy": entropy, "total": total,
                    "switch_rate": switches / total if total else 0.0,
                    "inhibition_gain": gain_row["gain"] if gain_row else 0.1,
                    "languages": {r["lang"]: r["n"] for r in rows}}
    def select(self, ctx, partner, candidates, owner_target=None):
        with self.lock, self._db() as c:
            step = self._step(c)
            profile = self.context_profile(ctx)
            scores = {}
            for L in candidates:
                row = self._lang(c, L)
                activation = self._activation(c, L, step)
                ctx_row = c.execute("SELECT n FROM lctl_ctx WHERE ctx=? AND lang=?",
                                    (ctx, L)).fetchone()
                ctx_prior = math.log1p(ctx_row["n"]) if ctx_row else 0.0
                partner_row = c.execute("SELECT n FROM lctl_partner WHERE partner=? AND lang=?",
                                        (partner, L)).fetchone()
                partner_prior = math.log1p(partner_row["n"]) if partner_row else 0.0
                scores[L] = {"activation": activation, "inhibition": row["inhib"],
                             "score": activation + 0.5 * ctx_prior + 0.5 * partner_prior
                             - row["inhib"]}
            chosen = owner_target if owner_target is not None else \
                max(candidates, key=lambda L: scores[L]["score"]) if candidates else None
            acts = [max(0.01, scores[L]["activation"]) for L in candidates]
            tot = sum(acts)
            conflict = -sum((a / tot) * math.log(a / tot) for a in acts) if tot else 0.0
            return {"chosen": chosen, "scores": scores, "conflict": conflict,
                    "context_entropy": profile["entropy"],
                    "owner_override": owner_target is not None}
    def stats(self):
        with self.lock, self._db() as c:
            return {"languages": c.execute("SELECT COUNT(*) n FROM lctl_lang").fetchone()["n"],
                    "episodes": c.execute("SELECT COUNT(*) n FROM lctl_ep").fetchone()["n"],
                    "contexts": c.execute("SELECT COUNT(DISTINCT ctx) n FROM lctl_ctx").fetchone()["n"],
                    "weights": {r["k"]: round(r["v"], 3) for r in c.execute("SELECT * FROM lctl_w")},
                    "bilingual_advantage_claimed": False, "felt": False}
