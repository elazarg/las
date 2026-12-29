"""Reuse unilateral best responses under the independent play of Together."""

from dataclasses import dataclass
from fractions import Fraction
from math import prod

from las.best_response import best_response
from las.kernel import (Done, Game, InvalidGame, Profile, _choices, _initial,
                        _policies, equally_likely, explore)
from las.together import Together


@dataclass(frozen=True)
class Optimum:
    baseline: Fraction
    value: Fraction
    policy: Profile  # a full profile in which only this player deviates

    @property
    def gain(self):
        return self.value - self.baseline


@dataclass(frozen=True)
class Analysis:
    game: Game
    profile: Profile
    replies: dict[str, Optimum]
    histories: int


def _check_timing(game):
    """A player's view must determine the round of the next request or disclosure."""
    times = {}

    def visit(node, state):
        if isinstance(node, Done):
            return

        def observe(player, view, event):
            if times.setdefault((player, view), state.rounds) != state.rounds:
                raise InvalidGame(f"{player}'s next event has hidden timing at {view!r}")

        for successor, updated, _ in _choices(game, node, state, observe,
                                               lambda reqs: _policies(reqs, None)):
            visit(successor, updated)

    visit(game.program, _initial(game))


def analyze(game, profile=equally_likely):
    """Audit all legal histories, then solve once per role against this profile."""
    histories = len(explore(game))
    _check_timing(game)
    replies = {}
    for player in game.players:
        response = best_response(game, player, profile)
        replies[player] = Optimum(response.baseline, response.value, response.against(profile))
    return Analysis(game, profile, replies, histories)


def combine(*, seats=None, **parts):
    """Compose analyses from analyze or combine, without exploring the product.

    The combined policy is independent across tables. Each reply attains the
    optimum over all unilateral policies, including correlated ones. Recompute
    if any component, policy, or utility changes.
    """
    tables = Together(seats=seats, **{name: part.game for name, part in parts.items()})
    profiles = {name: part.profile for name, part in parts.items()}
    replies = {}
    for player in tables.game.players:
        local = {name: parts[name].replies[roles[player]]
                 for name, roles in tables.roles.items() if player in roles}
        policies = profiles | {name: opt.policy for name, opt in local.items()}
        replies[player] = Optimum(sum(opt.baseline for opt in local.values()),
                                  sum(opt.value for opt in local.values()),
                                  tables.independent(**policies))
    return Analysis(tables.game, tables.independent(**profiles), replies,
                    prod(part.histories for part in parts.values()))
