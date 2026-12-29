"""A single conversation specifies moves and information crossing endpoints."""

from examples.common import A, B, BID, BIT, BUYER, CLAIM, COIN, LOT, SALE, SELLER, QUOTA_TURNS, Examples, quota_menu, points
from las.forms import Party, at_referee, gather
from las.kernel import Reward, Done, Show, Transfer, bind, perform, uniform_draw


REF = Party("Referee")
SELLER_END = Party(SELLER)
BUYER_END = Party(BUYER)


def deal(player, label, values):
    return bind(at_referee(uniform_draw(label, values)), lambda located: bind(
        perform(player.learns("quality" if label == "quality" else "value", located)),
        lambda _: Done(located)))


def odds(even, odd):
    left, right = Party(even), Party(odd)

    def score(locations):
        bits = tuple(v.at(REF) for v in locations)
        first, second = points(even, odd, *bits)
        return bind(perform(Show((even, odd), "bits", bits)), lambda _: bind(
            perform(first), lambda _: bind(perform(second), lambda _: Done(bits))))

    return bind(gather(left.sends("bit", BIT), right.sends("bit", BIT)), score)


def market():
    def report(quality):
        return bind(gather(SELLER_END.sends("claim", CLAIM)),
                    lambda report: bind(perform(BUYER_END.learns("claim", report[0])),
                        lambda _: bind(gather(BUYER_END.sends("buy", SALE)),
                                       lambda option: settle(quality, report[0], option[0]))))

    def settle(quality, claim, answer):
        result = Done((quality.at(REF), claim.at(REF), answer.at(BUYER_END)))
        if answer.at(REF) == "Buy":
            return bind(perform(Transfer(COIN, BUYER, SELLER, 1)), lambda _: bind(
                perform(Transfer(LOT, SELLER, BUYER, 1)), lambda _: result))
        return result

    return bind(deal(SELLER_END, "quality", CLAIM.values), report)


def auction():
    def sell(va, vb, located_bids):
        a, b = (bid.at(REF) for bid in located_bids)
        winner, price = (A, b) if a >= b else (B, a)
        return bind(perform(Transfer(COIN, winner, SELLER, price)), lambda _: bind(
            perform(Transfer(LOT, SELLER, winner, 1)), lambda _: bind(
                perform(Show((A, B, SELLER), "sold", (winner, price))),
                lambda _: Done((va.at(REF), vb.at(REF), winner, price)))))

    left, right = Party(A), Party(B)
    return bind(deal(left, "valueA", (1, 2)), lambda va: bind(
        deal(right, "valueB", (1, 2)), lambda vb: bind(
            gather(left.sends("bid", BID), right.sends("bid", BID)),
            lambda bids: sell(va, vb, bids))))



def quota():
    def turn(index, left):
        if index == len(QUOTA_TURNS):
            return Done(left)
        actor = Party(QUOTA_TURNS[index])

        def publish(locations):
            taken = locations[0].at(actor)
            return bind(perform(Show((A, B), "take", (actor.name, taken))), lambda _: bind(
                perform(Reward(actor.name, "points", taken)), lambda _: turn(index + 1, left - taken)))

        return bind(gather(actor.sends("take", quota_menu(left))), publish)

    return turn(0, 1)


EXAMPLES = Examples(odds, market, auction, quota)
