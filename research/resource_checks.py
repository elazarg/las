"""Development checks for resource contracts. Run with python3 -m research.resource_checks."""

from dataclasses import replace
from fractions import Fraction
from random import Random

from examples.common import A, B, BUYER, COIN, LOT, SELLER
from examples.procedures.resources import (CARD, DECK, ESCROW, EXPERIMENTS, INSPECT,
                                           auction_review, inspect, peek, upgrade_review)
from las.kernel import Game, Show, Transfer, explore, law, play, uniform_draw
from las.procedural import build
from las.resources import at_most, exact, review
from research.procedural_checks import expect_invalid


def auction():
    sale = auction_review()
    assert sale.histories == 36 and sale.usage["rounds"] == exact(1)
    assert sale.requires == {(COIN, A): 2, (COIN, B): 1, (LOT, SELLER): 1}
    assert sale.knows["losing bid"] == set(sale.game.players)
    assert sale.receipts[A, 2].delta(COIN, A) == -2
    coarse = review(sale.game, classify=lambda r: r[2])
    expect_invalid(lambda: coarse.receipts[A].delta(COIN, A), "does not determine")
    expect_invalid(lambda: review(sale.game, limits={"rounds": exact(2)}), "observed 1")
    expect_invalid(lambda: review(sale.game, limits={"draws": at_most(1)}), "observed 2")

    upgraded = upgrade_review()
    assert upgraded.histories == 88 and upgraded.requires[COIN, B] == 2
    expect_invalid(lambda: review(upgraded.game, requires=sale.requires), "requires 2")
    for outcome, _, _ in explore(upgraded.game):
        _, _, winner, price, extra = outcome.result
        assert outcome.balance(COIN, winner) == 2 - price - extra
    expect_invalid(lambda: upgrade_review(False), "different next events")


def information():
    # A private exit tag must not help the player deduce the secret.
    def hidden():
        return (yield uniform_draw("secret", (0, 1)))

    game = Game((A,), {}, build(hidden)(), lambda _: (0,))
    facts = {"secret": lambda o: o.result}
    report = review(game, classify=lambda r: r, facts=facts)
    assert report.receipts[0].possibilities["secret"][A] == {2}
    expect_invalid(lambda: review(game, classify=lambda r: r, facts=facts,
                                  knows=lambda r: {"secret": (A,)}), "must be known")


def inspection():
    report = inspect("inspection")
    assert report.histories == 32
    for (holder, action), receipt in report.receipts.items():
        assert receipt.delta(CARD, DECK) == 0
        for player in (A, B):
            sees = player == holder and action == "Peek"
            assert receipt.possibilities["card"][player] == ({1} if sees else {2})
    assert report.requires[CARD, DECK] == 1

    def misuse(*effects):
        yield from effects

    def check(*effects):
        review(replace(report.game, program=build(misuse)(*effects), utility=lambda _: (0, 0)),
               rights=(peek,))

    pay = peek.give(A, peek.used)
    show = Show((A,), "card", 0)
    expect_invalid(lambda: check(pay, Show((B,), "card", 0)), "lacks a paid")
    expect_invalid(lambda: check(pay, show, show), "lacks a paid")
    expect_invalid(lambda: check(pay), "undelivered")
    expect_invalid(lambda: check(peek.expire(A), peek.give(peek.expired, A)), "cannot reclaim")
    expect_invalid(lambda: check(peek.give(A, B), pay), "unfunded")


def offer():
    report = inspect("offer")
    assert report.histories == 10 and report.usage["rounds"] == at_most(3)
    for outcome, _, _ in explore(report.game):
        status, price = outcome.result
        assert outcome.balance(LOT, ESCROW) == 0
        assert outcome.balance(LOT, BUYER) == (status == "Accepted")
        assert outcome.balance(COIN, SELLER) == (price if status == "Accepted" else 0)
        if status == "Expired":
            assert outcome.rounds == 3
    assert report.receipts["Expired", 1].rounds == exact(3)
    assert report.receipts["Accepted", 2].rounds == at_most(3)
    expect_invalid(lambda: review(report.game, changes=lambda _: {}), "unexpected balance")
    expect_invalid(lambda: review(report.game, limits={"decisions Buyer": at_most(1)}), "observed 2")

    def stranded():
        yield Transfer(LOT, SELLER, ESCROW, 1)
        return "Expired", 1

    broken = replace(report.game, program=build(stranded)())
    expect_invalid(lambda: review(broken, changes=lambda _: {}), "unexpected balance")


if __name__ == "__main__":
    auction()
    information()
    inspection()
    offer()
    for name in EXPERIMENTS:
        game = inspect(name).game
        distribution = law(game)
        assert sum(distribution.values()) == Fraction(1)
        assert play(game, lambda p, n, menu, v: menu[0], Random(0)) in distribution
    print("Funding, receipts, disclosure rights, hidden exits and offer deadlines passed.")
