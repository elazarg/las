"""Exercise each small game exclusively through the one-position referee API."""

from collections import Counter
from fractions import Fraction
from itertools import product
from pathlib import Path

from las import api, audit, evaluation, runtime
from las.contracts import contract
from las.kernel import Draw


def compare(game):
    menus, leaves = {}, Counter()

    def remember(p, label, menu, view):
        menus[p, view] = label, audit.View(menu)

    def terminal(outcome, utilities, mass, rounds):
        leaves[outcome, utilities, mass, rounds] += 1

    reference = audit.check(game, decision=remember, terminal=terminal)
    seen, results = {}, Counter()
    todo = [(runtime.begin(game), Fraction(1), ())]
    while todo:
        position, mass, rounds = todo.pop()
        if isinstance(position, runtime.Result):
            results[position.outcome, position.utilities, mass, rounds] += 1
        elif isinstance(position.event, Draw):
            for value, chance in position.event.law:
                todo.append((position.advance(value), mass * chance, rounds))
        elif position.decisions:
            choices = position.decisions
            for d in choices:
                key = d.player, audit.View(d.view)
                offer = d.prompt, audit.View(d.menu)
                assert seen.setdefault(key, offer) == offer, (key, offer)
            next_rounds = rounds + (tuple((d.player, d.prompt) for d in choices),)
            for joint in product(*(d.menu for d in choices)):
                moves = {d.player: x for d, x in zip(choices, joint, strict=True)}
                todo.append((position.advance(moves), mass, next_rounds))
        else:
            todo.append((position.advance(), mass, rounds))
    assert menus == seen, (menus.keys() - seen.keys(), seen.keys() - menus.keys())
    assert leaves == results, (leaves - results, results - leaves)
    assert len(seen) == reference.decisions.total() and results.total() == reference.histories
    # Uniform play puts positive probability on every listed choice.
    uniform = evaluation.evaluate(game)
    assert uniform.histories == reference.histories
    assert uniform.law == contract(game).distribution()
    return Counter(games=1, histories=reference.histories, views=len(seen))


def replay():
    totals = Counter()
    skip = {("las", "committee"), ("library", "board"),
            ("games", "auction"), ("games", "rally"),
            ("games", "divide"), ("games", "districts"), ("games", "chase"),
            ("games", "seasons"), ("games", "orchard"), ("games", "yield_per_year")}
    for folder in ("las", "library", "games"):
        for path in sorted(Path("examples", folder).glob("*.las")):
            for name, obj in api.load(path).items():
                if isinstance(obj, (api.Table, api.Product)) and (folder, name) not in skip:
                    totals += compare(obj.game)
    return totals


if __name__ == "__main__":
    print(dict(replay()))
