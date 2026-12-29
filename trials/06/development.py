"""Check the response algorithm, positive strategic example and a boundary case."""

from fractions import Fraction
from itertools import product

from examples.common import A, B, BUYER, SELLER, BIT
from las.__main__ import example
from las.best_response import best_response, expected
from las.kernel import Domain, Game, InvalidGame, Show, equally_likely, explore, one, uniform_draw
from las.procedural import build
from las.together import Together, local_view
from research.prototype_checks import truthful_buy_high


def brute(game, actor, profile):
    menus = {}

    def record(p, label, menu, view):
        if p == actor:
            menus[view] = menu
        return equally_likely(p, label, menu, view)

    explore(game, record)

    def score(actions):
        strategy = dict(zip(menus, actions, strict=True))

        def candidate(p, label, menu, view):
            return {strategy[view]: 1} if p == actor else profile(p, label, menu, view)

        return expected(game, candidate)[actor]

    return max(score(actions) for actions in product(*menus.values()))


def check_solver():
    for name in ("market", "quota", "auction", "odds"):
        game = example("local", name)
        for player in game.players:
            reply = best_response(game, player)
            assert reply.value == brute(game, player, equally_likely)
            assert expected(game, reply.against(equally_likely))[player] == reply.value

    def delayed_reward():
        choice, = yield one(A, "stop", BIT)
        stop = yield uniform_draw("stop", (0, 1))
        yield Show((A,), "stop", stop)
        if choice or stop:
            return -2
        return -(yield one(A, "loss", BIT))[0]

    game = Game((A,), {}, build(delayed_reward)(), lambda o: (o.result,))
    assert best_response(game, A).value == brute(game, A, equally_likely) == -1


def truthful(player, name, menu, view):
    return {view[0][2]: 1}


def equilibrium():
    # A is the seller in the market and also bids in the auction. B buys and bids.
    auction = example("local", "auction")
    market = example("settlement", "market")
    pair = Together(sale=auction, trade=market, seats={"trade": {SELLER: A, BUYER: B}})
    profile = pair.independent(sale=truthful, trade=truthful_buy_high)
    histories = explore(pair.game)
    assert len(histories) == 288
    payoffs = expected(pair.game, profile)
    assert payoffs == {A: Fraction(3, 4), B: Fraction(3, 4), SELLER: Fraction(5, 4)}
    for game, strategy in ((auction, truthful), (market, truthful_buy_high), (pair.game, profile)):
        for p in game.players:
            response = best_response(game, p, strategy)
            assert response.gain == 0
            assert expected(game, response.against(strategy))[p] == response.value
    print("Auction and market: 288 joint histories. Expected utilities", payoffs)
    print("No profitable unilateral deviation in either component or the combined game.")


def coordination():
    # The policy API really admits correlation between the two simultaneous fields.
    odds = example("local", "odds")
    pair = Together(east=odds, west=odds)

    def same_bit(player, label, menu, view):
        return {a: Fraction(1, 2) for a in menu if a[0][2] == a[1][2]}

    law = explore(pair.game, same_bit)
    assert len(law) == 4 and all(m == Fraction(1, 4) for _, _, m in law)
    assert all(dict(o.result)["east"] == dict(o.result)["west"] for o, _, _ in law)
    assert len(explore(pair.game, pair.independent())) == 16


def local_menus():
    left = example("local", "quota")
    right = example("local", "quota")
    for o, _, _ in explore(Together(left=left, right=right).game):
        for name, original in o.result:
            for p, view in o.views:
                assert local_view(name, view) == dict(original.views)[p]


def hidden_schedule():
    def late():
        delay = yield uniform_draw("delay", (0, 1))
        yield Show((B,), "delay", delay)
        if delay:
            yield one(B, "wait", Domain(int, (0,)))
        return (yield one(A, "bit", BIT))[0]

    def other():
        return (yield one(A, "other", BIT))[0]

    x = Game((A, B), {}, build(late)(), lambda _: (0, 0))
    y = Game((A,), {}, build(other)(), lambda _: (0,))
    explore(x)
    explore(y)
    try:
        explore(Together(x=x, y=y).game)
    except InvalidGame as error:
        assert "different next events" in str(error)
    else:
        raise AssertionError("action grouping disclosed the delay")


if __name__ == "__main__":
    check_solver()
    equilibrium()
    coordination()
    local_menus()
    hidden_schedule()
    print("Enumeration, correlated strategies, local menus and hidden scheduling checks passed.")
