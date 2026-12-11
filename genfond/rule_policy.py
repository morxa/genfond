import itertools
import logging
from enum import Enum
from typing import Collection, Optional

from .minimize_rules import ANY_CHANGE, Cube, Transition, is_possible, minimize
from .policy import PolicyType

log = logging.getLogger("genfond.policy.rule")


class Cond(Enum):
    TRUE = 1
    FALSE = 2
    POSITIVE = 3
    ZERO = 4


class Effect(Enum):
    INCREASE = 1
    DECREASE = 2
    SET = 3
    UNSET = 4
    # The feature may change arbitrarily. A rule does not store this effect, see PolicyRule.
    ANY = 5


def is_boolean(feature: str) -> bool:
    return feature.startswith("b_")


def feature_changes(feature: str) -> dict[int, Optional[Effect]]:
    """The effect for every change of a feature: a decrease (-1), no change (0) and an increase (1)."""
    if is_boolean(feature):
        return {-1: Effect.UNSET, 0: None, 1: Effect.SET}
    return {-1: Effect.DECREASE, 0: None, 1: Effect.INCREASE}


def cond_to_str(feature, val, param_sub=None):
    if param_sub:
        feature = feature.replace("c_primitive(aparam0,0)", param_sub)
    if val == Cond.TRUE:
        return f"{feature}"
    elif val == Cond.FALSE:
        return f"¬{feature}"
    elif val == Cond.POSITIVE:
        return f"{feature} > 0"
    elif val == Cond.ZERO:
        return f"{feature} = 0"
    else:
        raise ValueError(f"Unexpected value {val} for feature {feature}")


def eff_to_str(feature, val):
    if val == Effect.SET:
        return f"{feature}"
    elif val == Effect.UNSET:
        return f"¬{feature}"
    elif val == Effect.INCREASE:
        return f"↑{feature}"
    elif val == Effect.DECREASE:
        return f"↓{feature}"
    elif val == Effect.ANY:
        return f"{feature}?"
    else:
        raise ValueError(f"Unexpected value {val} for feature {feature}")


def expand_any_effects(eff: Collection[tuple[str, Effect]]) -> set[frozenset[tuple[str, Effect]]]:
    """Replace every arbitrary change of a feature by its three alternatives."""
    alternatives = []
    for feature, val in eff:
        if val == Effect.ANY:
            alternatives.append([(feature, change) for change in feature_changes(feature).values()])
        else:
            alternatives.append([(feature, val)])
    return {
        frozenset((feature, val) for feature, val in alternative if val is not None)
        for alternative in itertools.product(*alternatives)
    }


def merge_any_effects(effs: Collection[frozenset[tuple[str, Effect]]]) -> Optional[list[tuple[str, Effect]]]:
    """Write a set of effects as a single effect that may contain arbitrary changes, if possible.

    This is the inverse of expand_any_effects.
    """
    features = sorted({feature for eff in effs for feature, _ in eff})
    changes: dict[str, set[Optional[Effect]]] = {feature: set() for feature in features}
    for eff in effs:
        eff_changes = dict(eff)
        for feature in features:
            changes[feature].add(eff_changes.get(feature))
    merged = []
    for feature in features:
        if len(changes[feature]) == 1:
            val = next(iter(changes[feature]))
            assert val is not None
            merged.append((feature, val))
        elif len(changes[feature]) == 3:
            merged.append((feature, Effect.ANY))
        else:
            return None
    # The effects must be all combinations of the changes.
    if expand_any_effects(merged) != set(effs):
        return None
    return merged


class PolicyRule:
    """A policy rule with conditions on the features and a set of alternative effects.

    An effect may contain Effect.ANY for a feature that may change arbitrarily.
    The rule stores it as three effects: the feature decreases, stays as it is, or increases.
    This matches how a constrained policy uses a rule: one outcome of an action must match one of its effects.
    """

    def __init__(self, conds: dict[str, Cond], effs: Collection[Collection[tuple[str, Effect]]]):
        self.conds = conds
        self.effs: set[frozenset[tuple[str, Effect]]] = set()
        for eff in effs:
            self.effs |= expand_any_effects(eff)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, PolicyRule):
            raise NotImplementedError
        return self.conds == other.conds and self.effs == other.effs

    def __repr__(self) -> str:
        return self.to_str()

    def to_str(self, merge_effects: bool = False) -> str:
        """Print the rule.

        Args:
            merge_effects: Print alternative effects that only differ in the change of a feature as one effect
                that changes the feature arbitrarily (f?). Only use this for constrained policies:
                an exact policy needs an action with all the alternative effects.
        """
        s_conds = []
        for feature, val in self.conds.items():
            s_conds.append(cond_to_str(feature, val))
        effs: Collection[Collection[tuple[str, Effect]]] = self.effs
        if merge_effects:
            merged = merge_any_effects(self.effs)
            if merged is not None:
                effs = [merged]
        s_effs = []
        for eff in effs:
            # Sort the literals: a set has no fixed order, and equal rules must print the same.
            s_eff = [eff_to_str(feature, val) for feature, val in sorted(eff, key=lambda e: (e[0], e[1].value))]
            s_effs.append(" ∧ ".join(s_eff))
        return f'{{ {" ∧ ".join(sorted(s_conds))} }}  ⇒  {{ {" ; ".join(sorted(s_effs))} }}'

    def __hash__(self) -> int:
        return hash((frozenset(self.conds.items()), frozenset(self.effs)))


class StateConstraint:

    def __init__(self, conds: dict[str, Cond]):
        self.conds = conds

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, StateConstraint):
            raise NotImplementedError
        return self.conds == other.conds

    def __repr__(self) -> str:
        s_conds = [cond_to_str(feature, val) for feature, val in self.conds.items()]
        return f'{{ {" ∧ ".join(sorted(s_conds))} }}'

    def __hash__(self) -> int:
        return hash(frozenset(self.conds.items()))


def minimize_constrained_rules(rules: Collection[PolicyRule]) -> set[PolicyRule]:
    """Find a smallest set of rules that permits the same transitions in a constrained policy.

    A constrained policy follows an action if one of its outcomes matches one effect of a rule.
    The result has the fewest rules, and among those the fewest conditions and effects.
    It may contain rules that change a feature arbitrarily.
    """
    features = sorted(
        {feature for rule in rules for feature in rule.conds}
        | {feature for rule in rules for eff in rule.effs for feature, _ in eff}
    )
    booleans = [is_boolean(feature) for feature in features]
    permitted: set[Transition] = set()
    for rule in rules:
        free = [feature for feature in features if feature not in rule.conds]
        for eff in rule.effs:
            changes = {feature: 1 if val in (Effect.SET, Effect.INCREASE) else -1 for feature, val in eff}
            for free_values in itertools.product((False, True), repeat=len(free)):
                values = {feature: cond in (Cond.TRUE, Cond.POSITIVE) for feature, cond in rule.conds.items()}
                values.update(zip(free, free_values))
                transition = tuple((values[feature], changes.get(feature, 0)) for feature in features)
                if all(is_possible(boolean, value, change) for boolean, (value, change) in zip(booleans, transition)):
                    permitted.add(transition)
    return {cube_to_rule(features, cube) for cube in minimize(booleans, permitted)}


def cube_to_rule(features: list[str], cube: Cube) -> PolicyRule:
    conds = dict()
    eff = []
    for feature, (value, changes) in zip(features, cube):
        if value is not None:
            if is_boolean(feature):
                conds[feature] = Cond.TRUE if value else Cond.FALSE
            else:
                conds[feature] = Cond.POSITIVE if value else Cond.ZERO
        if changes == ANY_CHANGE:
            eff.append((feature, Effect.ANY))
        else:
            (change,) = changes
            val = feature_changes(feature)[change]
            if val is not None:
                eff.append((feature, val))
    return PolicyRule(conds, [eff])


class Policy:

    def __init__(
        self,
        features: Collection[str],
        rules: Collection[PolicyRule],
        cost: Optional[tuple[int]] = None,
        constraints: Optional[Collection[PolicyRule]] = None,
        state_constraints: Optional[set[StateConstraint]] = None,
        type: PolicyType = PolicyType.EXACT,
    ):
        self.type = type
        self.features = frozenset(features)
        self.rules = frozenset(rules)
        self.constraints = constraints or set()
        self.state_constraints: set[StateConstraint] = state_constraints or set()
        self.cost = cost
        assert not constraints or type == PolicyType.CONSTRAINED

    def __repr__(self) -> str:
        if self.type == PolicyType.CONSTRAINED:
            s_constraints = ""
            s_state_constraints = ""
            if self.constraints:
                s_constraints = "\nConstraints:\n" + "\n".join(
                    sorted({repr(constraint) for constraint in self.constraints})
                )
            if self.state_constraints:
                s_state_constraints = "\nState Constraints:\n" + "\n".join(
                    sorted({repr(constraint) for constraint in self.state_constraints})
                )

            return (
                "{} rules,"
                " {} transition constraints,"
                " {} state constraints with {} features: {}"
                "\nRules:\n{}{}{}"
            ).format(
                len(self.rules),
                len(self.constraints),
                len(self.state_constraints),
                len(self.features),
                ", ".join(sorted(self.features)),
                "\n".join(sorted({rule.to_str(merge_effects=True) for rule in self.rules})),
                s_constraints,
                s_state_constraints,
            )
        else:
            return "{} rules with {} features: {}\n{}".format(
                len(self.rules),
                len(self.features),
                ", ".join(sorted(self.features)),
                "\n".join(sorted({repr(rule) for rule in self.rules})),
            )

    def simplify(self) -> None:
        self.simplify_rules()
        self.simplify_state_constraints()

    def simplify_rules(self) -> None:
        if self.type == PolicyType.CONSTRAINED:
            self.rules = frozenset(minimize_constrained_rules(self.rules))
            return
        new_rules = set()
        pruned_rules = set()
        for r1, r2 in itertools.combinations(self.rules, 2):
            if r1.effs == r2.effs:
                if r1.conds.keys() < r2.conds.keys() and all([r2.conds[k] == v for k, v in r1.conds.items()]):
                    # One condition is a subset of the other, keep the less restrictive one
                    pruned_rules.add(r2)
                    continue
                elif r1.conds.keys() > r2.conds.keys() and all([r1.conds[k] == v for k, v in r2.conds.items()]):
                    # One condition is a subset of the other, keep the less restrictive one
                    pruned_rules.add(r1)
                    continue
                if r1.conds.keys() ^ r2.conds.keys():
                    # The conditions have different keys but neither is a subset of the other,
                    # this can not be simplified.
                    continue
                diff = set()
                for k in r1.conds:
                    if r1.conds[k] != r2.conds[k]:
                        diff.add(k)
                if len(diff) != 1:
                    continue
                # The conditions have the same keys and only one is different,
                # merge by dropping the condition with the different value
                new_conds = dict()
                for k, v in r1.conds.items():
                    if k in r2.conds and r2.conds[k] == v:
                        new_conds[k] = v
                new_rule = PolicyRule(new_conds, r1.effs)
                log.debug(f"Pruning rule {r1} and {r2} to {new_rule}")
                new_rules.add(new_rule)
                pruned_rules |= {r1, r2}
        new_rules |= self.rules - pruned_rules
        if new_rules != self.rules:
            self.rules = frozenset(new_rules)
            self.simplify_rules()

    def simplify_state_constraints(self) -> None:
        new_constraints = set()
        pruned_constraints = set()
        for sc1, sc2 in itertools.combinations(self.state_constraints, 2):
            c1 = sc1.conds
            c2 = sc2.conds
            if c1.keys() < c2.keys() and all([c2[k] == v for k, v in c1.items()]):
                # One condition is a subset of the other, keep the less restrictive one
                pruned_constraints.add(sc2)
                continue
            elif c1.keys() > c2.keys() and all([c1[k] == v for k, v in c2.items()]):
                # One condition is a subset of the other, keep the less restrictive one
                pruned_constraints.add(sc1)
                continue
            if c1.keys() ^ c2.keys():
                # The conditions have different keys but neither is a subset of the other,
                # this can not be simplified.
                continue
            diff = set()
            for k in c1:
                if c1[k] != c2[k]:
                    diff.add(k)
            if len(diff) != 1:
                continue
            # The conditions have the same keys and only one is different,
            # merge by dropping the condition with the different value
            new_conds = dict()
            for k, v in c1.items():
                if k in c2 and c2[k] == v:
                    new_conds[k] = v
            new_constraints.add(StateConstraint(new_conds))
        updated_state_constraints = self.state_constraints - pruned_constraints | new_constraints
        if updated_state_constraints != self.state_constraints:
            self.state_constraints = updated_state_constraints
            self.simplify_state_constraints()
