"""Counterexample to solvency only. This is not a finite model of Puzzle."""

from las.kernel import Game, Transfer
from las.procedural import build


def witness(x, p, q):
    assert p * q == x and p != 1 and q != 1
    yield Transfer("wei", "Q", "Pot", 50)
    yield Transfer("wei", "Pot", "A", 100)


game = Game(("Q", "A"), {("wei", "Q"): 50, ("wei", "A"): 0, ("wei", "Pot"): 0},
            build(witness)(6, 2, 3), lambda _: (-50, 100))
