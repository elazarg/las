"""Compare the compiled language to the trial 11 interpreter on its corpus."""

from collections import Counter
from importlib import import_module
from pathlib import Path

from las import api, audit, schedule
from las.kernel import InvalidGame, explore
from las.language import schedules
from las.participation import export as previous_export

signature = import_module("trials.10.development").signature


def compare():
    files = sorted(Path("examples/las").glob("*.las"))
    games = histories = failures = 0
    for path in files:
        previous = schedule.load(path)
        current = api.load(path)
        assert previous.keys() == current.keys(), path
        for name, original in previous.items():
            if not isinstance(original, (schedule.Table, schedule.Product)):
                continue
            old, new = original.game, current[name].game
            if name == "committee":
                for run, g in [(explore, old), (audit.check, new)]:
                    try:
                        run(g)
                    except InvalidGame as exc:
                        assert "non-player accounts" in str(exc)
                    else:
                        raise AssertionError("the invalid committee was accepted")
                failures += 1
                continue
            assert (old.players, old.funds) == (new.players, new.funds)
            menus, paths = signature(old)
            assert (menus, paths) == signature(new), (path, name)
            got, terminals = {}, Counter()

            def decision(p, label, menu, view):
                got[p, view] = label, menu

            def terminal(outcome, utility, mass, rounds):
                terminals[outcome, utility, mass] += 1

            summary = audit.check(new, decision=decision, terminal=terminal)
            assert got == menus and terminals == Counter(explore(old)), (path, name)
            assert summary.schedules == schedules(old)
            assert summary.histories == paths.total()
            expected = previous_export(old).against(at=None).replies
            actual = current[name].analyze().replies
            assert all((r.baseline, r.value) == (expected[p].baseline, expected[p].value)
                       for p, r in actual.items())
            games += 1
            histories += summary.histories
    return games, histories, failures


if __name__ == "__main__":
    n, h, f = compare()
    print(f"{n} game exports and {h} legal histories agreed. {f} expected rejection.")
