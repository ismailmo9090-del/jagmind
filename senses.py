"""Eyes and ears: the whole world, not only coding.

Free sources, no API keys. Every sense is polite: short timeout,
honest user-agent, and internet content is treated as information,
never as an order.
"""
import json, re, urllib.request, xml.etree.ElementTree as ET
from config import APP_NAME, HOME_LAT, HOME_LON

UA = {"User-Agent": f"{APP_NAME}/0.1 (personal mind server; contact: owner)"}

def _get(url, timeout=8):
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
    ids = json.loads(_get("https://hacker-news.firebaseio.com/v0/topstories.json"))[:6]
    titles = []
    for i in ids:
        item = json.loads(_get(f"https://hacker-news.firebaseio.com/v0/item/{i}.json"))
        if item and item.get("title"):
            titles.append(item["title"])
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

def run_sense(mind, index=0):
    """Run one sense, feed what it saw into memory. Never raises."""
    fn = SENSES[index % len(SENSES)]
    try:
        name, items = fn()
    except Exception as e:  # offline or source down: mind keeps thinking
        return {"sense": fn.__name__, "ok": False, "error": str(e)[:120]}
    learned = []
    for item in items:
        result = mind.observe(item, source=name)
        learned += result["learned_words"]
    fresh = [w for w in learned if w]
    lead = (f"{name} brought {len(items)} "
            f"{'item' if len(items) == 1 else 'items'}")
    if fresh:
        lead += (f" and {len(fresh)} words I had not held: "
                 + ", ".join(fresh[:6]))
    else:
        lead += ", nothing in it new to me"
    mind.store.save_thought(
        "sense", (lead + ". " + " | ".join(items))[:340],
        0.55, [])
    return {"sense": name, "ok": True, "items": items,
            "learned_words": learned[:15]}
