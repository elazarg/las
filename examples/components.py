"""Reusable components have explicit input and output values."""

from examples.common import A, B, BID, BIT, BUYER, CLAIM, COIN, LOT, SALE, SELLER, QUOTA_TURNS, Examples, quota_menu, points
from las.forms import Component
from las.kernel import Reward, Done, Request, Round, Show, Transfer, bind, one, perform, uniform_draw


def retain(effect):
    """Run an effect on a component's input and forward the input."""
    return Component(lambda data: bind(perform(effect(data)), lambda _: Done(data)))


def append(operation):
    """Append a new piece of data to the component record."""
    return Component(lambda data: bind(perform(operation(data)), lambda value: Done((*data, value))))


def odds_component(even, odd):
    return (Component.operation(lambda _: Round((Request(even, "bit", BIT), Request(odd, "bit", BIT))))
            .then(retain(lambda bits: Show((even, odd), "bits", bits)))
            .then(retain(lambda bits: points(even, odd, *bits)[0]))
            .then(retain(lambda bits: points(even, odd, *bits)[1])))


def market():
    def settle(fields):
        quality, (claim,), (answer,) = fields
        result = Done((quality, claim, answer))
        if answer == "Buy":
            return bind(perform(Transfer(COIN, BUYER, SELLER, 1)), lambda _: bind(
                perform(Transfer(LOT, SELLER, BUYER, 1)), lambda _: result))
        return result

    pipeline = (append(lambda _: uniform_draw("quality", CLAIM.values))
                .then(retain(lambda fields: Show((SELLER,), "quality", fields[0])))
                .then(append(lambda _: one(SELLER, "claim", CLAIM)))
                .then(retain(lambda fields: Show((BUYER,), "claim", fields[1][0])))
                .then(append(lambda _: one(BUYER, "buy", SALE)))
                .then(Component(settle)))
    return pipeline(())


def deal(player):
    return append(lambda _: uniform_draw("value" + player, (1, 2))).then(
        retain(lambda fields: Show((player,), "value", fields[-1])))


def settlement():
    return (retain(lambda fields: Transfer(COIN, fields[2], SELLER, fields[3]))
            .then(retain(lambda fields: Transfer(LOT, SELLER, fields[2], 1)))
            .then(retain(lambda fields: Show((A, B, SELLER), "sold", fields[2:]))))


def auction():
    def price(fields):
        va, vb, (a, b) = fields
        return va, vb, A if a >= b else B, min(a, b)

    pipeline = (deal(A).then(deal(B))
                .then(append(lambda _: Round((Request(A, "bid", BID), Request(B, "bid", BID)))))
                .then(Component.function(price))
                .then(settlement()))
    return pipeline(())


def tournament():
    west, east = ("WestEven", "WestOdd"), ("EastEven", "EastOdd")
    return Component.parallel((west, (), odds_component(*west)),
                              (east, (), odds_component(*east)))(None)



def quota():
    def taking_turn(player):
        return (Component.function(lambda left: (left,))
                .then(append(lambda f: one(player, "take", quota_menu(f[0]))))
                .then(retain(lambda f: Show((A, B), "take", (player, f[1][0]))))
                .then(retain(lambda f: Reward(player, "points", f[1][0])))
                .then(Component.function(lambda f: f[0] - f[1][0])))

    pipeline = Component.function(lambda left: left)
    for player in QUOTA_TURNS:
        pipeline = pipeline.then(taking_turn(player))
    return pipeline(1)


EXAMPLES = Examples(lambda e, o: odds_component(e, o)(None), market, auction, quota)
