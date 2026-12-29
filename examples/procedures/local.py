"""An endpoint computes its own menu from its observation history."""

from examples.common import A, B, BID, BIT, BUYER, CLAIM, COIN, LOT, QUOTA_TURNS, SALE, SELLER, Examples, quota_menu
from las.kernel import Reward, Round, Show, Transfer, uniform_draw
from las.procedural import Player, build


def odds(even, odd):
    e, o = yield Round((Player(even).request("bit", lambda _: BIT),
                        Player(odd).request("bit", lambda _: BIT)))
    yield Show((even, odd), "bits", (e, o))
    point = 1 if e == o else -1
    yield Reward(even, "points", point)
    yield Reward(odd, "points", -point)
    return e, o


def market():
    seller, buyer = Player(SELLER), Player(BUYER)
    quality = yield uniform_draw("quality", CLAIM.values)
    yield seller.sees("quality", quality)
    claim = yield from seller.choose("claim", lambda _: CLAIM)
    yield buyer.sees("claim", claim)
    answer = yield from buyer.choose("buy", lambda _: SALE)
    if answer == "Buy":
        yield Transfer(COIN, BUYER, SELLER, 1)
        yield Transfer(LOT, SELLER, BUYER, 1)
    return quality, claim, answer


def auction():
    buyer_a, buyer_b = Player(A), Player(B)
    va = yield uniform_draw("valueA", (1, 2))
    yield buyer_a.sees("value", va)
    vb = yield uniform_draw("valueB", (1, 2))
    yield buyer_b.sees("value", vb)
    a, b = yield Round((buyer_a.request("bid", lambda _: BID),
                        buyer_b.request("bid", lambda _: BID)))
    winner, price = (A, b) if a >= b else (B, a)
    yield Transfer(COIN, winner, SELLER, price)
    yield Transfer(LOT, SELLER, winner, 1)
    yield Show((A, B, SELLER), "sold", (winner, price))
    return va, vb, winner, price


def quota():
    def remaining_from(view):
        used = sum(value[1] for kind, label, value in view if (kind, label) == ("show", "take"))
        return quota_menu(1 - used)

    left = 1
    for role in QUOTA_TURNS:
        taken = yield from Player(role).choose("take", remaining_from)
        left -= taken
        yield Show((A, B), "take", (role, taken))
        yield Reward(role, "points", taken)
    return left


EXAMPLES = Examples(build(odds), build(market), build(auction), build(quota))
