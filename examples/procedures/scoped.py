"""Lexical blocks set the default audience for draws and announcements."""

from examples.common import A, B, BID, BIT, BUYER, CLAIM, COIN, LOT, QUOTA_TURNS, SALE, SELLER, Examples, quota_menu
from las.kernel import Request, Reward, Round, Transfer, one
from las.procedural import Audience, build


def odds(even, odd):
    audience = Audience((even, odd))
    e, o = yield Round((Request(even, "bit", BIT), Request(odd, "bit", BIT)))
    yield audience.show("bits", (e, o))
    point = 1 if e == o else -1
    yield Reward(even, "points", point)
    yield Reward(odd, "points", -point)
    return e, o


def market():
    audience = Audience((SELLER, BUYER))
    with audience.to(SELLER):
        quality = yield from audience.draw("quality", CLAIM.values)
    claim, = yield one(SELLER, "claim", CLAIM)
    with audience.to(BUYER):
        yield audience.show("claim", claim)
    answer, = yield one(BUYER, "buy", SALE)
    if answer == "Buy":
        yield Transfer(COIN, BUYER, SELLER, 1)
        yield Transfer(LOT, SELLER, BUYER, 1)
    return quality, claim, answer


def auction():
    audience = Audience((A, B, SELLER))
    with audience.to(A):
        va = yield from audience.draw("valueA", (1, 2), as_="value")
    with audience.to(B):
        vb = yield from audience.draw("valueB", (1, 2), as_="value")
    a, b = yield Round((Request(A, "bid", BID), Request(B, "bid", BID)))
    winner, price = (A, b) if a >= b else (B, a)
    yield Transfer(COIN, winner, SELLER, price)
    yield Transfer(LOT, SELLER, winner, 1)
    yield audience.show("sold", (winner, price))
    return va, vb, winner, price


def quota():
    audience = Audience((A, B))
    left = 1
    for player in QUOTA_TURNS:
        taken, = yield one(player, "take", quota_menu(left))
        left -= taken
        yield audience.show("take", (player, taken))
        yield Reward(player, "points", taken)
    return left


EXAMPLES = Examples(build(odds), build(market), build(auction), build(quota))
