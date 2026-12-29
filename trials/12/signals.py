"""A complete small family of information structures, checked against direct play."""

from collections import Counter
from fractions import Fraction
from itertools import combinations, product
from pathlib import Path
from tempfile import TemporaryDirectory

from las import api
from las.contracts import contract
from las.kernel import explore

BITS = 0, 1
POLICIES = tuple(product(BITS, repeat=2))
SOURCE = '''
table = {signals}

@game(Guesser)
def guess():
    secret = draw("hidden", (0, 1))
    noise = draw("noise", (0, 1))
    show(Guesser, "hint", table[2 * secret + noise])
    answer_bit = choose(Guesser, "guess", (0, 1))
    return payoff(Guesser=1 if answer_bit == secret else 0)
'''


def direct(signals, policy):
    """Compute the law by hand on four equally likely worlds."""
    result = Counter()
    for i, (secret, _) in enumerate(product(BITS, repeat=2)):
        hint = signals[i]
        answer = policy[hint]
        result[hint, answer, int(answer == secret)] += Fraction(1, 4)
    return result


def play(game, policy):
    def choose(player, prompt, menu, view):
        (kind, name, hint), = view
        assert (kind, name, prompt, menu) == ("show", "hint", "guess", BITS)
        return {policy[hint]: 1}

    result = Counter()
    for outcome, (score,), weight in explore(game, choose):
        (_, ((_, _, hint), (_, _, answer))), = outcome.views
        result[hint, answer, score] += weight
    projected = Counter()
    for row, weight in contract(game).distribution(choose).items():
        (_, ((_, _, hint), (_, _, answer))), = row.views
        projected[hint, answer, row.utilities[0]] += weight
    assert result == projected
    return result


def success(law):
    return sum(mass for (_, _, right), mass in law.items() if right)


def run():
    with TemporaryDirectory() as tmp:
        file = Path(tmp) / "guess.las"
        tables, laws, scores, best = {}, {}, {}, {}
        for signals in product(BITS, repeat=4):
            file.write_text(SOURCE.format(signals=signals), encoding="utf-8")
            entry = api.entry(file)
            tables[signals] = contract(entry.game)
            laws[signals] = [direct(signals, policy) for policy in POLICIES]
            assert laws[signals] == [play(entry.game, policy) for policy in POLICIES]
            scores[signals] = list(map(success, laws[signals]))
            best[signals] = max(scores[signals])
            reply = entry.analyze().replies["Guesser"]
            assert reply.baseline == Fraction(1, 2) and reply.value == best[signals]

    pairs = Counter()
    for a, b in combinations(tables, 2):
        same = tables[a].difference(tables[b]) is None
        assert same == (laws[a] == laws[b])
        pairs["pairs"] += 1
        pairs["same menus"] += tables[a].menus == tables[b].menus
        pairs["same optimum"] += best[a] == best[b]
        pairs["same scores for all policies"] += scores[a] == scores[b]
        pairs["same contract"] += same
    assert pairs["pairs"] == 120 and pairs["same contract"] == 10
    return pairs


if __name__ == "__main__":
    print(dict(run()))
