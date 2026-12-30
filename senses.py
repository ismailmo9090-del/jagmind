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
import ipaddress as _ipaddress
import os as _os
import sqlite3 as _sqlite3
import threading as _threading
import time as _time
import urllib.error as _urlerr
import urllib.parse as _urlparse

# What leaves the server when a provider is configured,
# stated in /status and /agent/protocol (Mahnoor audit
# 2026-12-30: disclosure + minimisation). Memory ids,
# confidence values and keys are never sent; feelings go
# only as a coarse top-need bias label.
LLM_DATA_NOTE = (
    "minimised structure text is sent to the configured "
    "provider: task text, typed propositions, goal, "
    "mechanism kinds needed, constraints, association "
    "words with provenance tiers, correction "
    "assertion/superseded text, JagMind idea skeletons, "
    "abstention_reason and a coarse feelings-bias label; "
    "the critic call also sends candidate mechanism, "
    "evidence-link ids and falsifier text plus "
    "constraints; memory ids, confidence values and "
    "keys are not sent")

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
    or raise TimeoutError/OSError. None restores urllib.
    Test hook only: also resets cache and the budget ledger
    so test sections stay isolated."""
    global _llm_transport
    _llm_transport = fn
    with _llm_lock:
        _llm_cache.clear()
        _llm_calls.clear()
        _llm_budget_save([])


def _llm_forget_memory():
    """Drop in-memory cache/counters only (tests simulate a
    process restart; the persisted budget ledger, when
    DB_PATH is set, must still bind)."""
    with _llm_lock:
        _llm_cache.clear()
        _llm_calls.clear()


_LLM_PROVIDER_HOSTS = {
    "groq": {"api.groq.com"},
    "cloudflare": {"api.cloudflare.com"},
    "openrouter": {"openrouter.ai"},
    "gemini": {"generativelanguage.googleapis.com"},
    "cerebras": {"api.cerebras.ai"},
    "together": {"api.together.ai"},
    "huggingface": {"router.huggingface.co"},
}


def _llm_canonical_ip(host):
    """IP for any numeric host encoding (dotted, short,
    octal, decimal, hex -- inet_aton forms), else None."""
    import re as _re_ip
    import socket as _socket_ip
    if not _re_ip.fullmatch(r"[0-9a-fA-FxX.]+", host):
        return None
    if not any(ch.isdigit() for ch in host):
        return None
    try:
        packed = _socket_ip.inet_aton(host)
    except Exception:
        return _ipaddress.ip_address("0.0.0.0")
    return _ipaddress.ip_address(packed)


def _llm_hostname_ok(host):
    """Principled hostname classes, no DNS resolution:
    special-use / loopback / private-network suffixes
    (localhost and *.localhost, *.localdomain, mDNS
    *.local, *.home.arpa, *.internal and friends, and the
    RFC special-use TLDs) are rejected by name class, as
    are IP-encoding DNS names -- a dotted-quad or
    hyphen-quad embedded in the labels, or a bare numeric
    label that canonicalises as an address -- because
    wildcard-DNS names of that shape resolve to the
    encoded address. Honest limit: without resolving, an
    arbitrary public name that secretly points at a
    private address (rebinding) cannot be detected here;
    that is why a custom host still needs the explicit
    owner flag, and provider hosts stay allowlisted."""
    import re as _re_hn
    if not host or len(host) > 253 or "_" in host:
        return False
    try:
        host.encode("idna")
    except Exception:
        return False
    labels = host.split(".")
    if any(not lab or len(lab) > 63
           or lab.startswith("-") or lab.endswith("-")
           or not _re_hn.fullmatch(r"[a-z0-9-]+", lab)
           for lab in labels):
        return False
    if host in ("localhost", "localdomain") or \
            host.endswith((
                ".localhost", ".localdomain", ".local",
                ".arpa", ".internal", ".lan",
                ".home", ".corp", ".intranet", ".invalid",
                ".test", ".example", ".onion", ".alt",
                ".private", ".mesh", ".i2p", ".bit",
                ".exit", ".gnu", ".zkey", ".bazar",
                ".coin", ".emc", ".lib")):
        return False
    # known loopback / wildcard-IP DNS services: public
    # names whose whole purpose is resolving to loopback
    # or to an address encoded in the name. Registry of
    # the service domains, exact or any subdomain; an
    # arbitrary rebinding name still cannot be caught
    # without resolution (honest limit above), but the
    # known classes are name classes, not rebinding.
    for svc in ("lvh.me", "localtest.me", "vcap.me",
                "traefik.me", "nip.io", "sslip.io",
                "xip.io", "local.gd", "localho.st",
                "localhost.run", "fuf.me", "127.0.0.1.nip.io"):
        if host == svc or host.endswith("." + svc):
            return False
    if labels[-1].isdigit():
        return False  # numeric TLD: an address in disguise
    # IP-encoding DNS name: four numeric labels in a row
    # (127.0.0.1.<wildcard-dns>) or a hyphen-quad label
    # (127-0-0-1.<wildcard-dns>), decimal/hex/octal alike;
    # hex-byte quads (c0.a8.01.01 / c0-a8-01-01) and a
    # bare 8-hex-digit label (c0a80101, 7f000001) encode
    # the same address in one label
    def _numeric(lab):
        return bool(_re_hn.fullmatch(
            r"(0[xX][0-9a-fA-F]+|[0-9]+)", lab))

    def _hexbyte(lab):
        return bool(_re_hn.fullmatch(
            r"(0[xX])?[0-9a-f]{1,2}", lab)) and \
            any(c.isdigit() for c in lab)
    for i in range(len(labels) - 3):
        quad = labels[i:i + 4]
        if all(_numeric(lab) for lab in quad):
            return False
        if all(_hexbyte(lab) for lab in quad) and any(
                any(c.isalpha() for c in lab)
                for lab in quad):
            return False
    for lab in labels:
        parts = lab.split("-")
        if len(parts) == 4 and (
                all(_numeric(p) for p in parts)
                or (all(_hexbyte(p) for p in parts)
                    and any(any(c.isalpha() for c in p)
                            for p in parts))):
            return False
        if _re_hn.fullmatch(r"(0x)?[0-9a-f]{8}", lab) \
                and any(c.isdigit() for c in lab):
            return False  # hex-encoded IPv4 in one label
        if _numeric(lab) and _llm_canonical_ip(lab) \
                is not None:
            return False  # bare address label in a name
    return True


def _llm_ip_global(ip):
    """Globality of the address a connection would reach:
    translation prefixes embed an IPv4 (NAT64 well-known
    and local-use, 6to4, Teredo, v4-mapped) and Python
    calls NAT64-embedded loopback/RFC1918 global, so the
    embedded address must itself be global."""
    if isinstance(ip, _ipaddress.IPv6Address):
        embedded = ip.ipv4_mapped or ip.sixtofour
        if ip.teredo is not None:
            embedded = ip.teredo[1]
        packed = ip.packed
        if packed[:6] == bytes.fromhex("0064ff9b0001"):
            return False  # NAT64 local-use prefix, not global
        if packed[:12] == bytes.fromhex(
                "0064ff9b0000000000000000"):
            embedded = _ipaddress.IPv4Address(packed[12:])
        if embedded is not None:
            return bool(embedded.is_global)
    return bool(ip.is_global)


def _llm_base_ok(base, provider=None):
    """Provider base URL: https on the default port only
    (an alternate port on a provider host is still a
    different service), no embedded credentials, host on
    the provider allowlist. Alternate IP encodings
    (0177.0.0.1, 2130706433, 0x7f000001, 127.1, CGNAT)
    canonicalise and are blocked; a custom host needs the
    explicit owner flag JAGMIND_LLM_ALLOW_CUSTOM_HOST=1
    and still must be a public global address or a
    hostname outside every loopback/private/IP-encoding
    name class (Mahnoor re-audit 3 SSRF)."""
    try:
        u = _urlparse.urlparse(str(base or ""))
        port = u.port
    except Exception:
        return False
    if u.scheme != "https" or not u.hostname:
        return False
    if port is not None and port != 443:
        return False
    if u.username or u.password:
        return False
    host = u.hostname.lower().rstrip(".")
    ip = None
    try:
        ip = _ipaddress.ip_address(host)
    except ValueError:
        ip = _llm_canonical_ip(host)
    if ip is None and not _llm_hostname_ok(host):
        return False
    if ip is not None:
        # an IP host is never a provider host: allowlist
        # providers reject it outright; custom needs flag
        if provider in _LLM_PROVIDER_HOSTS:
            return False
        if _os.environ.get(
                "JAGMIND_LLM_ALLOW_CUSTOM_HOST") != "1":
            return False
        return _llm_ip_global(ip)
    allowed = _LLM_PROVIDER_HOSTS.get(provider or "")
    if allowed is not None:
        return host in allowed
    if _os.environ.get(
            "JAGMIND_LLM_ALLOW_CUSTOM_HOST") != "1":
        return False
    return "." in host and not host.endswith(".invalid")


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
    elif not _llm_base_ok(base, provider):
        missing.append(prefix + "BASE_URL"
                       "(https public host only)")
    return {"provider": provider or "custom", "model": model,
            "base_url": base, "api_key": key,
            "configured": not missing, "missing": missing}


def _llm_config_full():
    """Internal adapter config INCLUDING keys. Never
    serialise, log or return this beyond the adapter;
    llm_config() is the redacted public view."""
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


def llm_config():
    """Redacted public config: provider/model/missing and
    whether a key is set -- never the key or base URL, so
    an accidental json.dumps(llm_config()) cannot leak."""
    cfg = _llm_config_full()
    out = {k: v for k, v in cfg.items()
           if k not in ("primary", "fallback")}
    for name in ("primary", "fallback"):
        slot = cfg[name]
        out[name] = None if slot is None else {
            "provider": slot["provider"],
            "model": slot["model"],
            "configured": slot["configured"],
            "missing": list(slot["missing"]),
            "api_key_set": bool(slot["api_key"])}
    return out


def _llm_env_float(name, default, lo, hi):
    try:
        return max(lo, min(hi, float(_os.environ[name])))
    except Exception:
        return default


def llm_status():
    """Public status: configured/provider/model/degraded
    reason. Never the key, never the base URL (a Cloudflare
    base URL embeds the account id). Fallback-only is
    configured truthfully: provider/model name the slot
    that will actually answer (Mahnoor audit)."""
    cfg = _llm_config_full()
    p, f = cfg["primary"], cfg["fallback"]
    primary_ok = bool(p and p["configured"])
    fb_ok = bool(f and f["configured"])
    configured = primary_ok or fb_ok
    effective = p if primary_ok else (f if fb_ok else p)
    if configured:
        reason = None
    elif p is None and f is None:
        reason = ("no LLM configured: JAGMIND_LLM_API_KEY is "
                  "not set; degraded mode, JagMind thinks "
                  "without a language sense")
    else:
        missing = []
        for slot in (p, f):
            if slot is not None and not slot["configured"]:
                missing += slot["missing"]
        reason = ("LLM incompletely configured, missing "
                  + ", ".join(missing or ["configuration"])
                  + "; degraded mode")
    now = _time.time()
    persisted = _llm_budget_load()
    with _llm_lock:
        stamps = persisted if persisted is not None else [
            ts for ts, _ in _llm_calls]
    today = sum(1 for ts in stamps if now - ts < 86400)
    return {"configured": configured,
            "primary_configured": primary_ok,
            "provider": effective["provider"]
            if effective else None,
            "model": effective["model"] if effective
            else None,
            "fallback_configured": fb_ok,
            "fallback_provider": f["provider"] if f else None,
            "fallback_model": f["model"] if f else None,
            "degraded": not configured,
            "degraded_reason": reason,
            "calls_last_24h": today,
            "daily_budget": cfg["daily_budget"],
            "budget_scope": "global across providers, "
                            "HTTP attempts counted",
            "budget_persisted": persisted is not None,
            "data_sent_to_provider": LLM_DATA_NOTE,
            "role": "language sense only: propose, verbalise, "
                    "criticise; JagMind memory, feelings and "
                    "gates decide"}


def _llm_budget_load():
    """Persisted HTTP-attempt timestamps from the existing
    store state table, when DB_PATH is explicitly set
    (Render sets it; a bare repo checkout does not, so
    tests/dev never dirty the live DB file). None means
    persistence unavailable -> in-memory ledger only.
    Snapshot restore can roll the ledger back, which is
    why the daily self-cap stays below the provider cap."""
    path = _os.environ.get("DB_PATH")
    if not path:
        return None
    try:
        db = _sqlite3.connect(path, timeout=2)
        try:
            db.execute(
                "CREATE TABLE IF NOT EXISTS state("
                "key TEXT PRIMARY KEY, value TEXT)")
            row = db.execute(
                "SELECT value FROM state WHERE key=?",
                ("llm_budget_v1",)).fetchone()
        finally:
            db.close()
        if not row:
            return []
        return [float(x) for x in json.loads(row[0])]
    except Exception:
        return None


def _llm_budget_save(stamps):
    path = _os.environ.get("DB_PATH")
    if not path:
        return
    try:
        db = _sqlite3.connect(path, timeout=2)
        try:
            db.execute(
                "CREATE TABLE IF NOT EXISTS state("
                "key TEXT PRIMARY KEY, value TEXT)")
            db.execute(
                "INSERT INTO state(key,value) VALUES(?,?) "
                "ON CONFLICT(key) DO UPDATE SET "
                "value=excluded.value",
                ("llm_budget_v1", json.dumps(stamps)))
            db.commit()
        finally:
            db.close()
    except Exception:
        pass


def _llm_rate_ok(cfg, provider):
    """GLOBAL guards across providers combined (primary +
    fallback share one daily budget and one per-minute
    cap; Mahnoor audit: per-provider caps doubled the
    spend). Every HTTP attempt reserves a slot before it
    is sent, so fallback/repair attempts count too.
    Cache hits never reach here."""
    now = _time.time()
    with _llm_lock:
        persisted = _llm_budget_load()
        stamps = persisted if persisted is not None else [
            ts for ts, _ in _llm_calls]
        stamps = [ts for ts in stamps if now - ts < 86400]
        if len(stamps) >= cfg["daily_budget"]:
            return "daily budget reached"
        minute = sum(1 for ts in stamps if now - ts < 60)
        if minute >= cfg["rpm"]:
            return "rate guard: per-minute cap"
        stamps.append(now)
        _llm_calls[:] = [(ts, provider) for ts in stamps]
        if persisted is not None:
            _llm_budget_save(stamps)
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
    if not isinstance(status, int) \
            or isinstance(status, bool):
        # transport-internal shape, but a malformed status
        # abstains like any malformed response, never raises
        return {"ok": False, "error": "malformed response",
                "provider": slot["provider"],
                "model": slot["model"], "retryable": True,
                "latency_ms": latency}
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
        text = None
    if not isinstance(text, str):
        # provider output is external input: a non-string
        # content (int/list/dict/bool/null) is a malformed
        # response to abstain on, never an exception
        # (Mahnoor re-audit 3)
        return {"ok": False, "error": "malformed response",
                "provider": slot["provider"],
                "model": slot["model"], "retryable": True,
                "latency_ms": latency}
    return {"ok": True, "text": text,
            "provider": slot["provider"],
            "model": slot["model"], "latency_ms": latency,
            "usage": body.get("usage") or {}}


def llm_chat_json(messages, max_attempts=None,
                  cache_scope=None):
    """Ask the language sense for one JSON object.

    Returns {ok, data|error, provider, model, attempts,
    cached, latency_ms}. Primary first; a retryable failure
    (429/timeout/5xx/rate guard) AND a parse failure fall
    to the fallback slot once (Mahnoor audit: garbage from
    the primary never tried the fallback); after that the
    caller abstains in degraded mode. max_attempts caps
    HTTP attempts for this logical call (the task pass
    enforces a per-task HTTP cap across propose/critic/
    repair). Identical prompts are cached (free tiers are
    small); the cache key is scoped to the calling mind
    and to provider/model/base/key rotation, and a cached
    answer is labelled cached."""
    cfg = _llm_config_full()
    slots = [s for s in (cfg["primary"], cfg["fallback"])
             if s and s["configured"]]
    if not slots:
        st = llm_status()
        return {"ok": False, "error": "not configured",
                "degraded": True,
                "degraded_reason": st["degraded_reason"],
                "attempts": [], "cached": False}
    if max_attempts is not None:
        slots = slots[:max(0, int(max_attempts))]
        if not slots:
            return {"ok": False,
                    "error": "attempt cap reached",
                    "degraded": True,
                    "degraded_reason": (
                        "per-task HTTP attempt cap reached; "
                        "abstaining honestly"),
                    "attempts": [], "cached": False}
    cache_key = _hashlib.sha256(json.dumps(
        [str(cache_scope or ""),
         [[s["provider"], s["model"], s["base_url"],
           _hashlib.sha256(s["api_key"].encode())
           .hexdigest()[:12]] for s in slots],
         messages],
        sort_keys=True, default=str).encode()).hexdigest()
    now = _time.time()
    with _llm_lock:
        hit = _llm_cache.get(cache_key)
        if hit and hit[0] > now:
            out = dict(hit[1])
            out["cached"] = True
            return out
    attempts = []
    last_parse = None
    for slot in slots:
        res = _llm_attempt(cfg, slot, messages)
        attempts.append({"provider": res["provider"],
                         "model": res["model"],
                         "ok": res["ok"],
                         "http": res.get("error") not in (
                             "daily budget reached",
                             "rate guard: per-minute cap"),
                         "error": res.get("error")})
        if not res["ok"]:
            if res.get("retryable"):
                continue
            break
        text = res.get("text")
        text = text.strip() if isinstance(text, str) \
            else ""
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "",
                          text)
        try:
            data = json.loads(text)
            if not isinstance(data, dict):
                raise ValueError("not an object")
        except Exception:
            # garbage JSON is a provider failure like any
            # other: the fallback gets its one chance
            # within the attempt cap before parse abstain
            last_parse = res
            attempts[-1]["ok"] = False
            attempts[-1]["error"] = "parse failure"
            continue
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
    if last_parse is not None and attempts and all(
            a.get("error") == "parse failure"
            for a in attempts):
        return {"ok": False, "error": "parse failure",
                "provider": last_parse["provider"],
                "model": last_parse["model"],
                "attempts": attempts, "cached": False,
                "latency_ms": last_parse.get("latency_ms")}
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
