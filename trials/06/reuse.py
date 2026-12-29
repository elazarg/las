"""Follow-up after trial 06. Test the reusable analysis against full search."""

from fractions import Fraction
from math import prod

from las.__main__ import example
from las.best_response import best_response, expected
from las.factored import analyze, combine
from las.kernel import (Domain, Game, InvalidGame, Show, equally_likely, explore,
                        one, uniform_draw)
from las.procedural import build
from .clients import privacy_noise, random_leader
from .development import truthful, truthful_buy_high
from .laws import biased


def check(report):
    assert len(explore(report.game)) == report.histories
    for player, reply in report.replies.items():
        unrestricted = best_response(report.game, player, report.profile)
        assert (reply.value, reply.baseline) == (unrestricted.value, unrestricted.baseline)
        assert expected(report.game, reply.policy)[player] == reply.value


def decision_counts(report, player):
    menus = {}

    def record(p, label, menu, view):
        if p == player:
            menus[view] = len(menu)
        return equally_likely(p, label, menu, view)

    explore(report.game, record)
    return len(menus), prod(menus.values())


def two_games():
    query = analyze(privacy_noise())
    vote = analyze(random_leader())
    both = combine(query=query, vote=vote, seats={"vote": {"V1": "Owner", "V2": "Querier"}})
    check(both)
    for owner, voter in [("Owner", "V1"), ("Querier", "V2")]:
        a, b = query.replies[owner], vote.replies[voter]
        c = both.replies[owner]
        print(f"{owner} gain {a.gain} + {b.gain} = {c.gain}")
        q, v, j = (decision_counts(query, owner), decision_counts(vote, voter),
                   decision_counts(both, owner))
        print(f"  decision views {q[0]} + {v[0]} vs {j[0]} joint")
        print(f"  pure plans {q[1] * v[1]} independent vs {j[1]} joint")
    assert both.replies["Owner"].gain == Fraction(440, 27)
    # Count by multiplication only. Never enumerate or play this large game.
    repeated = combine(**{f"vote{i}": vote for i in range(12)})
    assert repeated.histories == 125**12
    assert repeated.replies["V1"].gain == 12 * vote.replies["V1"].gain
    print(f"12 elections, derived only. {repeated.histories} histories, "
          f"V1 gain {repeated.replies['V1'].gain}.")


def three_games():
    x = analyze(example("local", "quota"), biased)
    y = analyze(example("local", "odds"))
    z = analyze(example("local", "odds"), biased)
    flat = combine(x=x, y=y, z=z)
    left = combine(xy=combine(x=x, y=y), z=z)
    right = combine(x=x, yz=combine(y=y, z=z))
    for group in (flat, left, right):
        check(group)
        for p, reply in group.replies.items():
            assert (reply.baseline, reply.value) == (flat.replies[p].baseline,
                                                     flat.replies[p].value)
    print("Flat and both nested three-game analyses match full search and replay.")


def equilibrium():
    sale = analyze(example("local", "auction"), truthful)
    trade = analyze(example("settlement", "market"), truthful_buy_high)
    both = combine(sale=sale, trade=trade, seats={"trade": {"Seller": "A", "Buyer": "B"}})
    assert all(r.gain == 0 for r in both.replies.values())
    check(both)
    print("Auction and market equilibrium reproduced from the two analyses.")


def timing():
    def hidden():
        delay = yield uniform_draw("delay", (0, 1))
        yield Show(("B",), "delay", delay)
        if delay:
            yield one("B", "wait", Domain(int, (0,)))
        return (yield one("A", "answer", Domain(int, (0, 1))))[0]

    try:
        analyze(Game(("A", "B"), {}, build(hidden)(), lambda _: (0, 0)))
    except InvalidGame as error:
        assert "hidden timing" in str(error)
    else:
        raise AssertionError("hidden timing accepted")
    print("Hidden timing rejected before composition.")


if __name__ == "__main__":
    timing()
    three_games()
    equilibrium()
    two_games()
