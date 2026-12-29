"""Check the LAS projections against the rational policy model in Deviations.lean."""

from itertools import product
from pathlib import Path
import subprocess

from las import api, audit
from .replay import LEAN


def extract(game):
    """Export the four exact leaves. The source controls no Lean identifiers."""
    assert game.players == ("Even", "Odd") and not game.funds
    rows = {}

    def request(p, label, menu, view):
        assert label == "bit" and tuple(menu) == (0, 1)
        assert all(type(x) is int for x in menu)

    def finish(outcome, payoffs, mass, rounds):
        assert mass == 1 and not outcome.rewards and not outcome.balances
        even, odd = (dict(outcome.views)[p] for p in game.players)
        assert len(even) == 1 and len(odd) in (1, 2)
        assert even[0][:2] == odd[-1][:2] == ("answer", "bit")
        e, o = even[0][2], odd[-1][2]
        signal = None
        if len(odd) == 2:
            assert odd[0][:2] == ("show", "bit")
            signal = odd[0][2]
            assert type(signal) is int and signal in (0, 1)
        assert tuple(request for phase in rounds for request in phase) == (
            ("Even", "bit"), ("Odd", "bit"))
        assert all(type(u) is int and u >= 0 for u in payoffs)
        assert (e, o) not in rows
        rows[e, o] = len(rounds), signal, payoffs

    audit.check(game, decision=request, terminal=finish)
    assert set(rows) == set(product((0, 1), repeat=2))
    return rows


def instance(index, table):
    name = f"t{index}"
    bits = ("false", "true")
    yield f"def {name} : Table"
    for (e, o), (rounds, signal, (a, b)) in sorted(table.items()):
        obs = "none" if signal is None else f"some {bits[signal]}"
        yield f"  | {bits[e]}, {bits[o]} => ⟨{rounds}, {obs}, {a}, {b}⟩"
    yield f"theorem scores{index} : prizes {name} = award := by"
    yield "  funext p e o"
    yield "  cases p <;> cases e <;> cases o <;> rfl"
    yield f"theorem rounds{index} (e o : Bool) : ({name} e o).rounds = {1 if index == 0 else 2} := by"
    yield "  cases e <;> cases o <;> rfl"
    obs = "some e" if index == 2 else "none"
    yield f"theorem sees{index} (e o : Bool) : ({name} e o).signal = {obs} := by"
    yield "  cases e <;> cases o <;> rfl"
    if index != 2:
        yield f"theorem stable{index} : Nash (withPrizes simultaneous (prizes {name})) bothFair := by"
        yield f"  rw [(joint_table {name} scores{index} sees{index}).1]"
        yield "  exact joint_nash"
        yield f"theorem blind{index} (p q) : conditionOn {name} p q = simultaneous (p, q none) :="
        yield f"  (joint_table {name} scores{index} sees{index}).2 p q"
    else:
        yield "def target := withPrizes (allowsReaction t2) (prizes t2)"
        yield "theorem target_eq : target = game posted := posted_table t2 scores2 sees2"
        yield "theorem target_law (s : Joint) : allowsReaction t2 (translate s) = simultaneous s := by"
        yield "  funext e o"
        yield "  rfl"
        yield "theorem target_gain : target.payoff react odd - target.payoff (translate bothFair) odd = 26 := by"
        yield "  rw [target_eq]"
        yield "  exact gain"
        yield "theorem unstable : ¬ Nash target (translate bothFair) := by"
        yield "  rw [target_eq]"
        yield "  exact posted_not_nash"


def run():
    module = api.load("examples/games/odds.las")
    code = Path(__file__).with_name("Deviations.lean").read_text()
    proof = ["open LAS.Deviations LAS.Deviations.Odds LAS.Deviations.Odds.Player"]
    for i, name in enumerate(("odds", "hidden", "posted")):
        proof.extend(instance(i, extract(module[name].game)))
    for theorem in ("transfer_iff", "stable0", "stable1", "blind1", "target_law",
                    "target_gain", "best_reaction", "unstable", "uncovered"):
        proof.append(f"#print axioms {theorem}")
    result = subprocess.run(LEAN, input=code + "\n" + "\n".join(proof) + "\n",
                            capture_output=True, text=True, timeout=60)
    output = result.stdout + result.stderr
    if result.returncode or "sorryAx" in output or "warning:" in output:
        raise AssertionError(output[:2000])
    print("Joint, hidden and posted. 12 LAS leaves checked against the Lean model.")
    print(output.strip())


if __name__ == "__main__":
    run()
