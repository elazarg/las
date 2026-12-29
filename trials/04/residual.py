"""Post-trial diagnostic. Assign the remainder to Protocol in a separate variant."""

from dataclasses import replace

from .check import HERE, check_chair, compare_styles, oracle
from .clients import staking, staking_award


def residual_award(result):
    payouts = staking_award(result)
    payouts["Protocol"] = 300 - payouts["Validator"] - payouts["Watcher"]
    return payouts


if __name__ == "__main__":
    residual = replace(staking, distribute=residual_award)
    print("Modified staking game, histories and information sets:",
          oracle.compare(residual.game(), HERE / "StakingResidual.efg", residual.order))
    baseline = compare_styles(residual, False)
    differences = [o.result for o, _, _ in baseline if staking_award(o.result) != residual_award(o.result)]
    assert len(differences) == 1
    assert dict(differences[0]) == {"Validator": False, "Watcher": False}
    check_chair(baseline, compare_styles(residual, True))
