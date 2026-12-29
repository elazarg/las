"""Compare the procedural variants and test the interactions distinguishing them."""

from fractions import Fraction

from examples.common import A, B, BIT, COIN, LOT, SELLER
from las.__main__ import PROCEDURES, check, example
from las.kernel import Domain, Game, InvalidGame, Request, equally_likely, explore, law, uniform_draw
from las.procedural import Audience, Asset, Payments, Player, Table, Task, build, join, seal
from las.statements import compile_procedures


def expect_invalid(operation, message):
    try:
        operation()
    except InvalidGame as error:
        assert message in str(error), error
    else:
        raise AssertionError(f"expected InvalidGame containing {message!r}")


def expected(game, profile):
    return sum(payoffs[-1] * chance for (_, payoffs), chance in law(game, profile).items())


def publication_and_strategy():
    def public_guess():
        table = Table((A, B))
        bit = yield from table.ask(A, "bit", BIT)
        guess = yield from table.ask(B, "guess", BIT, publish=False)
        return int(bit == guess)

    def sealed_guess():
        envelopes = yield from seal(Request(A, "bit", BIT), Request(B, "guess", BIT))
        return envelopes.resolve(lambda bit, guess: int(bit == guess))

    def copy_if_visible(player, name, menu, view):
        if player == B:
            for kind, label, value in view:
                if (kind, label) == ("show", "bit"):
                    return {value: 1}
        return equally_likely(player, name, menu, view)

    def game(body):
        return Game((A, B), {}, build(body)(), lambda outcome: (0, outcome.result))

    assert expected(game(public_guess), copy_if_visible) == 1
    assert expected(game(sealed_guess), copy_if_visible) == Fraction(1, 2)


def scope_and_client():
    def scope_game():
        audience = Audience((A, B))
        with audience.to(A):
            yield audience.show("private", 1)
        yield audience.show("public", 2)
        return ()

    branches = explore(Game((A, B), {}, build(scope_game)(), lambda _: (0, 0)))
    outcome, _, _ = branches[0]
    views = dict(outcome.views)
    assert tuple(label for _, label, _ in views[A]) == ("private", "public")
    assert tuple(label for _, label, _ in views[B]) == ("public",)

    def widened():
        audience = Audience((A, B))
        with audience.to(A):
            with audience.to(B):
                yield audience.show("escaped", 1)
        return ()

    expect_invalid(build(widened), "must narrow")

    for name in PROCEDURES:
        for outcome, _, _ in explore(example(name, "auction")):
            for player in (A, B):
                view = dict(outcome.views)[player]
                assert len([x for x in view if x[:2] == ("show", "value")]) == 1
                assert all(label != "bids" for _, label, _ in view)


def authoring_rejections():
    def duplicate():
        return (yield join(Task((A,), (), lambda: iter(())), Task((A,), (), lambda: iter(()))))

    expect_invalid(build(duplicate), "share players")

    def overspend():
        payments = Payments()
        payments.move(Asset(COIN), A, SELLER, 1)
        payments.move(Asset(LOT, unique=True), SELLER, A)
        yield payments.settle()
        raise AssertionError("resumed after the rejected settlement")

    funds = {(COIN, A): 1, (COIN, SELLER): 0, (LOT, SELLER): 0}
    game = Game((A, SELLER), funds, build(overspend)(), lambda _: (0, 0))
    expect_invalid(lambda: explore(game), "unfunded")
    assert funds == {(COIN, A): 1, (COIN, SELLER): 0, (LOT, SELLER): 0}
    expect_invalid(lambda: Asset(LOT, unique=True).move(SELLER, A, 2), "single unit")

    impure_condition = '''
def example():
    if pick(A, "secret", BIT):
        return 1
    return 0
'''
    expect_invalid(lambda: compile_procedures(impure_condition, {"A": A, "BIT": BIT}),
                   "unavailable call")

    def local_menu(disclose):
        actor = Player(A)
        limit = yield uniform_draw("limit", (1, 2))
        if disclose:
            yield actor.sees("limit", limit)

        def menu(view):
            cap = view[-1][2] if disclose else limit
            return Domain(int, tuple(range(cap + 1)))

        return (yield from actor.choose("price", menu))

    def check_menu(disclose):
        return explore(Game((A,), {}, build(local_menu)(disclose), lambda o: (o.result,)))

    assert len(check_menu(True)) == 5
    expect_invalid(lambda: check_menu(False), "different next events")


if __name__ == "__main__":
    check()
    publication_and_strategy()
    scope_and_client()
    authoring_rejections()
    print("Publication, client visibility, scope, settlement and statement-grammar checks passed.")
