"""Named values flow through a dependency graph with explicit request batches."""

from examples.common import A, B, BID, BIT, BUYER, CLAIM, COIN, LOT, SALE, SELLER, QUOTA_TURNS, Examples, quota_menu, points
from las.forms import Task, dataflow
from las.kernel import Reward, Done, Request, Round, Show, Transfer, one, uniform_draw


def odds(even, odd):
    return dataflow([
        Task("bits", (), lambda: Round((Request(even, "bit", BIT), Request(odd, "bit", BIT)))),
        Task("published", ("bits",), lambda bits: Show((even, odd), "bits", bits)),
        Task("even paid", ("published", "bits"), lambda _, bits: points(even, odd, *bits)[0]),
        Task("odd paid", ("even paid", "bits"), lambda _, bits: points(even, odd, *bits)[1]),
    ], lambda f: f["bits"])


def market():
    def if_bought(reply, transfer):
        return transfer if reply == ("Buy",) else Done(None)

    return dataflow([
        Task("quality", (), lambda: uniform_draw("quality", CLAIM.values)),
        Task("seller informed", ("quality",), lambda q: Show((SELLER,), "quality", q)),
        Task("claim", ("seller informed",), lambda _: one(SELLER, "claim", CLAIM)),
        Task("buyer informed", ("claim",), lambda c: Show((BUYER,), "claim", c[0])),
        Task("answer", ("buyer informed",), lambda _: one(BUYER, "buy", SALE)),
        Task("paid", ("answer",), lambda a: if_bought(a, Transfer(COIN, BUYER, SELLER, 1))),
        Task("delivered", ("answer", "paid"), lambda a, _: if_bought(a, Transfer(LOT, SELLER, BUYER, 1))),
    ], lambda f: (f["quality"], f["claim"][0], f["answer"][0]))


def auction():
    def allocate(bids):
        a, b = bids
        return Done((A, b) if a >= b else (B, a))

    return dataflow([
        Task("va", (), lambda: uniform_draw("valueA", (1, 2))),
        Task("dealt A", ("va",), lambda a: Show((A,), "value", a)),
        Task("vb", ("dealt A",), lambda _: uniform_draw("valueB", (1, 2))),
        Task("dealt B", ("vb",), lambda b: Show((B,), "value", b)),
        Task("bids", ("dealt B",), lambda _: Round((Request(A, "bid", BID), Request(B, "bid", BID)))),
        Task("terms", ("bids",), allocate),
        Task("paid", ("terms",), lambda t: Transfer(COIN, t[0], SELLER, t[1])),
        Task("delivered", ("paid", "terms"), lambda _, t: Transfer(LOT, SELLER, t[0], 1)),
        Task("notified", ("delivered", "terms"), lambda _, t: Show((A, B, SELLER), "sold", t)),
    ], lambda f: (f["va"], f["vb"], *f["terms"]))



def quota():
    tasks = []
    for index, player in enumerate(QUOTA_TURNS):
        previous, answer = f"left{index}", f"take{index}"
        visible, scored = f"shown{index}", f"scored{index}"
        tasks.extend((
            Task(answer, (previous,), lambda left, p=player: one(p, "take", quota_menu(left))),
            Task(visible, (answer,), lambda a, p=player: Show((A, B), "take", (p, a[0]))),
            Task(scored, (answer, visible), lambda a, _, p=player: Reward(p, "points", a[0])),
            Task(f"left{index + 1}", (previous, answer, scored),
                 lambda left, a, _: Done(left - a[0])),
        ))
    return dataflow(tasks, lambda f: f[f"left{len(QUOTA_TURNS)}"], {"left0": 1})


EXAMPLES = Examples(odds, market, auction, quota)
