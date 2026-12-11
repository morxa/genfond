from genfond.generate_rule_policy import generate_rule_policy
from genfond.policy import PolicyType
from genfond.rule_policy import Cond, Effect, PolicyRule


def solution_with_two_actions():
    """States 0 and 3 have the same feature values.

    Action a in state 0 has two good outcomes, one increases n_f and one increases n_g.
    Action b in state 3 has one good outcome, which increases n_f.
    """
    return {
        "selected": {"n_f", "n_g"},
        "cost": (2,),
        "good_action": {(0, 0, "a"), (0, 3, "b")},
        "bool_eval": {
            (0, 0, "n_f", 0),
            (0, 0, "n_g", 0),
            (0, 3, "n_f", 0),
            (0, 3, "n_g", 0),
        },
        "good_trans_delta": {
            (0, 0, "a", 1, "n_f", 1),
            (0, 0, "a", 1, "n_g", 0),
            (0, 0, "a", 2, "n_f", 0),
            (0, 0, "a", 2, "n_g", 1),
            (0, 3, "b", 4, "n_f", 1),
            (0, 3, "b", 4, "n_g", 0),
        },
    }


def test_generate_constrained_policy_has_one_rule_per_effect():
    policy = generate_rule_policy(solution_with_two_actions(), PolicyType.CONSTRAINED)
    conds = {"n_f": Cond.ZERO, "n_g": Cond.ZERO}
    assert policy.rules == {
        PolicyRule(conds, [[("n_f", Effect.INCREASE)]]),
        PolicyRule(conds, [[("n_g", Effect.INCREASE)]]),
    }


def test_generate_exact_policy_keeps_the_outcomes_of_an_action_together():
    policy = generate_rule_policy(solution_with_two_actions(), PolicyType.EXACT)
    conds = {"n_f": Cond.ZERO, "n_g": Cond.ZERO}
    assert policy.rules == {
        PolicyRule(conds, [[("n_f", Effect.INCREASE)], [("n_g", Effect.INCREASE)]]),
        PolicyRule(conds, [[("n_f", Effect.INCREASE)]]),
    }


def test_generate_constrained_policy_merges_all_changes_of_a_feature():
    # The good outcomes of action a increase n_f, decrease n_f and leave n_f as it is.
    solution = {
        "selected": {"n_f"},
        "cost": (1,),
        "good_action": {(0, 0, "a")},
        "bool_eval": {(0, 0, "n_f", 1)},
        "good_trans_delta": {
            (0, 0, "a", 1, "n_f", 1),
            (0, 0, "a", 2, "n_f", -1),
            (0, 0, "a", 3, "n_f", 0),
        },
    }
    policy = generate_rule_policy(solution, PolicyType.CONSTRAINED)
    assert policy.rules == {PolicyRule({"n_f": Cond.POSITIVE}, [[("n_f", Effect.ANY)]])}
    policy = generate_rule_policy(solution, PolicyType.EXACT)
    assert policy.rules == {
        PolicyRule({"n_f": Cond.POSITIVE}, [[("n_f", Effect.INCREASE)], [("n_f", Effect.DECREASE)], []])
    }
