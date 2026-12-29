"""Cross-check the LAS perfect-recall tree against an independent board recursion."""

from collections import Counter
from fractions import Fraction as F
from functools import lru_cache

from las import api, audit


# Masks run from low to high in row order. Test rows, columns and diagonals.
LINES = (7, 56, 448, 73, 146, 292, 273, 84)


@lru_cache(None)
def solve(x=0, o=0, first=True):
    for board, sign in [(x, 1), (o, -1)]:
        if any(board & line == line for line in LINES):
            return Counter({sign: 1}), F(sign), F(sign), F(-sign)
    occupied = x | o
    if occupied == 511:
        return Counter({0: 1}), F(), F(), F()
    counts = Counter()
    scores = []
    for square in range(9):
        bit = 1 << square
        if not bit & occupied:
            child = solve(x | bit, o, False) if first else solve(x, o | bit, True)
            counts.update(child[0])
            scores.append(child[1:])

    def mean(sequence):
        return sum(sequence) / len(sequence)

    uniform, best_x, best_o = zip(*scores)
    return (counts, mean(uniform), (max if first else mean)(best_x),
            (mean if first else max)(best_o))


def run():
    counts, uniform, x, o = solve()
    assert counts == {1: 131184, 0: 46080, -1: 77904}
    print(solve.cache_info().currsize, "boards.", dict(counts), uniform, x, o, flush=True)
    game = api.entry("examples/library/board.las").game
    summary = audit.check(game, outcomes=True)
    assert summary.histories == counts.total()
    assert summary.outcomes == {(v, -v): n for v, n in counts.items()}
    quick = audit.analyze(game)
    assert (quick.replies["X"].value, quick.replies["O"].value) == (x, o)
    assert (quick.replies["X"].baseline, quick.replies["O"].baseline) == (uniform, -uniform)
    table = audit.export(game)
    assert table.histories == counts.total()
    assert len(table.cells) == table.histories
    assert all(c.mass == 1 and c.payoff[0] == -c.payoff[1] for c in table.cells)
    assert Counter(c.payoff[0] for c in table.cells) == counts
    assert Counter(d.player for d in table.decisions) == summary.decisions
    replies = table.against().replies
    assert (replies["X"].baseline, replies["O"].baseline) == (uniform, -uniform)
    assert (replies["X"].value, replies["O"].value) == (x, o)
    # Evaluate both compact replies at every eligible decision of the full game.
    for player, reply in quick.replies.items():
        realized = table.against(reply.policy)
        assert realized.replies[player].baseline == reply.value
    print(table.histories, "histories.", dict(Counter(d.player for d in table.decisions)),
          "Uniform scores and both best replies agree.")


if __name__ == "__main__":
    run()
