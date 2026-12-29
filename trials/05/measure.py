"""Compare final decisions under a uniform prefix. All payments use principal utility."""

from collections import defaultdict
from fractions import Fraction

from las.kernel import equally_likely, explore


def optimum(game, actor, principal, prompt):
    """The named request must occur exactly once and last on each path."""
    menus = {}

    def uniform(p, name, menu, view):
        if (p, name) == (actor, prompt):
            assert menus.setdefault(view, menu) == menu
        return equally_likely(p, name, menu, view)

    idx = game.players.index(principal)
    totals = defaultdict(lambda: defaultdict(Fraction))
    for outcome, utility, probability in explore(game, uniform):
        decisions = [e for e in outcome.trace if e[1:2] == ("answer",)]
        assert decisions[-1][:3] == (actor, "answer", prompt)
        view = dict(outcome.views)[actor]
        pos, = (i for i, e in enumerate(view) if e[:2] == ("answer", prompt))
        before = view[:pos]
        action = view[pos][2]
        # Remove the uniform final choice probability, retaining the prefix mass.
        totals[before][action] += probability * len(menus[before]) * utility[idx]

    best = {v: {a for a, value in scores.items() if value == max(scores.values())}
            for v, scores in totals.items()}
    score = sum(max(scores.values()) for scores in totals.values())

    def policy(p, name, menu, view):
        if (p, name) == (actor, prompt):
            return {next(a for a in menu if a in best[view]): 1}
        return equally_likely(p, name, menu, view)

    assert sum(u[idx] * mass for _, u, mass in explore(game, policy)) == score
    return score, best


def advice(best):
    """Smallest set of recommendations meeting every set of optimal actions."""
    def cover(remaining):
        if not remaining:
            return frozenset()
        smallest = min(remaining, key=len)
        return min((cover([s for s in remaining if a not in s]) | {a}
                    for a in sorted(smallest, key=repr)), key=len)

    return cover(list(best.values()))
