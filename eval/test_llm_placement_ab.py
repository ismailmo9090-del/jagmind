"""Unit tests for the LLM placement A/B harness (mock only).

Synthetic packets, no DB, no network, no keys. Run:
  python3 -m unittest eval.test_llm_placement_ab
or python3 eval/test_llm_placement_ab.py
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "eval"))
for _k in list(os.environ):
    if _k.startswith("JAGMIND_LLM_"):
        del os.environ[_k]

import llm_placement_ab as ab


def packet(status="done", headline=None, task=None):
    task = task or ("How can a small bakery reduce bread waste "
                    "without discounts?")
    headline = headline if headline is not None else (
        "Hypothesis anchored on bread via wheat (life): wheat "
        "lit beside bread (glue life holding bread, 0.52); put "
        "bread on a dated queue at the bakery and weigh waste "
        "before and after; inside 'without discounts'.")
    result = {
        "status": status, "new_idea": headline,
        "candidates": [headline,
                       "Check 'owning past' before committing"],
        "activated": ["bread", "waste"],
        "inner_state": {
            "problem_root": {
                "goal": task, "action": "reduce",
                "object": "bread",
                "constraints": ["without discounts"],
                "constraints_inferred": False},
            "evidence": {"cases": [], "analogies": [],
                         "book_facts": [{
                             "a": "bread", "rel": "created-by",
                             "b": "baker", "fact": "bread baker",
                             "actionability": 3.0}]},
            "idea_skeletons": [{
                "core_concept": "queue bread",
                "mechanism": "dated queue for bread",
                "first_step": "Put bread on a dated queue at "
                              "the bakery and weigh waste "
                              "before and after."}],
            "associations": [{"word": "wheat"}],
        },
    }
    return ab.packet_of(task, result)


class GateTests(unittest.TestCase):
    def test_verbalize_gate_catches_prior_injection(self):
        p = packet()
        text = ("Put bread on a dated queue at the bakery and "
                "weigh waste before and after. A subscription "
                "app could amplify it.")
        gate = ab.verbalize_gate(text, p)
        self.assertFalse(gate["pass"])
        self.assertIn("prior-word", gate["reasons"])

    def test_verbalize_gate_catches_constraint_inversion(self):
        p = packet()
        text = ("Offer discounts on bread at the bakery and "
                "weigh waste before and after each week.")
        gate = ab.verbalize_gate(text, p)
        self.assertFalse(gate["pass"])
        self.assertIn("constraint-inversion", gate["reasons"])

    def test_verbalize_gate_passes_grounded_wording(self):
        p = packet()
        text = ("Put bread on a dated queue at the bakery and "
                "weigh waste before and after, staying inside "
                "'without discounts'.")
        self.assertTrue(ab.verbalize_gate(text, p)["pass"])

    def test_propose_gate_rejects_generic_prior(self):
        p = packet()
        mock = ab.MockLLM()
        cands = mock.propose(p)
        judged, survivors = ab.propose_gate_rank(cands, p)
        generic = [j for j in judged
                   if "subscription campaign" in j["text"]]
        self.assertTrue(generic)
        self.assertFalse(generic[0]["pass"])
        for s in survivors:
            self.assertNotIn("subscription", s["text"])

    def test_critic_bound_limits_override(self):
        p = packet()
        arm = ab.arm_critic(p)
        # chosen headline is always a mind candidate, never
        # critic-invented text
        self.assertIn(arm["headline"],
                      [p["headline"]] + p["candidates"])
        self.assertEqual(arm["calls"], 1)

    def test_low_confidence_abstains_zero_calls(self):
        p = packet(status="low_confidence", headline="")
        arms = ab.run_arms(p)
        for name, arm in arms.items():
            self.assertEqual(arm["headline"], "", name)
            self.assertEqual(arm["calls"], 0, name)

    def test_deterministic(self):
        p = packet()
        a = ab.run_arms(p)
        b = ab.run_arms(p)
        for name in a:
            self.assertEqual(a[name]["headline"],
                             b[name]["headline"], name)
            self.assertEqual(a[name]["calls"],
                             b[name]["calls"], name)

    def test_no_server_key(self):
        # No LLM inside JagMind: the old llm_config surface was
        # removed entirely, so the guard is now absence of any
        # server-LLM config/completion entry point (stronger
        # than an empty key), plus no JAGMIND_LLM_* env config.
        import task_engine
        self.assertFalse(hasattr(task_engine, "llm_config"))
        self.assertFalse(hasattr(task_engine, "llm_complete"))
        self.assertFalse([k for k in os.environ
                          if k.startswith("JAGMIND_LLM_")])

    def test_rubric_abstain_is_none(self):
        self.assertIsNone(ab.rubric("", packet()))


if __name__ == "__main__":
    unittest.main()
