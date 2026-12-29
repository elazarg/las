"""Player decisions announce by default. Sealed rounds opt out explicitly."""

from examples.common import A, B, BID, BIT, BUYER, CLAIM, COIN, LOT, QUOTA_TURNS, SALE, SELLER, Examples, quota_menu
from las.kernel import Request, Reward, Show, Transfer
from las.procedural import Table, build


def odds(even, odd):
    table = Table((even, odd))
    e, o = yield from table.round("bits", Request(even, "bit", BIT), Request(odd, "bit", BIT))
    point = 1 if e == o else -1
    yield Reward(even, "points", point)
    yield Reward(odd, "points", -point)
    return e, o


def market():
    table = Table((SELLER, BUYER))
    quality = yield from table.deal(SELLER, "quality", CLAIM.values, as_="quality")
    claim = yield from table.ask(SELLER, "claim", CLAIM, to=(BUYER,))
    answer = yield from table.ask(BUYER, "buy", SALE, publish=False)
    if answer == "Buy":
        yield Transfer(COIN, BUYER, SELLER, 1)
        yield Transfer(LOT, SELLER, BUYER, 1)
    return quality, claim, answer


def auction():
    table = Table((A, B, SELLER))
    va = yield from table.deal(A, "valueA", (1, 2), as_="value")
    vb = yield from table.deal(B, "valueB", (1, 2), as_="value")
    a, b = yield from table.round("bids", Request(A, "bid", BID), Request(B, "bid", BID),
                                 publish=False)
    winner, price = (A, b) if a >= b else (B, a)
    yield Transfer(COIN, winner, SELLER, price)
    yield Transfer(LOT, SELLER, winner, 1)
    yield Show(table.players, "sold", (winner, price))
    return va, vb, winner, price


def quota():
    table = Table((A, B))
    left = 1
    for player in QUOTA_TURNS:
        taken = yield from table.ask(player, "take", quota_menu(left), publish=False)
        left -= taken
        yield Show(table.players, "take", (player, taken))
        yield Reward(player, "points", taken)
    return left


EXAMPLES = Examples(build(odds), build(market), build(auction), build(quota))
