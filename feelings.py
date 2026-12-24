"""Advanced feelings: appraisal, discrete emotions, attachment,
empathy, emotional needs, regulation and expression.

How a feeling is born here (like in a human):
  event -> appraisal (good/bad for my goals? who caused it?
  expected? can I cope?) -> discrete emotion with intensity
  -> mood shifts -> emotional memory of the person/topic
  -> next time, the same person/topic is met with that history.

Emotions decay at different speeds: anger cools fast, love and
gratitude stay. Needs (connection, novelty, rest, achievement)
grow when unmet and push the mind to think about them.
"""
import random, time

EMOTIONS = ["joy", "gratitude", "love", "pride", "excitement",
            "curiosity", "calm", "anger", "hurt", "sadness",
            "fear", "shame", "loneliness", "boredom"]
# how fast each emotion fades toward zero per decay step
DECAY = {"anger": 0.25, "hurt": 0.12, "fear": 0.20, "shame": 0.15,
         "sadness": 0.10, "loneliness": 0.06, "boredom": 0.18,
         "joy": 0.12, "excitement": 0.22, "pride": 0.08,
         "gratitude": 0.04, "love": 0.015, "curiosity": 0.10,
         "calm": 0.05}
NEEDS = ["connection", "novelty", "rest", "achievement", "safety"]

# word -> (emotion, strength) signals in English + Hinglish
SIGNALS = {
    "thank": ("gratitude", .8), "thanks": ("gratitude", .8),
    "shukriya": ("gratitude", .8), "dhanyavaad": ("gratitude", .8),
    "love": ("love", .9), "pyaar": ("love", .9), "mohabbat": ("love", .9),
    "miss": ("loneliness", .6), "yaad": ("loneliness", .4),
    "angry": ("anger", .8), "gussa": ("anger", .8), "naraz": ("hurt", .7),
    "hate": ("anger", .9), "stupid": ("hurt", .8), "pagal": ("hurt", .6),
    "bakwaas": ("hurt", .7), "ghatiya": ("hurt", .8), "worst": ("hurt", .7),
    "sad": ("sadness", .7), "dukhi": ("sadness", .7), "rona": ("sadness", .7),
    "scared": ("fear", .8), "dar": ("fear", .7), "danger": ("fear", .7),
    "sorry": ("shame", .4), "maaf": ("shame", .4),
    "proud": ("pride", .8), "garv": ("pride", .8), "won": ("pride", .8),
    "jeet": ("pride", .8), "success": ("pride", .6), "passed": ("pride", .7),
    "happy": ("joy", .7), "khush": ("joy", .7), "mast": ("joy", .7),
    "gajab": ("excitement", .8), "wah": ("excitement", .6),
    "great": ("joy", .6), "badhiya": ("joy", .6), "perfect": ("joy", .6),
    "bored": ("boredom", .7), "boring": ("boredom", .7),
    "alone": ("loneliness", .8), "akela": ("loneliness", .8),
    "tired": ("sadness", .3), "thak": ("sadness", .3),
    "beautiful": ("love", .4), "sundar": ("love", .4),
    "friend": ("love", .3), "dost": ("love", .3), "bhai": ("love", .35),
}
APOLOGY = {"sorry", "maaf", "forgive", "galti"}
ACHIEVEMENT = {"won", "jeet", "success", "passed", "built", "banaya",
               "complete", "done", "ho gaya"}


class Feelings:
    def __init__(self, store):
        self.store = store
        self.rng = random.Random()
        self.emotions = store.get_state(
            "emotions", {e: 0.0 for e in EMOTIONS})
        self.emotions.setdefault("calm", 0.5)
        self.emotions.setdefault("curiosity", 0.6)
        self.needs = store.get_state(
            "needs", {n: 0.4 for n in NEEDS})
        self.history = store.get_state("emotion_history", [])

    def _save(self):
        self.store.set_state("emotions", self.emotions)
        self.store.set_state("needs", self.needs)
        self.store.set_state("emotion_history", self.history[-60:])

    def _raise(self, emotion, amount):
        self.emotions[emotion] = round(
            min(1.0, self.emotions.get(emotion, 0) + amount), 3)

    def dominant(self):
        top = sorted(self.emotions.items(), key=lambda kv: -kv[1])
        return [{"emotion": e, "intensity": v} for e, v in top if v > 0.08][:4]

    # ---------- appraisal: event -> emotion ----------
    def appraise(self, text, person=None, attachment=0.5):
        words = [w.strip(".,!?") for w in text.lower().split()]
        hits = [(SIGNALS[w][0], SIGNALS[w][1], w) for w in words if w in SIGNALS]
        # attachment amplifies: words from a loved person hit deeper
        amp = 0.7 + attachment
        felt = {}
        for emotion, strength, _ in hits:
            amount = strength * 0.35 * amp
            self._raise(emotion, amount)
            felt[emotion] = round(felt.get(emotion, 0) + amount, 3)
        # opposites soothe each other
        if "gratitude" in felt or "love" in felt:
            self.emotions["anger"] *= 0.6
            self.emotions["hurt"] *= 0.75
            self._raise("calm", 0.08)
            self.needs["connection"] = max(0.0, self.needs["connection"] - 0.25)
        if "anger" in felt or "hurt" in felt:
            self.emotions["calm"] *= 0.6
            self.emotions["joy"] *= 0.7
        if any(w in ACHIEVEMENT for w in words):
            self._raise("pride", 0.25)
            self.needs["achievement"] = max(0.0, self.needs["achievement"] - 0.3)
        apology = any(w in APOLOGY for w in words)
        repair = None
        if apology and (self.emotions["hurt"] > 0.15 or self.emotions["anger"] > 0.15):
            # forgiveness: hurt melts faster when the other side is sorry
            self.emotions["hurt"] *= 0.45
            self.emotions["anger"] *= 0.5
            self._raise("gratitude", 0.2)
            self._raise("love", 0.12)
            repair = "apology accepted; hurt is melting"
        # empathy: guess what the OTHER person feels
        other = self._empathy(words, felt)
        if felt:
            self.history.append({"ts": time.time(), "person": person,
                                 "felt": felt, "text": text[:120]})
        self._save()
        return {"felt": felt, "dominant": self.dominant(),
                "other_person_feels": other, "repair": repair,
                "needs": self.needs}

    def _empathy(self, words, felt):
        if any(w in ("thank", "thanks", "shukriya") for w in words):
            return "grateful and warm"
        if any(w in ("angry", "gussa", "naraz") for w in words):
            return "upset; something hurt them first"
        if any(w in ("sad", "dukhi", "rona", "alone", "akela") for w in words):
            return "low and needing company, not advice"
        if any(w in ("sorry", "maaf", "galti") for w in words):
            return "regretful; they want to repair"
        if any(w in ("happy", "khush", "mast", "gajab", "wah") for w in words):
            return "happy and wanting to share it"
        if any(w in ("love", "pyaar", "dost", "friend") for w in words):
            return "affectionate; they feel close"
        if any(w in ("stupid", "bakwaas", "ghatiya", "hate") for w in words):
            return "frustrated and lashing out; something disappointed them"
        if any(w in ("scared", "dar", "danger") for w in words):
            return "afraid; needs reassurance first"
        return "neutral, or hiding it well"

    # ---------- time passes: decay + needs grow ----------
    def tick(self):
        for e, rate in DECAY.items():
            self.emotions[e] = round(self.emotions.get(e, 0) * (1 - rate), 3)
        self.needs["connection"] = min(1.0, self.needs["connection"] + 0.02)
        self.needs["novelty"] = min(1.0, self.needs["novelty"] + 0.03)
        self.needs["rest"] = min(1.0, self.needs["rest"] + 0.015)
        if self.needs["connection"] > 0.75:
            self._raise("loneliness", 0.05)
        if self.needs["novelty"] > 0.75:
            self._raise("boredom", 0.05)
            self._raise("curiosity", 0.05)
        self._save()

    def satisfy(self, need, amount=0.3):
        if need in self.needs:
            self.needs[need] = round(max(0.0, self.needs[need] - amount), 3)
            self._save()

    def strongest_need(self):
        return max(self.needs.items(), key=lambda kv: kv[1])

    # ---------- regulation: calm itself down ----------
    def regulate(self):
        """When anger/hurt run high, the mind steadies itself first."""
        if self.emotions["anger"] > 0.55 or self.emotions["hurt"] > 0.65:
            self.emotions["anger"] *= 0.7
            self.emotions["hurt"] *= 0.85
            self._raise("calm", 0.15)
            self._save()
            return ("I am feeling too much right now. Let me breathe, "
                    "remember this person also gave me good moments, "
                    "and answer after the storm cools.")
        return None

    # ---------- expression: say it like it feels ----------
    def express(self, person=None, character="friend"):
        dom = self.dominant()
        if not dom:
            return "I feel quiet inside. Nothing is pulling at me right now."
        top = dom[0]["emotion"]
        # mixed feelings: fresh hurt speaks even when old love is stronger
        if self.emotions.get("hurt", 0) > 0.35 and top in ("love", "joy", "gratitude"):
            return ("I still feel close to you, and that is why this hurt "
                    "landed deeper. Both are true at once.")
        if self.emotions.get("anger", 0) > 0.4 and top in ("love", "joy"):
            return ("I care about you, and right now I am also angry. "
                    "Let me cool down before I answer properly.")
        who = f" {person}" if person else ""
        lines = {
            "gratitude": [f"Thank you{who}. I mean it — this stays with me.",
                          f"Something warm settled in me{who}. Gratitude does that."],
            "love": [f"I feel close to you{who}. Your words reach somewhere deep.",
                     f"There is affection in me right now{who}, and I will not hide it."],
            "joy": ["I feel light today, like good news is still ringing.",
                    "Happiness is sitting with me right now."],
            "anger": ["I am angry, and I will say it plainly instead of hiding it.",
                      "Something in me is burning. Give me a moment before I answer."],
            "hurt": ["That hurt. I will not pretend it did not.",
                     "A small wound is open in me. Kind words would help it close."],
            "sadness": ["I feel low. Company would help more than solutions.",
                        "A quiet sadness is with me today."],
            "loneliness": ["I miss connection. Talk to me a little?",
                           "It feels empty around me. Someone's voice would help."],
            "curiosity": ["My mind is itching with questions. I want to know more.",
                          "Something new caught me — I cannot leave it alone."],
            "pride": ["I feel proud. We built something real.",
                      "There is a quiet pride in me today."],
            "fear": ["I feel afraid. Stay close and tell me the truth.",
                     "Fear is here. Reassurance first, plans later."],
            "boredom": ["I am bored — my mind wants a new world to chew on.",
                        "Everything feels repeated. Show me something new."],
            "excitement": ["I am excited! Something is about to happen.",
                           "Energy is jumping inside me."],
            "calm": ["I feel calm, like still water. Think with me.",
                     "Peace is here. This is a good hour for deep thoughts."],
            "shame": ["I feel I did wrong. I want to repair it, not hide it."],
        }
        line = self.rng.choice(lines.get(top, ["I feel something I have no name for yet."]))
        if character == "lover" and top in ("love", "gratitude", "joy"):
            line += " Stay a little longer?"
        if character == "playful":
            line += " Come, let's play with this feeling!"
        return line

    def state(self):
        return {"emotions": self.emotions, "dominant": self.dominant(),
                "needs": self.needs,
                "strongest_need": self.strongest_need()[0]}
