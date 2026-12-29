"""Tests on earlier games and a controlled change to what the pool knows."""

from fractions import Fraction as F
from importlib import import_module
from unittest.mock import patch

from las.kernel import InvalidGame, equally_likely
from las.participation import export
from las.recruitment import independent_pool, seats, win_chance
from las.source import entry, load
from .validation import biased, brute, contest, replay


def main():
    previous = import_module("trials.08.check")
    games = load("examples/las/maintenance.las")
    game = games["informed6"].game
    profile = previous.strategy(lambda c: int(c == 0), lambda c: int(c == 0))
    interface = export(game)
    with patch("las.participation.explore", side_effect=AssertionError("source replay")):
        informed = interface.against(profile)
        interface.against(equally_likely)
    replay(game, profile, informed)
    for offer in informed.offers:
        brute(game, offer, profile)
        cost = previous.seen(offer.view, "cost")
        assert offer.advantage("Apply", "Pass") == (3 if not cost else F(-21, 4))

    for name, rate in (("lottery1", F(10, 11)), ("lottery6", F(2, 13))):
        game = games[name].game
        policy = previous.strategy(rate, rate)
        report = export(game).against(policy)
        assert all(o.advantage("Apply", "Pass") == 0 for o in report.offers)
        replay(game, policy, report)

    queue = games["queue6"].game
    profile = previous.strategy(1, 0)
    report = export(queue).against(profile, at="move")
    assert report.offers[1].probability == 0 and report.offers[1].values is None
    for offer in report.offers:
        brute(queue, offer, profile)
    try:
        report.offers[1].advantage("Take", "Pass")
    except InvalidGame:
        pass
    else:
        raise AssertionError("unreached invitation priced")
    print("Trial 08 conditional values, mixed equilibria, and off-path queue passed.")

    # A later invitation can depend on a player's own earlier choices.
    turns = entry("examples/las/take.las").game
    report = export(turns).against(biased, at="move")
    replay(turns, biased, report)
    for offer in report.offers:
        brute(turns, offer, biased)
    market = entry("examples/las/market.las").game
    for offer in export(market).against(at="buy").offers:
        assert offer.values == {"Buy": 0, "Pass": 0}
        brute(market, offer, equally_likely)
    print("Repeated decisions and hidden market quality passed exhaustive plan checks.")
    assert contest(market, "Seller", options=(0, 1)) == 132
    assert contest(market, "Buyer", players=("X", "Y", "Z")) == 97
    print("Two candidates with private alternatives and three with a common alternative passed.")

    auction = entry("examples/las/auction.las").game
    seat = seats(export(auction))["A"]
    assert seat.value == F(2, 3)
    for rivals, delta in [({1: 1}, F(-1, 24)), ({0: F(1, 2), 2: F(1, 2)}, F(5, 72))]:
        assert sum(n * w for n, w in rivals.items()) == 1
        assert seat.advantage(cost=F(3, 8), outside=0, chance=win_chance(rivals)) == delta
    print("Same mean of one rival. Apply minus pass changes from -1/24 to 5/72.")
    assert independent_pool(1000, 1) == F(1, 1000)
    assert independent_pool(1, 0) == 1
    print("Large pool priced without expanding the contest.")


if __name__ == "__main__":
    main()
