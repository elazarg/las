"""Compare typed LAS decisions with the independent Vegas Gambit tree."""

from fractions import Fraction
from pathlib import Path
import re

from las.kernel import equally_likely, explore
from las.protocols import Submission


def read_tree(path):
    lines = path.read_text().splitlines()
    roles = tuple(re.findall('"([^"]+)"', lines[0])[1:])
    nodes = iter(lines[3:])

    def read(moves, mass):
        head, body = next(nodes).split("{")
        entries = body.split("}")[0].replace('"', '').split()
        if head.startswith("t "):
            yield moves, tuple(map(int, entries)), mass
            return
        assert head.startswith("p ")
        player, info = map(int, head.split()[2:4])
        for answer in entries:
            move = (roles[player-1], info, tuple(entries), answer)
            yield from read(moves + [move], mass / len(entries))

    leaves = list(read([], Fraction(1)))
    assert next(nodes, None) is None
    return roles, leaves


def label(prompt, action):
    if isinstance(action, Submission):
        if action.value is None:
            return "Quit"
        value = label("", action.value)
        return f"Hidden({value})" if prompt.startswith("commit ") else value
    if isinstance(action, tuple):
        return "&".join(label("", part) for part in action)
    return str(action).lower() if type(action) is bool else str(action)


def compare(game, path):
    roles, leaves = read_tree(Path(path))
    assert roles == game.players
    expected = {tuple((p, a) for p, _, _, a in moves): (moves, utility, mass)
                for moves, utility, mass in leaves}
    assert len(expected) == len(leaves)
    menus = {}

    def uniform(player, prompt, menu, view):
        menus[player, view] = tuple(label(prompt, a) for a in menu)
        return equally_likely(player, prompt, menu, view)

    branches = explore(game, uniform)
    assert len(leaves) == len(branches), (len(leaves), len(branches))
    by_view, by_info = {}, {}
    for outcome, utility, mass in branches:
        actions = tuple((e[0], label(e[2], e[3])) for e in outcome.trace if e[1:2] == ("answer",))
        moves, net, weight = expected.pop(actions)
        assert (utility, mass) == (net, weight), (actions, utility, net)
        assert outcome.balance("wei", "Pot") == 0
        for p, change in zip(roles, net, strict=True):
            assert outcome.balance("wei", p) == game.funds["wei", p] + change
            view = dict(outcome.views)[p]
            prefixes = [view[:i] for i, e in enumerate(view) if e[0] == "answer"]
            decisions = [m for m in moves if m[0] == p]
            for before, (_, info, menu, _) in zip(prefixes, decisions, strict=True):
                assert set(menus[p, before]) == set(menu), (menus[p, before], menu)
                assert by_view.setdefault((p, before), info) == info
                assert by_info.setdefault((p, info), before) == before
    assert not expected and menus.keys() == by_view.keys()
    return len(leaves), len(by_view)
