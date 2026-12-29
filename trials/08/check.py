"""Compare an entry game reduced to continuation values with the entire LAS program."""

from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from pathlib import Path

from las.best_response import best_response, expected
from las.kernel import Transfer, explore
from las.source import load


PEOPLE = ("Ada", "Bo")


def seen(view, label):
    values = [value for kind, name, value in view if kind == "show" and name == label]
    assert len(values) == 1, (view, label)
    return values[0]


def strategy(a, b):
    """Each entry probability is constant or a function of privately known cost."""
    accept = dict(zip(PEOPLE, (a, b)))

    def policy(p, prompt, menu, view):
        if prompt == "service":
            cost = seen(view, "cost")
            _, bond = seen(view, "terms")
            return {"Complete" if 6 - cost > -bond else "Abandon": 1}
        assert prompt in ("move", "apply")
        prob = accept[p]
        if callable(prob):
            prob = prob(seen(view, "cost"))
        return {menu[0]: prob, "Pass": 1 - prob}

    return policy


def audit(game, bond):
    assert game.players == PEOPLE
    paths = explore(game)
    for outcome, utility, _ in paths:
        views = dict(outcome.views)
        worker = seen(views["Ada"], "appointed")
        assert worker == seen(views["Bo"], "appointed")
        terms = ("maintenance", bond)
        assert all(seen(view, "terms") == terms for view in views.values())
        moves = [(e[0], e[2], e[3]) for e in outcome.trace if e[1:2] == ("answer",)]
        volunteers = {p for p, label, v in moves if v in ("Apply", "Take")}
        assert (worker in volunteers) if volunteers else worker is None
        work = [(p, action) for p, label, action in moves if label == "service"]
        transfers = [e[0] for e in outcome.trace if isinstance(e[0], Transfer)]
        assert outcome.balance("Coin", "Escrow") == 0
        if worker is None:
            assert not work and not transfers and utility == (0, 0)
            continue
        assert len(work) == 1 and work[0][0] == worker
        complete = work[0][1] == "Complete"
        target = worker if complete else "Sink"
        assert transfers == [Transfer("Coin", worker, "Escrow", bond),
                             Transfer("Coin", "Escrow", target, bond)]
        assert outcome.balance("Coin", "Sink") == (0 if complete else bond)
        for person, payoff in zip(PEOPLE, utility, strict=True):
            delta = outcome.balance("Coin", person) - 6
            if person != worker:
                assert delta == 0
            effort = seen(views[worker], "cost") if complete and person == worker else 0
            assert payoff == delta + (6 if complete else 0) - effort
    return len(paths)


def summary(bond):
    # Compute the continuation from the rules alone, before considering entry.
    work = [6 - cost for cost in (0, 11)]
    own = sum(max(x, -bond) for x in work) * F(1, 2)
    other = 6 * sum(x > -bond for x in work) * F(1, 2)
    return 0, own, other


def reduced(rule, bond, a, b):
    empty, own, other = summary(bond)
    if rule == "lottery":
        wa, wb = a * (1 - F(b, 2)), b * (1 - F(a, 2))
    elif rule == "queue":
        wa, wb = a, (1 - a) * b
    else:
        assert rule == "one"
        wa, wb = F(a, 2), F(b, 2)
    return {"Ada": own * wa + other * wb + empty * (1 - wa - wb),
            "Bo": other * wa + own * wb + empty * (1 - wa - wb)}


def verify_equilibrium(game, profile):
    appointed = completed = F()
    for player in PEOPLE:
        # Deviations can change entry, service and every off-path choice together.
        assert best_response(game, player, profile).gain == 0
    for o, _, mass in explore(game, profile):
        worker = seen(dict(o.views)["Ada"], "appointed")
        if worker is not None:
            appointed += mass
            if ("answer", "service", "Complete") in dict(o.views)[worker]:
                completed += mass
    return appointed, completed / appointed, completed


def late_cost(game, rule, bond):
    paths = audit(game, bond)
    equilibria = []
    for a, b in product((0, 1), repeat=2):
        profile = strategy(a, b)
        payoffs = expected(game, profile)
        assert payoffs == reduced(rule, bond, a, b)
        gains = []
        for player in PEOPLE:
            alternative = (1-a, b) if player == "Ada" else (a, 1-b)
            best = max(payoffs[player], reduced(rule, bond, *alternative)[player])
            response = best_response(game, player, profile)
            assert best == response.value
            gains.append(response.gain)
        if not any(gains):
            equilibria.append((a, b))

    _, own, other = summary(bond)
    if rule == "lottery":
        assert equilibria == [(0, 1), (1, 0)]
        assert 0 < own < other
        p = 2 * own / (own + other)
        a, b = p, p
        for pure in (0, 1):
            assert reduced(rule, bond, pure, p)["Ada"] == p * other
        for x, y in equilibria:
            assert verify_equilibrium(game, strategy(x, y)) == (1, other/6, other/6)
    elif rule == "queue":
        # If Ada takes the job, Bo's threat to refuse is never tested.
        # Force Ada to pass and compare both continuations at Bo's actual turn.
        assert equilibria == [(0, 1), (1, 0)]
        assert (expected(game, strategy(0, 1))["Bo"] >
                expected(game, strategy(0, 0))["Bo"])
        assert (expected(game, strategy(0, 1))["Ada"] >
                expected(game, strategy(1, 1))["Ada"])
        a, b = 0, 1
    else:
        assert equilibria == [(1, 1)]
        a, b = 1, 1

    profile = strategy(a, b)
    assert expected(game, profile) == reduced(rule, bond, a, b)
    result = verify_equilibrium(game, profile)
    if rule != "lottery":
        assert result == (1, other/6, other/6)
    print(f"{rule:8} {bond}   {paths:2}   {str(a):>5} {str(b):>5}  " +
          " ".join(f"{str(n):>9}" for n in result))
    return result


def early_cost(game):
    paths = audit(game, 6)

    def accept(cost):
        return int(cost == 0)

    profile = strategy(accept, accept)
    result = verify_equilibrium(game, profile)
    assert result == (F(3, 4), 1, F(3, 4))
    for person in PEOPLE:
        for cost, gain in ((0, 3), (11, F(-21, 4))):
            values = []
            for choice in (0, 1):
                policy = strategy(*[choice if p == person else accept for p in PEOPLE])
                total = mass = F()
                for o, u, w in explore(game, policy):
                    if seen(dict(o.views)[person], "cost") == cost:
                        total += w * u[PEOPLE.index(person)]
                        mass += w
                assert mass == F(1, 2)
                values.append(total / mass)
            assert values[1] - values[0] == gain
    assert reduced("lottery", 6, F(1, 2), F(1, 2)) != expected(game, profile)
    print(f"Private cost before entry, {paths} histories. Apply minus pass: 3 at 0, -21/4 at 11.")
    print("Completion 3/4. The unconditional late-cost summary no longer works.")


def main():
    for file in ("trials/07/frozen.sha256", "trials/08/frozen.sha256"):
        for line in Path(file).read_text().splitlines():
            digest, name = line.split()
            assert sha256(Path(name).read_bytes()).hexdigest() == digest
    games = load("examples/las/maintenance.las")
    print("rule     bond paths   Ada    Bo     filled   if full   complete")
    results = {}
    for rule, bond in product(("lottery", "queue", "one"), (1, 6)):
        results[rule, bond] = late_cost(games[f"{rule}{bond}"].game, rule, bond)
    weak, strong = results["lottery", 1], results["lottery", 6]
    assert weak == (F(120, 121), F(1, 2), F(60, 121))
    assert strong == (F(48, 169), 1, F(48, 169))
    assert weak[1] < strong[1] and weak[2] > strong[2]
    print("Each lottery also has two pure entry equilibria with one designated volunteer.")
    print("The queue has two Nash entry profiles. Only pass then take survives backward induction.")
    print("All 24 pure entry profiles matched the reduced payoffs and best values.")
    early_cost(games["informed6"].game)


if __name__ == "__main__":
    main()
