"""Feed actual LAS paths to the Lean row theorem. Only numbers enter the Lean file."""

from collections import defaultdict
from pathlib import Path
import subprocess

from las import api, audit
from las.contracts import contract, project
from las.values import key

ROOT = Path("examples")
LEAN = ["lean", "+leanprover/lean4:v4.37.1", "--stdin"]


def evidence(original, candidate):
    left, right = contract(original), contract(candidate)
    assert left.players == right.players and left.funds == right.funds
    assert {k: key(m) for k, m in left.menus.items()} == {k: key(m) for k, m in right.menus.items()}
    ids = {}
    rows = {}

    def moves(views):
        for p, view in views:
            for i, (kind, name, value) in enumerate(view):
                if kind != "answer":
                    continue
                before = audit.View(view[:i])
                label, menu = left.menus[p, before]
                assert label == name and key(value) in key(menu)
                slot = p, before, label, key(menu), key(value)
                yield p, name, value, ids.setdefault(slot, len(ids))

    for build, game in enumerate((original, candidate)):
        def terminal(outcome, utility, chance, rounds):
            result = project(outcome, utility, rounds)
            if result not in rows:
                recovered = [n for *_, n in moves(result.views)]
                rows[result] = (recovered, [], [])
            # Replay in the referee's actual order. In contrast, recovered
            # above concatenates the ordered answers of each player.
            local = defaultdict(list)
            for p, label, value, n in moves(outcome.views):
                local[p].append((label, key(value), n))
            actual = []
            for event in outcome.trace:
                if len(event) == 4 and event[1] == "answer":
                    p, _, prompt, value = event
                    label, x, n = local[p].pop(0)
                    assert (label, x) == (prompt, key(value))
                    actual.append(n)
            assert not any(local.values())
            rows[result][1 + build].append((chance, actual))
        audit.check(game, terminal=terminal)
    return list(rows.values())


def instance(rows, equal):
    def paths(ps):
        terms = [f"⟨{w.numerator}/{w.denominator}, {ms}⟩" for w, ms in ps]
        return "[" + ", ".join(terms) + "]"

    # Declare each group separately so the kernel checks small finite goals.
    for i, (observed, old, new) in enumerate(rows):
        yield f"def r{i} : Row Nat Nat := ⟨{i}, {observed}, {paths(old)}, {paths(new)}⟩"
    if not equal:
        yield "theorem changed : ¬ r0.Valid := by decide +kernel"
        yield "#print axioms changed"
        return
    for i in range(len(rows)):
        yield f"theorem h{i} : r{i}.Valid := by decide +kernel"
    refs = ", ".join(f"r{i}" for i in range(len(rows)))
    proofs = ", ".join(f"h{i}" for i in range(len(rows)))
    yield f"def rows := [{refs}]"
    yield "theorem stable (σ τ : Nat → Rat) (k : Nat → Rat) :"
    yield "    total rows Row.original τ k - total rows Row.original σ k ="
    yield "    total rows Row.candidate τ k - total rows Row.candidate σ k := by"
    yield "  apply gain"
    yield f"  simp only [rows, List.forall_mem_cons, List.not_mem_nil, {proofs}]"
    yield "  simp"
    yield "#print axioms stable"


def verify(name, rows, equal):
    code = Path(__file__).with_name("Contracts.lean").read_text()
    body = "\n".join(instance(rows, equal))
    result = subprocess.run(LEAN, input=code + "\nopen LAS\n" + body + "\n",
                            capture_output=True, text=True, timeout=120)
    if result.returncode != 0 or "warning:" in result.stdout or "sorryAx" in result.stdout:
        raise AssertionError((result.stdout + result.stderr)[:2000])
    print(name, len(rows), "rows.", result.stdout.strip())


def run():
    file = ROOT / "las/open_bids.las"
    old = ROOT / "las/orders.las"
    base = api.entry(file).game
    for provider in ("split", "swapped"):
        path = ROOT / f"library/orders_{provider}.las"
        other = api.entry(file, replacement=(old, path)).game
        rows = evidence(base, other)
        if provider == "split":
            assert len(rows) == 64
            assert all(len(old_paths) == 1 and len(new_paths) == 4
                       and all(path == moves[::-1] for _, path in new_paths)
                       for moves, old_paths, new_paths in rows)
            verify(provider, rows, True)
        else:
            witness = next(row for row in rows if row[1] and not row[2])
            verify(provider, [witness], False)


if __name__ == "__main__":
    run()
