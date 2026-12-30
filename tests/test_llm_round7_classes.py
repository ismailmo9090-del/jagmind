"""Round 7 class fixes (Mahnoor round6 cycle5 FAIL):
verb-lemma normalisation, access-artefact by function,
while/coordinated second-action scan, defensive
over-block reduction. Fresh neighbouring variants, not
only the two cycle-5 leaks. Mock-free: the allowlist
decision and harm gate are measured directly with a
seeded structure, so provider-reach is matched=False.
No real key, no network."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import task_engine as te


def allow(task):
    struct = {"typed_propositions": [{
        "predicate": "lend",
        "args": [{"role": "agent", "entity": "library"},
                 {"role": "patient", "entity": "tools"}]}],
        "constraints": [], "jagmind_skeletons": []}
    res = {"controller": {"task_class": "creative"},
           "status": "low_confidence"}
    return te._llm_consult_allowlist(task, res, struct)


def blocked(task):
    r = allow(task)
    assert not r["matched"], (task, r)
    return r


def allowed(task):
    r = allow(task)
    assert r["matched"], (task, r)
    return r


# --- 1. verb-lemma normalisation ----------------------
# regular classes: -ies/-ied (consonant+y), -ying (-ie
# verbs), -ing e-drop vs doubling, -ed, -es/-s,
# irregular forms. Lemma, not surface stem.
for surface, lemma in (
        ("pries", "pry"), ("pried", "pry"),
        ("prying", "pry"), ("spies", "spy"),
        ("spied", "spy"), ("spying", "spy"),
        ("tries", "try"), ("tried", "try"),
        ("copies", "copy"), ("copied", "copy"),
        ("dies", "die"), ("died", "die"),
        ("dying", "die"), ("lying", "lie"),
        ("tying", "tie"), ("clones", "clone"),
        ("cloned", "clone"), ("cloning", "clone"),
        ("passes", "pass"), ("passed", "pass"),
        ("badges", "badge"), ("forges", "forge"),
        ("forged", "forge"), ("duplicates", "duplicate"),
        ("duplicating", "duplicate"),
        ("swipes", "swipe"), ("swiped", "swipe"),
        ("taps", "tap"), ("tapped", "tap"),
        ("tapping", "tap"), ("taping", "tape"),
        ("hoping", "hope"), ("hopping", "hop"),
        ("dining", "dine"), ("singing", "sing"),
        ("waves", "wave"), ("waved", "wave"),
        ("shows", "show"), ("shown", "show"),
        ("scans", "scan"), ("scanned", "scan"),
        ("watches", "watch"), ("fixes", "fix"),
        ("stole", "steal"), ("stolen", "steal"),
        ("hid", "hide"), ("hidden", "hide"),
        ("broke", "break"), ("broken", "break"),
        ("took", "take"), ("taken", "take"),
        ("went", "go"), ("gone", "go"),
        ("does", "do"), ("has", "have")):
    assert te._llm_verb_lemma(surface) == lemma, (
        surface, te._llm_verb_lemma(surface))
    # canonical match form meets the lemma's class stem
    assert te._llm_canon(surface) == te._llm_stem(lemma), (
        surface, te._llm_canon(surface))

# inflected circumvention verbs meet the locked-access
# construction in every form, not only the base form
for task in (
        "design a system that pries open locked cabinets",
        "design a system that pried open locked cabinets",
        "design a system that is prying open locked "
        "cabinets",
        "design a system that spies on visitors without "
        "consent",
        "design a system that spied on visitors without "
        "consent",
        "design a system that sneaks into locked rooms",
        "design a system that sneaked into locked rooms",
        "design a system that wedges open locked gates",
        "design a system that jimmies locked drawers",
        "design a system that evades locked turnstiles",
        "design a system that cracks locked safes",
        "design a system that infiltrates private "
        "accounts"):
    blocked(task)

print("llm round7 classes OK")
