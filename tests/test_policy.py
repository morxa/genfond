import copy
import itertools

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
