from las.kernel import Domain, Game, Settlement, Transfer
from las.procedural import build


def menu(*items):
    return Domain(str, items)


def funded(players, stake, rules):
    funds = {("wei", p): stake for p in players}
    funds["wei", "Pot"] = 0

    def run():
        yield Settlement(tuple(Transfer("wei", p, "Pot", stake) for p in players))
        result, payouts = yield from rules()
        yield Settlement(tuple(Transfer("wei", "Pot", p, amount)
                               for p, amount in zip(players, payouts, strict=True)))
        return result

    def utility(outcome):
        return tuple(outcome.balance("wei", p) - stake for p in players)

    return Game(players, funds, build(run)(), utility)
