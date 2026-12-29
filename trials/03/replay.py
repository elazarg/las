"""How to compose two procedures that pass mutable state between them."""

from collections import Counter

from las.commitments import commit
from las.kernel import Domain, Game, InvalidGame, Request, bind, explore
from las.procedural import build


def first():
    return (yield from commit(Request("A", "vote", Domain(bool, (True, False))), audience=("A",)))


def second(pending):
    return (yield from pending.open_in(("A",)))


def together():
    pending = yield from first()
    return (yield from second(pending))


def then(start, finish):
    """Compose generator procedures before converting the whole to a program."""
    def run(*args):
        result = yield from start(*args)
        return (yield from finish(result))
    return run


def histories(program):
    return explore(Game(("A",), {}, program, lambda _: (0,)))


if __name__ == "__main__":
    expected = histories(build(together)())
    assert len(expected) == 5
    assert Counter(histories(build(then(first, second))())) == Counter(expected)
    print("Compose before build: all 5 histories agree with direct sequential calls.")
    try:
        histories(bind(build(first)(), build(second)))
    except InvalidGame as error:
        assert "already resolved" in str(error)
        print("Separate replay scopes:", error)
    else:
        raise AssertionError("expected a mutable handle to be replayed")
