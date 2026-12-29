"""Gambit extensive-form output. Simultaneous choices share the pre-round views."""

from __future__ import annotations

from collections import defaultdict
from itertools import count
import json

from . import limits
from .api import FormGame
from .audit import View, check
from .kernel import Done, Draw, InvalidGame, _initial, _outcome
from .runtime import depth_first, transitions


@limits.exact
def write(game, stream, *, title="LAS"):
    """Audit before emitting even the prologue. Output is for analysts."""
    if isinstance(game, FormGame):
        raise InvalidGame("attach a valuation with value(form, rule) before EFG export")
    check(game)
    indices = {p: i for i, p in enumerate(game.players, 1)}
    infos = defaultdict(dict)
    chances, outcomes = count(1), count(1)

    def line(text):
        print(text, file=stream)

    def quote(text):
        return json.dumps(text, ensure_ascii=False)

    def label(value):
        return quote(repr(value))

    def visit(node, state):
        if isinstance(node, Done):
            _, payoffs = _outcome(game, node, state)
            scores = " ".join(map(str, payoffs))
            line(f't "" {next(outcomes)} "" {{ {scores} }}')
            return
        effect = node.effect
        if isinstance(effect, Draw):
            moves = " ".join(f"{label(v)} {w}" for v, w in effect.law)
            line(f'c "" {next(chances)} {quote(effect.name)} {{ {moves} }} 0')

        def decisions(requests, prefix=()):
            if len(prefix) == len(requests):
                yield prefix, 1
                return
            req, menu, view = requests[len(prefix)]
            table = infos[req.player]
            # The prefix contains earlier answers in this serialization.
            # Giving any of them to this player would change the game.
            info = table.setdefault(View(view), len(table) + 1)
            choices = " ".join(map(label, menu))
            line(f'p "" {indices[req.player]} {info} {quote(req.name)} {{ {choices} }} 0')
            for answer in menu:
                yield from decisions(requests, prefix + (answer,))

        for child, updated, _ in transitions(game, node, state, lambda *_: None, decisions):
            yield child, updated

    players = " ".join(map(quote, game.players))
    line(f"EFG 2 R {quote(title)} {{ {players} }}")
    depth_first(visit, game.program, _initial(game))
