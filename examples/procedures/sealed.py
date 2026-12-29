"""Collect first, then explicitly open the tuple or resolve it at the referee."""

from examples.common import A, B, BID, BIT, BUYER, CLAIM, COIN, LOT, QUOTA_TURNS, SALE, SELLER, Examples, quota_menu
from las.kernel import Request, Reward, Show, Transfer, uniform_draw
from las.procedural import build, seal


def odds(even, odd):
    envelopes = yield from seal(Request(even, "bit", BIT), Request(odd, "bit", BIT))
    yield envelopes.open((even, odd), "bits")
    point = envelopes.resolve(lambda e, o: 1 if e == o else -1)
    yield Reward(even, "points", point)
    yield Reward(odd, "points", -point)
    return envelopes.resolve(lambda *bits: bits)


def market():
    quality = yield uniform_draw("quality", CLAIM.values)
    yield Show((SELLER,), "quality", quality)
    claim = yield from seal(Request(SELLER, "claim", CLAIM))
    yield Show((BUYER,), "claim", claim.resolve(str))
    envelope = yield from seal(Request(BUYER, "buy", SALE))
    answer = envelope.resolve(str)
    if answer == "Buy":
        yield Transfer(COIN, BUYER, SELLER, 1)
        yield Transfer(LOT, SELLER, BUYER, 1)
    return quality, claim.resolve(str), answer


def auction():
    va = yield uniform_draw("valueA", (1, 2))
    yield Show((A,), "value", va)
    vb = yield uniform_draw("valueB", (1, 2))
    yield Show((B,), "value", vb)
    bids = yield from seal(Request(A, "bid", BID), Request(B, "bid", BID))
    winner, price = bids.resolve(lambda a, b: (A, b) if a >= b else (B, a))
    yield Transfer(COIN, winner, SELLER, price)
    yield Transfer(LOT, SELLER, winner, 1)
    yield Show((A, B, SELLER), "sold", (winner, price))
    return va, vb, winner, price


def quota():
    left = 1
    for player in QUOTA_TURNS:
        envelope = yield from seal(Request(player, "take", quota_menu(left)))
        taken = envelope.resolve(int)
        yield Show((A, B), "take", (player, taken))
        yield Reward(player, "points", taken)
        left -= taken
    return left


EXAMPLES = Examples(build(odds), build(market), build(auction), build(quota))
