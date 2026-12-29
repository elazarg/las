"""Follow-up. Same game, same people, same expected number of rivals."""

from fractions import Fraction as F

from las.best_response import best_response, expected
from las.participation import export
from las.recruitment import Contest, seats, win_chance
from las.source import entry


def main():
    sale = entry("examples/las/auction.las").game
    base = export(sale)
    seat = seats(base)["A"]
    uniform_value = base.against(at=None).replies["A"].baseline
    fee = F(3, 8)
    hiring = Contest(sale, "A", ("Me", "Kai", "Lee"), cost=fee)
    interface = export(hiring.game)
    print(f"Seat value {seat.value}. Application cost {fee}. {interface.histories} histories.")
    half = F(1, 2)
    for kai, lee in [(1, 0), (half, half)]:
        def apply(p, label, menu, view):
            rate = {"Me": half, "Kai": kai, "Lee": lee}[p]
            return {"Apply": rate, "Pass": 1 - rate}

        rivals = {0: (1-kai)*(1-lee), 1: kai*(1-lee) + lee*(1-kai), 2: kai*lee}
        assert sum(n*w for n, w in rivals.items()) == 1
        chance = win_chance(rivals)
        delta = seat.advantage(chance=chance, cost=fee, outside=0)
        profile = hiring.profile(apply)
        report = interface.against(profile)
        offer, = (o for o in report.offers if o.player == "Me")
        assert offer.advantage("Apply", "Pass") == delta
        full = best_response(hiring.game, "Me", profile)
        assert full.value == max(delta, 0)
        # Baseline bids uniformly if appointed. The offer values optimize bids.
        assert full.baseline == (chance * uniform_value - fee) / 2
        assert full.baseline == report.replies["Me"].baseline
        assert expected(hiring.game, report.replies["Me"].against(profile))["Me"] == full.value
        action = full.choices[offer.view]
        assert action == ("Apply" if delta > 0 else "Pass")
        print(f"Kai {kai}, Lee {lee}. Selection if applying {chance}. "
              f"Apply minus pass {delta}. Best choice {action}.")


if __name__ == "__main__":
    main()
