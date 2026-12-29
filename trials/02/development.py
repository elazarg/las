"""Exercise changes of rule and reuse outside a funded game."""

from pathlib import Path

from las.kernel import Game, InvalidGame, explore, one
from las.procedural import build
from .availability import PRODUCER, USERS, VALIDATOR, YES_NO, attest, game
from .oracle import compare


def information(game):
    contexts = {}
    for outcome, _, _ in explore(game):
        for role, view in outcome.views:
            for i, event in enumerate(view):
                if event[0] == "answer" and event[1].startswith("open "):
                    contexts.setdefault(role, set()).add(view[:i])
    return {role: len(views) for role, views in contexts.items()}


def rules():
    original = game()
    reverse = game(order=(VALIDATOR, PRODUCER))
    assert information(original) == {PRODUCER: 6, VALIDATOR: 12}
    assert information(reverse) == {PRODUCER: 12, VALIDATOR: 6}
    # Opening order changes what a player sees. Money follows the same opened values.
    def payouts(g):
        return {(o.result, u) for o, u, _ in explore(g)}

    assert payouts(original) == payouts(reverse)
    refund = game(award=lambda result: {PRODUCER: 100, VALIDATOR: 100, USERS: 100})
    baseline = explore(original)
    refunded = explore(refund)
    assert [(o.views, o.result) for o, _, _ in baseline] == [(o.views, o.result) for o, _, _ in refunded]
    assert all(u == (0, 0, 0) for _, u, _ in refunded)
    print("Opening contexts by player", information(original), "reversed", information(reverse))


def appeal():
    published, attested = yield from attest((PRODUCER, VALIDATOR))
    if published is not None and attested is not None and published != attested:
        return (yield one(USERS, "appeal", YES_NO))[0]
    return None


def reuse():
    g = Game((PRODUCER, VALIDATOR, USERS), {}, build(appeal)(), lambda o: (0, 0, int(bool(o.result))))
    branches = explore(g)
    assert len(branches) == 27
    assert sum(o.result is not None for o, _, _ in branches) == 4
    print("Unfunded appeal continuation", len(branches), "paths")


def bad_inputs():
    for order, award in (((PRODUCER, PRODUCER), None),
                         ((PRODUCER, VALIDATOR), lambda _: dict.fromkeys((PRODUCER, VALIDATOR, USERS), 99))):
        try:
            explore(game(order=order) if award is None else game(award=award))
        except InvalidGame as e:
            assert ("order" if award is None else "full pot") in str(e)
        else:
            raise AssertionError("invalid game admitted")


if __name__ == "__main__":
    reference = Path(__file__).resolve().parents[1] / "01" / "DataAvailability.efg"
    assert compare(game(), reference) == (25, 20)
    rules()
    reuse()
    bad_inputs()
