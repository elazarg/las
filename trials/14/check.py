"""Check Beacon's answer key and, optionally, a reader's edited rules."""

import argparse
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from las import api, audit, evaluation, limits, runtime
from las.contracts import contract
from las.kernel import InvalidGame

SOURCE = Path(__file__).with_name("beacon.las")
ROUTES = ("East", "West")


def earlier(source):
    lines = source.splitlines(keepends=True)
    i = lines.index("    simultaneous:\n")
    calls = lines[i+1:i+3]
    assert all(line.startswith("        ") for line in calls)
    return "".join(lines[:i] + [line[4:] for line in calls] + lines[i+3:])


def inspect(game, guide, sequential):
    report = audit.check(game)
    assert report.histories == 16
    assert report.decisions == {"Scout": 2, "Pilot": 6 if sequential else 5}
    assert {len(seq) for seq in report.schedules} == {3 if sequential else 2}
    fixed = evaluation.evaluate(game, guide, report="accurate")
    assert (fixed.histories, fixed.expected) == (8, (F(1, 2), 1))
    assert fixed.reports == {(True,): 1}
    all_moves = evaluation.evaluate(game, report="accurate")
    assert all_moves.reports == {(True,): F(1, 2), (False,): F(1, 2)}
    reply = audit.analyze(game, guide).replies["Pilot"]
    assert reply.value == (2 if sequential else F(3, 2))

    # Check the roles' interfaces, including all eight paths on which
    # the flag is inaccurate. Both players can submit either answer.
    outcomes = Counter()
    for safe, flag, guess, sail in product(ROUTES, repeat=4):
        pos = runtime.begin(game).advance(safe).advance()
        scout = pos.decisions[0]
        assert scout.view == (("show", "safe", safe),)
        if sequential:
            pos = pos.advance({"Scout": flag}).advance()
            assert pos.decisions[0].view == (("show", "flag", flag),)
            pos = pos.advance({"Pilot": guess})
        else:
            assert pos.decisions[1].view == ()
            pos = pos.advance({"Scout": flag, "Pilot": guess}).advance()
        pos = pos.advance()  # referee report
        request, = pos.decisions
        events = (("answer", "guess", guess), ("show", "flag", flag))
        assert request.player == "Pilot" and request.prompt == "sail"
        assert request.view == (events[::-1] if sequential else events)
        end = pos.advance({"Pilot": sail})
        assert end.utilities == (int(sail == safe), int(sail == safe) + int(guess == safe))
        outcomes[safe, flag, guess, sail] = end.utilities
    return outcomes


def check(candidate=None):
    source = SOURCE.read_text(encoding="utf-8")
    m = api.load(SOURCE)
    guide, game = m["guide"], m["beacon"].game
    original = inspect(game, guide, False)
    with TemporaryDirectory() as tmp:
        file = Path(tmp) / SOURCE.name
        file.write_text(earlier(source), encoding="utf-8")
        posted = api.entry(file).game
        assert inspect(posted, guide, True) == original
        if candidate:
            with limits.search():
                contract(posted).require(contract(api.entry(candidate, "beacon").game))
        reveal = source.replace('report("accurate",', 'show(Pilot, "accurate",')
        file.write_text(reveal, encoding="utf-8")
        try:
            audit.check(api.entry(file).game)
        except InvalidGame as exc:
            assert "expected possible values" in str(exc), str(exc)
        else:
            raise AssertionError("disclosure should invalidate the possibility claim")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", nargs="?", help="an edited .las file declaring game beacon")
    args = parser.parse_args()
    try:
        check(args.candidate)
    except limits.Inconclusive as exc:
        parser.exit(3, f"Comparison inconclusive. {exc}\n")
    except InvalidGame as exc:
        parser.exit(2, f"Different or invalid game. {exc}\n")
    print("Beacon. All 16 paths agree on scores. Pilot's best reply changes from 3/2 to 2.")
    print("Showing accuracy invalidates the possibility claim.")
    if args.candidate:
        print("The edited game has the same contract as the sequential reference.")
