"""Cognitive reserve and resilience (Round 128). Functional analogue.

Three separable mechanisms: reserve (adaptability -- redundancy
capital, efficiency, flexibility; measured as moderation of the
degradation->function slope), capital threshold (decompensation
curve: shallow then steep), maintenance (rate at which degradation
accumulates, dissociated from reserve). Recruitment under load/damage
saturates (CRUNCH); compensation is credited only on measured gain
net of cost -- useless recruitment learns negative gain and stops
(dedifferentiation guard). Exposure/proxy history is recorded
separately and never summed into reserve; no exposure type is
hard-coded as reserve-building. Degradation is a caller-measured
numeric; no medical claims.
"""
import json, math, sqlite3, threading, time

def _clip(x, lo, hi): return max(lo, min(hi, x))
def _softplus(x): return math.log1p(math.exp(-abs(x))) + max(x, 0.0)

class ReserveMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS cres_subsystems(sub_id TEXT PRIMARY KEY,
              degradation REAL DEFAULT 0, exposure_total REAL DEFAULT 0,
              maint_rate REAL, n_obs INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS cres_functions(func_id TEXT PRIMARY KEY,
              base_ema REAL, base_n INT DEFAULT 0, cap_ema REAL, cap_n INT DEFAULT 0,
              slope_sxy REAL DEFAULT 0, slope_sxx REAL DEFAULT 0, slope_n INT DEFAULT 0,
              theta_ema REAL, theta_n INT DEFAULT 0, proxy_exposure REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS cres_routes(func_id TEXT, route_id TEXT, sub_id TEXT,
              n INT DEFAULT 0, perf_ema REAL DEFAULT 0, cost_ema REAL DEFAULT 0,
              switch_n INT DEFAULT 0, switch_perf_ema REAL DEFAULT 0,
              PRIMARY KEY(func_id,route_id));
            CREATE TABLE IF NOT EXISTS cres_pairs(func_id TEXT, primary_route TEXT, alt_route TEXT,
              n INT DEFAULT 0, gain_ema REAL DEFAULT 0, cost_ema REAL DEFAULT 0,
              PRIMARY KEY(func_id,primary_route,alt_route));
            CREATE TABLE IF NOT EXISTS cres_episodes(id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL, func_id TEXT, load REAL, d_primary REAL, d_eff REAL,
              recruited TEXT, recruit_cost REAL, perf REAL, perf_hat REAL, residual REAL);
            CREATE TABLE IF NOT EXISTS cres_weights(k TEXT PRIMARY KEY, v REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS cres_phi_weights(kind TEXT, idx INT, v REAL DEFAULT 0,
              n INT DEFAULT 0, PRIMARY KEY(kind,idx));
            CREATE TABLE IF NOT EXISTS cres_slope(func_id TEXT, kind TEXT, sxy REAL DEFAULT 0,
              sxx REAL DEFAULT 0, n INT DEFAULT 0, PRIMARY KEY(func_id,kind));
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _w(self, c, k):
        r = c.execute("SELECT v FROM cres_weights WHERE k=?", (k,)).fetchone()
        return r["v"] if r else 0.0
    def _func(self, c, func_id):
        c.execute("INSERT OR IGNORE INTO cres_functions(func_id) VALUES(?)", (func_id,))
        return dict(c.execute("SELECT * FROM cres_functions WHERE func_id=?", (func_id,)).fetchone())
    def _sub(self, c, sub_id):
        c.execute("INSERT OR IGNORE INTO cres_subsystems(sub_id) VALUES(?)", (sub_id,))
        return dict(c.execute("SELECT * FROM cres_subsystems WHERE sub_id=?", (sub_id,)).fetchone())
    def _routes(self, c, func_id):
        return [dict(r) for r in c.execute("SELECT * FROM cres_routes WHERE func_id=?", (func_id,))]
    def register_route(self, func_id, route_id, sub_id):
        with self.lock, self._db() as c:
            self._func(c, func_id); self._sub(c, sub_id)
            c.execute("INSERT OR IGNORE INTO cres_routes(func_id,route_id,sub_id) VALUES(?,?,?)",
                      (func_id, route_id, sub_id))
            return {"registered": route_id}
    def set_degradation(self, sub_id, d):
        with self.lock, self._db() as c:
            self._sub(c, sub_id)
            c.execute("UPDATE cres_subsystems SET degradation=? WHERE sub_id=?", (_clip(d, 0, 1), sub_id))
    def _capital(self, c, func_id):
        routes = [r for r in self._routes(c, func_id) if r["n"] > 0]
        strengths = [r["perf_ema"] for r in routes]
        tot = sum(strengths)
        if not routes or tot <= 0:
            return 0.0, 0.0, 0.0
        p = [s / tot for s in strengths]
        pr = 1.0 / sum(x * x for x in p)
        distinct = len({r["sub_id"] for r in routes})
        capital = pr * distinct / len(routes)
        eff = sum(pi * (r["perf_ema"] / (r["perf_ema"] + r["cost_ema"]) if r["perf_ema"] + r["cost_ema"] > 0 else 0)
                  for pi, r in zip(p, routes))
        func = self._func(c, func_id)
        base = func["base_ema"] or 0.0
        flex_vals = [r["switch_perf_ema"] / base for r in routes if r["switch_n"] > 0 and base > 0]
        flex = sum(flex_vals) / len(flex_vals) if flex_vals else 0.0
        return capital, eff, flex
    def practice(self, func_id, route_id, load, perf, cost, enrich_phi=None, dose=0.0):
        with self.lock, self._db() as c:
            func = self._func(c, func_id)
            route = c.execute("SELECT * FROM cres_routes WHERE func_id=? AND route_id=?",
                              (func_id, route_id)).fetchone()
            if not route:
                return {"error": "route not registered"}
            sub = self._sub(c, route["sub_id"])
            wgt = 1.0 - sub["degradation"]
            old_perf = route["perf_ema"]
            n = route["n"] + 1
            alpha = 0.3 * max(0.05, wgt)
            new_perf = old_perf + alpha * (perf - old_perf) if route["n"] else perf
            new_cost = route["cost_ema"] + 0.3 * (cost - route["cost_ema"]) if route["n"] else cost
            c.execute("UPDATE cres_routes SET n=?,perf_ema=?,cost_ema=? WHERE func_id=? AND route_id=?",
                      (n, new_perf, new_cost, func_id, route_id))
            cap = func["cap_ema"] if func["cap_ema"] is not None else 0.5
            base = func["base_ema"]
            if sub["degradation"] < 0.1 and load <= cap:
                base = perf if base is None else base + 0.2 * (perf - base)
                c.execute("UPDATE cres_functions SET base_ema=?,base_n=base_n+1 WHERE func_id=?",
                          (base, func_id))
            if base is not None:
                if perf >= base - 0.05 and load > cap:
                    cap = cap + 0.3 * (load - cap)
                elif perf < base - 0.15 and load < cap:
                    cap = cap + 0.3 * (load - cap)
                c.execute("UPDATE cres_functions SET cap_ema=?,cap_n=cap_n+1 WHERE func_id=?",
                          (cap, func_id))
            if dose:
                c.execute("UPDATE cres_functions SET proxy_exposure=proxy_exposure+? WHERE func_id=?",
                          (dose, func_id))
            if enrich_phi is not None:
                gain = max(0.0, new_perf - old_perf) if route["n"] else 0.0
                self._phi_learn(c, "enrich", enrich_phi, gain)
            return {"route_strength": new_perf, "base": base, "capacity": cap}
    def _phi_learn(self, c, kind, phi, target):
        pred = sum(self._phi_w(c, kind, i) * x for i, x in enumerate(phi))
        err = target - pred
        for i, x in enumerate(phi):
            if x == 0: continue
            r = c.execute("SELECT v,n FROM cres_phi_weights WHERE kind=? AND idx=?", (kind, i)).fetchone()
            v, n = (r["v"], r["n"]) if r else (0.0, 0)
            v = _clip(v + err * x / (10 + n) * 4, -2, 2)
            c.execute("""INSERT INTO cres_phi_weights(kind,idx,v,n) VALUES(?,?,?,1)
              ON CONFLICT(kind,idx) DO UPDATE SET v=excluded.v,n=n+1""", (kind, i, v))
    def _phi_w(self, c, kind, idx):
        r = c.execute("SELECT v FROM cres_phi_weights WHERE kind=? AND idx=?", (kind, idx)).fetchone()
        return r["v"] if r else 0.0
    def enrichment_value(self, phi):
        with self.lock, self._db() as c:
            return sum(self._phi_w(c, "enrich", i) * x for i, x in enumerate(phi))
    def observe_wear(self, sub_id, exposure, delta_d, maint_phi=None):
        with self.lock, self._db() as c:
            sub = self._sub(c, sub_id)
            rate = delta_d / exposure if exposure > 0 else 0.0
            maint = rate if sub["maint_rate"] is None else sub["maint_rate"] + 0.3 * (rate - sub["maint_rate"])
            c.execute("""UPDATE cres_subsystems SET degradation=?,exposure_total=exposure_total+?,
              maint_rate=?,n_obs=n_obs+1 WHERE sub_id=?""",
              (_clip(sub["degradation"] + delta_d, 0, 1), exposure, maint, sub_id))
            if maint_phi is not None:
                # learn which phi predicts LOWER wear rate (target = -rate)
                self._phi_learn(c, "maint", maint_phi, -rate)
            return {"maint_rate": maint, "degradation": _clip(sub["degradation"] + delta_d, 0, 1)}
    def maintenance_value(self, phi):
        # weights learn to predict -wear_rate, so value = predicted reduction
        with self.lock, self._db() as c:
            return -sum(self._phi_w(c, "maint", i) * x for i, x in enumerate(phi))
    def observe_repair(self, sub_id, d_before, d_after, phi=None):
        with self.lock, self._db() as c:
            self._sub(c, sub_id)
            c.execute("UPDATE cres_subsystems SET degradation=? WHERE sub_id=?",
                      (_clip(d_after, 0, 1), sub_id))
            if phi is not None:
                self._phi_learn(c, "repair", phi, d_before - d_after)
            return {"degradation": d_after}
    def _predict(self, c, func_id, load, primary_route=None, forced_route=None):
        func = self._func(c, func_id)
        routes = self._routes(c, func_id)
        base = func["base_ema"] if func["base_ema"] is not None else 0.0
        cap = func["cap_ema"] if func["cap_ema"] is not None else 0.5
        capital, eff, flex = self._capital(c, func_id)
        theta_struct = 1 - math.exp(-0.25 * max(0.0, capital - 1))
        if func["theta_n"] > 0 and func["theta_ema"] is not None:
            wgt = func["theta_n"] / (func["theta_n"] + 2)
            theta = (1 - wgt) * theta_struct + wgt * func["theta_ema"]
        else:
            theta = theta_struct
        if not routes:
            return {"perf_hat": base, "capital": capital, "efficiency": eff,
                    "flexibility": flex, "capacity": cap, "theta": theta,
                    "d_primary": 0.0, "d_eff": 0.0, "recruited": [], "recruit_cost": 0.0,
                    "reserve_index": math.log1p(max(0.0, capital - 1)) + eff + flex}
        primary = None
        if forced_route or primary_route:
            primary = next((r for r in routes if r["route_id"] == (forced_route or primary_route)), None)
        if primary is None:
            primary = max(routes, key=lambda r: r["perf_ema"])
        d_primary = self._sub(c, primary["sub_id"])["degradation"]
        recruited = [primary]
        recruit_cost = 0.0
        if not forced_route:
            demand_gap = max(0.0, load - cap) + d_primary
            alternates = [r for r in routes if r["route_id"] != primary["route_id"]]
            def score(r):
                pair = c.execute("SELECT * FROM cres_pairs WHERE func_id=? AND primary_route=? AND alt_route=?",
                                 (func_id, primary["route_id"], r["route_id"])).fetchone()
                gain = pair["gain_ema"] if pair else 0.0
                known_bad = pair is not None and pair["n"] >= 3 and gain < 0
                uncertainty = 0.05 / math.sqrt(1 + (pair["n"] if pair else 0))
                return (-1.0 if known_bad else gain + uncertainty), r
            alternates.sort(key=lambda r: -score(r)[0])
            if demand_gap <= 0.05:
                alternates = []
            covered = primary["perf_ema"] * (1 - d_primary)
            for r in alternates:
                if covered >= demand_gap and len(recruited) > 1:
                    break
                pair = c.execute("SELECT * FROM cres_pairs WHERE func_id=? AND primary_route=? AND alt_route=?",
                                 (func_id, primary["route_id"], r["route_id"])).fetchone()
                if pair is not None and pair["n"] >= 3 and pair["gain_ema"] < 0:
                    continue  # measured useless recruitment: stop (dedifferentiation guard)
                d_alt = self._sub(c, r["sub_id"])["degradation"]
                recruited.append(r)
                recruit_cost += r["cost_ema"]
                covered += r["perf_ema"] * (1 - d_alt)
                if covered >= demand_gap + 0.5:
                    break
        shares = []
        for r in recruited:
            d = self._sub(c, r["sub_id"])["degradation"]
            shares.append(max(0.01, r["perf_ema"] * (1 - d)))
        tot = sum(shares)
        d_eff = sum(s / tot * self._sub(c, r["sub_id"])["degradation"]
                    for s, r in zip(shares, recruited))
        perf_hat = _clip(base - self._w(c, "slope") * d_eff
                         - self._w(c, "decomp") * _softplus(d_primary - theta)
                         - self._w(c, "overload") * max(0.0, load - cap) ** 2
                         - self._w(c, "cost_w") * recruit_cost, 0.0, 1.5)
        return {"perf_hat": perf_hat, "base": base, "capital": capital,
                "efficiency": eff, "flexibility": flex, "capacity": cap,
                "theta": theta, "d_primary": d_primary, "d_eff": d_eff,
                "primary_route": primary["route_id"],
                "recruited": [r["route_id"] for r in recruited],
                "recruit_cost": recruit_cost,
                "reserve_index": math.log1p(max(0.0, capital - 1)) + eff + flex}
    def predict(self, func_id, load, primary_route=None, forced_route=None):
        with self.lock, self._db() as c:
            return self._predict(c, func_id, load, primary_route, forced_route)
    def perform(self, func_id, load, perf, cost=0.0, primary_route=None, forced_route=None):
        with self.lock, self._db() as c:
            pred = self._predict(c, func_id, load, primary_route, forced_route)
            func = self._func(c, func_id)
            base = pred.get("base", 0.0); cap = pred["capacity"]
            err = perf - pred["perf_hat"]
            feats = {"slope": -pred["d_eff"],
                     "decomp": -_softplus(pred["d_primary"] - pred["theta"]),
                     "overload": -(max(0.0, load - cap) ** 2),
                     "cost_w": -pred["recruit_cost"]}
            for k, f in feats.items():
                if f == 0: continue
                r = c.execute("SELECT v,n FROM cres_weights WHERE k=?", (k,)).fetchone()
                v, n = (r["v"], r["n"]) if r else (0.0, 0)
                v = max(0.0, v + err * f / (2 + n) * 8)
                c.execute("INSERT INTO cres_weights(k,v,n) VALUES(?,?,1) ON CONFLICT(k) DO UPDATE SET v=excluded.v,n=n+1",
                          (k, v))
            # measured slope of perf vs primary degradation (load-partialled)
            if load <= cap + 0.01 and base:
                x = pred["d_primary"]; y = base - perf
                c.execute("""UPDATE cres_functions SET slope_sxy=slope_sxy+?,slope_sxx=slope_sxx+?,
                  slope_n=slope_n+1 WHERE func_id=?""", (x * y, x * x, func_id))
            # decompensation episode: perf fell well below base
            if base and perf < base - 0.15:
                theta_ema = pred["d_primary"] if func["theta_ema"] is None else \
                    func["theta_ema"] + 0.3 * (pred["d_primary"] - func["theta_ema"])
                c.execute("UPDATE cres_functions SET theta_ema=?,theta_n=theta_n+1 WHERE func_id=?",
                          (theta_ema, func_id))
            # pair credit: residual vs degradation-alone prediction, net of
            # cost -- compensation credited only on measured gain
            # compensation credit needs a primary-only counterfactual:
            # slope learned from episodes where no alternate was recruited
            if len(pred["recruited"]) == 1 and base:
                x = pred["d_primary"]; y = base - perf
                c.execute("""INSERT INTO cres_slope(func_id,kind,sxy,sxx,n)
                  VALUES(?,'primary_only',?,?,1)
                  ON CONFLICT(func_id,kind) DO UPDATE SET sxy=sxy+excluded.sxy,
                  sxx=sxx+excluded.sxx,n=n+1""", (func_id, x * y, x * x))
            po = c.execute("SELECT * FROM cres_slope WHERE func_id=? AND kind='primary_only'",
                           (func_id,)).fetchone()
            if po is not None and po["sxx"] > 0 and po["n"] >= 2:
                beta_po = po["sxy"] / po["sxx"]
                gain = perf - (base - beta_po * pred["d_primary"]) - pred["recruit_cost"] * 0.1
            else:
                gain = err - pred["recruit_cost"] * 0.1
            for alt in pred["recruited"][1:]:
                pair = c.execute("SELECT * FROM cres_pairs WHERE func_id=? AND primary_route=? AND alt_route=?",
                                 (func_id, pred["primary_route"], alt)).fetchone()
                if pair:
                    g = pair["gain_ema"] + 0.3 * (gain - pair["gain_ema"])
                    c.execute("UPDATE cres_pairs SET n=n+1,gain_ema=? WHERE func_id=? AND primary_route=? AND alt_route=?",
                              (g, func_id, pred["primary_route"], alt))
                else:
                    c.execute("INSERT INTO cres_pairs(func_id,primary_route,alt_route,n,gain_ema) VALUES(?,?,?,1,?)",
                              (func_id, pred["primary_route"], alt, gain))
                route = c.execute("SELECT * FROM cres_routes WHERE func_id=? AND route_id=?",
                                  (func_id, alt)).fetchone()
                sw = perf if route["switch_n"] == 0 else route["switch_perf_ema"] + 0.3 * (perf - route["switch_perf_ema"])
                c.execute("UPDATE cres_routes SET switch_n=switch_n+1,switch_perf_ema=? WHERE func_id=? AND route_id=?",
                          (sw, func_id, alt))
            residual = perf - (base - self._w(c, "slope") * pred["d_primary"])
            c.execute("""INSERT INTO cres_episodes(ts,func_id,load,d_primary,d_eff,recruited,
              recruit_cost,perf,perf_hat,residual) VALUES(?,?,?,?,?,?,?,?,?,?)""",
              (time.time(), func_id, load, pred["d_primary"], pred["d_eff"],
               json.dumps(pred["recruited"]), pred["recruit_cost"], perf, pred["perf_hat"], residual))
            return {**pred, "perf": perf, "residual": residual,
                    "residual_note": "contains unmeasured factors"}
    def reserve_profile(self, func_id):
        with self.lock, self._db() as c:
            func = self._func(c, func_id)
            capital, eff, flex = self._capital(c, func_id)
            beta = -(func["slope_sxy"] / func["slope_sxx"]) if func["slope_sxx"] > 0 else None
            return {"capital": capital, "efficiency": eff, "flexibility": flex,
                    "capacity": func["cap_ema"], "base": func["base_ema"],
                    "beta_D_measured": beta, "slope_n": func["slope_n"],
                    "proxy_exposure": func["proxy_exposure"],
                    "reserve_index": math.log1p(max(0.0, capital - 1)) + eff + flex,
                    "note": "proxy exposure shown separately, never summed into reserve"}
    def stats(self):
        with self.lock, self._db() as c:
            funcs = [r["func_id"] for r in c.execute("SELECT func_id FROM cres_functions")]
            caps = [self._capital(c, f)[0] for f in funcs]
            return {"functions": len(funcs),
                    "routes": c.execute("SELECT COUNT(*) n FROM cres_routes").fetchone()["n"],
                    "mean_capital": sum(caps) / len(caps) if caps else 0.0,
                    "episodes": c.execute("SELECT COUNT(*) n FROM cres_episodes").fetchone()["n"],
                    "weights": {r["k"]: round(r["v"], 3) for r in c.execute("SELECT * FROM cres_weights")},
                    "felt": False}
