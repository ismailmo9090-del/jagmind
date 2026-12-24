"""Innate seed (v2): drives and a tiny sensory vocabulary only.

A human is not born with a dictionary of associations. Almost
everything must be learned from senses, interaction and feedback.
Owner examples are never seed content.
"""

SEED = {
    "curiosity": ("mind", ["question", "wonder"]),
    "question": ("mind", ["curiosity"]),
    "wonder": ("mind", ["curiosity"]),
    "safety": ("life", ["calm"]),
    "calm": ("feelings", ["safety"]),
    "play": ("life", ["joy"]),
    "joy": ("feelings", ["play"]),
    "love": ("feelings", ["care", "trust"]),
    "care": ("feelings", ["love"]),
    "trust": ("feelings", ["love"]),
    "hunger": ("life", ["food"]),
    "food": ("life", ["hunger"]),
    "sleep": ("life", ["dream", "rest"]),
    "dream": ("mind", ["sleep"]),
    "rest": ("life", ["sleep"]),
    "people": ("life", ["care", "talk"]),
    "talk": ("life", ["people", "listen"]),
    "listen": ("life", ["talk"]),
    "see": ("mind", ["world"]),
    "hear": ("mind", ["world"]),
    "world": ("world", ["see", "hear"]),
    "learn": ("mind", ["curiosity", "question"]),
    "remember": ("mind", ["learn"]),
    "imagine": ("mind", ["dream", "wonder"]),
}

def seed_graph(store):
    for word, (field, links) in SEED.items():
        store.add_node(word, field=field, novelty=0.2)
        for other in links:
            store.add_node(other, novelty=0.2)
            store.link(word, other, 0.6)
