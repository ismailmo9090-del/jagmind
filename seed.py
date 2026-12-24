"""Seed knowledge: one all-rounder graph across every field.

Each entry: word -> (field, [associated words]).
The graph grows from here through senses, observation and feedback.
"""

SEED = {
    # everyday life / creator
    "charger": ("life", ["phone", "battery", "electricity", "travel"]),
    "phone": ("life", ["app", "camera", "internet", "friends", "charger"]),
    "app": ("tech", ["phone", "coding", "startup", "users", "design"]),
    "battery": ("life", ["charger", "energy", "solar"]),
    "rain": ("nature", ["weather", "umbrella", "chai", "roads", "farm"]),
    "chai": ("life", ["rain", "friends", "morning", "conversation"]),
    "shop": ("business", ["market", "customers", "money", "road"]),
    "market": ("business", ["shop", "money", "customers", "competition"]),
    "money": ("business", ["market", "work", "saving", "freedom"]),
    "customers": ("business", ["shop", "trust", "service"]),
    # tech / engineering (strong coding knowledge lives here)
    "coding": ("tech", ["python", "bug", "logic", "app", "computer"]),
    "python": ("tech", ["coding", "ai", "automation", "data"]),
    "ai": ("tech", ["python", "agent", "mind", "data", "future"]),
    "agent": ("tech", ["ai", "tools", "mind", "work"]),
    "mind": ("mind", ["thinking", "memory", "imagination", "feelings", "agent"]),
    "thinking": ("mind", ["mind", "question", "imagination", "logic"]),
    "memory": ("mind", ["mind", "forgetting", "childhood", "learning"]),
    "imagination": ("mind", ["thinking", "dream", "story", "invention"]),
    "dream": ("mind", ["sleep", "imagination", "hope"]),
    "bug": ("tech", ["coding", "patience", "testing"]),
    "computer": ("tech", ["coding", "internet", "electricity"]),
    "internet": ("tech", ["computer", "news", "video", "world", "phone"]),
    "video": ("creator", ["youtube", "camera", "story", "audience"]),
    "youtube": ("creator", ["video", "audience", "earning", "teaching"]),
    "teaching": ("education", ["student", "youtube", "patience", "knowledge"]),
    # education
    "student": ("education", ["exam", "teacher", "books", "forgetting", "future"]),
    "exam": ("education", ["student", "stress", "memory", "result"]),
    "forgetting": ("education", ["memory", "exam", "revision"]),
    "books": ("education", ["student", "story", "knowledge", "library"]),
    "knowledge": ("education", ["books", "teaching", "question", "wisdom"]),
    "question": ("mind", ["curiosity", "knowledge", "thinking"]),
    "curiosity": ("mind", ["question", "childhood", "discovery", "cat"]),
    # health / doctor
    "fever": ("health", ["doctor", "rest", "water", "infection", "thermometer"]),
    "doctor": ("health", ["fever", "hospital", "care", "trust", "medicine"]),
    "medicine": ("health", ["doctor", "pharmacy", "recovery"]),
    "sleep": ("health", ["dream", "rest", "energy", "night"]),
    "energy": ("health", ["sleep", "food", "battery", "morning"]),
    "food": ("life", ["hunger", "home", "mother", "energy", "market"]),
    # feelings / relationships
    "feelings": ("feelings", ["heart", "love", "anger", "happiness", "mind"]),
    "heart": ("feelings", ["love", "feelings", "heartbeat"]),
    "love": ("feelings", ["heart", "trust", "care", "poetry", "time"]),
    "anger": ("feelings", ["feelings", "friend", "patience", "words"]),
    "happiness": ("feelings", ["smile", "friends", "success", "music"]),
    "friend": ("feelings", ["trust", "chai", "anger", "help", "childhood"]),
    "trust": ("feelings", ["friend", "love", "doctor", "customers", "promise"]),
    "mother": ("feelings", ["home", "food", "care", "childhood"]),
    "home": ("life", ["mother", "food", "rest", "family"]),
    "childhood": ("feelings", ["memory", "friend", "play", "curiosity", "mother"]),
    "play": ("life", ["childhood", "kite", "cricket", "laughter"]),
    "kite": ("life", ["play", "sky", "wind", "childhood"]),
    "poetry": ("art", ["love", "words", "heart", "night"]),
    "music": ("art", ["song", "happiness", "memory", "rain"]),
    "song": ("art", ["music", "singer", "feelings"]),
    "story": ("art", ["books", "imagination", "video", "childhood"]),
    "film": ("art", ["story", "camera", "audience", "music"]),
    # world
    "news": ("world", ["internet", "world", "politics", "weather"]),
    "weather": ("nature", ["rain", "sun", "farm", "news"]),
    "sun": ("nature", ["solar", "morning", "energy", "sky"]),
    "solar": ("nature", ["sun", "battery", "electricity", "future"]),
    "electricity": ("tech", ["charger", "computer", "solar", "light"]),
    "farm": ("nature", ["rain", "weather", "food", "village"]),
    "cricket": ("sport", ["play", "india", "stadium", "friends"]),
    "india": ("world", ["cricket", "people", "festival", "future"]),
    "future": ("mind", ["hope", "ai", "student", "solar", "dream"]),
    "hope": ("feelings", ["future", "dream", "patience"]),
    "patience": ("mind", ["bug", "anger", "hope", "teaching"]),
    "work": ("business", ["money", "agent", "success", "tired"]),
    "success": ("business", ["work", "happiness", "youtube", "patience"]),
    "discovery": ("science", ["curiosity", "science", "invention", "space"]),
    "science": ("science", ["discovery", "experiment", "space", "doctor"]),
    "space": ("science", ["stars", "discovery", "sky", "dream"]),
    "invention": ("science", ["imagination", "discovery", "app", "future"]),
}

def seed_graph(store):
    if store.counts()["nodes"] > 0:
        return 0
    n = 0
    for word, (field, links) in SEED.items():
        store.add_node(word, field, novelty=0.6)
        n += 1
        for other in links:
            store.add_node(other, SEED.get(other, (field, []))[0], novelty=0.6)
            store.link(word, other, 1.0)
    return n
