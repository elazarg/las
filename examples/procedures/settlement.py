"""Referee procedures assemble atomic, asset-checked settlements."""

from examples.common import A, B, BID, BIT, BUYER, CLAIM, COIN, LOT, QUOTA_TURNS, SALE, SELLER, Examples, quota_menu
from las.kernel import Request, Reward, Round, Show, one, uniform_draw
from las.procedural import Asset, Payments, build


coin = Asset(COIN)
lot = Asset(LOT, unique=True)


def odds(even, odd):
    e, o = yield Round((Request(even, "bit", BIT), Request(odd, "bit", BIT)))
    yield Show((even, odd), "bits", (e, o))
    point = 1 if e == o else -1
    yield Reward(even, "points", point)
    yield Reward(odd, "points", -point)
    return e, o


def market():
    quality = yield uniform_draw("quality", CLAIM.values)
    yield Show((SELLER,), "quality", quality)
    claim, = yield one(SELLER, "claim", CLAIM)
    yield Show((BUYER,), "claim", claim)
    answer, = yield one(BUYER, "buy", SALE)
    if answer == "Buy":
        sale = Payments()
        sale.move(coin, BUYER, SELLER)
        sale.move(lot, SELLER, BUYER)
        yield sale.settle()
    return quality, claim, answer


def auction():
    va = yield uniform_draw("valueA", (1, 2))
    yield Show((A,), "value", va)
    vb = yield uniform_draw("valueB", (1, 2))
    yield Show((B,), "value", vb)
    a, b = yield Round((Request(A, "bid", BID), Request(B, "bid", BID)))
    winner, price = (A, b) if a >= b else (B, a)
    sale = Payments()
    sale.move(coin, winner, SELLER, price)
    sale.move(lot, SELLER, winner)
    yield sale.settle()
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


EXAMPLES = Examples(build(odds), build(market), build(auction), build(quota))
