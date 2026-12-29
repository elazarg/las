"""Test synchronization, composability, observable information, and rejection."""

from collections import Counter
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from las import blocks, source
from las.best_response import best_response
from las.kernel import InvalidGame, equally_likely, explore


def signature(game):
    """Every player-facing decision plus the referee record under uniform play."""
    menus = {}

    def record(p, label, menu, view):
        menus[p, view] = label, menu
        return equally_likely(p, label, menu, view)

    paths = Counter(explore(game, record))
    return menus, paths


def program(tmp, text, name="test"):
    file = Path(tmp) / "test.las"
    file.write_text(text)
    return blocks.entry(file, name).game


def bids(tmp):
    manual = program(tmp, '''
@game(A, B, Seller)
@fund("Coin", A=3, B=3)
@fund("Lot", Seller=1)
def test():
    va = draw("valueA", (1, 3))
    show(A, "value", va)
    vb = draw("valueB", (1, 3))
    show(B, "value", vb)
    x, y = collect(request(A, "bid", upto(3)), request(B, "bid", upto(3)))
    show(B, "bid", (A, x))
    show(A, "bid", (B, y))
    if x >= y:
        pay("Coin", A, Seller, x)
        pay("Lot", Seller, A, 1)
        return payoff(A=va - x, B=0, Seller=x)
    pay("Coin", B, Seller, y)
    pay("Lot", Seller, B, 1)
    return payoff(A=0, B=vb - y, Seller=y)
''')
    programs = blocks.load("examples/las/open_bids.las")
    joint = programs["open_bids"].game
    sequential = programs["sequential"].game
    menus, paths = signature(joint)
    assert (menus, paths) == signature(manual)
    assert paths.total() == len(explore(sequential)) == 64
    assert sum(p == "B" for p, view in menus) == 2
    assert sum(p == "B" for p, view in signature(sequential)[0]) == 8
    assert best_response(joint, "B").value == F(1, 4)
    assert best_response(sequential, "B").value == F(3, 8)
    print("Bids matched explicit phases on 64 histories. B's best payoff 1/4 simultaneous, 3/8 sequential.")


def grouping(tmp):
    prelude = '''
def vote(p):
    q = grant(request(p, "vote", (1, 2)))
    return exercise(q)

def pair(a, b):
    return simultaneous(vote(a), vote(b))

@game(A, B, C)
def test():
'''
    original = prelude + '''
    a, b, c = collect(request(A, "vote", (1, 2)), request(B, "vote", (1, 2)),
                      request(C, "vote", (1, 2)))
    return payoff(A=a, B=b, C=c)
'''
    reference = signature(program(tmp, original))
    for combined in [
        'a, b, c = simultaneous(vote(A), vote(B), vote(C))',
        'ab, c = simultaneous(pair(A, B), vote(C))\n    a, b = ab',
        'a, bc = simultaneous(vote(A), simultaneous(vote(B), vote(C)))\n    b, c = bc',
        'a, bc = simultaneous(vote(A), collect(request(B, "vote", (1, 2)), request(C, "vote", (1, 2))))\n    b, c = bc',
    ]:
        assert signature(program(tmp, prelude + '    ' + combined + '\n    return payoff(A=a, B=b, C=c)\n')) == reference
    print("Flat, both nested groups and a multi-actor branch match one three-player round.")


def errors(tmp):
    prelude = '''
def move(p):
    return choose(p, "move", (0, 1))

def skip(p):
    return p

def twice(p):
    x = move(p)
    if x == 1:
        return move(p)
    return x

def hidden(p):
    limit = draw("limit", (0, 1))
    return choose(p, "amount", upto(limit))

@game(A, B)
def test():
    x, y = '''
    for code, message in [
        ("simultaneous(move(A), move(A))", "twice"),
        ("simultaneous(move(A), skip(B))", "before asking"),
        ("simultaneous(move(A), twice(B))", "second round"),
        ("simultaneous(move(A), hidden(B))", "different next events"),
        ("simultaneous(move(A))", "two or more"),
        ("simultaneous(move(A), 0)", "positional procedure"),
        ("simultaneous(move(A), move(B, A))", "wrong arity"),
        ("simultaneous(move(A), unknown(B))", "expected a procedure"),
        ("simultaneous(move(A), move(Z))", "unbound name"),
        ("simultaneous(move(A), move(move(B)))", "own statement"),
    ]:
        try:
            explore(program(tmp, prelude + code + '\n    return payoff(A=x, B=y)\n'))
        except InvalidGame as error:
            assert message in str(error), error
        else:
            raise AssertionError(code)
    print("10 invalid groups rejected, including a second round on only one path.")


def compatibility():
    count = 0
    snapshots = ("trials/09/frozen.sha256", "trials/09/first-run.sha256")
    sources = {Path(line.split()[1]) for manifest in snapshots
               for line in Path(manifest).read_text().splitlines() if line.endswith(".las")}
    for file in sorted(sources):
        previous, current = source.load(file), blocks.load(file)
        assert previous.keys() == current.keys()
        for name, table in previous.items():
            if not isinstance(table, (source.Table, source.Product)):
                continue
            if file.stem == "committee":
                try:
                    explore(current[name].game)
                except InvalidGame as e:
                    assert "non-player accounts" in str(e)
                else:
                    raise AssertionError("committee funding error disappeared")
                continue
            assert signature(table.game) == signature(current[name].game)
            count += 1
    print(count, "earlier game exports agree with the frozen interpreter. Committee still rejected.")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        bids(tmp)
        grouping(tmp)
        errors(tmp)
    compatibility()
