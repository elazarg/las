"""Independent reference checks for the two invitation interfaces."""

from fractions import Fraction as F
from itertools import product

from las.best_response import best_response, expected
from las.kernel import equally_likely, explore
from las.participation import export, first_with_probability
from las.recruitment import Contest, independent_pool, seats


def replay(game, profile, report):
    for p, response in report.replies.items():
        full = best_response(game, p, profile)
        assert (response.value, response.baseline) == (full.value, full.baseline)
        assert expected(game, response.against(profile))[p] == response.value


def biased(p, label, menu, view):
    total = len(menu) * (len(menu) + 1) // 2
    return {v: F(i, total) for i, v in enumerate(menu, 1)}


def contest(game, role, players=("X", "Y"), options=(0,), cost=F(1, 3)):
    # Export the seat before introducing candidates. Compare the scalar prediction,
    # the exported full contest, and fresh optimization on its executable tree.
    prices = export(game)
    hiring = Contest(game, role, players, outside=options, cost=cost)
    interface = export(hiring.game)
    for play, rate in ((equally_likely, F(0)), (equally_likely, F(1)),
                       (biased, F(1, 3))):
        price = seats(prices, play)[role]
        chance = independent_pool(len(players), rate)
        entry = first_with_probability("apply", rate)
        profile = hiring.profile(entry, play)
        report = interface.against(profile)
        assert len(report.offers) == len(players) * len(options)
        for offer in report.offers:
            x = offer.view[0][2]
            assert offer.probability == F(1, len(options))
            assert offer.values["Pass"] == x
            predicted = price.advantage(outside=x, cost=cost, chance=chance)
            assert offer.advantage("Apply", "Pass") == predicted

        # The candidate can change entry AND all subsequent moves. Every other
        # applicant and incumbent stays fixed. Optimize by the original solver.
        player = players[0]
        full = best_response(hiring.game, player, profile)
        response = report.replies[player]
        assert (response.value, response.baseline) == (full.value, full.baseline)
        assert expected(hiring.game, response.against(profile))[player] == full.value
        for action in ("Apply", "Pass"):
            def forced(p, label, menu, view):
                if p == player and label == "apply":
                    return {action: 1}
                return full.against(profile)(p, label, menu, view)

            # The original solver probes all own actions including off-support moves.
            totals = dict.fromkeys(options, F())
            for outcome, u, mass in explore(hiring.game, forced):
                x = dict(outcome.views)[player][0][2]
                totals[x] += mass * u[0] * len(options)
            for offer in report.offers:
                if offer.player == player:
                    assert totals[offer.view[0][2]] == offer.values[action]
    return interface.histories


def brute(game, offer, profile):
    """Check one invitation by enumerating later pure plans, including unseen states."""
    p = offer.player
    index = game.players.index(p)
    menus = {}

    def record(actor, label, menu, view):
        if actor == p and view[:len(offer.view)] == offer.view:
            menus[view] = menu
        return equally_likely(actor, label, menu, view)

    explore(game, record)
    best = {}
    for choices in product(*menus.values()):
        policy = dict(zip(menus, choices))
        def candidate(actor, label, menu, view):
            if actor == p and view in policy:
                return {policy[view]: 1}
            return profile(actor, label, menu, view)
        total = reach = F()
        for o, u, mass in explore(game, candidate):
            history = dict(o.views)[p]
            n = len(offer.view)
            if history[:n] == offer.view and len(history) > n and history[n][:2] == ("answer", offer.prompt):
                total += mass * u[index]
                reach += mass
        assert reach == offer.probability
        if reach:
            move = policy[offer.view]
            best[move] = max(best.get(move, total/reach), total/reach)
    assert (best or None) == offer.values
