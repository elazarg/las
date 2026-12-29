"""Reproduce the first trial using python3 -m trials.05.check."""

from hashlib import sha256
from importlib import import_module
from pathlib import Path

from las.handles import managed
from las.kernel import InvalidGame, equally_likely, explore
from las.protocols import pot_game
from .agency import AGENT
from .clients import (ACCEPT, PLAYERS, PROPOSER, RESPONDER, fraud_award,
                      fraud_witness, ultimatum)
from .measure import advice, optimum


HERE = Path(__file__).parent
oracle = import_module("trials.03.oracle")


def verify():
    for file in ("frozen.sha256", "reference.sha256"):
        for line in (HERE / file).read_text().splitlines():
            digest, name = line.split()
            assert sha256(Path(name).read_bytes()).hexdigest() == digest, name


def conservation():
    game = managed(pot_game({"Claimant": 100, "Inspector": 100}, fraud_witness,
                            fraud_award, asset="wei"))
    assert sum(fraud_award((True, False)).values()) == 210
    try:
        explore(game)
    except InvalidGame as error:
        assert "full pot" in str(error)
        print("ClaimFraud incomplete. Legal terminal owes 210 from a pot of 200.")
    else:
        raise AssertionError("unfunded distribution admitted")


def histories(game, actor):
    paths, groups = {}, {}
    for o, utility, mass in explore(game, equally_likely):
        if actor == AGENT:
            assert utility[-1] == o.balance("wei", AGENT) == 0
        actions = [e for e in o.trace if e[1:2] == ("answer",)]
        assert [e[0] for e in actions] == [PROPOSER, actor]
        assert o.result == tuple(e[3].value for e in actions)
        assert o.result not in paths
        paths[o.result] = (utility[:2], mass, tuple(o.balance("wei", p) for p in PLAYERS))
        view = dict(o.views)[actor]
        i, = (i for i, e in enumerate(view) if e[:2] == ("answer", "accept"))
        groups.setdefault(view[:i], set()).add(o.result)
    return paths, {frozenset(keys) for keys in groups.values()}


if __name__ == "__main__":
    verify()
    conservation()
    print("UltimatumGame matched histories and information sets:",
          oracle.compare(ultimatum("principal"), HERE / "UltimatumGame.efg", (PROPOSER,)))
    expected, original = histories(ultimatum("principal"), RESPONDER)
    for mode in ("principal", "blind", "briefed"):
        game = ultimatum(mode)
        actor = RESPONDER if mode == "principal" else AGENT
        paths, groups = histories(game, actor)
        assert paths == expected
        if mode == "blind":
            assert len(groups) == 1
        else:
            assert groups == original
        score, best = optimum(game, actor, RESPONDER, ACCEPT.name)
        assert len(groups) == len(best)
        print(f"{mode}: {len(groups)} decision views, best expected net payoff {score},"
              f" minimum recommendations {len(advice(best))}")
    verify()
