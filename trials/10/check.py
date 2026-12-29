"""Check the three translations against explicit LAS and direct finite specifications."""

from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from pathlib import Path

from las import blocks, source
from las.best_response import best_response, expected
from las.forms import procedure
from las.kernel import Game, equally_likely, explore
from .development import signature


HERE = Path(__file__).parent
ROOT = Path("examples/las")
PLAYERS = ("Left", "Right")
BITS = (False, True)


def experiment(name, manual):
    modules = blocks.load(ROOT / (name + ".las"))
    game = modules[name].game
    assert signature(game) == signature(manual[name].game)
    return game, modules


def mail(manual):
    game, _ = experiment("mail", manual)
    menus, outcomes = signature(game)
    assert set(menus) == {(p, (("show", "mail", signal),))
                          for p in game.players for signal in ("Quiet", "Message")}
    assert set(menus.values()) == {("act", ("Stay", "Go"))}
    actual = Counter()
    for (o, u, mass), count in outcomes.items():
        assert o.rounds == 1
        pair = tuple((history[0][2], history[1][2]) for _, history in o.views)
        actual[pair, u, mass] += count
    target = Counter()
    for signals in (("Quiet", "Quiet"), ("Message", "Quiet"), ("Message", "Message")):
        for moves in product(("Go", "Stay"), repeat=2):
            success = signals[0] == "Message" and all(m == "Go" for m in moves)
            net = tuple(0 if m == "Stay" else (1 if success else -2) for m in moves)
            target[tuple(zip(signals, moves)), net, F(1, 12)] += 1
    assert target == actual

    def go_on_message(p, label, menu, view):
        return {"Go" if view[0][2] == "Message" else "Stay": 1}

    response = best_response(game, "First", go_on_message)
    assert response.baseline == F(-1, 3) and response.value == 0
    assert set(response.choices.values()) == {"Stay"}
    assert expected(game, response.against(go_on_message))["First"] == 0
    print("ElectronicMail: 12 histories, 4 decision views. First improves from -1/3 to 0.")


def bits(manual):
    game, modules = experiment("two_bits", manual)
    menus, _ = signature(game)
    assert menus == {(p, ()): ("bit", BITS) for p in PLAYERS}
    # Evaluate the procedure itself so that its pair result is checked before
    # adding any utility or converting it to the two standalone client games.
    pair = Game(PLAYERS, {}, procedure(modules["pair"].run, *PLAYERS), lambda _: (0, 0))
    observed = Counter()
    for o, u, w in explore(pair, equally_likely):
        assert o.rounds == 1 and o.result == tuple(v[0][2] for _, v in o.views)
        assert all(len(v) == 1 for _, v in o.views)
        observed[o.result, w] += 1
    assert observed == Counter((xy, F(1, 4)) for xy in product(BITS, repeat=2))
    assert signature(modules["agreement"].game) == signature(manual["agreement"].game)
    assert expected(modules["agreement"].game) == {p: F(1, 2) for p in PLAYERS}
    print("FOSG: 4 ordered outcomes, 2 decision views. Neutral and agreement callers matched.")


def histories(state, steps, records=(), probability=F(1)):
    if not steps:
        yield records, probability
        return
    for x, y in product(BITS, repeat=2):
        successors = BITS if x != y else (not state,)
        for z in successors:
            yield from histories(z, steps-1, records + ((state, x, y, z),),
                                 probability / (4 * len(successors)))


def stochastic(manual):
    _, modules = experiment("stochastic", manual)

    def instantiate(lib, start, n):
        program = procedure(lib["play_steps"].run, *PLAYERS, start, tuple(range(n)))
        return Game(PLAYERS, {}, program, lambda o: o.result)

    for n in range(4):
        for initial in BITS:
            game = instantiate(modules, initial, n)
            menus, results = signature(game)
            assert (menus, results) == signature(instantiate(manual, initial, n))
            target, observed = Counter(), Counter()
            decision_views = {}
            for records, prob in histories(initial, n):
                for k, player in enumerate(PLAYERS, 1):
                    view = ()
                    for r in records:
                        decision_views[player, view] = "bit", BITS
                        view += (("answer", "bit", r[k]), ("show", "record", r))
                averages = tuple(F(sum(r[0] == r[k] for r in records), n or 1) for k in (1, 2))
                target[records, prob, averages] += 1
            assert menus == decision_views
            for (o, u, w), count in results.items():
                assert o.rounds == n
                left, right = (tuple(value for kind, _, value in v if kind == "show")
                               for _, v in o.views)
                assert left == right and len(left) == n
                observed[left, w, tuple(F(x, n or 1) for x in u)] += count
            assert observed == target and observed.total() == 6**n
        print(f"StochasticUniform: both starts, horizon {n}, {observed.total()} histories each, "
              f"{len(menus)} decision views each. Checked averages from totals.")


def main():
    for manifest in ("frozen.sha256", "first-run.sha256"):
        for line in (HERE / manifest).read_text().splitlines():
            digest, name = line.split()
            assert sha256(Path(name).read_bytes()).hexdigest() == digest, name
    manual = source.load(HERE / "manual.las")
    mail(manual)
    bits(manual)
    stochastic(manual)


if __name__ == "__main__":
    main()
