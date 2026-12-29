"""A bounded follow-up. Compose two candidates' entry strategies with truthful bidding."""

from fractions import Fraction as F
from itertools import product

from las.best_response import best_response
from las.kernel import explore
from las.participation import export
from las.recruitment import Contest, seats
from las.source import entry


def truthful(player, prompt, menu, view):
    assert prompt == "bid"
    return {next(value for kind, name, value in view if name == "value"): 1}


def main():
    auction = entry("examples/las/auction.las").game
    assert all(best_response(auction, p, truthful).gain == 0 for p in auction.players)
    value = seats(export(auction), truthful)["A"].value
    fee = F(3, 16)
    assert value == F(1, 4)
    # If the rival applies with probability p, I win with probability 1-p/2.
    # Solve indifference and independently check the four pure profiles.
    mixed = 2 * (1 - fee / value)
    assert 0 < mixed < 1
    hiring = Contest(auction, "A", ("Kai", "Lee"), cost=fee)
    game = hiring.game
    explore(game)
    accepted = []
    for a, b in [*product((0, 1), repeat=2), (mixed, mixed)]:
        def apply(player, prompt, menu, view):
            rate = a if player == "Kai" else b
            return {"Apply": rate, "Pass": 1-rate}

        profile = hiring.profile(apply, truthful)
        if any(best_response(game, p, profile).gain for p in game.players):
            continue
        accepted.append((a, b))
        empty = sum((mass for o, _, mass in explore(game, profile)
                     if o.result[0][2] is None), F())
        assert empty == (1-a)*(1-b)
        print(f"Kai {a}, Lee {b}. Vacancy {empty}. No profitable unilateral deviation.")
    assert accepted == [(0, 1), (1, 0), (F(1, 2), F(1, 2))]


if __name__ == "__main__":
    main()
