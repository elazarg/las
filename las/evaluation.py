"""Exact laws of specified profiles, visiting only positive-probability histories.

A player may have infinitely many legal moves. An explicitly supplied
strategy can still have finite support at every decision it reaches.
"""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from functools import cached_property
from itertools import product
from math import prod

from . import limits, runtime, spaces
from .api import FormGame
from .audit import View
from .contracts import project
from .kernel import Draw, equally_likely
from .values import key, require


@dataclass(frozen=True)
class Evaluation:
    histories: int
    law: Counter
    expected: tuple | None
    joint: Counter | None = None

    @cached_property
    def reports(self):
        """Distribution of ordered reports, including plays with no matching event."""
        if self.joint is None:
            return None
        totals = Counter()
        for (_, seq), probability in self.joint.items():
            totals[seq] += probability
        return totals


@dataclass(frozen=True)
class Deviation:
    player: str
    baseline: Evaluation
    changed: Evaluation
    gain: Fraction


class _Policies:
    """Reuse one distribution per local view, even across a unilateral change."""

    def __init__(self, profile):
        self.profile = profile
        self.menus = {}
        self.laws = {}

    def support(self, choice, switch):
        at = choice.player, View(choice.view)
        request = choice.prompt, key(choice.menu)
        require(self.menus.setdefault(at, request) == request,
                f"{choice.player} faces different requests at {choice.view!r}")
        changed = switch is not None and choice.player == switch[0]
        slot = at, changed
        if slot not in self.laws:
            strategy = switch[1] if changed else self.profile
            self.laws[slot] = choice.distribution(strategy)
        return self.laws[slot]


def _evaluate(game, policies, report, switch=None):
    budget = limits.current()
    law = Counter()
    histories = 0
    joint_law = Counter() if report is not None else None

    def visit(position, mass, rounds, remaining):
        nonlocal histories
        if isinstance(position, runtime.Result):
            histories += 1
            budget.admit(histories)
            row = project(position.outcome, position.utilities, rounds)
            law[row] += mass
            if joint_law is not None:
                sequence = View(runtime.reports(position.outcome, report))
                joint_law[row, sequence] += mass
            return
        if not remaining:
            raise limits.Inconclusive(f"step limit {budget.steps} exceeded")
        if isinstance(position.event, Draw):
            events = position.event.law
            budget.admit(histories + spaces.size(events))
            for value, chance in events:
                yield position._advance(value), mass * chance, rounds, remaining - 1
        elif choices := position.decisions:
            # Each law was validated against the same pre-round position.
            laws = [policies.support(choice, switch) for choice in choices]
            budget.admit(histories + prod(map(spaces.size, laws)))
            schedule = rounds + (tuple((d.player, d.prompt) for d in choices),)
            for joint in product(*laws):
                answers = tuple(a for a, _ in joint)
                weight = prod(w for _, w in joint)
                yield position._advance(answers), mass * weight, schedule, remaining - 1
        else:
            yield position.advance(), mass, rounds, remaining - 1

    runtime.depth_first(visit, runtime.begin(game), Fraction(1), (), budget.steps)
    require(law.total() == 1, "incomplete probability distribution")
    expected = None
    if not isinstance(game, FormGame):
        expected = tuple(sum(row.utilities[i] * p for row, p in law.items())
                         for i in range(len(game.players)))
    return Evaluation(histories, law, expected, joint_law)


@limits.exact
def evaluate(game, profile=equally_likely, *, report=None):
    """Only visited choices are evaluated. This is not an audit of all moves."""
    return _evaluate(game, _Policies(profile), report)


@limits.exact
def deviate(game, profile, player, alternative, *, report=None):
    """Compare one specified change while keeping each other policy fixed."""
    require(not isinstance(game, FormGame), "attach a valuation before comparing deviations")
    require(player in game.players, "choose a player from " + ", ".join(game.players))
    policies = _Policies(profile)
    baseline = _evaluate(game, policies, report)
    changed = _evaluate(game, policies, report, (player, alternative))
    i = game.players.index(player)
    return Deviation(player, baseline, changed, changed.expected[i] - baseline.expected[i])
