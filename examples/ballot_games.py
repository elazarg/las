"""Two callers of the same ballot. Run with python3 -m examples.ballot_games."""

from examples.ballots import unanimous
from las.kernel import Domain, Game, Show, explore, one
from las.procedural import build
from las.protocols import pot_game
from las.resources import at_most, exact, review


def deal():
    return (yield from unanimous(("A", "B"), "Split 3 to 1?", audience=("A", "B")))


def payout(accepted):
    return {"A": 3, "B": 1} if accepted else {"A": 2, "B": 2}


split = pot_game({"A": 2, "B": 2}, deal, payout)


committee = ("A", "B", "Chair")


def venue():
    agreed = yield from unanimous(("A", "B"), "Meet in Central?", audience=committee)
    if agreed:
        return "Central"
    site, = yield one("Chair", "choose site", Domain(str, ("North", "South")))
    yield Show(committee, "site", site)
    return site


def preferences(outcome):
    return tuple(int(outcome.result == favorite) for favorite in ("North", "South", "Central"))


meeting = Game(committee, {}, build(venue)(), preferences)


if __name__ == "__main__":
    sale = review(split, limits={"rounds": exact(1)}, classify=lambda passed: passed)
    sites = review(meeting, limits={"rounds": at_most(2)},
                   facts={"site": lambda o: o.result}, knows={"site": committee})
    assert sale.histories == 4 and sites.histories == 7
    assert sale.receipts[True].delta("Coin", "A") == 1
    assert sale.receipts[False].delta("Coin", "A") == 0
    for outcome, _, _ in explore(meeting):
        view = dict(outcome.views)["Chair"]
        if outcome.result == "Central":
            assert view == (("show", "unanimous", True),)
        else:
            assert view[:2] == (("show", "unanimous", False),
                                ("answer", "choose site", outcome.result))
    print("Split", *sale.describe(), sep="\n")
    print("Meeting", *sites.describe(), sep="\n")
