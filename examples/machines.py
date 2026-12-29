"""Explicit states and typed transitions."""

from examples.common import A, B, BID, BIT, BUYER, CLAIM, COIN, LOT, SALE, SELLER, QUOTA_TURNS, Examples, quota_menu, points
from las.forms import Transition, machine
from las.kernel import Reward, Done, Request, Round, Show, Transfer, one, uniform_draw


def next_phase(effect, phase, data):
    return Transition(effect, lambda _: (phase, data))


def odds(even, odd):
    return machine(("decide", None), {
        "decide": lambda _: Transition(
            Round((Request(even, "bit", BIT), Request(odd, "bit", BIT))),
            lambda bits: ("reveal", bits)),
        "reveal": lambda bits: next_phase(Show((even, odd), "bits", bits), "even scores", bits),
        "even scores": lambda bits: next_phase(points(even, odd, *bits)[0], "odd scores", bits),
        "odd scores": lambda bits: Transition(points(even, odd, *bits)[1], lambda _: Done(bits)),
    })


def market():
    def bought(history, answer):
        result = (*history, answer[0])
        return ("charge", result) if answer[0] == "Buy" else Done(result)

    return machine(("draw", None), {
        "draw": lambda _: Transition(uniform_draw("quality", CLAIM.values), lambda q: ("deal", q)),
        "deal": lambda q: next_phase(Show((SELLER,), "quality", q), "quote", q),
        "quote": lambda q: Transition(one(SELLER, "claim", CLAIM), lambda c: ("notify", (q, c[0]))),
        "notify": lambda qc: next_phase(Show((BUYER,), "claim", qc[1]), "offer", qc),
        "offer": lambda qc: Transition(one(BUYER, "buy", SALE), lambda answer: bought(qc, answer)),
        "charge": lambda results: next_phase(Transfer(COIN, BUYER, SELLER, 1), "deliver", results),
        "deliver": lambda results: Transition(Transfer(LOT, SELLER, BUYER, 1), lambda _: Done(results)),
    })


def auction():
    def won(values, bids):
        a, b = bids
        return ("pay", (*values, A if a >= b else B, min(bids)))

    return machine(("draw A", None), {
        "draw A": lambda _: Transition(uniform_draw("valueA", (1, 2)), lambda a: ("tell A", a)),
        "tell A": lambda a: next_phase(Show((A,), "value", a), "draw B", a),
        "draw B": lambda a: Transition(uniform_draw("valueB", (1, 2)), lambda b: ("tell B", (a, b))),
        "tell B": lambda ab: next_phase(Show((B,), "value", ab[1]), "bid", ab),
        "bid": lambda ab: Transition(Round((Request(A, "bid", BID), Request(B, "bid", BID))),
                                      lambda bids: won(ab, bids)),
        "pay": lambda sale: next_phase(Transfer(COIN, sale[2], SELLER, sale[3]), "allocate", sale),
        "allocate": lambda sale: next_phase(Transfer(LOT, SELLER, sale[2], 1), "result", sale),
        "result": lambda sale: Transition(Show((A, B, SELLER), "sold", sale[2:]), lambda _: Done(sale)),
    })



def quota():
    def turn(data):
        index, left = data
        player = QUOTA_TURNS[index]
        return Transition(one(player, "take", quota_menu(left)),
                          lambda reply: ("publish", (index, left, player, reply[0])))

    def score(data):
        index, left, player, taken = data
        remaining = left - taken
        following = Done(remaining) if index + 1 == len(QUOTA_TURNS) else ("turn", (index + 1, remaining))
        return Transition(Reward(player, "points", taken), lambda _: following)

    return machine(("turn", (0, 1)), {
        "turn": turn,
        "publish": lambda d: next_phase(Show((A, B), "take", (d[2], d[3])), "score", d),
        "score": score,
    })


EXAMPLES = Examples(odds, market, auction, quota)
