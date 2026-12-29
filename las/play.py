"""An in-process endpoint for one player of an audited finite game."""

from dataclasses import dataclass, field
from fractions import Fraction
from math import lcm
from random import Random
from typing import Callable

from .audit import View, check
from .kernel import (Done, InvalidGame, Round, _choices, _initial, equally_likely)
from .values import checked, key, require


@dataclass(frozen=True, slots=True)
class Finished:
    view: tuple


@dataclass(frozen=True, slots=True)
class Turn:
    player: str
    prompt: str
    menu: tuple
    view: tuple
    _send: Callable = field(repr=False, compare=False)

    def submit(self, action):
        """Answer exactly once. An illegal attempt leaves the request available."""
        for entry in self.menu:
            if key(entry) == key(action):
                return self._send(entry)
        raise InvalidGame(f"illegal answer to {self.prompt!r}")


def _sample(law, rng):
    total = lcm(*(Fraction(w).denominator for _, w in law))
    ticket = rng.randrange(total)
    for value, w in law:
        ticket -= int(w * total)
        if ticket < 0:
            return value
    raise AssertionError("incomplete distribution")


def start(game, player, *, opponents=equally_likely, seed=None):
    """Only the caller's view, prompt and menu cross this boundary.

    Resolve all other policies on their *own* possible views in advance.
    A simultaneous opponent cannot react to the submitted action.
    """
    require(player in game.players, "choose a player from " + ", ".join(game.players))
    policies = {}
    opponent = checked(opponents)

    def decision(p, prompt, menu, view):
        if p != player:
            policies[p, view] = tuple(opponent(p, prompt, menu, view).items())

    uniform = opponents is equally_likely
    check(game, decision=None if uniform else decision)
    rng = Random(seed)

    def advance(node, state, action=None):
        def decide(requests):
            def answer(r, menu, view):
                if r.player == player:
                    return action
                if uniform:
                    return rng.choice(menu)
                return _sample(policies[r.player, View(view)], rng)

            values = tuple(answer(*request) for request in requests)
            return ((values, 1),)

        ((child, updated, _),) = _choices(game, node, state, lambda *_: None, decide,
                                          lambda draw: ((_sample(draw.law, rng), 1),))
        return child, updated

    def run(node, state):
        while not isinstance(node, Done):
            if isinstance(node.effect, Round):
                for req in node.effect.requests:
                    if req.player != player:
                        continue
                    view = state.views[player]
                    domain = req.domain(view) if callable(req.domain) else req.domain
                    used = False

                    def send(answer):
                        nonlocal used
                        require(not used, "request already answered")
                        used = True
                        return run(*advance(node, state, answer))

                    return Turn(player, req.name, domain.values, view, send)
            node, state = advance(node, state)
        return Finished(state.views[player])

    return run(game.program, _initial(game))


def interactive(game, player, seed=None, opponents=equally_likely):
    current = start(game, player, seed=seed, opponents=opponents)
    printed = 0
    while True:
        for kind, label, value in current.view[printed:]:
            print(f"  {kind} {label}  {value!r}")
        if isinstance(current, Finished):
            print("Game complete.")
            return
        printed = len(current.view)
        print(f"{player} / {current.prompt}")
        for i, value in enumerate(current.menu, 1):
            print(f"  {i}. {value!r}")
        while True:
            number = input("Choice: ").strip()
            if number.isascii() and number.isdecimal() and len(number) <= len(str(len(current.menu))):
                if 1 <= int(number) <= len(current.menu):
                    current = current.submit(current.menu[int(number)-1])
                    break
            print("Enter a listed number.")
