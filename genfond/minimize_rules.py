"""Find a smallest set of rules for a constrained policy.

A constrained policy follows an action if one of its outcomes matches one effect of a rule.
The rules therefore stand for a set of permitted transitions,
where a transition is given by the truth value and the change of every feature.
This module finds a smallest set of rules that permits exactly the same transitions.

Some transitions are not possible at all: a numerical feature that is zero cannot decrease,
and a boolean feature can only become true if it is false and the other way round.
A rule may cover such a transition without changing the policy,
e.g., a rule for a feature that is zero may permit an arbitrary change of this feature
if the feature may stay as it is and may increase.

The search generates every rule that only permits permitted transitions and then selects a smallest cover.
It is exponential in the number of features in the worst case and meant for the few features of a policy.
"""

import math
from typing import Iterator, Optional, Sequence

# A transition gives for every feature whether it is true (or positive) and whether it decreases (-1),
# stays as it is (0) or increases (1). A boolean feature decreases if it becomes false.
Transition = tuple[tuple[bool, int], ...]
# A cube gives for every feature the required truth value (None: any) and the permitted changes.
Cube = tuple[tuple[Optional[bool], frozenset[int]], ...]

ANY_CHANGE = frozenset({-1, 0, 1})


def is_possible(boolean: bool, value: bool, change: int) -> bool:
    """Check whether a feature with the given truth value can change in the given direction."""
    if boolean:
        return change == 0 or change == (-1 if value else 1)
    return value or change != -1


def minimize(booleans: Sequence[bool], permitted: set[Transition]) -> list[Cube]:
    """Find a smallest set of cubes that covers all permitted transitions and no other possible transition.

    Among the smallest sets, the result is one with the fewest conditions and effects.

    Args:
        booleans: For every feature, whether it is a boolean feature.
        permitted: The permitted transitions; all of them must be possible.
    """
    transitions = sorted(permitted)

    def num_possible(i: int, value: Optional[bool], changes: frozenset[int]) -> int:
        values = (False, True) if value is None else (value,)
        return sum(is_possible(booleans[i], v, change) for v in values for change in changes)

    def covered(cube: Cube) -> Optional[int]:
        """The covered transitions as a bit mask, or None if the cube covers a transition that is not permitted."""
        mask = 0
        count = 0
        for index, transition in enumerate(transitions):
            if all(
                (value is None or value == t_value) and t_change in changes
                for (value, changes), (t_value, t_change) in zip(cube, transition)
            ):
                mask |= 1 << index
                count += 1
        size = math.prod(num_possible(i, value, changes) for i, (value, changes) in enumerate(cube))
        return mask if count == size else None

    def generalizations(cube: Cube) -> Iterator[Cube]:
        for i, (value, changes) in enumerate(cube):
            # Only drop a condition that the effect does not imply: decreasing a feature needs a positive value.
            if value is not None and num_possible(i, None, changes) > num_possible(i, value, changes):
                yield cube[:i] + ((None, changes),) + cube[i + 1 :]
            if changes != ANY_CHANGE:
                yield cube[:i] + ((value, ANY_CHANGE),) + cube[i + 1 :]

    def cost(cube: Cube) -> int:
        """The number of conditions and effects; prefer a definite change over an arbitrary one."""
        num_conds = sum(value is not None for value, _ in cube)
        num_effs = sum(changes != frozenset({0}) for _, changes in cube)
        num_any = sum(changes == ANY_CHANGE for _, changes in cube)
        return 100 * (num_conds + num_effs) + num_any

    def sort_key(cube: Cube) -> tuple:
        return tuple((-1 if value is None else int(value), sorted(changes)) for value, changes in cube)

    # All cubes that cover only permitted transitions, starting from the single transitions.
    masks: dict[Cube, Optional[int]] = dict()
    todo: list[Cube] = [tuple((value, frozenset({change})) for value, change in t) for t in transitions]
    while todo:
        cube = todo.pop()
        if cube in masks:
            continue
        masks[cube] = covered(cube)
        if masks[cube] is not None:
            todo.extend(generalizations(cube))
    # For every set of covered transitions, keep the cheapest cube.
    cheapest: dict[int, Cube] = dict()
    for cube in sorted((cube for cube, mask in masks.items() if mask is not None), key=sort_key):
        mask = masks[cube]
        assert mask is not None
        if mask not in cheapest or cost(cube) < cost(cheapest[mask]):
            cheapest[mask] = cube
    # A cube is useless if another cube covers more and is not more expensive.
    candidates = [
        (mask, cost(cube), cube)
        for mask, cube in cheapest.items()
        if not any(
            mask != other_mask and mask & other_mask == mask and cost(other) <= cost(cube)
            for other_mask, other in cheapest.items()
        )
    ]
    covering = [[c for c in candidates if c[0] >> index & 1] for index in range(len(transitions))]

    best_cost = (math.inf, math.inf)
    best: list[Cube] = []

    def search(uncovered: int, chosen: list[Cube], chosen_cost: int) -> None:
        nonlocal best_cost, best
        if not uncovered:
            if (len(chosen), chosen_cost) < best_cost:
                best_cost = (len(chosen), chosen_cost)
                best = list(chosen)
            return
        # Any completion needs at least one more cube and costs more.
        if (len(chosen) + 1, chosen_cost) >= best_cost:
            return
        # Branch on the transition that the fewest cubes cover.
        index = min(
            (index for index in range(len(transitions)) if uncovered >> index & 1),
            key=lambda index: len(covering[index]),
        )
        options = sorted(covering[index], key=lambda c: (-(c[0] & uncovered).bit_count(), c[1]))
        for mask, cube_cost, cube in options:
            chosen.append(cube)
            search(uncovered & ~mask, chosen, chosen_cost + cube_cost)
            chosen.pop()

    search((1 << len(transitions)) - 1, [], 0)
    return best
