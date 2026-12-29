"""Check the routing counterexample and the lottery comparator before selection."""

from importlib import import_module
from pathlib import Path

from las.commitments import commit, commit_and_open
from las.kernel import Domain, Game, InvalidGame, Request, explore, law
from las.procedural import build
from las.protocols import pot_game
from .oracle import compare


routing = import_module("trials.02.routing")
lottery = import_module("trials.02.lottery")
old = Path(__file__).resolve().parents[1] / "02"


def route():
    return (yield from commit_and_open(
        *(Request(p, "use shared route", routing.USE_SHARED) for p in routing.roles),
        open_in=routing.roles, audience=routing.roles))


def settle(result):
    return routing.distribute((result[routing.S1], result[routing.S2]))


deposits = dict.fromkeys(routing.roles, routing.STAKE)


def forgive(result):
    return deposits if result.declined else settle(result)


def routing_test():
    original = pot_game(deposits, route, settle, asset="wei")
    assert compare(original, old / "CongestionRouting.efg", routing.roles) == (25, 20)
    revised = pot_game(deposits, route, forgive, asset="wei")
    assert sum(law(revised).values()) == 1
    results = set()
    for (o, net, _), (changed, new_net, _) in zip(explore(original), explore(revised), strict=True):
        assert o.views == changed.views and o.result == changed.result
        results.add(o.result)
        declined = {e[0] for e in o.trace if e[1:2] == ("answer",)
                    and e[2].startswith("commit ") and e[3].value is None}
        assert o.result.declined == declined
        assert o.result.withheld == {p for p, x in o.result.items() if x is None} - declined
        assert new_net == ((0, 0) if declined else net)
    assert len(results) == 16


def lottery_test():
    def tickets():
        return (yield from commit_and_open(
            *(Request(p, "ticket", lottery.TICKETS) for p in lottery.roles),
            open_in=lottery.roles, audience=lottery.roles))

    def award(opened):
        return lottery.distribute(tuple(opened[p] for p in lottery.roles))

    game = pot_game(dict.fromkeys(lottery.roles, 12), tickets, award, asset="wei")
    reference = old / "ThreeWayLotteryBuggy.efg"
    assert compare(game, reference, lottery.roles) == (343, 159)
    try:
        compare(lottery.game(order=lottery.roles[::-1]), reference, lottery.roles)
    except KeyError:
        pass
    else:
        raise AssertionError("reordered sequential openings passed")


def misuse():
    def bad(cancel):
        pending = yield from commit(Request("A", "vote", Domain(bool, (True, False))), audience=("A",))
        if cancel:
            pending.cancel()
        else:
            yield from pending.open_in(("A",))
        yield from pending.open_in(("A",))

    for cancel in (True, False):
        try:
            explore(Game(("A",), {}, build(bad)(cancel), lambda o: (0,)))
        except InvalidGame as error:
            assert "already resolved" in str(error)
        else:
            raise AssertionError("reused a consumed handle")


if __name__ == "__main__":
    routing_test()
    lottery_test()
    misuse()
    print("Routing refunds, public results, lottery ordering and duplicate resolution passed.")
