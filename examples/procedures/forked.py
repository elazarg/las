"""Subgame calls and isolated forks retain procedural control within each branch."""

from examples.common import A, B, BID, BIT, BUYER, CLAIM, COIN, LOT, QUOTA_TURNS, SALE, SELLER, Examples, quota_menu
from las.kernel import Request, Reward, Round, Show, Transfer, one, uniform_draw
from las.procedural import Task, build, join


def deal(player, label, values, public_name):
    value = yield uniform_draw(label, values)
    yield Show((player,), public_name, value)
    return value


def odds(even, odd):
    e, o = yield Round((Request(even, "bit", BIT), Request(odd, "bit", BIT)))
    yield Show((even, odd), "bits", (e, o))
    point = 1 if e == o else -1
    yield Reward(even, "points", point)
    yield Reward(odd, "points", -point)
    return e, o


def market():
    quality = yield from deal(SELLER, "quality", CLAIM.values, "quality")
    claim, = yield one(SELLER, "claim", CLAIM)
    yield Show((BUYER,), "claim", claim)
    answer, = yield one(BUYER, "buy", SALE)
    if answer == "Buy":
        yield Transfer(COIN, BUYER, SELLER, 1)
        yield Transfer(LOT, SELLER, BUYER, 1)
    return quality, claim, answer


def auction():
    va, vb = yield join(
        Task((A,), (), deal, (A, "valueA", (1, 2), "value")),
        Task((B,), (), deal, (B, "valueB", (1, 2), "value")),
    )
    a, b = yield Round((Request(A, "bid", BID), Request(B, "bid", BID)))
    winner, price = (A, b) if a >= b else (B, a)
    yield Transfer(COIN, winner, SELLER, price)
    yield Transfer(LOT, SELLER, winner, 1)
    yield Show((A, B, SELLER), "sold", (winner, price))
    return va, vb, winner, price


def quota():
    left = 1
    for player in QUOTA_TURNS:
        taken, = yield one(player, "take", quota_menu(left))
        left -= taken
        yield Show((A, B), "take", (player, taken))
        yield Reward(player, "points", taken)
    return left


def tournament(west, east):
    west_bits, east_bits = yield join(Task(west, (), odds, west), Task(east, (), odds, east))
    return west_bits, east_bits


EXAMPLES = Examples(build(odds), build(market), build(auction), build(quota), build(tournament))
