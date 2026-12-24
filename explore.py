"""Exploration: the hunger for new words and new things.

A human mind does not rotate the same words forever. It explores:
hears an unknown word and researches it, stumbles on something new
in the world, and when no word exists for a feeling or idea, it
coins one. This module is that hunger.
"""
import json, re, urllib.parse, urllib.request

UA = {"User-Agent": "JagMind/0.1 (personal mind server; contact: owner)"}
STOP = set("the and for with that this from were was are has have had "
           "not but its it is in on of to a an as by at or be".split())


def _get_json(url, timeout=3):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def words_of(text, limit=30):
    return [w for w in re.findall(r"[a-z]+", text.lower())
            if w not in STOP and len(w) > 3][:limit]


def research_word(word):
    """Look up an unknown word in the real world (Wikipedia)."""
    q = urllib.parse.quote(word)
    try:
        data = _get_json(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{q}")
        extract = data.get("extract", "")
        if extract:
            return {"word": word, "source": "wikipedia",
                    "meaning": extract[:400],
                    "words": words_of(extract)}
    except Exception:
        pass
    try:
        data = _get_json(
            f"https://api.dictionaryapi.dev/api/v2/entries/en/{q}")
        meaning = data[0]["meanings"][0]["definitions"][0]["definition"]
        return {"word": word, "source": "dictionary",
                "meaning": meaning[:400], "words": words_of(meaning)}
    except Exception:
        return None


def discover_random():
    """Stumble on something entirely new in the world."""
    try:
        data = _get_json(
            "https://en.wikipedia.org/api/rest_v1/page/random/summary")
        title = data.get("title", "")
        extract = data.get("extract", "")
        if title and extract:
            return {"word": title.lower(), "source": "wikipedia-random",
                    "meaning": extract[:400],
                    "words": words_of(title + " " + extract)}
    except Exception:
        pass
    return None


def coin_word(a, b, rng):
    """Invent a new word for a concept that has no name yet."""
    def root(w):
        w = re.sub(r"[^a-z]", "", w.lower())
        return w[:max(3, len(w) // 2 + 1)]
    endings = ["ara", "ilo", "una", "ek", "ora", "ima", "esh", "alu"]
    candidates = [
        root(a) + root(b)[1:],
        root(a) + rng.choice(endings),
        root(b) + root(a)[1:],
        a[:3] + b[-3:] + rng.choice(endings),
    ]
    word = rng.choice([c for c in candidates if 4 <= len(c) <= 11]
                      or candidates)
    return word
