import copy
import itertools
import random

from genfond.policy import PolicyType
from genfond.rule_policy import Cond, Effect, Policy, PolicyRule


def test_policy_rule_equal_rules_have_equal_hash():
    # The order in which a set yields its elements depends on the order of insertion when hashes collide.
    # Try many pairs of literals, so that some of them collide whatever the hash seed is.
    for i, j in itertools.combinations(range(40), 2):
        eff1 = (f"n_{i}", Effect.INCREASE)
        eff2 = (f"n_{j}", Effect.DECREASE)
        rule1 = PolicyRule({"b_f": Cond.TRUE}, [[eff1, eff2]])
        rule2 = PolicyRule({"b_f": Cond.TRUE}, [[eff2, eff1]])
        assert rule1 == rule2
        assert hash(rule1) == hash(rule2)
        assert repr(rule1) == repr(rule2)
        assert len({rule1, rule2}) == 1


def test_policy_rule_repr_sorts_effect_literals():
    rule = PolicyRule(
        {"b_f": Cond.TRUE},
        [[("n_h", Effect.DECREASE), ("b_g", Effect.SET), ("n_a", Effect.INCREASE)]],
    )
    assert repr(rule) == "{ b_f }  ⇒  { b_g ∧ ↑n_a ∧ ↓n_h }"


def test_policy_simplify():
    policy = Policy(
        {"b_f", "b_g", "n_h"},
        {
            PolicyRule(
                {
                    "b_f": Cond.TRUE,
                    "b_g": Cond.FALSE,
                },
                [[("n_h", Effect.INCREASE)]],
            ),
            PolicyRule(
                {
                    "b_f": Cond.TRUE,
                    "b_g": Cond.TRUE,
                },
                [[("n_h", Effect.INCREASE)]],
            ),
        },
    )
    policy.simplify()
    assert policy.rules == {PolicyRule({"b_f": Cond.TRUE}, [[("n_h", Effect.INCREASE)]])}


def test_policy_simplify_two_different_conditions():
    policy = Policy(
        {"b_f", "b_g", "n_h"},
        {
            PolicyRule(
                {
                    "b_f": Cond.TRUE,
                    "b_g": Cond.FALSE,
                    "n_h": Cond.POSITIVE,
                },
                [[("n_h", Effect.INCREASE)]],
            ),
            PolicyRule(
                {
                    "b_f": Cond.TRUE,
                    "b_g": Cond.TRUE,
                    "n_h": Cond.ZERO,
                },
                [[("n_h", Effect.INCREASE)]],
            ),
        },
    )
    orig_policy = copy.deepcopy(policy)
    policy.simplify()
    assert policy.rules == orig_policy.rules


def test_policy_simplify_subset():
    policy = Policy(
        {"b_f", "b_g", "n_h"},
        {
            PolicyRule(
                {
                    "b_f": Cond.TRUE,
                },
                [[("n_h", Effect.INCREASE)]],
            ),
            PolicyRule(
                {
                    "b_f": Cond.TRUE,
                    "b_g": Cond.TRUE,
                },
                [[("n_h", Effect.INCREASE)]],
            ),
        },
    )
    policy.simplify()
    assert policy.rules == {PolicyRule({"b_f": Cond.TRUE}, [[("n_h", Effect.INCREASE)]])}


def test_policy_simplify_subset2():
    policy = Policy(
        {"b_f", "b_g", "n_h"},
        {
            PolicyRule(
                {
                    "b_f": Cond.TRUE,
                    "b_g": Cond.TRUE,
                },
                [[("n_h", Effect.INCREASE)]],
            ),
            PolicyRule(
                {
                    "b_f": Cond.TRUE,
                },
                [[("n_h", Effect.INCREASE)]],
            ),
        },
    )
    policy.simplify()
    assert policy.rules == {PolicyRule({"b_f": Cond.TRUE}, [[("n_h", Effect.INCREASE)]])}


def test_policy_simplify_mismatching_subset():
    policy = Policy(
        {"b_f", "b_g", "n_h"},
        {
            PolicyRule(
                {
                    "b_f": Cond.TRUE,
                    "b_g": Cond.TRUE,
                },
                [[("n_h", Effect.INCREASE)]],
            ),
            PolicyRule(
                {
                    "b_f": Cond.FALSE,
                },
                [[("n_h", Effect.INCREASE)]],
            ),
        },
    )
    policy.simplify()
    assert policy.rules == {
        PolicyRule(
            {
                "b_f": Cond.TRUE,
                "b_g": Cond.TRUE,
            },
            [[("n_h", Effect.INCREASE)]],
        ),
        PolicyRule(
            {
                "b_f": Cond.FALSE,
            },
            [[("n_h", Effect.INCREASE)]],
        ),
    }


def test_policy_simplify_mismatching_keys():
    policy = Policy(
        {"b_f", "b_g", "n_h"},
        {
            PolicyRule(
                {
                    "b_f": Cond.TRUE,
                    "b_g": Cond.FALSE,
                },
                [[("n_h", Effect.INCREASE)]],
            ),
            PolicyRule(
                {
                    "b_f": Cond.TRUE,
                    "n_h": Cond.ZERO,
                },
                [[("n_h", Effect.INCREASE)]],
            ),
        },
    )
    orig_policy = copy.deepcopy(policy)
    policy.simplify()
    assert policy.rules == orig_policy.rules


def test_policy_simplify_recurse():
    policy = Policy(
        {"b_f", "b_g", "n_h"},
        {
            PolicyRule(
                {
                    "b_f": Cond.TRUE,
                    "b_g": Cond.FALSE,
                    "n_h": Cond.ZERO,
                },
                [[("n_h", Effect.INCREASE)]],
            ),
            PolicyRule(
                {
                    "b_f": Cond.TRUE,
                    "b_g": Cond.FALSE,
                    "n_h": Cond.POSITIVE,
                },
                [[("n_h", Effect.INCREASE)]],
            ),
            PolicyRule(
                {
                    "b_f": Cond.TRUE,
                    "b_g": Cond.TRUE,
                    "n_h": Cond.ZERO,
                },
                [[("n_h", Effect.INCREASE)]],
            ),
            PolicyRule(
                {
                    "b_f": Cond.TRUE,
                    "b_g": Cond.TRUE,
                    "n_h": Cond.POSITIVE,
                },
                [[("n_h", Effect.INCREASE)]],
            ),
        },
    )
    policy.simplify()
    assert policy.rules == {PolicyRule({"b_f": Cond.TRUE}, [[("n_h", Effect.INCREASE)]])}


def test_policy_rule_expands_any_effect():
    rule = PolicyRule({"b_f": Cond.TRUE}, [[("n_h", Effect.ANY), ("b_g", Effect.SET)]])
    assert rule == PolicyRule(
        {"b_f": Cond.TRUE},
        [
            [("b_g", Effect.SET)],
            [("b_g", Effect.SET), ("n_h", Effect.INCREASE)],
            [("b_g", Effect.SET), ("n_h", Effect.DECREASE)],
        ],
    )
    assert rule.to_str(merge_effects=True) == "{ b_f }  ⇒  { b_g ∧ n_h? }"
    assert repr(rule) == "{ b_f }  ⇒  { b_g ; b_g ∧ ↑n_h ; b_g ∧ ↓n_h }"


def test_policy_rule_expands_any_effect_of_boolean_feature():
    rule = PolicyRule({}, [[("b_g", Effect.ANY)]])
    assert rule == PolicyRule({}, [[], [("b_g", Effect.SET)], [("b_g", Effect.UNSET)]])
    assert rule.to_str(merge_effects=True) == "{  }  ⇒  { b_g? }"


def test_policy_rule_does_not_merge_incomplete_effects():
    rule = PolicyRule({}, [[("n_h", Effect.INCREASE)], [("n_h", Effect.DECREASE)]])
    assert rule.to_str(merge_effects=True) == "{  }  ⇒  { ↑n_h ; ↓n_h }"
    # All changes of both features occur, but not all combinations.
    rule = PolicyRule(
        {},
        [
            [],
            [("n_g", Effect.INCREASE), ("n_h", Effect.INCREASE)],
            [("n_g", Effect.DECREASE), ("n_h", Effect.DECREASE)],
        ],
    )
    assert rule.to_str(merge_effects=True) == "{  }  ⇒  {  ; ↑n_g ∧ ↑n_h ; ↓n_g ∧ ↓n_h }"


def test_constrained_policy_prints_any_effects():
    policy = Policy(
        {"n_h"}, {PolicyRule({"n_h": Cond.POSITIVE}, [[("n_h", Effect.ANY)]])}, type=PolicyType.CONSTRAINED
    )
    assert "{ n_h > 0 }  ⇒  { n_h? }" in repr(policy)


def test_constrained_policy_simplify_merges_all_changes_of_a_feature():
    conds = {"b_f": Cond.TRUE, "n_h": Cond.POSITIVE}
    policy = Policy(
        {"b_f", "b_g", "n_h"},
        {
            PolicyRule(conds, [[("b_g", Effect.SET), ("n_h", Effect.INCREASE)]]),
            PolicyRule(conds, [[("b_g", Effect.SET), ("n_h", Effect.DECREASE)]]),
            PolicyRule(conds, [[("b_g", Effect.SET)]]),
        },
        type=PolicyType.CONSTRAINED,
    )
    policy.simplify()
    # Setting b_g implies that it is false.
    assert policy.rules == {
        PolicyRule(
            {"b_f": Cond.TRUE, "b_g": Cond.FALSE, "n_h": Cond.POSITIVE}, [[("b_g", Effect.SET), ("n_h", Effect.ANY)]]
        )
    }


def test_constrained_policy_simplify_keeps_incomplete_changes_of_a_feature():
    conds = {"n_h": Cond.POSITIVE}
    rules = {
        PolicyRule(conds, [[("n_h", Effect.INCREASE)]]),
        PolicyRule(conds, [[("n_h", Effect.DECREASE)]]),
    }
    policy = Policy({"n_h"}, rules, type=PolicyType.CONSTRAINED)
    policy.simplify()
    assert policy.rules == rules


def test_constrained_policy_simplify_ignores_impossible_changes():
    # A feature that is zero cannot decrease, and a feature that is true cannot become true.
    policy = Policy(
        {"b_f", "n_h"},
        {
            PolicyRule({"b_f": Cond.TRUE, "n_h": Cond.ZERO}, [[]]),
            PolicyRule({"b_f": Cond.TRUE, "n_h": Cond.ZERO}, [[("n_h", Effect.INCREASE)]]),
            PolicyRule({"b_f": Cond.TRUE, "n_h": Cond.POSITIVE}, [[]]),
            PolicyRule({"b_f": Cond.TRUE, "n_h": Cond.POSITIVE}, [[("b_f", Effect.UNSET)]]),
        },
        type=PolicyType.CONSTRAINED,
    )
    policy.simplify()
    assert policy.rules == {
        PolicyRule({"b_f": Cond.TRUE, "n_h": Cond.ZERO}, [[("n_h", Effect.ANY)]]),
        PolicyRule({"b_f": Cond.TRUE, "n_h": Cond.POSITIVE}, [[("b_f", Effect.ANY)]]),
    }


def test_constrained_policy_simplify_splits_alternative_effects():
    conds = {"n_g": Cond.POSITIVE, "n_h": Cond.POSITIVE}
    policy = Policy(
        {"n_g", "n_h"},
        {
            PolicyRule(conds, [[("n_g", Effect.DECREASE)], [("n_h", Effect.DECREASE)]]),
            PolicyRule(conds, [[("n_g", Effect.DECREASE)]]),
            PolicyRule(conds, [[("n_h", Effect.DECREASE)]]),
        },
        type=PolicyType.CONSTRAINED,
    )
    policy.simplify()
    assert policy.rules == {
        PolicyRule(conds, [[("n_g", Effect.DECREASE)]]),
        PolicyRule(conds, [[("n_h", Effect.DECREASE)]]),
    }


def test_constrained_policy_simplify_merges_conditions():
    policy = Policy(
        {"b_f", "n_g", "n_h"},
        {
            PolicyRule({"b_f": Cond.TRUE, "n_g": Cond.ZERO, "n_h": Cond.ZERO}, [[("n_h", Effect.INCREASE)]]),
            PolicyRule({"b_f": Cond.TRUE, "n_g": Cond.POSITIVE, "n_h": Cond.ZERO}, [[("n_h", Effect.INCREASE)]]),
            PolicyRule({"b_f": Cond.TRUE, "n_g": Cond.POSITIVE, "n_h": Cond.POSITIVE}, [[("n_h", Effect.INCREASE)]]),
            PolicyRule({"b_f": Cond.TRUE, "n_g": Cond.ZERO, "n_h": Cond.POSITIVE}, [[("n_h", Effect.INCREASE)]]),
        },
        type=PolicyType.CONSTRAINED,
    )
    policy.simplify()
    assert policy.rules == {PolicyRule({"b_f": Cond.TRUE}, [[("n_h", Effect.INCREASE)]])}


def test_constrained_policy_simplify_keeps_condition_implied_by_effect():
    rules = {PolicyRule({"b_f": Cond.TRUE, "n_h": Cond.POSITIVE}, [[("b_f", Effect.UNSET), ("n_h", Effect.DECREASE)]])}
    policy = Policy({"b_f", "n_h"}, rules, type=PolicyType.CONSTRAINED)
    policy.simplify()
    assert policy.rules == rules


def test_constrained_policy_simplify_drops_redundant_merged_rule():
    # The rules can be merged pairwise to (¬b_a ∧ b_b), (b_a ∧ b_c) and (b_b ∧ b_c); the last one is redundant.
    eff = [[("n_h", Effect.INCREASE)]]
    policy = Policy(
        {"b_a", "b_b", "b_c", "n_h"},
        {
            PolicyRule({"b_a": Cond.FALSE, "b_b": Cond.TRUE, "b_c": Cond.FALSE}, eff),
            PolicyRule({"b_a": Cond.FALSE, "b_b": Cond.TRUE, "b_c": Cond.TRUE}, eff),
            PolicyRule({"b_a": Cond.TRUE, "b_b": Cond.TRUE, "b_c": Cond.TRUE}, eff),
            PolicyRule({"b_a": Cond.TRUE, "b_b": Cond.FALSE, "b_c": Cond.TRUE}, eff),
        },
        type=PolicyType.CONSTRAINED,
    )
    policy.simplify()
    assert policy.rules == {
        PolicyRule({"b_a": Cond.FALSE, "b_b": Cond.TRUE}, eff),
        PolicyRule({"b_a": Cond.TRUE, "b_c": Cond.TRUE}, eff),
    }


def test_exact_policy_simplify_does_not_merge_effects():
    conds = {"n_h": Cond.POSITIVE}
    rules = {
        PolicyRule(conds, [[("n_h", Effect.INCREASE)]]),
        PolicyRule(conds, [[("n_h", Effect.DECREASE)]]),
        PolicyRule(conds, [[]]),
    }
    policy = Policy({"n_h"}, rules)
    policy.simplify()
    assert policy.rules == rules


def permits(rules, values, effect):
    """Check whether a constrained policy with the given rules permits a transition."""
    return any(
        all(values[feature] == (cond in (Cond.TRUE, Cond.POSITIVE)) for feature, cond in rule.conds.items())
        and effect in rule.effs
        for rule in rules
    )


def test_constrained_policy_simplify_permits_the_same_transitions():
    features = ["b_f", "b_g", "n_h", "n_i"]
    changes = {
        "b_f": {False: [None, Effect.SET], True: [None, Effect.UNSET]},
        "b_g": {False: [None, Effect.SET], True: [None, Effect.UNSET]},
        "n_h": {False: [None, Effect.INCREASE], True: [None, Effect.INCREASE, Effect.DECREASE]},
        "n_i": {False: [None, Effect.INCREASE], True: [None, Effect.INCREASE, Effect.DECREASE]},
    }
    # All transitions that are possible at all.
    transitions = []
    for feature_values in itertools.product([False, True], repeat=len(features)):
        values = dict(zip(features, feature_values))
        for vals in itertools.product(*[changes[feature][values[feature]] for feature in features]):
            transitions.append((values, frozenset((f, val) for f, val in zip(features, vals) if val is not None)))
    rng = random.Random(0)
    for _ in range(50):
        rules = set()
        for values, effect in rng.sample(transitions, rng.randint(1, 40)):
            conds = {
                "b_f": Cond.TRUE if values["b_f"] else Cond.FALSE,
                "b_g": Cond.TRUE if values["b_g"] else Cond.FALSE,
                "n_h": Cond.POSITIVE if values["n_h"] else Cond.ZERO,
                "n_i": Cond.POSITIVE if values["n_i"] else Cond.ZERO,
            }
            # Drop some conditions, so that the rules overlap.
            for feature in rng.sample(features, rng.randint(0, 2)):
                del conds[feature]
            rules.add(PolicyRule(conds, [effect]))
        policy = Policy(features, rules, type=PolicyType.CONSTRAINED)
        policy.simplify()
        assert len(policy.rules) <= len(rules)
        for values, effect in transitions:
            assert permits(policy.rules, values, effect) == permits(rules, values, effect)
