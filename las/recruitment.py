"""Offer one role in an existing game by fair lottery among willing candidates."""

import argparse
from dataclasses import dataclass
from fractions import Fraction as F

from las.forms import procedure
from las.kernel import (Domain, Done, Game, InvalidGame, Request, Round, Show, bind,
                        equally_likely, uniform_draw)
from las.participation import export
from las.together import Together


def _number(x):
    if type(x) not in (int, F):
        raise InvalidGame("expected an integer or Fraction")
    return F(x)


def _probability(x):
    if not 0 <= _number(x) <= 1:
        raise InvalidGame("invalid probability")
    return F(x)


def win_chance(rivals):
    """rivals[k] is the conditional probability of k competing applications."""
    if (not rivals or any(type(k) is not int or k < 0 for k in rivals)
            or sum(map(_probability, rivals.values())) != 1):
        raise InvalidGame("expected a probability law on nonnegative counts")
    return sum(F(p, k + 1) for k, p in rivals.items())


def independent_pool(size, rate):
    """Probability of winning if I apply. Size includes me."""
    if type(size) is not int or size < 1:
        raise InvalidGame("pool must include at least the candidate")
    p = _probability(rate)
    return (1 - (1 - p)**size) / (size * p) if p else F(1)


@dataclass(frozen=True)
class Seat:
    value: F

    def advantage(self, *, outside, cost, chance):
        """Apply minus pass. The application cost is paid even on a lost lottery."""
        if _number(cost) < 0:
            raise InvalidGame("application cost must be nonnegative")
        return _probability(chance) * (self.value - _number(outside)) - cost


def seats(interface, profile=equally_likely):
    """Price each role once under fixed, role-local opponent strategies."""
    return {p: Seat(r.value) for p, r in interface.against(profile, at=None).replies.items()}


class Contest:
    """Executable reference for a finite candidate pool, with independent private alternatives.

    The winning candidate uses the original role's funded accounts and utility.
    Other candidates keep their outside option. Incumbents get zero on vacancy.
    Application cost is a utility cost, not a payment from the game's ledger.
    """

    def __init__(self, game, role, candidates, *, outside=(0,), cost=0):
        people, options = tuple(candidates), tuple(outside)
        if (role not in game.players or not people or len(set(people)) != len(people)
                or set(game.players).intersection(people)
                or not all(type(p) is str and p for p in people)):
            raise InvalidGame("supply an existing role and distinct new candidate names")
        if (not options or len(set(options)) != len(options) or _number(cost) < 0
                or any(type(x) not in (int, F) for x in options)):
            raise InvalidGame("supply distinct outside values and a nonnegative cost")
        incumbents = tuple(p for p in game.players if p != role)
        roster = people + incumbents
        tables = {p: Together(play=game, seats={"play": {role: p}}) for p in people}
        self.people = people
        self.tables = tables

        def invite():
            alternatives = []
            for p in people:
                x = yield uniform_draw("outside", options)
                alternatives.append(x)
                yield Show((p,), "outside", x)
            menu = Domain(str, ("Apply", "Pass"))
            decisions = yield Round(tuple(Request(p, "apply", menu) for p in people))
            applicants = tuple(p for p, a in zip(people, decisions) if a == "Apply")
            winner = None
            if applicants:
                winner = yield uniform_draw("lottery", applicants)
            yield Show(roster, "appointed", winner)
            return tuple(alternatives), applicants, winner

        def start(result):
            winner = result[2]
            if winner is None:
                return Done((result, None))
            return bind(tables[winner].game.program, lambda record: Done((result, record)))

        def utility(outcome):
            (alternatives, applicants, winner), record = outcome.result
            values = dict.fromkeys(incumbents, 0) | dict(zip(people, alternatives))
            if winner is not None:
                original = dict(record)["play"]
                for name, u in zip(game.players, game.utility(original), strict=True):
                    values[winner if name == role else name] = u
            for p in applicants:
                values[p] -= cost
            return tuple(values[p] for p in roster)

        funds = tables[people[0]].game.funds
        self.game = Game(roster, funds, bind(procedure(invite), start), utility)

    def profile(self, entry=equally_likely, play=equally_likely):
        """Use original local strategies after the public appointment."""
        policies = {p: table.independent(play=play) for p, table in self.tables.items()}

        def policy(p, label, menu, view):
            if label == "apply":
                return entry(p, label, menu, view)
            index = 2 if p in self.people else 0
            winner = view[index][2]
            return policies[winner](p, label, menu, view[index + 1:])

        return policy


def main():
    from las.source import entry

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    parser.add_argument("--game")
    parser.add_argument("--role", required=True)
    parser.add_argument("--pool", type=int, nargs="+", required=True, help="sizes, including me")
    parser.add_argument("--rate", default="1", help="rivals' independent application probability")
    parser.add_argument("--outside", default="0")
    parser.add_argument("--cost", default="0")
    args = parser.parse_args()
    try:
        prices = seats(export(entry(args.file, args.game).game))
        if args.role not in prices:
            raise InvalidGame(f"expected a role in {tuple(prices)}")
        seat = prices[args.role]
        print(f"{args.role} is worth {seat.value} against uniform incumbent play.")
        print("Pool     Chance if applying     Apply minus pass")
        for n in args.pool:
            w = independent_pool(n, F(args.rate))
            delta = seat.advantage(outside=F(args.outside), cost=F(args.cost), chance=w)
            print(f"{n:4} {str(w):>22} {str(delta):>20}")
    except (ValueError, ZeroDivisionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
