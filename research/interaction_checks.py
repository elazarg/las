"""Exact finite witnesses for docs/typing-game-programs.md. Run with Python 3."""

from collections import Counter
from fractions import Fraction
from itertools import product


BITS = (0, 1)
POLICIES = tuple(product(BITS, repeat=2))
HALF = Fraction(1, 2)


def sale_payoffs(quality, claim, buy, lying_cost):
    seller = buy - lying_cost * int(claim != quality)
    buyer = buy * (2 * quality - 1)
    return seller, buyer


def expected_sale(sender, receiver, lying_cost):
    totals = [0, 0]
    for quality in BITS:
        claim = sender[quality]
        payoffs = sale_payoffs(quality, claim, receiver[claim], lying_cost)
        for role, utility in enumerate(payoffs):
            totals[role] += utility
    return tuple(HALF * total for total in totals)


def check_signaling():
    truthful = (0, 1)
    buy_on_high = (0, 1)
    for cost in (0, HALF, 1, 2):
        seller, buyer = expected_sale(truthful, buy_on_high, cost)
        seller_gain = max(expected_sale(other, buy_on_high, cost)[0]
                          for other in POLICIES) - seller
        buyer_gain = max(expected_sale(truthful, other, cost)[1]
                         for other in POLICIES) - buyer
        assert seller_gain == HALF * max(1 - cost, 0)
        assert buyer_gain == 0
        print(f"Claim game, cost {cost}: gains over truthful/buy-on-high "
              f"seller {seller_gain}, buyer {buyer_gain}")


def check_prompt_locality():
    # The buyer starts with the same view at both reserve values. Generate
    # the authorized view before attaching any candidate implementation menu.
    reserves = (1, 2)
    fixed_menu = tuple(range(3))
    for show_reserve in (False, True):
        for adaptive_menu in (False, True):
            menus_by_view = {}
            for reserve in reserves:
                view = (reserve,) if show_reserve else ()
                menu = tuple(range(reserve + 1)) if adaptive_menu else fixed_menu
                menus_by_view.setdefault(view, set()).add(menu)
            uniform = all(len(menus) == 1 for menus in menus_by_view.values())
            assert uniform == (show_reserve or not adaptive_menu)
    print("Menus: a reserve-dependent upper bound distinguishes hidden reserves 1 and 2")


def check_transcript_leak():
    transcripts = [{(pad, pad ^ secret) for pad in BITS} for secret in BITS]
    for position in (0, 1):
        marginals = [Counter(pair[position] for pair in law) for law in transcripts]
        assert marginals[0] == marginals[1] == Counter(BITS)
    assert transcripts[0].isdisjoint(transcripts[1])
    assert all(x ^ y == secret for secret, law in enumerate(transcripts)
               for x, y in law)
    print("Transcripts: two fair marginals disclose the bit jointly, with certainty")


def check_joint_decision():
    # Bob guesses one bit. Ana wins exactly on (x,y) = (1-g,1-g).
    paired = {(0, 0): HALF, (1, 1): HALF}
    independent = {pair: HALF * HALF for pair in POLICIES}
    for law, expected in ((paired, HALF), (independent, HALF * HALF)):
        guarantee = min(law.get((1 - guess, 1 - guess), 0) for guess in BITS)
        assert guarantee == expected
    print("One player, two fields: fair paired bits secure 1/2; independent fair bits secure 1/4")


def check_monty():
    # Guest picked 0. If the car is there, t is the host's probability of
    # opening door 2. Otherwise the host has exactly one legal door.
    for t in (0, HALF, 1):
        runs = []
        for car in range(3):
            p_open_two = {0: t, 1: 1, 2: 0}[car]
            for door, probability in ((1, 1 - p_open_two), (2, p_open_two)):
                if probability:
                    assert door != car
                    runs.append((door, car, Fraction(probability, 3)))
        switch_wins = sum(mass for _, car, mass in runs if car != 0)
        opened_two = sum(mass for door, _, mass in runs if door == 2)
        switch_and_two = sum(mass for door, car, mass in runs if door == 2 and car != 0)
        assert switch_wins == Fraction(2, 3)
        assert switch_and_two / opened_two == Fraction(1, 1 + t)
        print(f"Monty, tie probability {t}: switch wins {switch_wins}; "
              f"given door 2 opened, {switch_and_two / opened_two}")


def check_solvency():
    budget = 2
    for fee in (0, 1):
        overdrafts = []
        for a, b in product(range(budget + 1), repeat=2):
            price = min(a, b) + fee
            final = (budget - price, budget, price)  # winner, loser, seller
            assert sum(final) == 2 * budget
            if min(final) < 0:
                overdrafts.append((a, b))
        assert overdrafts == ([(2, 2)] if fee else [])
    print("Settlement: a one-coin surcharge overdraws at bids (2, 2) despite conserving cash")


def check_discounting():
    # Same duration and reward marginals in both games, with different pairing.
    early_prize = ((1, 2), (2, 0))
    late_prize = ((1, 0), (2, 2))
    values = [sum(HALF * HALF**duration * reward for duration, reward in cases)
              for cases in (early_prize, late_prize)]
    assert values == [HALF, HALF * HALF]
    print("Discounting: same duration and reward marginals, present values 1/2 and 1/4")


if __name__ == "__main__":
    check_signaling()
    check_prompt_locality()
    check_transcript_leak()
    check_joint_decision()
    check_monty()
    check_solvency()
    check_discounting()
