"""Exact best response against fixed behavioral policies in finite LAS games."""

from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction

from las.kernel import Game, InvalidGame, View, Value, equally_likely, explore


@dataclass(frozen=True)
class Response:
    player: str
    baseline: Fraction
    value: Fraction
    choices: dict[View, Value]

    @property
    def gain(self):
        return self.value - self.baseline

    def against(self, profile):
        """Replace this player's policy, retaining the baseline off support."""
        def policy(p, prompt, menu, view):
            if p == self.player and view in self.choices:
                return {self.choices[view]: Fraction(1)}
            return profile(p, prompt, menu, view)
        return policy


def expected(game, profile=equally_likely):
    totals = dict.fromkeys(game.players, Fraction())
    for _, utility, mass in explore(game, profile):
        for p, payoff in zip(game.players, utility, strict=True):
            totals[p] += mass * payoff
    return totals


def best_response(game: Game, player: str, profile=equally_likely) -> Response:
    """Optimize over the player's full view. Call explore(game) to audit all paths first.

    Remove the player's own choice probabilities from each leaf. Under perfect
    recall each decision view has a unique preceding own view and action. Fold
    the best continuation back through that forest, keeping chance and opponent
    weights intact. The opponent policies may respond to earlier decisions.
    """
    if player not in game.players:
        raise InvalidGame("best response requires a player in this game")
    index = game.players.index(player)
    menus = {}

    def probe(p, prompt, menu, view):
        if p == player:
            menus[view] = menu
            return equally_likely(p, prompt, menu, view)
        return profile(p, prompt, menu, view)

    scores = defaultdict(lambda: defaultdict(Fraction))
    parents = {}
    value = Fraction()
    for outcome, utility, weight in explore(game, probe):
        history = dict(outcome.views)[player]
        previous = None
        for i, (kind, _, action) in enumerate(history):
            if kind == "answer":
                view = history[:i]
                parents[view] = previous
                weight *= len(menus[view])
                previous = view, action
        if previous is None:
            value += weight * utility[index]
        else:
            view, action = previous
            scores[view][action] += weight * utility[index]

    choices = {}
    for view in sorted(parents, key=len, reverse=True):
        action = max(menus[view], key=lambda a: scores[view][a])
        choices[view] = action
        contribution = scores[view][action]
        if parents[view] is None:
            value += contribution
        else:
            earlier, move = parents[view]
            scores[earlier][move] += contribution
    return Response(player, expected(game, profile)[player], value, choices)
