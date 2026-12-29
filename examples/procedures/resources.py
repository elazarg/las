"""Ordinary procedures with finite resource contracts and reusable exit receipts."""

from dataclasses import dataclass, replace

from examples.common import (A, B, BID, BIT, BUYER, CLAIM, COIN, LOT, QUOTA_TURNS,
                             SALE, SELLER, Examples, quota_menu)
from las.kernel import (Domain, Game, InvalidGame, Request, Reward, Round, Settlement,
                        Show, Transfer, one, uniform_draw)
from las.procedural import build
from las.resources import DisclosureRight, at_most, exact, review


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
        yield Settlement(exchange(BUYER, 1))
    return quality, claim, answer


def exchange(buyer, price, source=SELLER):
    return Transfer(COIN, buyer, SELLER, price), Transfer(LOT, source, buyer, 1)


def sold(buyer, price):
    return {(COIN, buyer): -price, (COIN, SELLER): price,
            (LOT, SELLER): -1, (LOT, buyer): 1}


def auction(publish_price=True):
    va = yield uniform_draw("valueA", (1, 2))
    yield Show((A,), "value", va)
    vb = yield uniform_draw("valueB", (1, 2))
    yield Show((B,), "value", vb)
    a, b = yield Round((Request(A, "bid", BID), Request(B, "bid", BID)))
    winner, price = (A, b) if a >= b else (B, a)
    yield Settlement(exchange(winner, price))
    yield Show((A, B, SELLER), "sold", (winner, price) if publish_price else winner)
    return va, vb, winner, price


def quota():
    left = 1
    for player in QUOTA_TURNS:
        amount, = yield one(player, "take", quota_menu(left))
        left -= amount
        yield Show((A, B), "take", (player, amount))
        yield Reward(player, "points", amount)
    return left


EXAMPLES = Examples(build(odds), build(market), build(auction), build(quota))


def losing_bid(outcome):
    winner = outcome.result[2]
    return next(event[3] for event in outcome.trace
                if event[1:3] == ("answer", "bid") and event[0] != winner)


def auction_review(publish_price=True):
    game = EXAMPLES.game("auction")
    if not publish_price:
        game = replace(game, program=build(auction)(False))
    return review(
        game, classify=lambda result: result[2:],
        limits={"rounds": exact(1), "draws": exact(2)},
        requires={(COIN, A): 2, (COIN, B): 2, (LOT, SELLER): 1},
        changes=lambda sale: sold(*sale),
        facts={"winner": lambda o: o.result[2], "losing bid": losing_bid},
        knows={"winner": game.players, "losing bid": game.players if publish_price else ()},
    )


def upgrade_review(publish_price=True):
    sale = auction_review(publish_price)

    def upgrade(result, receipt):
        winner = result[2]
        remaining = sale.game.funds[COIN, winner] + receipt.delta(COIN, winner)
        extra, = yield one(winner, "upgrade", quota_menu(remaining))
        yield Transfer(COIN, winner, SELLER, extra)
        return *result, extra

    def utility(outcome):
        va, vb, winner, price, extra = outcome.result
        # The first upgrade adds two units of value. Further spending buys no bonus.
        bonus = 2 * (extra > 0)
        return tuple((v + bonus - price - extra) if p == winner else 0
                     for p, v in ((A, va), (B, vb))) + (price + extra,)

    game = replace(sale.game, program=sale.then(build(upgrade)), utility=utility)
    return review(game, classify=lambda r: (r[2], r[3] + r[4]),
                  limits={"rounds": exact(2)}, requires=sale.game.funds,
                  changes=lambda total: sold(*total))


INSPECT, CARD = "Inspection", "Card"
DECK = "Deck"
peek = DisclosureRight(INSPECT, "card")


def inspection():
    card = yield uniform_draw("card", BIT.values)
    holder, = yield one(A, "holder", Domain(str, (A, B)))
    if holder == B:
        yield peek.give(A, B)
    yield Show((A, B), "holder", holder)
    action, = yield one(holder, "inspection", Domain(str, ("Peek", "Skip")))
    yield Show((A, B), "inspection", action)
    if action == "Peek":
        yield Transfer(CARD, DECK, holder, 1)
        yield from peek.reveal(holder, card)
        yield Transfer(CARD, holder, DECK, 1)
    else:
        yield peek.expire(holder)
    guesses = yield Round((Request(A, "guess", BIT), Request(B, "guess", BIT)))
    return holder, action, card, guesses


def inspection_review():
    def utility(outcome):
        holder, action, card, guesses = outcome.result
        return tuple(3 * (guess == card) - int(p == holder and action == "Peek")
                     for p, guess in zip((A, B), guesses, strict=True))

    funds = {(INSPECT, A): 1, (INSPECT, B): 0, (INSPECT, peek.used): 0,
             (INSPECT, peek.expired): 0, (CARD, DECK): 1}
    game = Game((A, B), funds, build(inspection)(), utility)
    return review(
        game, classify=lambda r: r[:2], limits={"rounds": exact(3)},
        requires=game.funds, rights=(peek,),
        changes=lambda exit_: {(INSPECT, A): -1,
                               (INSPECT, peek.used if exit_[1] == "Peek" else peek.expired): 1},
        facts={"card": lambda o: o.result[2]},
        knows=lambda r: {"card": (r[0],)} if r[1] == "Peek" else {},
    )


ESCROW = "Escrow"


@dataclass(frozen=True)
class Offer:
    price: int
    turns: int

    def open(self):
        if self.turns <= 0:
            raise InvalidGame("offer needs a positive lifetime")
        yield Transfer(LOT, SELLER, ESCROW, 1)
        yield Show((BUYER,), "offer", (self.price, self.turns))
        for _ in range(self.turns):
            answer, = yield one(BUYER, "reply", Domain(str, ("Accept", "Decline", "Wait")))
            if answer == "Accept":
                yield Settlement(exchange(BUYER, self.price, ESCROW))
                return "Accepted"
            if answer == "Decline":
                break
        yield Transfer(LOT, ESCROW, SELLER, 1)
        return "Declined" if answer == "Decline" else "Expired"


def negotiation():
    price, = yield one(SELLER, "price", Domain(int, (1, 2)))
    status = yield from Offer(price, turns=2).open()
    yield Show((SELLER, BUYER), "closed", status)
    return status, price


def offer_review():
    def utility(outcome):
        status, price = outcome.result
        return (price, 3 - price) if status == "Accepted" else (0, 0)

    game = Game((SELLER, BUYER), {(LOT, SELLER): 1, (COIN, BUYER): 2, (LOT, ESCROW): 0},
                build(negotiation)(), utility)
    return review(game, classify=lambda result: result, requires=game.funds,
                  limits={"rounds": at_most(3), "decisions Buyer": at_most(2)},
                  changes=lambda r: sold(BUYER, r[1]) if r[0] == "Accepted" else {},
                  facts={"status": lambda o: o.result[0]}, knows={"status": game.players})


EXPERIMENTS = {"upgrade": upgrade_review, "inspection": inspection_review, "offer": offer_review}


def inspect(name):
    if name in EXPERIMENTS:
        return EXPERIMENTS[name]()
    if name == "auction":
        return auction_review()
    game = EXAMPLES.game(name)
    if name == "market":
        return review(game, classify=lambda r: r[2], limits={"rounds": exact(2)},
                      changes=lambda answer: sold(BUYER, 1) if answer == "Buy" else {},
                      facts={"quality": lambda o: o.result[0], "claim": lambda o: o.result[1]},
                      knows={"claim": game.players})
    if name == "quota":
        return review(game, classify=lambda left: left, limits={"rounds": exact(3)},
                      facts={"remaining quota": lambda o: o.result}, knows={"remaining quota": game.players})
    return review(game, limits={"rounds": exact(2 if name == "parallel" else 1)}, requires={})
