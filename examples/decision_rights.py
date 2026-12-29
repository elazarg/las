"""Library examples using the same decision right for a sale and an inspection."""

from examples.common import A, B, BIT, BUYER, LOT, SELLER
from examples.procedures.resources import CARD, DECK, ESCROW, exchange, peek
from las.kernel import Domain, InvalidGame, Request, Round, Settlement, Show, Transfer, one, uniform_draw
from las.rights import grant


REPLY = Domain(str, ("Accept", "Decline", "Wait"))


def offer(price, turns):
    """Reserve a lot now. Each Wait consumes one of the available replies."""
    if type(turns) is not int or turns <= 0:
        raise InvalidGame("offer needs a positive lifetime")
    yield Transfer(LOT, SELLER, ESCROW, 1)
    yield Show((BUYER,), "offer", (price, turns))

    def close(status):
        yield Transfer(LOT, ESCROW, SELLER, 1)
        return status

    def expire(holder):
        return (yield from close("Expired"))

    def reply(holder, answer):
        for _ in range(turns - 1):
            if answer != "Wait":
                break
            answer, = yield one(holder, "reply", REPLY)
        if answer == "Accept":
            # The buyer pays even if an agent answered for the buyer.
            yield Settlement(exchange(BUYER, price, ESCROW))
            return "Accepted"
        if answer == "Decline":
            return (yield from close("Declined"))
        return (yield from expire(holder))

    return (yield from grant(Request(BUYER, "reply", REPLY), resolve=reply, on_expire=expire))


def negotiation():
    price, = yield one(SELLER, "price", Domain(int, (1, 2)))
    pending = yield from offer(price, turns=2)
    status = yield from pending.exercise()
    yield Show((SELLER, BUYER), "closed", status)
    return status, price


def inspection_right(card):
    """The inspection token and the right to see the card follow the holder."""
    def transfer(old, new):
        yield peek.give(old, new)

    def expire(holder):
        yield peek.expire(holder)
        return "Skip"

    def inspect(holder, action):
        yield Show((A, B), "inspection", action)
        if action == "Skip":
            return (yield from expire(holder))
        yield Transfer(CARD, DECK, holder, 1)
        yield from peek.reveal(holder, card)
        yield Transfer(CARD, holder, DECK, 1)
        return action

    request = Request(A, "inspection", Domain(str, ("Peek", "Skip")))
    return (yield from grant(request, resolve=inspect, on_expire=expire, on_delegate=transfer))


def inspection():
    card = yield uniform_draw("card", BIT.values)
    right = yield from inspection_right(card)
    holder, = yield one(A, "holder", Domain(str, (A, B)))
    if holder == B:
        right = yield from right.delegate(B)
    yield Show((A, B), "holder", holder)
    action = yield from right.exercise()
    guesses = yield Round((Request(A, "guess", BIT), Request(B, "guess", BIT)))
    return holder, action, card, guesses
