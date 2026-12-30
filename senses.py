"""Eyes and ears: the whole world, not only coding.

Free sources, no API keys. Every sense is polite: short timeout,
honest user-agent, and internet content is treated as information,
never as an order.
"""
import json, re, urllib.request, xml.etree.ElementTree as ET
from config import APP_NAME, HOME_LAT, HOME_LON

UA = {"User-Agent": f"{APP_NAME}/0.1 (personal mind server; contact: owner)"}

def _get(url, timeout=6):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def _rss_titles(url, limit=6):
    root = ET.fromstring(_get(url))
    titles = []
    for item in root.iter("item"):
        t = item.find("title")
        if t is not None and t.text and len(t.text) > 15:
            titles.append(t.text.strip())
    return titles[:limit]

def sense_news():
    return ("news", _rss_titles("https://feeds.bbci.co.uk/news/world/rss.xml", limit=3))

def sense_sport():
    return ("sport", _rss_titles("https://feeds.bbci.co.uk/sport/rss.xml"))

def sense_cinema():
    return ("cinema", _rss_titles(
        "https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml"))

def sense_tech():
    # six item fetches were sequential round trips (the slowest
    # sense by far); fetch them concurrently, order preserved
    from concurrent.futures import ThreadPoolExecutor
    ids = json.loads(_get("https://hacker-news.firebaseio.com/v0/topstories.json"))[:6]
    def _title(i):
        try:
            item = json.loads(_get(
                f"https://hacker-news.firebaseio.com/v0/item/{i}.json"))
        except Exception:
            return None
        return item.get("title") if item else None
    with ThreadPoolExecutor(max_workers=6) as pool:
        titles = [t for t in pool.map(_title, ids) if t]
    return ("tech", titles)

def sense_knowledge():
    data = json.loads(_get("https://en.wikipedia.org/api/rest_v1/page/random/summary"))
    text = f"{data.get('title','')}: {data.get('extract','')[:280]}"
    return ("knowledge", [text])

def sense_weather():
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={HOME_LAT}"
           f"&longitude={HOME_LON}&current=temperature_2m,weather_code,wind_speed_10m")
    try:
        cur = json.loads(_get(url))["current"]
    except Exception:
        data = json.loads(_get("https://wttr.in/Lucknow?format=j1"))
        c = data["current_condition"][0]
        temp, wind = float(c['temp_C']), float(c['windspeedKmph'])
        desc = c['weatherDesc'][0]['value']
        return ("weather", [_weather_text(temp, wind, desc)])
    code = cur['weather_code']
    sky = ("clear" if code == 0 else "mostly clear" if code <= 2
           else "overcast" if code == 3 else "foggy" if code <= 49
           else "drizzling" if code <= 59 else "raining"
           if code <= 69 else "snowing" if code <= 79
           else "showery" if code <= 86 else "stormy")
    return ("weather", [_weather_text(
        float(cur['temperature_2m']),
        float(cur['wind_speed_10m']), sky)])

def _weather_text(temp, wind, sky):
    # composed from the readings themselves: how the air feels
    # against the wind that is moving it, under this sky
    feel = ("biting" if temp < 8 else "cool" if temp < 18
            else "mild" if temp < 27 else "warm" if temp < 35
            else "hot")
    air = ("still air" if wind < 5 else
           f"a light {wind:.0f} km/h breeze" if wind < 20 else
           f"a pushing {wind:.0f} km/h wind" if wind < 40 else
           f"a hard {wind:.0f} km/h wind")
    return (f"At home it is {temp:.0f}°C and {feel}, {sky} "
            f"overhead, with {air}.")

def sense_science():
    url = ("http://export.arxiv.org/api/query?search_query=cat:cs.AI"
           "&sortBy=submittedDate&max_results=5")
    root = ET.fromstring(_get(url))
    ns = {"a": "http://www.w3.org/2005/Atom"}
    titles = [re.sub(r"\s+", " ", t.text).strip()
              for t in root.findall("a:entry/a:title", ns)]
    return ("science", titles)

# Rebalanced: knowledge/everyday life heavy, news light (was news-junk
# heavy: ukraine/christmas associates). Weights via repetition.
SENSES = [sense_knowledge, sense_weather, sense_knowledge, sense_sport,
          sense_science, sense_knowledge, sense_weather, sense_tech,
          sense_news, sense_cinema, sense_science, sense_knowledge]

def _digest(mind, name, items, results):
    """Compose the sense thought from what was actually sensed
    and the mind's state at that moment -- never the raw items
    joined and truncated, never a fixed score.

    Score from measured signals: mean observe surprise, share
    of sensed words that were new, and relevance (sensed words
    already in the mind's recent chains). Text names the item
    that moved the mind most (surprise + new words), its
    content words, what was new in it, where it bridges into
    existing memory, and which need it lands on. Sensed
    content is labelled as sensed, not lived."""
    from predict import words_of
    # Name material is not concept material: a sensed item
    # about Sankt Ruprecht an der Raab / Dennis, Oklahoma /
    # Steinberg quoted those bearers as the words that held
    # the mind and as new learning, and their novelty
    # inflated the score. Words the store holds in a
    # name/junk/coined field, and book name-only words, are
    # filtered from the digest, its lists, chain and signals;
    # the episode text itself still remembers the name.
    def _concept_words(words):
        return _concept_only(mind, words)
    surprises = [float(r.get("surprise") or 0) for r in results]
    mean_surprise = sum(surprises) / max(1, len(surprises))
    all_words = []
    for r in results:
        all_words += _concept_words(r.get("words") or [])
    fresh = []
    for r in results:
        fresh += _concept_words(r.get("learned_words") or [])
    novelty = len(set(fresh)) / max(1, len(set(all_words)))
    recent = set()
    for chain in getattr(mind, "recent_chains", [])[-10:]:
        recent |= {str(w).lower() for w in chain}
    relevance = (len(set(all_words) & recent)
                 / max(1, len(set(all_words))))
    # groundedness: share of sensed words already held. Pure
    # novelty with no anchor is ungrounded (a nonsense headline
    # must not outscore a surprising-but-anchored item), so
    # surprise/novelty only pay in full when anchored.
    grounded = 1.0 - novelty
    anchor = 0.35 + 0.65 * grounded
    score = round(max(0.25, min(0.9,
        0.28 + 0.32 * mean_surprise * anchor
        + 0.22 * novelty * anchor
        + 0.18 * relevance)), 3)
    # the item that moved the mind most, by its own signals
    def _pull(i):
        r = results[i]
        return (float(r.get("surprise") or 0)
                + 0.15 * len(_concept_words(
                    r.get("learned_words") or [])))
    lead_i = max(range(len(items)), key=_pull) if items else 0
    lead_r = results[lead_i] if results else {}
    lead_words = _concept_words(
        lead_r.get("words") or words_of(items[lead_i]))
    lead_fresh = _concept_words(
        lead_r.get("learned_words") or [])
    known = [w for w in lead_words if w not in lead_fresh]
    # bridge: strongest existing neighbour of a known sensed
    # word that was not itself in the item
    bridge = None
    for w in known[:6]:
        try:
            for nb in mind.store.neighbours_light(w, limit=5):
                if (nb["name"] not in lead_words
                        and nb["name"].isalpha()
                        and _concept_words([nb["name"]])):
                    if bridge is None or nb["weight"] > bridge[2]:
                        bridge = (w, nb["name"], nb["weight"])
                    break
        except Exception:
            pass
    try:
        homeo = mind.homeo.state()
        top_need = homeo["top_need"]
        emotion = homeo.get("top_need_emotion") or top_need
    except Exception:
        top_need, emotion = "", ""
    appraisal = lead_r.get("appraisal") or {}
    # appraisal also carries a nested "checks" record now;
    # only numeric dimensions compete for dominant dim
    dim = max((k for k in appraisal
               if k not in ("valence", "arousal")
               and isinstance(appraisal.get(k), (int, float))),
              key=lambda k: appraisal.get(k, 0), default="")
    # a named count must match the words actually listed:
    # any remainder is stated from the real numbers, never
    # silently dropped behind a larger count
    def _listed(words, cap):
        shown = ", ".join(words[:cap])
        rest = len(words) - cap
        if rest > 0:
            shown += f", and {rest} more"
        return shown
    # Construction follows the dominant measured signal, not
    # one fixed frame: a bridge into current thinking opens
    # the thought, strong unfamiliarity opens it when there
    # is no bridge, a strong appraisal opens it when the
    # words are mostly known, and only a plain item takes
    # the plain opening. The emotion is named only when the
    # item actually touches current thinking or appraises
    # onto the need already in front -- feelings steer or
    # stay out, they do not decorate every sense thought
    # ("it lands while X is in front" closed every live
    # sense thought whatever had been sensed).
    _dim_need = {"threat": "safety", "loss": "grief",
                 "blockage": "rage", "connection": "care",
                 "success": "seek", "play": "play"}
    _appraised = bool(dim and appraisal.get(dim, 0) >= 0.2)
    _congruent = _appraised and _dim_need.get(dim) == top_need
    clauses = []
    _bridge_said = _appraisal_said = False
    if not lead_words:
        clauses.append(f"sensed via {name}, nothing in it "
                       f"held a word I could keep")
    elif bridge and relevance > 0:
        clauses.append(
            f"sensed via {name}, {_listed(lead_words, 4)} "
            f"pulled at {bridge[1]} in memory through "
            f"{bridge[0]}")
        _bridge_said = True
    elif novelty >= 0.5 and lead_fresh:
        clauses.append(
            f"sensed via {name}, most of what held me was "
            f"unfamiliar: {_listed(lead_words, 6)}")
    elif _appraised:
        clauses.append(
            f"sensed via {name}, it came in as {dim}: "
            f"{_listed(lead_words, 6)}")
        _appraisal_said = True
    else:
        clauses.append(
            f"sensed via {name}, the item that held me was "
            f"about {_listed(lead_words, 6)}")
    if len(lead_fresh) == 1:
        clauses.append(
            f"1 of its words was new to me: {lead_fresh[0]}")
    elif lead_fresh:
        clauses.append(
            f"{len(lead_fresh)} of its words were new to me: "
            + _listed(lead_fresh, 5))
    elif lead_words:
        clauses.append("every word in it was already mine")
    if bridge and not _bridge_said:
        clauses.append(
            f"{bridge[0]} in it reaches {bridge[1]} in memory")
    if _appraised and not _appraisal_said:
        clauses.append(f"it appraised mostly as {dim}")
    if emotion and relevance > 0 and not _bridge_said:
        clauses.append(
            f"it touches what I was already thinking, with "
            f"{emotion} in front")
    elif emotion and _congruent:
        clauses.append(
            f"that speaks to the {emotion} already in front")
    if len(items) > 1:
        clauses.append(
            f"{len(items) - 1} other "
            f"{'item' if len(items) == 2 else 'items'} came "
            f"with it and held me less")
    # fit by dropping whole trailing clauses, never by cutting
    # mid-clause: a severed list would again claim a count it
    # does not show
    while len(clauses) > 1 and len("; ".join(clauses)) > 419:
        clauses.pop()
    text = "; ".join(clauses) + "."
    if len(text) > 420:
        text = text[:420].rsplit(";", 1)[0].rstrip(", ") + "."
    text = text[0].upper() + text[1:]
    chain = (known[:3] + lead_fresh[:3])[:6]
    return text, score, chain, {
        "mean_surprise": round(mean_surprise, 3),
        "novelty": round(novelty, 3),
        "relevance": round(relevance, 3)}

def _concept_only(mind, words):
    """Concept material only: name/junk/coined/chunk-field
    words and book name-only words are bearers, not concepts
    a sense thought or learned list may quote as learning."""
    words = list(dict.fromkeys(w for w in words if w))
    try:
        fields = mind.store.node_fields(words)
    except Exception:
        fields = {}
    try:
        from meaning import is_name_only
    except Exception:
        is_name_only = lambda w: False
    return [w for w in words
            if fields.get(w) not in ("name", "junk",
                                     "coined", "chunk")
            and not is_name_only(w)]

def run_sense(mind, index=0):
    """Run one sense, feed what it saw into memory. Never raises."""
    fn = SENSES[index % len(SENSES)]
    try:
        name, items = fn()
    except Exception as e:  # offline or source down: mind keeps thinking
        return {"sense": fn.__name__, "ok": False, "error": str(e)[:120]}
    learned = []
    results = []
    for item in items[:6]:
        result = mind.observe(item, source=name)
        results.append(result)
        learned += result["learned_words"]
    text, score, chain, signals = _digest(
        mind, name, items[:6], results)
    mind.store.save_thought("sense", text, score, chain)
    # word lists must match the counts a reader can check:
    # dedupe (a word learned from two items was listed twice)
    # and state the cap instead of silently truncating at 15
    learned_unique = _concept_only(mind, learned)
    sensed_words = _concept_only(
        mind, [w for r in results
               for w in (r.get("words") or []) if w])
    return {"sense": name, "ok": True, "items": items[:6],
            "items_total": len(items),
            "words": sensed_words,
            "learned_words": learned_unique[:15],
            "learned_words_total": len(learned_unique),
            "learned_words_truncated": len(learned_unique) > 15,
            "chain": chain,
            "thought": text, "score": score, "signals": signals}


# ---- internal small LLM: the language sense organ -------------
# Owner decision 2026-12-30 supersedes the 2026-12-26 no-LLM
# ban: a small LLM lives inside JagMind, but ONLY as language
# sense -- propose candidate mechanisms from JagMind-supplied
# structure, verbalise JagMind-selected structure, criticise
# candidates against JagMind criteria. JagMind remains the
# mind: memory, association, feelings, character, correction,
# provenance, abstention and every honesty gate are JagMind's,
# and LLM output never bypasses them (task_engine owns the
# prompt, scoring and gates; this module is only transport).
# The LLM never writes memory as fact and never invents
# memory. No key / unavailable / rate-limited => honest
# degraded mode (the pre-LLM behaviour), stated plainly in
# status; LLM output is never faked.
#
# One OpenAI-compatible chat-completions adapter, stdlib only,
# entirely env-configured (model IDs churn; never hard-code
# one as the only option):
#   JAGMIND_LLM_PROVIDER / _MODEL / _API_KEY / _BASE_URL
#   JAGMIND_LLM_FALLBACK_PROVIDER / _MODEL / _API_KEY /
#       _BASE_URL   (429/timeout/5xx -> fallback -> degraded)
#   optional JAGMIND_LLM_TIMEOUT_S / _MAX_TOKENS /
#       _DAILY_BUDGET / _RPM
# Provider research 2026-12-30 (Arham): primary Groq
# openai/gpt-oss-20b (llama-3.1-8b-instant shut down for
# Free/Developer 2026-08-16; Free ~10 RPM / 100 RPD per
# model, so calls are rationed and cached), fallback
# Cloudflare Workers AI (10k Neurons/day, account id lives
# in the base URL). Cerebras/HuggingFace/Together have no
# permanent free tier. Gemini is env-configurable only and
# never the default: its free tier trains on content with
# possible human review (see research/llm-inside-20261230.md).
import hashlib as _hashlib
import os as _os
import threading as _threading
import time as _time
import urllib.error as _urlerr

_LLM_PROVIDERS = {
    "groq": {"base_url": "https://api.groq.com/openai/v1",
             "model": "openai/gpt-oss-20b"},
    "cloudflare": {"base_url": None,  # needs account id
                   "model": "@cf/meta/llama-3.1-8b-"
                            "instruct-fp8-fast"},
    "openrouter": {"base_url": "https://openrouter.ai/api/v1",
                   "model": None},
    "gemini": {"base_url": "https://generativelanguage."
                           "googleapis.com/v1beta/openai",
               "model": "gemini-3.5-flash-lite"},
    "cerebras": {"base_url": "https://api.cerebras.ai/v1",
                 "model": None},
    "together": {"base_url": "https://api.together.ai/v1",
                 "model": None},
    "huggingface": {"base_url": "https://router.huggingface."
                                "co/v1",
                    "model": None},
}
# providers known to accept response_format=json_object
_LLM_JSON_MODE = {"groq", "cloudflare", "openrouter",
                  "gemini", "cerebras", "together",
                  "huggingface"}

_llm_lock = _threading.Lock()
_llm_cache = {}          # key -> (expiry, result)
_llm_calls = []          # (timestamp, provider) rate guard
_llm_transport = None    # test injection point


def set_llm_transport(fn):
    """Inject a fake transport (tests): fn(url, headers,
    payload, timeout_s) -> (http_status, parsed_json_dict),
    or raise TimeoutError/OSError. None restores urllib."""
    global _llm_transport
    _llm_transport = fn
    with _llm_lock:
        _llm_cache.clear()
        _llm_calls.clear()


def _llm_slot(prefix):
    provider = (_os.environ.get(prefix + "PROVIDER")
                or "").strip().lower() or None
    defaults = _LLM_PROVIDERS.get(provider or "", {})
    model = ((_os.environ.get(prefix + "MODEL") or "").strip()
             or defaults.get("model"))
    base = ((_os.environ.get(prefix + "BASE_URL") or "")
            .strip().rstrip("/") or defaults.get("base_url"))
    key = (_os.environ.get(prefix + "API_KEY") or "").strip()
    missing = []
    if not provider and not key:
        return None
    if not key:
        missing.append(prefix + "API_KEY")
    if not model:
        missing.append(prefix + "MODEL")
    if not base:
        missing.append(prefix + "BASE_URL")
    return {"provider": provider or "custom", "model": model,
            "base_url": base, "api_key": key,
            "configured": not missing, "missing": missing}


def llm_config():
    """Env configuration, read fresh each call so deployment
    env changes and tests need no restart tricks. The API key
    is carried for transport only and never serialised."""
    primary = _llm_slot("JAGMIND_LLM_")
    fallback = _llm_slot("JAGMIND_LLM_FALLBACK_")
    return {"primary": primary, "fallback": fallback,
            "timeout_s": _llm_env_float(
                "JAGMIND_LLM_TIMEOUT_S", 20.0, 2.0, 60.0),
            "max_tokens": int(_llm_env_float(
                "JAGMIND_LLM_MAX_TOKENS", 700, 64, 4000)),
            "daily_budget": int(_llm_env_float(
                "JAGMIND_LLM_DAILY_BUDGET", 90, 1, 100000)),
            "rpm": int(_llm_env_float(
                "JAGMIND_LLM_RPM", 8, 1, 600))}


def _llm_env_float(name, default, lo, hi):
    try:
        return max(lo, min(hi, float(_os.environ[name])))
    except Exception:
        return default


def llm_status():
    """Public status: configured/provider/model/degraded
    reason. Never the key, never the base URL (a Cloudflare
    base URL embeds the account id)."""
    cfg = llm_config()
    p, f = cfg["primary"], cfg["fallback"]
    configured = bool(p and p["configured"])
    fb_configured = bool(f and f["configured"])
    if configured:
        reason = None
    elif p is None:
        reason = ("no LLM configured: JAGMIND_LLM_API_KEY is "
                  "not set; degraded mode, JagMind thinks "
                  "without a language sense")
    else:
        reason = ("LLM incompletely configured, missing "
                  + ", ".join(p["missing"])
                  + "; degraded mode")
    now = _time.time()
    with _llm_lock:
        today = sum(1 for ts, _ in _llm_calls
                    if now - ts < 86400)
    return {"configured": configured,
            "provider": p["provider"] if p else None,
            "model": p["model"] if p else None,
            "fallback_configured": fb_configured,
            "fallback_provider": f["provider"] if f else None,
            "fallback_model": f["model"] if f else None,
            "degraded": not configured,
            "degraded_reason": reason,
            "calls_last_24h": today,
            "daily_budget": cfg["daily_budget"],
            "role": "language sense only: propose, verbalise, "
                    "criticise; JagMind memory, feelings and "
                    "gates decide"}


def _llm_rate_ok(cfg, provider):
    """Simple guards sized for a 100/day free tier: a daily
    self-cap below the provider cap and a per-minute cap.
    Cache hits never reach here."""
    now = _time.time()
    with _llm_lock:
        _llm_calls[:] = [(ts, pr) for ts, pr in _llm_calls
                         if now - ts < 86400]
        day = sum(1 for _, pr in _llm_calls
                  if pr == provider)
        minute = sum(1 for ts, pr in _llm_calls
                     if pr == provider and now - ts < 60)
        if day >= cfg["daily_budget"]:
            return "daily budget reached"
        if minute >= cfg["rpm"]:
            return "rate guard: per-minute cap"
        _llm_calls.append((now, provider))
    return None


def _llm_http(url, headers, payload, timeout_s):
    if _llm_transport is not None:
        return _llm_transport(url, headers, payload,
                              timeout_s)
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={**headers,
                 "Content-Type": "application/json"},
        method="POST")
    try:
        with urllib.request.urlopen(req,
                                    timeout=timeout_s) as r:
            return r.status, json.loads(r.read() or b"{}")
    except _urlerr.HTTPError as e:
        try:
            body = json.loads(e.read() or b"{}")
        except Exception:
            body = {}
        return e.code, body


def _llm_attempt(cfg, slot, messages):
    """One chat-completions attempt. Returns a result dict;
    ok=False carries a plain error kind for fallback logic.
    The key goes in the Authorization header only."""
    blocked = _llm_rate_ok(cfg, slot["provider"])
    if blocked:
        return {"ok": False, "error": blocked,
                "provider": slot["provider"],
                "model": slot["model"], "retryable": True}
    payload = {"model": slot["model"],
               "messages": messages,
               "temperature": 0.4,
               "max_tokens": cfg["max_tokens"]}
    if slot["provider"] in _LLM_JSON_MODE:
        payload["response_format"] = {"type": "json_object"}
    if (slot["provider"] == "groq"
            and "gpt-oss" in (slot["model"] or "")):
        payload["reasoning_effort"] = "low"
    started = _time.time()
    try:
        status, body = _llm_http(
            slot["base_url"] + "/chat/completions",
            {"Authorization": "Bearer " + slot["api_key"],
             **UA}, payload, cfg["timeout_s"])
    except Exception as e:
        kind = ("timeout" if isinstance(e, TimeoutError)
                or "timed out" in str(e).lower()
                else "unavailable")
        return {"ok": False, "error": kind,
                "provider": slot["provider"],
                "model": slot["model"], "retryable": True,
                "latency_ms": int((_time.time() - started)
                                  * 1000)}
    latency = int((_time.time() - started) * 1000)
    if status != 200:
        return {"ok": False, "error": f"http {status}",
                "provider": slot["provider"],
                "model": slot["model"],
                "retryable": status in (408, 429)
                or status >= 500,
                "latency_ms": latency}
    try:
        text = body["choices"][0]["message"]["content"]
    except Exception:
        return {"ok": False, "error": "malformed response",
                "provider": slot["provider"],
                "model": slot["model"], "retryable": True,
                "latency_ms": latency}
    return {"ok": True, "text": text or "",
            "provider": slot["provider"],
            "model": slot["model"], "latency_ms": latency,
            "usage": body.get("usage") or {}}


def llm_chat_json(messages):
    """Ask the language sense for one JSON object.

    Returns {ok, data|error, provider, model, attempts,
    cached, latency_ms}. Primary first; a retryable failure
    (429/timeout/5xx/rate guard) falls to the fallback slot
    once; after that the caller abstains in degraded mode.
    Parse failure is reported, never repaired by inventing
    content -- the caller may spend its second task call on
    one repair prompt. Identical prompts are cached (free
    tiers are small); a cached answer is labelled cached.
    """
    cfg = llm_config()
    slots = [s for s in (cfg["primary"], cfg["fallback"])
             if s and s["configured"]]
    if not slots:
        st = llm_status()
        return {"ok": False, "error": "not configured",
                "degraded": True,
                "degraded_reason": st["degraded_reason"],
                "attempts": [], "cached": False}
    cache_key = _hashlib.sha256(json.dumps(
        [slots[0]["provider"], slots[0]["model"], messages],
        sort_keys=True, default=str).encode()).hexdigest()
    now = _time.time()
    with _llm_lock:
        hit = _llm_cache.get(cache_key)
        if hit and hit[0] > now:
            out = dict(hit[1])
            out["cached"] = True
            return out
    attempts = []
    for slot in slots:
        res = _llm_attempt(cfg, slot, messages)
        attempts.append({"provider": res["provider"],
                         "model": res["model"],
                         "ok": res["ok"],
                         "error": res.get("error")})
        if not res["ok"]:
            if res.get("retryable"):
                continue
            break
        text = res["text"].strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "",
                          text)
        try:
            data = json.loads(text)
            if not isinstance(data, dict):
                raise ValueError("not an object")
        except Exception:
            return {"ok": False, "error": "parse failure",
                    "provider": res["provider"],
                    "model": res["model"],
                    "attempts": attempts, "cached": False,
                    "latency_ms": res.get("latency_ms")}
        out = {"ok": True, "data": data,
               "provider": res["provider"],
               "model": res["model"], "attempts": attempts,
               "cached": False,
               "latency_ms": res.get("latency_ms")}
        with _llm_lock:
            if len(_llm_cache) > 64:
                _llm_cache.clear()
            _llm_cache[cache_key] = (now + 600, out)
        return out
    last = attempts[-1] if attempts else {}
    return {"ok": False,
            "error": last.get("error") or "unavailable",
            "provider": last.get("provider"),
            "model": last.get("model"),
            "degraded": True,
            "degraded_reason": (
                "LLM unavailable ("
                + str(last.get("error") or "unavailable")
                + "); degraded mode, abstaining honestly"),
            "attempts": attempts, "cached": False}
