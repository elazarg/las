"""Effect expressions with typed-result binding and continuation composition."""

from examples.common import A, B, BID, BIT, BUYER, CLAIM, COIN, LOT, SALE, SELLER, QUOTA_TURNS, Examples, quota_menu, points
from las.forms import Expression
from las.kernel import Reward, Request, Round, Show, Transfer, one, uniform_draw


effect = Expression.effect
value = Expression.value


def odds(even, odd):
    def resolve(bits):
        positive, negative = points(even, odd, *bits)
        return (effect(Show((even, odd), "bits", bits))
                .then(lambda: effect(positive))
                .then(lambda: effect(negative))
                .then(lambda: value(bits)))

    return effect(Round((Request(even, "bit", BIT), Request(odd, "bit", BIT)))).let(resolve).program


def market():
    def settle(quality, claim, answer):
        settlement = value(None)
        if answer == "Buy":
            settlement = effect(Transfer(COIN, BUYER, SELLER, 1)).then(
                lambda: effect(Transfer(LOT, SELLER, BUYER, 1)))
        return settlement.then(lambda: value((quality, claim, answer)))

    def informed(quality):
        return effect(Show((SELLER,), "quality", quality)).then(
            lambda: effect(one(SELLER, "claim", CLAIM)).let(
                lambda claim: effect(Show((BUYER,), "claim", claim[0])).then(
                    lambda: effect(one(BUYER, "buy", SALE)).let(
                        lambda answer: settle(quality, claim[0], answer[0])))))

    return effect(uniform_draw("quality", CLAIM.values)).let(informed).program


def auction():
    def deal(player):
        return effect(uniform_draw("value" + player, (1, 2))).let(
            lambda v: effect(Show((player,), "value", v)).then(lambda: value(v)))

    def settle(va, vb, bids):
        a, b = bids
        winner, price = (A, b) if a >= b else (B, a)
        return (effect(Transfer(COIN, winner, SELLER, price))
                .then(lambda: effect(Transfer(LOT, SELLER, winner, 1)))
                .then(lambda: effect(Show((A, B, SELLER), "sold", (winner, price))))
                .then(lambda: value((va, vb, winner, price))))

    offer = Round((Request(A, "bid", BID), Request(B, "bid", BID)))
    return deal(A).let(lambda va: deal(B).let(
        lambda vb: effect(offer).let(lambda bids: settle(va, vb, bids)))).program



def quota():
    def period(turns, left):
        if not turns:
            return value(left)
        player, *rest = turns
        return effect(one(player, "take", quota_menu(left))).let(
            lambda reply: effect(Show((A, B), "take", (player, reply[0])))
            .then(lambda: effect(Reward(player, "points", reply[0])))
            .then(lambda: period(rest, left - reply[0])))

    return period(QUOTA_TURNS, 1).program


EXAMPLES = Examples(odds, market, auction, quota)
