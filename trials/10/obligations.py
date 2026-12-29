"""Post-trial stress test. A simultaneous branch can return a live commitment."""

from collections import Counter
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from las.blocks import entry
from las.kernel import InvalidGame, explore

ROOT = Path("examples/las")


def main():
    game = entry(ROOT / "reserve_sale.las").game
    paths = explore(game)
    observed = Counter()
    for o, u, _ in paths:
        views = dict(o.views)
        assert all(v[0][0] == "answer" for v in views.values())
        assert all(views[p][0][1] == "commit bid" for p in ("A", "B"))
        first, second, reserve = (v[0][2].value for v in views.values())
        assert views["Seller"][0][1] == "reserve"
        for v in views.values():
            assert v[1] == ("show", "committed", (("A", first is not None), ("B", second is not None)))
        opened = tuple(e[3].value for e in o.trace if e[1:3] == ("answer", "open bid"))
        if reserve is None:
            assert not opened and o.rounds == 1
            assert all(all(name != "bid" for _, name, _ in v) for v in views.values())
        else:
            assert o.rounds == 3
            for p in ("A", "B"):
                assert views[p][2] == ("show", "reserve", reserve)
        winner, = (p for p in game.players if o.balance("Lot", p))
        assert o.balance("Coin", "Seller") == u[2]
        for p in ("A", "B"):
            assert o.balance("Coin", p) == 2 - (u[2] if winner == p else 0)
        observed[first, second, reserve, opened, winner, u] += 1

    target = Counter()
    for x, y, price in product((1, 2, None), repeat=3):
        if price is None:
            target[x, y, price, (), "Seller", (0, 0, 0)] += 1
            continue
        for a, b in product(*[((v, None) if v else (None,)) for v in (x, y)]):
            amount = max(a or 0, b or 0)
            if amount < price:
                winner, util = "Seller", (0, 0, 0)
            elif amount == a:
                winner, util = "A", (3-amount, 0, amount)
            else:
                winner, util = "B", (0, 3-amount, amount)
            target[x, y, price, (a, b), winner, util] += 1
    assert target == observed and len(paths) == 59
    print("59 histories. 9 cancellations with no opening, 50 ordered opening paths.")

    with TemporaryDirectory() as tmp:
        for stem in ("choices", "trade", "bidding"):
            f = ROOT / (stem + ".las")
            (Path(tmp) / f.name).write_text(f.read_text())
        body = (ROOT / "reserve_sale.las").read_text()
        for replacement, error in [("", "unresolved handles"),
                                   ("cancel(bids)\n        cancel(bids)", "already consumed")]:
            f = Path(tmp) / "reserve_sale.las"
            f.write_text(body.replace("cancel(bids)", replacement))
            try:
                explore(entry(f).game)
            except InvalidGame as exc:
                assert error in str(exc)
            else:
                raise AssertionError("broken obligation escaped the scope")
    print("Removing or duplicating cancellation was rejected.")


if __name__ == "__main__":
    main()
