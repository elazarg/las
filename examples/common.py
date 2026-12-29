"""Benchmark domains and analyst utilities. Game rules are written in each form."""

from dataclasses import dataclass

from las.kernel import Branch, Domain, Game, Parallel, Reward, perform


BIT = Domain(int, (0, 1))
BID = Domain(int, (0, 1, 2))
CLAIM = Domain(str, ("Low", "High"))
SALE = Domain(str, ("Pass", "Buy"))
SELLER, BUYER = "Seller", "Buyer"
A, B = "A", "B"
LOT = "Lot"
COIN = "Coin"


@dataclass(frozen=True)
class Examples:
    odds: object
    market: object
    auction: object
    quota: object
    parallel: object = None

    def game(self, name, lying_cost=1):
        if name == "odds":
            players = ("Even", "Odd")
            return Game(players, {}, self.odds(*players), lambda o: tuple(
                o.score(p, "points") for p in players))
        if name == "market":
            def utility(outcome):
                quality, claim, answer = outcome.result
                bought = int(answer == "Buy")
                return bought - lying_cost * (quality != claim), bought * (2 * (quality == "High") - 1)

            return Game((SELLER, BUYER), {(COIN, BUYER): 1, (LOT, SELLER): 1},
                        self.market(), utility)
        if name == "auction":
            def utility(outcome):
                va, vb, winner, price = outcome.result
                return ((va if winner == A else 0) + outcome.balance(COIN, A) - 2,
                        (vb if winner == B else 0) + outcome.balance(COIN, B) - 2, price)

            return Game((A, B, SELLER), {(COIN, A): 2, (COIN, B): 2, (LOT, SELLER): 1},
                        self.auction(), utility)
        if name == "parallel":
            west, east = ("WestEven", "WestOdd"), ("EastEven", "EastOdd")
            players = west + east
            program = self.parallel(west, east) if self.parallel else perform(Parallel((
                Branch(west, (), self.odds(*west)),
                Branch(east, (), self.odds(*east)),
            )))
            return Game(players, program=program, funds={}, utility=lambda o: tuple(
                o.score(p, "points") for p in players))
        if name == "quota":
            return Game((A, B), {}, self.quota(), lambda o: (
                o.score(A, "points"), o.score(B, "points")))
        raise KeyError(name)


def points(even, odd, e, o):
    score = 1 if e == o else -1
    return Reward(even, "points", score), Reward(odd, "points", -score)


QUOTA_TURNS = (A, B, A)


def quota_menu(left):
    return Domain(int, tuple(range(left + 1)))
