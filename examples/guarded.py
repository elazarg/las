"""Guards select enabled actions from facts. Phases emerge from accumulated facts."""

from examples.common import A, B, BID, BIT, BUYER, CLAIM, COIN, LOT, SALE, SELLER, QUOTA_TURNS, Examples, quota_menu, points
from las.forms import Rule, rules
from las.kernel import Reward, Done, Request, Round, Show, Transfer, one, uniform_draw


def derive(name, missing, needs, action, record=lambda f, answer: answer, guard=lambda f: True):
    def enabled(facts):
        return missing not in facts and all(k in facts for k in needs) and guard(facts)

    return Rule(name, enabled, action, lambda facts, answer: {missing: record(facts, answer)})


def odds(even, odd):
    def point(f, index):
        return points(even, odd, *f["bits"])[index]

    return rules({}, [
        derive("collect bits", "bits", (), lambda _: Round(
            (Request(even, "bit", BIT), Request(odd, "bit", BIT)))),
        derive("announce", "shown", ("bits",), lambda f: Show((even, odd), "bits", f["bits"])),
        derive("award even", "even scored", ("shown",), lambda f: point(f, 0)),
        derive("award odd", "odd scored", ("even scored",), lambda f: point(f, 1)),
        Rule("finish", lambda f: "odd scored" in f, lambda f: Done(f["bits"])),
    ])


def market():
    def sale(facts):
        return facts["answer"] == "Buy"

    return rules({}, [
        derive("draw", "quality", (), lambda _: uniform_draw("quality", CLAIM.values)),
        derive("inform seller", "informed", ("quality",), lambda f: Show((SELLER,), "quality", f["quality"])),
        derive("ask seller", "claim", ("informed",), lambda _: one(SELLER, "claim", CLAIM), lambda _, a: a[0]),
        derive("inform buyer", "reported", ("claim",), lambda f: Show((BUYER,), "claim", f["claim"])),
        derive("ask buyer", "answer", ("reported",), lambda _: one(BUYER, "buy", SALE), lambda _, a: a[0]),
        derive("collect price", "paid", ("answer",), lambda _: Transfer(COIN, BUYER, SELLER, 1), guard=sale),
        derive("deliver", "shipped", ("paid",), lambda _: Transfer(LOT, SELLER, BUYER, 1)),
        Rule("finish", lambda f: "shipped" in f or f.get("answer") == "Pass",
             lambda f: Done((f["quality"], f["claim"], f["answer"]))),
    ])


def auction():
    def deal(p, after):
        return [
            derive("sample " + p, "value " + p, after, lambda _: uniform_draw("value" + p, (1, 2))),
            derive("tell " + p, "told " + p, ("value " + p,),
                   lambda f: Show((p,), "value", f["value " + p])),
        ]

    def closing(_, bids):
        a, b = bids
        return (A, b) if a >= b else (B, a)

    return rules({}, [
        *deal(A, ()), *deal(B, ("told " + A,)),
        derive("solicit bids", "terms", ("told " + B,), lambda _: Round(
            (Request(A, "bid", BID), Request(B, "bid", BID))), closing),
        derive("pay", "paid", ("terms",), lambda f: Transfer(COIN, f["terms"][0], SELLER, f["terms"][1])),
        derive("allocate", "allocated", ("paid",), lambda f: Transfer(LOT, SELLER, f["terms"][0], 1)),
        derive("notify", "closed", ("allocated",), lambda f: Show((A, B, SELLER), "sold", f["terms"])),
        Rule("finish", lambda f: "closed" in f, lambda f: Done((f["value A"], f["value B"], *f["terms"]))),
    ])



def quota():
    def actor(f):
        return QUOTA_TURNS[f["turn"]]

    return rules({"turn": 0, "left": 1, "phase": "choose"}, [
        Rule("move", lambda f: f["turn"] < len(QUOTA_TURNS) and f["phase"] == "choose",
             lambda f: one(actor(f), "take", quota_menu(f["left"])),
             lambda f, reply: {"phase": "show", "taken": reply[0]}),
        Rule("reveal", lambda f: f["phase"] == "show",
             lambda f: Show((A, B), "take", (actor(f), f["taken"])),
             lambda f, _: {"phase": "score"}),
        Rule("score", lambda f: f["phase"] == "score",
             lambda f: Reward(actor(f), "points", f["taken"]),
             lambda f, _: {"phase": "choose", "left": f["left"] - f["taken"], "turn": f["turn"] + 1}),
        Rule("finish", lambda f: f["turn"] == len(QUOTA_TURNS), lambda f: Done(f["left"])),
    ])


EXAMPLES = Examples(odds, market, auction, quota)
