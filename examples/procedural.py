"""Sequential statements, conditional settlement and returned values."""

from examples.common import A, B, BID, BIT, BUYER, CLAIM, COIN, LOT, SALE, SELLER, QUOTA_TURNS, Examples, quota_menu
from las.forms import procedure
from las.kernel import Request, Reward, Round, Show, Transfer, one, uniform_draw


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
        yield Transfer(COIN, BUYER, SELLER, 1)
        yield Transfer(LOT, SELLER, BUYER, 1)
    return quality, claim, answer


def auction():
    va = yield uniform_draw("valueA", (1, 2))
    yield Show((A,), "value", va)
    vb = yield uniform_draw("valueB", (1, 2))
    yield Show((B,), "value", vb)
    a, b = yield Round((Request(A, "bid", BID), Request(B, "bid", BID)))
    winner, price = (A, b) if a >= b else (B, a)
    yield Transfer(COIN, winner, SELLER, price)
    yield Transfer(LOT, SELLER, winner, 1)
    yield Show((A, B, SELLER), "sold", (winner, price))
    return va, vb, winner, price



def quota():
    left = 1
    for player in QUOTA_TURNS:
        amount, = yield one(player, "take", quota_menu(left))
        left -= amount
        yield Show((A, B), "take", (player, amount))
        yield Reward(player, "points", amount)
    return left


EXAMPLES = Examples(*(lambda *args, body=body: procedure(body, *args)
                      for body in (odds, market, auction, quota)))
