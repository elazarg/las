"""Check one year in both observed states against the repeated-game model."""

from fractions import Fraction
from itertools import product
from pathlib import Path
import subprocess

from las import api, runtime
from las.effects import Tick
from las.kernel import Reward, Show
from .replay import LEAN


def year(position, n, s):
    after = position.advance({"North": n, "South": s})
    harvests = []
    for player in ("North", "South"):
        reward = after.event
        assert isinstance(reward, Reward) and (reward.player, reward.stream) == (player, "fruit")
        assert type(reward.amount) is int and reward.amount >= 0
        harvests.append(reward.amount)
        after = after.advance()
    signal = after.event
    assert isinstance(signal, Show) and signal.name == "ripe"
    assert signal.audience == ("North", "South") and type(signal.value) is bool
    clock = after.advance()
    assert clock.event == Tick(1)
    following = clock.advance()
    assert following.state.rounds == position.state.rounds + 1
    for p, pick in (("North", n), ("South", s)):
        assert following.state.views[p] == position.state.views[p] + (
            ("answer", "pick", pick), ("show", "ripe", signal.value))
    return (*harvests, signal.value), following


def extract(module, name):
    root = runtime.begin(module[name].game)
    assert root.game.players == ("North", "South") and not root.game.funds
    assert not any(root.state.views.values())
    table = {}

    def inspect(position, ripe):
        assert tuple(d.player for d in position.decisions) == root.game.players
        for d in position.decisions:
            assert d.prompt == "pick" and len(d.menu) == 2
            assert d.menu[0] is False and d.menu[1] is True
            for who, want in (("wait_for_six", ripe), ("every_year", True)):
                (pick, prob), = d.distribution(module[who])
                assert pick is want and prob == 1

    # Inspect all actions at the initial decision and at every second
    # decision. Repeated observations of the same state must agree.
    for n, s in product((False, True), repeat=2):
        inspect(root, False)
        row, position = year(root, n, s)
        assert table.setdefault((False, n, s), row) == row
        ripe = row[2]
        inspect(position, ripe)
        for a, b in product((False, True), repeat=2):
            row, after = year(position, a, b)
            assert table.setdefault((ripe, a, b), row) == row
            inspect(after, row[2])
    assert len(table) == 8
    return table


def run():
    module = api.load("examples/games/orchard.las")
    assert module["orchard"].game.objective.discount == Fraction(1, 3)
    table = extract(module, "orchard")
    assert table == extract(module, "seasons") == extract(module, "yield_per_year")
    source = Path(__file__).with_name("Orchard.lean").read_text()
    proof = ["open LAS.Orchard", "def observed : Table"]
    bits = ("false", "true")
    for (r, n, s), (x, y, next_state) in sorted(table.items()):
        proof.append(f"  | {bits[r]}, {bits[n]}, {bits[s]} => ⟨{x}, {y}, {bits[next_state]}⟩")
    proof += [
        "theorem matches_season : observed = season := by",
        "  funext r n s",
        "  cases r <;> cases n <;> cases s <;> simp [observed, season, take] <;> grind",
        "theorem optimal (d : Rat) (lo : 0 ≤ d) (hi : d ≤ 1) (moves : List Bool) :",
        "    earned observed d false moves ≤",
        "    earned observed d false (List.replicate moves.length true) :=",
        "  best_reply observed matches_season d lo hi moves",
        "theorem strict_gain (d : Rat) (lo : 0 ≤ d) (hi : d ≤ 1) (rest : List Bool) :",
        "    earned observed d false (false :: rest) + (2 - d) ≤",
        "    earned observed d false (List.replicate (rest.length + 1) true) :=",
        "  first_year observed matches_season d lo hi rest",
        "theorem harvests (n : Nat) :",
        "    earned observed 1 false (waiting n) = 3 * (n : Rat) ∧",
        "    earned observed 1 false (List.replicate (2 * n) true) = 4 * (n : Rat) :=",
        "  two_years observed matches_season n",
        "#print axioms optimal", "#print axioms strict_gain", "#print axioms harvests",
    ]
    result = subprocess.run(LEAN, input=source + "\n" + "\n".join(proof) + "\n",
                            capture_output=True, text=True, timeout=60)
    out = result.stdout + result.stderr
    if result.returncode or "sorryAx" in out or "warning:" in out:
        raise AssertionError(out[:2000])
    print("Orchard. 8 observed transitions checked against the two-state model.")
    print(out.strip())


if __name__ == "__main__":
    run()
