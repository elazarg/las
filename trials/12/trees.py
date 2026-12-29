"""Read emitted EFG independently, align each choice with the LAS pre-answer view."""

from collections import Counter
from fractions import Fraction
from io import StringIO
from pathlib import Path
import shlex

from las import api, efg
from las.kernel import explore, equally_likely


def read(text):
    lines = iter(text.splitlines())
    header = shlex.split(next(lines))
    assert header[:3] == ["EFG","2","R"] and header[4] == "{" and header[-1] == "}"
    players = tuple(header[5:-1])
    infos, outcomes, chance_ids = {}, set(), set()

    def visit(prefix, weight):
        row = shlex.split(next(lines))
        tag = row[0]
        assert row[1] == ""
        if tag == "t":
            outcome = int(row[2])
            assert outcome > 0 and outcome not in outcomes
            outcomes.add(outcome)
            assert row[3:5] == ["","{"] and row[-1] == "}"
            scores = tuple(map(Fraction, row[5:-1]))
            assert len(scores) == len(players)
            yield prefix, scores, weight
        elif tag == "c":
            n = int(row[2])
            assert n > 0 and n not in chance_ids
            chance_ids.add(n)
            assert row[4] == "{" and row[-2:] == ["}","0"]
            labels = row[5:-2:2]
            masses = list(map(Fraction, row[6:-2:2]))
            assert len(labels) == len(set(labels)) and all(w > 0 for w in masses)
            assert sum(masses) == 1
            for x, w in zip(labels, masses, strict=True):
                yield from visit(prefix + (("draw", row[3], x),), weight*w)
        else:
            assert tag == "p" and row[5] == "{" and row[-2:] == ["}","0"]
            i, num = map(int, row[2:4])
            assert 1 <= i <= len(players) and num > 0
            name, menu = row[4], tuple(row[6:-2])
            assert menu and len(set(menu)) == len(menu)
            assert infos.setdefault((i,num), (name,menu)) == (name,menu)
            for x in menu:
                action = (players[i-1], name, num, menu, x)
                yield from visit(prefix + (action,), weight/len(menu))

    leaves = list(visit((), Fraction(1)))
    assert next(lines, None) is None
    return players, leaves


def compare(game):
    output = StringIO()
    efg.write(game, output)
    players, branches = read(output.getvalue())
    assert game.players == players
    menus = {}

    def uniform(p, prompt, menu, view):
        menus[p, view] = prompt, tuple(map(repr, menu))
        return equally_likely(p, prompt, menu, view)

    paths = explore(game, uniform)
    expected = {}
    for o, payoff, weight in paths:
        actions = []
        for e in o.trace:
            if e[0] == 'draw':
                actions.append(('draw',e[1],repr(e[2])))
            elif len(e) == 4 and e[1] == 'answer':
                actions.append((e[0],e[2],repr(e[3])))
        assert tuple(actions) not in expected
        expected[tuple(actions)] = (o.views,payoff,weight)

    ltr, rtl = {}, {}
    for moves, utility, probability in branches:
        key = tuple((m[0],m[1],m[-1]) for m in moves)
        views, scores, mass = expected.pop(key)
        assert (utility, probability) == (scores, mass)
        for p, view in views:
            prefixes = [view[:i] for i, e in enumerate(view) if e[0] == "answer"]
            decisions = [m for m in moves if len(m)==5 and m[0]==p]
            for prefix, (_, prompt, num, menu, _) in zip(prefixes,decisions,strict=True):
                assert menus[p,prefix] == (prompt,menu)
                assert ltr.setdefault((p,prefix), num)==num
                assert rtl.setdefault((p,num), prefix)==prefix
    assert not expected and menus.keys() == ltr.keys()
    return len(branches), len(ltr)


def all_games():
    totals = Counter()
    for root in (Path("examples/las"), Path("examples/library")):
        for path in sorted(root.glob("*.las")):
            for name, t in api.load(path).items():
                if name in ("committee","board") or getattr(t,"form",False):
                    continue
                if isinstance(t,(api.Table,api.Product)):
                    n, m = compare(t.game)
                    totals.update(games=1,histories=n,views=m)
    return totals


if __name__ == "__main__":
    print(dict(all_games()))
