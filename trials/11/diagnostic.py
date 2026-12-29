"""Post-trial checks of decisions and utility only. No funded-game claim."""
from importlib import import_module
from pathlib import Path

from las.kernel import equally_likely, explore
from las.schedule import entry

reference = import_module("trials.02.oracle")
HERE = Path(__file__).parent


def compare(game, name, same_information=True):
    roles, leaves = reference.read_tree(HERE / f"{name}.scores.efg")
    assert roles == game.players and not game.funds
    expected = {tuple((p, a) for p, _, _, a in moves): (moves, utility, mass)
                for moves, utility, mass in leaves}
    assert len(expected) == len(leaves)
    menus = {}

    def record(p, label, menu, view):
        menus[p, view] = tuple(reference.label(label, a) for a in menu)
        return equally_likely(p, label, menu, view)

    paths = explore(game, record)
    to_info, to_view = {}, {}
    mirror = {}
    for outcome, utility, mass in paths:
        actions = tuple((e[0], reference.label(e[2], e[3])) for e in outcome.trace
                        if e[1:2] == ("answer",))
        moves, target, weight = expected.pop(actions)
        assert (utility, mass) == (target, weight), (actions, utility, target)
        for p, view in outcome.views:
            prefixes = [view[:i] for i, e in enumerate(view) if e[0] == "answer"]
            decisions = [move for move in moves if move[0] == p]
            if name == "TwoRobotCorridor" and p == "R2":
                # Ask whether R2 can mirror R1's first opening whenever both
                # committed. The required action must be a function of R2's view.
                (left, a), (right, b), (opener, reveal), (responder, _) = actions[:4]
                assert (left, right, opener, responder) == ("R1", "R2", "R1", "R2")
                if a != "Quit" and b != "Quit":
                    before = prefixes[1]
                    opening, refusal = menus[p, before]
                    assert b == f"Hidden({opening})" and refusal == "Quit"
                    required = refusal if reveal == "Quit" else opening
                    mirror.setdefault(before, set()).add(required)
            for before, (_, info, menu, _) in zip(prefixes, decisions, strict=True):
                assert menus[p, before] == tuple(menu)
                if same_information:
                    assert to_info.setdefault((p, before), info) == info, (p, before, info)
                    assert to_view.setdefault((p, info), before) == before, (p, before, info)
    assert not expected
    if same_information:
        assert menus.keys() == to_info.keys()
    sizes = tuple(sum(actor == p for actor, _ in menus) for p in roles)
    rounds = {o.rounds for o, _, _ in paths}
    assert len(rounds) == 1
    print(f"{name}: {len(paths)} histories, {rounds.pop()} rounds, decision views {sizes}.")
    if name == "TwoRobotCorridor":
        conflicts = sum(len(required) > 1 for required in mirror.values())
        assert (len(mirror), conflicts) == ((6, 0) if same_information else (2, 2))
        print(f"  Mirror R1's first opening when both committed: {conflicts} of "
              f"{len(mirror)} R2 views require conflicting answers.")
    return sizes


def main():
    print("Utility-only follow-up. No terminal balances tested.")
    compare(entry("examples/las/hidden_reserve.las").game, "HiddenReserve")
    file = "examples/las/corridor.las"
    ordered = compare(entry(file).game, "TwoRobotCorridor")
    print("Ordered disclosures matched both partitions. Now change only the schedule.")
    joint = compare(entry(file, "simultaneous_opening").game, "TwoRobotCorridor", False)
    assert joint[0] == ordered[0] and joint[1] < ordered[1]
    print("Joint disclosures preserve paths, menus, weights and scores but change R2's information.")


if __name__ == "__main__":
    main()
