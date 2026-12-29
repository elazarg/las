"""Compare source games with existing games, including failed information/resource checks."""

from collections import Counter
from fractions import Fraction
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory

from las.__main__ import example
from las.kernel import InvalidGame, equally_likely, explore
from las.source import entry
from las.together import Together

oracle = import_module("trials.03.oracle")
folder = Path("examples/las")


def read(name):
    return entry(folder / (name + ".las"))


def signature(game):
    menus = {}

    def record(p, label, menu, view):
        menus[p, view] = label, menu
        return equally_likely(p, label, menu, view)

    paths = Counter((o.views, o.trace, o.balances, o.rounds, u, w)
                    for o, u, w in explore(game, record))
    return menus, paths


def compare():
    sale = example("settlement", "auction")
    trade = example("settlement", "market")
    fair = Together(sale=sale, trade=trade, seats={"trade": {"Seller": "A", "Buyer": "B"}})
    for name, reference in (("auction", sale), ("market", trade), ("fair", fair.game)):
        game = read(name).game
        assert game.players == reference.players and game.funds == reference.funds
        assert signature(game) == signature(reference)
        print(name, "matches menus, views, traces, balances, rounds, utilities and weights.")
    for name, file, actors in [("privacy", "PrivacyNoise", ("Querier",)),
                               ("election", "RandomLeader", ("V1", "V2", "V3"))]:
        print(name, oracle.compare(read(name).game, f"trials/06/{file}.efg", actors))
    report = read("council").analyze()
    assert report.histories == 875
    assert report.replies["Owner"].gain == Fraction(440, 27)
    assert report.replies["Querier"].gain == Fraction(2270, 27)
    assert report.replies["V3"].gain == Fraction(50, 27)
    offer = explore(read("offer").game)
    assert len(offer) == 8
    for o, utility, _ in offer:
        broker = dict(o.views)["Broker"]
        assert broker[0][2] == (len(broker) == 2)
        assert o.balance("Lot", "Buyer") == utility[1]
    assert len(explore(read("commons").game)) == 10
    print("Composed analysis, broker decision and quota passed.")


def errors():
    cases = [
        ('if False:\n    show(A, "x", A.secret)', "unsupported expression"),
        ('if False:\n    choose(A)', "choose:"),
        ('x = choose(A, "x", (1,)) + 1', "own statement"),
        ('x = choose(A, "x", (1, True))', "well-typed"),
        ('x = draw("x", (0, 1))\ny = choose(A, "y", upto(x))', "different next events"),
        ('x = grant(request(A, "x", (1,)))', "unresolved handles"),
        ('x = grant(request(A, "x", (1,)))\ny = delegate(x, B)\nexercise(x)', "already consumed"),
        ('x = grant(request(A, "x", (1,)))\nshow(A, "x", x)', "public data"),
        ('pay("Coin", A, B, 2)', "unfunded"),
        ('if 1:\n    return net("Coin")', "expected bool"),
        ('x = draw("x", (0, 1))\nif x == 0:\n    choose(B, "yes", (True,))', "different next events"),
        ('return payoff(A=0)', "every role"),
    ]
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "bad.las"
        for body, expected in cases:
            path.write_text('@game(A, B)\n@fund("Coin", A=1, B=0)\ndef bad():\n    '
                            + body.replace('\n', '\n    ') + '\n    return net("Coin")\n')
            try:
                explore(entry(path).game)
            except InvalidGame as exc:
                assert expected in str(exc), exc
            else:
                raise AssertionError(body)
        path.write_text("from bad import bad")
        try:
            entry(path)
        except InvalidGame as exc:
            assert "cyclic" in str(exc)
        else:
            raise AssertionError("cycle accepted")
    print(len(cases) + 1, "invalid programs rejected.")


if __name__ == "__main__":
    compare()
    errors()
