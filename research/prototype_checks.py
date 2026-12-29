"""Semantic regressions for the language prototypes. Run as a module."""

from collections import Counter
from fractions import Fraction

from examples.common import A, B, BUYER, SELLER
from examples.components import tournament
from las.__main__ import LANGUAGES, check, example
from las.kernel import (Branch, Domain, Done, Game, InvalidGame, Parallel, Show, Step,
                        Transfer, equally_likely, explore, law, one, perform, uniform_draw)


def quality_from(view):
    return next(value for kind, name, value in view if (kind, name) == ("show", "quality"))


def claim_from(view):
    return next(value for kind, name, value in view if (kind, name) == ("show", "claim"))


def truthful_buy_high(player, name, menu, view):
    if name == "claim":
        return {quality_from(view): 1}
    return {"Buy" if claim_from(view) == "High" else "Pass": 1}


def expected(game, profile):
    totals = [Fraction() for _ in game.players]
    for (_, utility), mass in law(game, profile).items():
        for index, payoff in enumerate(utility):
            totals[index] += mass * payoff
    return tuple(totals)


def strategic_examples():
    for language in LANGUAGES:
        sale = example(language, "market")
        assert expected(sale, truthful_buy_high) == (Fraction(1, 2), Fraction(1, 2))
        for outcome, _, _ in explore(sale):
            assert all(name != "quality" for _, name, _ in dict(outcome.views)[BUYER])
            assert outcome.balance("Lot", SELLER) + outcome.balance("Lot", BUYER) == 1

        def truthful(player, name, menu, view):
            ((kind, label, value),) = view
            assert (kind, label) == ("show", "value")
            return {value: 1}

        auction = example(language, "auction")
        assert expected(auction, truthful) == (Fraction(1, 4), Fraction(1, 4), Fraction(5, 4))
        quota = example(language, "quota")
        assert Counter(o.result for o, _, _ in explore(quota)) == {0: 3, 1: 1}

    wrapper = example("components", "parallel")
    native = Game(wrapper.players, wrapper.funds, tournament(), wrapper.utility)
    assert law(wrapper) == law(native)
    for outcome, _, _ in explore(native):
        for p, view in outcome.views:
            assert sum(kind == "show" for kind, _, _ in view) == 1


def rejected(program, players, funds, message):
    game = Game(players, funds, program, lambda _: (0,) * len(players))
    try:
        explore(game)
    except InvalidGame as error:
        assert message in str(error), error
    else:
        raise AssertionError(f"expected rejection containing {message!r}")


def invalid_models():
    def secret_menu(secret):
        return perform(one(A, "bid", Domain(int, tuple(range(secret + 1)))))

    rejected(Step(uniform_draw("reserve", (1, 2)), secret_menu),
             (A,), {}, "different next events")
    rejected(Step(uniform_draw("secret", (0, 1)), lambda secret:
                  perform(one(A, "bid", Domain(int, (0,)))) if secret else Done(None)),
             (A,), {}, "different next events")
    rejected(perform(Transfer("Coin", A, B, 2)), (A, B), {("Coin", A): 1, ("Coin", B): 0},
             "unfunded")
    rejected(perform(Parallel((Branch((A,), (), perform(Show((B,), "secret", 2))),
                               Branch((B,), (), Done(None))))),
             (A, B), {}, "outside player scope")

    # The same apparent policy passes on the first reply but returns bool for the
    # other player. Bool and int must remain distinct on the wire.
    def wrong_type(player, name, menu, view):
        return equally_likely(player, name, menu, view) if player == "Even" else {False: 1}

    try:
        law(example("procedural", "odds"), wrong_type)
    except InvalidGame as error:
        assert "invalid strategy" in str(error)
    else:
        raise AssertionError("accepted a bool as an integer action")


if __name__ == "__main__":
    check()
    strategic_examples()
    invalid_models()
    print("Role-local strategy, settlement, and rejection checks passed.")
