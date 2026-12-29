"""Development gates for the transferable decision library."""

from collections import Counter
from dataclasses import replace

from examples.common import A, B, BUYER, COIN, LOT, SELLER
from examples.decision_rights import inspection, negotiation, offer
from examples.procedures.resources import ESCROW, inspection_review, offer_review, peek
from las.handles import managed
from las.kernel import Domain, Game, InvalidGame, Request, Show, bind, explore, law
from las.procedural import build
from las.resources import review
from las.rights import grant


def compare():
    for source, body in ((offer_review(), negotiation), (inspection_review(), inspection)):
        old = source.game
        new = managed(replace(old, program=build(body)()))
        assert Counter(explore(old)) == Counter(explore(new))
        assert law(old) == law(new)
        if body == inspection:
            review(new, rights=(peek,))
        print(f"{body.__name__}: {source.histories} histories match the original, including transfers and views")


def use_agent(pending):
    moved = yield from pending.delegate("Agent")
    return (yield from moved.exercise())


def lapse(pending):
    return (yield from pending.expire())


def sale_test():
    base = offer_review().game
    def sale(finish):
        program = bind(build(offer)(2, 2), build(finish))
        game = Game((*base.players, "Agent"), base.funds, program, lambda o: (0, 0, 0))
        return explore(managed(game))

    delegated = sale(use_agent)
    assert len(delegated) == 5
    for o, _, _ in delegated:
        accepted = o.result == "Accepted"
        assert o.balance(LOT, ESCROW) == 0
        assert o.balance(LOT, BUYER) == int(accepted)
        assert o.balance(COIN, SELLER) == 2 * accepted
        assert dict(o.views)["Buyer"] == (("show", "offer", (2, 2)),)
        assert all(event[:2] == ("answer", "reply") for event in dict(o.views)["Agent"])
    (o, _, _), = sale(lapse)
    assert o.result == "Expired" and o.balance(LOT, SELLER) == 1 and not o.rounds


def bad(body, expected):
    try:
        explore(managed(Game((A, B), {}, build(body)(), lambda _: (0, 0))))
    except InvalidGame as e:
        assert expected in str(e), e
    else:
        raise AssertionError("invalid right accepted")


def misuse():
    question = Request(A, "vote", Domain(bool, (True, False)))

    def stale():
        old = yield from grant(question)
        moved = yield from old.delegate(B)
        yield from old.exercise()
        yield from moved.exercise()

    def early_close():
        right = yield from grant(question)
        yield from right.expire()

    def stranded():
        right = yield from grant(question)
        yield from right.delegate(B)

    def menu():
        yield Show((A,), "limit", 2)
        request = Request(A, "take", lambda view: Domain(int, (len(view),)))
        right = yield from grant(request)
        right = yield from right.delegate(B)
        return (yield from right.exercise())

    bad(stale, "already consumed")
    bad(early_close, "cannot expire")
    bad(stranded, "unresolved handles")
    (o, _, _), = explore(managed(Game((A, B), {}, build(menu)(), lambda _: (0, 0))))
    assert o.result == 0 and dict(o.views)[B] == (("answer", "take", 0),)


if __name__ == "__main__":
    compare()
    sale_test()
    misuse()
    print("Agency, separate compilation, expiry, local menus and stale handles passed.")
