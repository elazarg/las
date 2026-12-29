"""A single player's endpoint. Whole-game verification is an explicit option."""

from dataclasses import dataclass, field
from random import Random
from typing import Callable

from . import spaces
from .kernel import equally_likely
from .protocols import QUIT, Submission
from .runtime import Decision, Referee, begin
from .values import action, checked, require


@dataclass(frozen=True, slots=True)
class Finished:
    view: tuple


@dataclass(frozen=True, slots=True)
class Turn(Decision):
    _send: Callable = field(repr=False, compare=False)

    def submit(self, value):
        """Answer once. An illegal attempt leaves the request available."""
        return self._send(action(self.menu, value, self.prompt))


def _verified(game, player, opponents):
    from .audit import View, check

    prepared = {}
    policy = checked(opponents)

    def inspect(p, prompt, menu, view):
        if p != player:
            prepared[p, view] = policy(p, prompt, menu, view)

    if opponents is equally_likely:
        check(game)
        return opponents
    check(game, decision=inspect)
    return lambda p, prompt, menu, view: prepared[p, View(view)]


def start(game, player, *, opponents=equally_likely, seed=None, verify=False):
    """Play one history. Optionally verify every legal history before starting.

    Sample simultaneous opponents from their pre-round views before offering
    this player a turn. Nothing from the referee reaches the player directly.
    """
    require(player in game.players, "choose a player from " + ", ".join(game.players))
    if verify:
        opponents = _verified(game, player, opponents)
    rng = Random(seed)

    def play(position):
        while isinstance(position, Referee):
            choices = position.decisions
            own = next((d for d in choices if d.player == player), None)
            if own is None:
                position = position.sample(rng, opponents)
                continue
            answers = {d.player: d.sample(rng, opponents) for d in choices if d.player != player}
            used = False

            def send(answer):
                nonlocal used
                require(not used, "request already answered")
                used = True
                return play(position.advance(answers | {player: answer}))

            return Turn(player, own.prompt, own.menu, own.view, send)
        return Finished(dict(position.outcome.views)[player])

    return play(begin(game))


def _read_action(menu):
    """Read one answer without expanding an interval or a table product."""
    if isinstance(menu, spaces.Joint):
        fields = []
        for table, label, values in menu.fields:
            print(f"  {table} / {label}")
            fields.append((table, label, _read_action(values)))
        return tuple(fields)

    optional = isinstance(menu, spaces.Optional)
    values = menu.values if optional else menu
    if type(values) is range:
        interval = f"{values.start}..{values.stop - 1}"
        while True:
            text = input(f"Value [{interval}]{' or quit' if optional else ''}: ").strip()
            if optional and text == "quit":
                return QUIT
            try:
                value = int(text)
            except ValueError:
                pass
            else:
                if value in values:
                    return Submission(value) if optional else value
            print(f"Enter an integer in {interval}." + (" Or enter quit." if optional else ""))

    count = spaces.size(menu)
    page, width = 0, 20
    while True:
        for i in range(page, min(count, page + width)):
            print(f"  {i+1}. {menu[i]!r}")
        prompt = f"Choice [1..{count}, n/p for pages]: " if count > width else "Choice: "
        text = input(prompt).strip()
        if text == "n" and page + width < count:
            page += width
        elif text == "p" and page:
            page -= width
        elif (text.isascii() and text.isdecimal() and len(text) <= len(str(count))
              and 1 <= int(text) <= count):
            return menu[int(text)-1]
        else:
            print("Enter a listed number.")


def interactive(game, player, seed=None, opponents=equally_likely, *, verify=False):
    current = start(game, player, seed=seed, opponents=opponents, verify=verify)
    printed = 0
    while True:
        for kind, label, value in current.view[printed:]:
            print(f"  {kind} {label}  {value!r}")
        if isinstance(current, Finished):
            print("Game complete.")
            return
        printed = len(current.view)
        print(f"{player} / {current.prompt}")
        current = current.submit(_read_action(current.menu))
