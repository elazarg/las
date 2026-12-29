"""Exact checks for two shared-player components. No component-specific logic."""

from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product

from las.best_response import best_response, expected
from las.kernel import Done, _choices, _initial, _policies, equally_likely, explore
from las.together import Together, local_view


def schedule(game):
    """Sufficient condition: a local prefix determines when the next event arrives."""
    explore(game)
    times = defaultdict(set)

    def visit(node, state):
        if isinstance(node, Done):
            return

        def record(p, view, event):
            times[p, view].add(state.rounds)

        for nxt, updated, _ in _choices(game, node, state, record,
                                         lambda reqs: _policies(reqs, None)):
            visit(nxt, updated)

    visit(game.program, _initial(game))
    return all(len(t) == 1 for t in times.values())


def biased(p, label, menu, view):
    """Positive weights depend on the player's own local history."""
    order = menu[::-1] if len(view) % 2 else menu
    total = len(menu) * (len(menu) + 1) // 2
    return {a: Fraction(i, total) for i, a in enumerate(order, 1)}


def observe(game):
    menus = {}

    def record(p, label, menu, view):
        assert menus.setdefault((p, view), (label, menu)) == (label, menu)
        return equally_likely(p, label, menu, view)

    paths = explore(game, record)
    # The referee can serialize draws and transfers in different orders.
    # Retain each complete internal history, plus every player-facing field.
    outcomes = Counter((o.result, o.views, o.balances, o.rounds, u, w)
                       for o, u, w in paths)
    return menus, outcomes


def product_paths(pair, strategy=None):
    profiles = {} if strategy is None else {name: strategy for name in pair.tables}
    policy = None if strategy is None else pair.independent(**profiles)
    tables = sorted(pair.tables)
    factors = [explore(pair.tables[name], strategy) for name in tables]
    expected_paths = Counter()
    for (a, u, p), (b, v, q) in product(*factors):
        net = defaultdict(int)
        for table, utilities in zip(tables, (u, v), strict=True):
            for role, payoff in zip(pair.tables[table].players, utilities, strict=True):
                net[pair.players[table][role]] += payoff
        expected_paths[a, b, tuple(net[p] for p in pair.game.players), p*q] += 1
    actual = Counter()
    for o, net, mass in explore(pair.game, policy):
        components = dict(o.result)
        for name, record in components.items():
            for role, view in record.views:
                player = pair.players[name][role]
                assert local_view(name, dict(o.views)[player]) == view
            for (asset, account), amount in record.balances:
                assert o.balance(asset, name + ":" + account) == amount
        assert o.rounds == max(r.rounds for r in components.values())
        actual[components[tables[0]], components[tables[1]], net, mass] += 1
    assert actual == expected_paths
    return actual.total()


def strategic(pair, strategy):
    profile = pair.independent(**{name: strategy for name in pair.tables})
    gains = {}
    for player in pair.game.players:
        responses = {name: best_response(pair.tables[name], roles[player], strategy)
                     for name, roles in pair.roles.items() if player in roles}
        joint = best_response(pair.game, player, profile)
        assert joint.baseline == sum(r.baseline for r in responses.values())
        assert joint.value == sum(r.value for r in responses.values())
        assert expected(pair.game, joint.against(profile))[player] == joint.value
        # Construct the combined best response from the two local solutions.
        local = pair.independent(**{name: responses[name].against(strategy)
                                    if name in responses else strategy for name in pair.tables})
        assert expected(pair.game, local)[player] == joint.value
        gains[player] = str(joint.gain)
    return gains


def experiment(left, right, seats):
    pair = Together(left=left, right=right, seats=seats)
    reverse = Together(right=right, left=left, seats=seats)
    assert schedule(left) and schedule(right)
    histories = product_paths(pair)
    assert observe(pair.game) == observe(reverse.game)
    print(f"  {histories} histories. Projection, order and schedule passed.")
    for policy in (equally_likely, biased):
        assert product_paths(pair, policy) == histories
        print(f"  {policy.__name__} gains {strategic(pair, policy)}")
