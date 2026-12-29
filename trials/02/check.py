"""Run python3 -m trials.02.check from the repository root."""

from collections import Counter
from hashlib import sha256
from pathlib import Path

from las.kernel import Domain, Game, explore, one
from las.procedural import build
from . import lottery, routing
from .oracle import compare


HERE = Path(__file__).parent


def verify():
    for manifest in ("frozen.sha256", "reference.sha256"):
        for line in (HERE / manifest).read_text().splitlines():
            digest, file = line.split()
            assert sha256(Path(file).read_bytes()).hexdigest() == digest, file


def order_check(baseline, client):
    reverse = client.roles[::-1]
    changed = explore(client.game(order=reverse))

    def receipts(branches, order):
        counts = Counter()
        for outcome, net, mass in branches:
            moves = [e[0] for e in outcome.trace if e[1:2] == ("answer",) and e[2].startswith("open ")]
            assert tuple(moves) == order
            counts[outcome.result, net, mass] += 1
        return counts

    assert receipts(baseline, client.roles) == receipts(changed, reverse)


def refund_check(baseline, client, stake):
    changed = explore(client.game(award=lambda result: dict.fromkeys(client.roles, stake)))
    for (o, _, mass), (refunded, net, new_mass) in zip(baseline, changed, strict=True):
        assert (o.views, o.result, mass) == (refunded.views, refunded.result, new_mass)
        assert not any(net)


def observer_check(baseline, client, interaction):
    audience = client.roles + ("Observer",)

    def observe():
        result = yield from interaction(audience=audience)
        if None in result:
            return result, None
        answer, = yield one("Observer", "endorse", Domain(bool, (True, False)))
        return result, answer

    game = Game(audience, {}, build(observe)(), lambda o: (0,) * len(client.roles) + (int(bool(o.result[1])),))
    branches = explore(game)
    expected = Counter()
    for o, _, mass in baseline:
        for answer in ((None,) if None in o.result else (True, False)):
            expected[(o.result, answer), o.views, mass] += 1
    actual = Counter()
    for o, _, mass in branches:
        assert not o.balances
        actual[o.result, o.views[:-1], mass] += 1
        observer_view = dict(o.views)["Observer"]
        if o.result[1] is not None:
            assert observer_view[-1] == ("answer", "endorse", o.result[1])
        else:
            assert all(kind != "answer" for kind, _, _ in observer_view)
    assert actual == expected
    return len(branches)


def check(name, client, stake, interaction):
    leaves, infos = compare(client.game(), HERE / (name + ".efg"))
    baseline = explore(client.game())
    order_check(baseline, client)
    refund_check(baseline, client, stake)
    paths = observer_check(baseline, client, interaction)
    print(f"{name}: {leaves} histories, {infos} information sets. Order and refund passed."
          f" Observer continuation: {paths} histories.")


if __name__ == "__main__":
    verify()
    check("CongestionRouting", routing, 100, routing.routes)
    check("ThreeWayLotteryBuggy", lottery, 12, lottery.tickets)
    verify()
