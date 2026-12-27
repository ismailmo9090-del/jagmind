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
