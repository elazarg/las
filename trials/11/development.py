"""Check grouping of multi-round procedures against explicit control programs."""

from collections import Counter
from fractions import Fraction
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory

from las import blocks, language
from las.best_response import best_response
from las.kernel import InvalidGame, explore
from las.protocols import QUIT

signature = import_module("trials.10.development").signature
root = Path("examples/las")


def barter():
    pair = language.entry(root / "barter.las").game
    manual = blocks.entry(Path(__file__).with_name("manual.las")).game
    assert signature(pair) == signature(manual)
    assert language.schedules(pair) == language.schedules(manual)
    assert Counter(o.rounds for o, _, _ in explore(pair)) == {1: 1, 2: 24}
    sequential = language.entry(root / "barter.las", "in_order").game

    def final(g):
        return Counter((o.balances, u, mass) for o, u, mass in explore(g))

    assert final(pair) == final(sequential)
    assert Counter(o.rounds for o, _, _ in explore(sequential)) == {2: 1, 3: 8, 4: 16}
    for p in pair.players:
        assert best_response(pair, p).value == best_response(sequential, p).value == Fraction(3, 2)
    print("Crossing offers: 25 histories, 4 schedules. Explicit round, settlement and strategy checks passed.")


def temporary(folder, body):
    path = Path(folder) / "test.las"
    path.write_text(body)
    return language.entry(path).game


def nested(folder):
    # A completed branch can still return an ordinary value, including None.
    # One branch makes a multi-actor request. Branches stop at different times.
    template = '''
def short(p):
    x = choose(p, "continue", (False, True))
    show(("A", "B"), "continue", x)
    if x:
        return choose(p, "last", (0, 1))
    return 2

def two(p, q):
    a, b = simultaneous(choose(p, "left", (0, 1)), choose(q, "right", (0, 1)))
    c = choose(q, "extra", (0, 1))
    return a + b + c

def none(p):
    show(p, "ready", True)
    return None

@game(A, B, C, D)
def test():
    BATCH
    return payoff(A=x, B=y, C=z, D=0 if w == None else 1)
'''
    a, b, c, d = "short(A)", "short(B)", "two(C, D)", "none(D)"
    versions = [
        f"x, y, z, w = lockstep({a}, {b}, {c}, {d})",
        f"ab, cd = lockstep(lockstep({a}, {b}), lockstep({c}, {d}))\n    x, y = ab\n    z, w = cd",
        f"x, rest = lockstep({a}, lockstep({b}, lockstep({c}, {d})))\n    y, cd = rest\n    z, w = cd",
        f"abc, w = lockstep(lockstep(lockstep({a}, {b}), {c}), {d})\n    ab, z = abc\n    x, y = ab",
    ]
    reference = None
    for version in versions:
        game = temporary(folder, template.replace("BATCH", version))
        actual = signature(game), language.schedules(game)
        if reference is None:
            reference = actual
        assert actual == reference
        assert actual[1].total() == 72
    print("Nested groups: 72 histories match across four ways to group the same calls.")


def commitments(folder):
    text = '''
def seal(p):
    token = commit((request(p, "value", (0, 1)),), ("A", "B"))
    if p in declined(token):
        cancel(token)
        return None
    opened = open_in(token, (p,))
    return opened[p]

@game(A, B)
def test():
    a, b = lockstep(seal(A), seal(B))
    return payoff(A=-1 if a == None else a, B=-1 if b == None else b)
'''
    game = temporary(folder, text)
    terminals = explore(game)
    assert len(terminals) == 25
    for o, u, _ in terminals:
        anyone = False
        for (_, view), value in zip(o.views, u, strict=True):
            replies = [v for k, _, v in view if k == "answer"]
            if replies[0] == QUIT:
                assert len(replies) == 1 and value == -1
            else:
                anyone = True
                assert len(replies) == 2 and replies[1] in (replies[0], QUIT)
                assert value == (-1 if replies[1] == QUIT else replies[0].value)
        assert o.rounds == 1 + anyone
    print("Two pending commitments: 25 paths, with independent cancellation or opening.")


def rejection(folder):
    prefix = '''
def chain(p, q):
    first = choose(p, "first", (True, False))
    if first:
        return choose(q, "second", (1, 2))
    return 0

def risky(p):
    hidden = draw("coin", (0, 1))
    if hidden == 1:
        return choose(p, "secret", (1, 2))
    return 0

@game(A, B, C)
def test():
    x, y = '''
    for call, message in (
        ("lockstep(chain(A, A), chain(B, A))", "round 2"),
        ("lockstep(chain(A, A), risky(B))", "different next events"),
        ('simultaneous(chain(A, A), choose(B, "other", (0, 1)))', "second round"),
        ('lockstep(choose(A, "one", (0, 1)), choose(A, "two", (0, 1)))', "both ask A"),
        ("lockstep(chain(A, A))", "two or more"),
        ("lockstep(chain(A, A), undefined(B))", "expected a procedure"),
    ):
        try:
            explore(temporary(folder, prefix + call + "\n    return payoff(A=x, B=y, C=0)\n"))
        except InvalidGame as exc:
            assert message in str(exc), exc
        else:
            raise AssertionError(call)
    print("Six invalid groups rejected, including a conflict first reached in round two.")


def previous():
    # Use only the entry files present at the start of this experiment.
    count = 0
    for name in (Path(__file__).with_name("previous.txt")).read_text().splitlines():
        old, new = blocks.load(name), language.load(name)
        assert tuple(old) == tuple(new)
        for key, value in old.items():
            if isinstance(value, (blocks.Table, blocks.Product)):
                if key == "committee":
                    try:
                        explore(new[key].game)
                    except InvalidGame as exc:
                        assert "non-player accounts" in str(exc)
                    else:
                        raise AssertionError("invalid funding accepted")
                    continue
                assert signature(value.game) == signature(new[key].game)
                count += 1
    print(count, "earlier game exports unchanged. Committee funding error retained.")


if __name__ == "__main__":
    barter()
    with TemporaryDirectory() as folder:
        nested(folder)
        commitments(folder)
        rejection(folder)
    previous()
