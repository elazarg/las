"""Direct calculations for Chase. Build moves by scanning the whole small grid."""

from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from itertools import product

from las import api, audit, evaluation

FILE = "examples/games/chase.las"
START = (0, 0)


def dist(a, b):
    return sum(abs(x - y) for x, y in zip(a, b))


def grid(side):
    cells = list(product(range(side), repeat=2))
    return {cell: [x for x in cells if dist(x, cell) <= 1] for cell in cells}


def instance(side, turns, visible=True):
    return api.entry(FILE, parameters={"side": side, "turns": turns, "visible": visible})


def one_turn(side):
    """A best response chooses one action per initial observation."""
    moves = grid(side)
    prior = F(1, len(moves) - 1)
    tracker = moves[START]
    by_distance = {}
    caught, evading = F(), F()
    paths = 0
    for r, runner in moves.items():
        if r == START:
            continue
        paths += len(tracker) * len(runner)
        row = by_distance.setdefault(dist(START, r), Counter())
        for t in tracker:
            weight = prior * (t in runner) / len(runner)
            row[t] += weight
            caught += weight / len(tracker)
        evading += prior * min(F(x in tracker, len(tracker)) for x in runner)
    best = sum(max(row.values()) for row in by_distance.values())
    table = instance(side, 1)
    report = table.analyze()
    assert report.histories == paths
    assert report.replies["Tracker"].baseline == 2 * caught - 1
    assert report.replies["Runner"].baseline == 1 - 2 * caught
    assert report.replies["Tracker"].value == 2 * best - 1
    assert report.replies["Runner"].value == 1 - 2 * evading
    assert audit.check(table.game).decisions == {"Tracker": len(by_distance),
                                                 "Runner": len(moves) - 1}
    return paths


def uniform(side, turns):
    """Count legal paths and average capture probabilities, allowing early capture."""
    moves = grid(side)

    @lru_cache(None)
    def from_here(t, r, left):
        if t == r:
            return 1, F(1)
        if not left:
            return 1, F()
        outcomes = [from_here(x, y, left - 1) for x in moves[t] for y in moves[r]]
        return (sum(n for n, _ in outcomes),
                sum(p for _, p in outcomes) / len(outcomes))

    starts = [from_here(START, r, turns) for r in moves if r != START]
    return sum(n for n, _ in starts), sum(p for _, p in starts) / len(starts)


def repeated(side, turns):
    n, p = uniform(side, turns)
    game = instance(side, turns).game
    report = evaluation.evaluate(game)
    assert audit.check(game).histories == report.histories == n
    assert report.expected == (2 * p - 1, 1 - 2 * p)
    return n, p


def disclosure(side):
    """Runner's two-turn best replies against uniform Tracker, with and without sight."""
    moves = grid(side)
    first = moves[START]
    paths, capture = uniform(side, 2)

    def risk(r1, visible):
        # The first Tracker move is uniform. On a surviving branch, which
        # of those moves can Runner distinguish before choosing r2?
        survivors = [t1 for t1 in first if t1 != r1]
        groups = [[t1] for t1 in survivors] if visible else [survivors]
        loss = F(r1 in first)
        for group in groups:
            loss += min(sum(F(r2 in moves[t1], len(moves[t1])) for t1 in group)
                        for r2 in moves[r1])
        return loss / len(first)

    replies = []
    for visible in (True, False):
        best = sum(min(risk(r1, visible) for r1 in moves[r0])
                   for r0 in moves if r0 != START) / (len(moves) - 1)
        report = instance(side, 2, visible).analyze()
        assert report.histories == paths
        assert report.replies["Runner"].baseline == 1 - 2 * capture
        assert report.replies["Runner"].value == 1 - 2 * best
        replies.append(1 - 2 * best)
    return tuple(replies)


if __name__ == "__main__":
    for side in range(2, 8):
        print("One turn", side, "x", side, one_turn(side), "histories and both best replies agree.")
    for side, turns in [(2, 2), (2, 3), (3, 2)]:
        print(side, "x", side, turns, "turns, histories and capture probability", repeated(side, turns))
    for side in (2, 3):
        print(side, "x", side, "two-turn Runner best replies with and without sight", disclosure(side))
