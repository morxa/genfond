import logging
from typing import Any, Optional

from .policy import PolicyType
from .rule_policy import Cond, Effect, Policy, PolicyRule, StateConstraint

log = logging.getLogger("genfond.generation.rule")


def trans_deltas_to_effects(
    instance: int, state: int, action: str, trans_deltas: list[tuple[int, int, str, int, str, int]]
):
    effs: dict[int, set[tuple[str, Effect]]] = dict()
    for i, s1, a, s2, f, v in trans_deltas:
        if i == instance and s1 == state and a == action:
            log.debug(f"Evaluating ({i}, {s1}, {s2}, {f}, {v}) for effects")
            eff = effs.setdefault(s2, set())
            if f.startswith("b_"):
                if v == 1:
                    eff.add((f, Effect.SET))
                    log.debug(f"Adding effect {f}={v}")
                elif v == -1:
                    eff.add((f, Effect.UNSET))
                    log.debug(f"Adding effect {f}={v}")
                elif v == 0:
                    continue
                else:
                    raise ValueError(f"Unknown value {v}")
            elif f.startswith("n_"):
                if v == 1:
                    eff.add((f, Effect.INCREASE))
                    log.debug(f"Adding effect {f}={v}")
                elif v == -1:
                    eff.add((f, Effect.DECREASE))
                    log.debug(f"Adding effect {f}={v}")
                elif v == 0:
                    continue
                else:
                    raise ValueError(f"Unknown value {v}")
            else:
                raise ValueError(f"Unknown value {v}")
    return effs


def feature_eval_to_cond(feature_str: str, feature_eval: int) -> Cond:
    log.debug(f"eval to cond: {feature_str} -> {feature_eval}")
    if feature_str.startswith("b_"):
        if feature_eval:
            return Cond.TRUE
        else:
            return Cond.FALSE
    elif feature_str.startswith("n_"):
        if feature_eval > 0:
            return Cond.POSITIVE
        else:
            return Cond.ZERO
    else:
        raise ValueError(f"Unknown feature type: {feature_str}")


def crit_states_to_constraints(
    crit_states: tuple[int, int], bool_eval: list[tuple[int, int, str, int]]
) -> set[StateConstraint]:
    constraints: dict[tuple[int, int], dict[str, Cond]] = dict()
    for i, s, f, v in bool_eval:
        if (i, s) in crit_states:
            log.debug(f"Adding state constraint {f}={v}")
            constraints.setdefault((i, s), dict())[f] = feature_eval_to_cond(f, v)
    return {StateConstraint(conds) for conds in constraints.values()}


def selected_action_to_rule(
    instance: int,
    state: int,
    action: str,
    bool_evals: list[tuple[int, int, str, int]],
    trans_deltas: list[tuple[int, int, str, int, str, int]],
) -> Optional[PolicyRule]:
    log.debug(f"Generating rule for instance {instance}, state {state}, action {action}")
    conds = dict()
    for i, s, f, v in bool_evals:
        if i == instance and s == state:
            log.debug(f"Adding condition {f}={v}")
            conds[f] = feature_eval_to_cond(f, v)
    effs = trans_deltas_to_effects(instance, state, action, trans_deltas)
    if effs:
        log.debug(f"Effects: {effs}")
        rule = PolicyRule(conds, frozenset({frozenset(e) for e in effs.values()}))
        return rule
    return None


def generate_rule_policy(solution: dict[str, Any], policy_type: PolicyType = PolicyType.EXACT) -> Policy:
    rules = set()
    constraints = set()
    state_constraints = set()
    features = solution["selected"]
    for instance, state, action in solution["good_action"]:
        rule = selected_action_to_rule(instance, state, action, solution["bool_eval"], solution["good_trans_delta"])
        if rule:
            log.debug(f"Adding rule {rule}")
            if policy_type == PolicyType.CONSTRAINED:
                # A constrained policy follows an action if one of its outcomes matches one effect of a rule.
                # The good outcomes of one action therefore do not belong together: each is a rule of its own.
                rules |= {PolicyRule(rule.conds, [eff]) for eff in rule.effs}
            else:
                rules.add(rule)
    for instance, state, action in solution.get("bad_action", []):
        constraint = selected_action_to_rule(
            instance, state, action, solution["bool_eval"], solution["bad_trans_delta"]
        )
        if constraint:
            log.debug(f"Adding constraint {constraint}")
            constraints.add(constraint)
    log.debug(f'Crit states: {solution.get("crit_state", [])}')
    state_constraints = crit_states_to_constraints(solution.get("crit_state", []), solution["bool_eval"])
    policy = Policy(
        features,
        rules,
        type=policy_type,
        cost=solution["cost"],
        constraints=constraints,
        state_constraints=state_constraints,
    )
    before_pruning_rules = len(policy.rules)
    before_pruning_state_constraints = len(policy.state_constraints)
    policy.simplify()
    log.info(
        f"Pruned {before_pruning_rules - len(policy.rules)} rules and "
        f"{before_pruning_state_constraints - len(policy.state_constraints)} state constraints"
    )
    return policy
