"""Compare the first joint move by participant. Later openings remain ordered."""

from collections import Counter
from importlib import import_module
from pathlib import Path

from las.kernel import equally_likely, explore


reference = import_module("trials.02.oracle")


def path_key(actions, count):
    joint = actions[:count]
    assert len({p for p, _ in joint}) == count
    return tuple(sorted(joint)), tuple(actions[count:])


def compare(game, path, participants):
    roles, leaves = reference.read_tree(Path(path))
    assert roles == game.players
    count = len(participants)
    expected = {}
    for moves, utility, mass in leaves:
        assert {p for p, *_ in moves[:count]} == set(participants)
        key = path_key([(p, a) for p, _, _, a in moves], count)
        assert key not in expected
        expected[key] = moves, utility, mass

    menus = {}

    def uniform(player, prompt, menu, view):
        menus[player, view] = Counter(reference.label(prompt, a) for a in menu)
        return equally_likely(player, prompt, menu, view)

    # Check all paths without a policy as well as the uniform distribution.
    assert len(explore(game)) == len(leaves)
    by_view, by_info = {}, {}
    for outcome, utility, mass in explore(game, uniform):
        actions = [(e[0], reference.label(e[2], e[3])) for e in outcome.trace
                   if e[1:2] == ("answer",)]
        moves, net, weight = expected.pop(path_key(actions, count))
        assert (utility, mass) == (net, weight), (actions, utility, net)
        assert outcome.balance("wei", "Pot") == 0
        for p, change in zip(roles, net, strict=True):
            assert outcome.balance("wei", p) == game.funds["wei", p] + change
            view = dict(outcome.views)[p]
            prefixes = [view[:i] for i, e in enumerate(view) if e[0] == "answer"]
            decisions = [m for m in moves if m[0] == p]
            for before, (_, info, menu, _) in zip(prefixes, decisions, strict=True):
                assert menus[p, before] == Counter(menu)
                assert by_view.setdefault((p, before), info) == info
                assert by_info.setdefault((p, info), before) == before
    assert not expected and menus.keys() == by_view.keys()
    return len(leaves), len(by_view)
