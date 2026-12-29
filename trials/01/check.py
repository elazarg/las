"""Reproduce from the repository root with python3 -m trials.01.check."""

from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from random import Random
from statistics import median, stdev

from las.kernel import (Domain, InvalidGame, Show, bind, equally_likely, explore, one,
                        perform, play, pure)
from . import arbitrator, arbitrator_contract, availability, availability_contract, puzzle
from .reference import public_events, tree


def verify():
    for manifest in ("frozen.sha256", "reference.sha256"):
        for line in Path(__file__).with_name(manifest).read_text().splitlines():
            digest, name = line.split()
            assert sha256(Path(name).read_bytes()).hexdigest() == digest, name


def lines(name):
    source = Path(__file__).with_name(name + ".py").read_text()
    return sum(bool(line.strip()) and not line.lstrip().startswith("#") for line in source.splitlines())


def compare(name, module, contract):
    game = module.game
    roles, reference = tree(name)
    assert roles == game.players
    report = contract.check(game)
    menus = {}

    def uniform(player, prompt, menu, view):
        menus[player, view] = menu
        return equally_likely(player, prompt, menu, view)

    branches = explore(game, uniform)
    assert len(branches) == report.histories == len(reference)
    assert sum(m for _, _, m in branches) == 1
    assert play(game, lambda p, label, menu, view: menu[-1], Random(0)) in [
        (o, utility) for o, utility, _ in branches]
    expected = {tuple(move[-1] for move in path): (path, u, m) for path, u, m in reference}
    # A bijection between local views at decisions and reference information sets.
    forward, backward = {}, {}
    for outcome, payoffs, mass in branches:
        actions = tuple(e[3] for e in outcome.trace if e[1:2] == ("answer",))
        path, net, weight = expected.pop(actions)
        assert (payoffs, mass) == (net, weight), actions
        assert outcome.balance("wei", "Pot") == 0
        for p, n in zip(roles, net, strict=True):
            assert outcome.balance("wei", p) == 100 + n
        events = public_events(name, actions)
        assert [e[0] for e in outcome.trace if isinstance(e[0], Show)] == [
            Show(roles, label, value) for label, value in events]
        moves = iter(path)
        views = dict.fromkeys(roles, ())
        for event in outcome.trace:
            if isinstance(event[0], Show):
                message = event[0]
                for p in message.audience:
                    views[p] += (("show", message.name, message.value),)
            elif event[1:2] == ("answer",):
                p, info, menu, action = next(moves)
                assert (p, action) == (event[0], event[3])
                key = p, views[p]
                assert menus[key] == menu
                assert forward.setdefault(key, info) == info
                assert backward.setdefault((p, info), views[p]) == views[p]
                views[p] += (event[1:],)
        assert next(moves, None) is None and views == dict(outcome.views)
    assert not expected and menus.keys() == forward.keys()

    def redundant(result):
        request = one(roles[0], "extra", Domain(int, (0,)))
        return bind(perform(request), lambda _: pure(result))

    mutant = replace(game, program=bind(game.program, redundant))
    assert len(explore(mutant)) == len(reference)
    try:
        contract.check(mutant)
    except InvalidGame as error:
        assert "rounds promised" in str(error)
        print(name, "mutant admitted by plain explorer, rejected by review:", error)
    else:
        raise AssertionError("mutant survived")

    base, added = (lines(m.__name__.split(".")[-1]) for m in (module, contract))
    print(f"{name}  {len(branches)}/{len(reference)} paths, {len(forward)} information sets,"
          f" {base} plain + {added} contract lines ({added / base:.1%})")
    return added / base


def check_puzzle():
    try:
        explore(puzzle.game)
    except InvalidGame as error:
        assert "unfunded" in str(error)
        print("Puzzle incomplete. Legal join (6,2,3):", error)
    else:
        raise AssertionError("unexpectedly funded")


if __name__ == "__main__":
    verify()
    ratios = [compare("BribedArbitrator", arbitrator, arbitrator_contract)]
    check_puzzle()
    ratios.append(compare("DataAvailability", availability, availability_contract))
    print(f"Shared pot library {lines('pot')} lines, used in both finite games")
    print(f"Extra lines relative to plain game: median {median(ratios):.1%},"
          f" range {min(ratios):.1%} to {max(ratios):.1%}, sample SD {stdev(ratios)*100:.2f} pp")
    verify()
