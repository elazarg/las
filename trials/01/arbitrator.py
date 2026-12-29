from las.kernel import Show, one
from .pot import funded, menu


players = ("P1", "P2", "Judge")


def rules():
    bribe, = yield one("P1", "bribe", menu("0", "1", "2", "Quit"))
    yield Show(players, "bribe", bribe)
    ruling, = yield one("Judge", "ruling", menu("true&1", "true&2", "false&1", "false&2", "Quit"))
    yield Show(players, "ruling", ruling)
    if bribe == "Quit":
        payouts = (0, 150, 150)
    elif ruling == "Quit":
        payouts = (150, 150, 0)
    else:
        accepted, verdict = ruling.split("&")
        winner = 20 if verdict == "1" else -20
        payment = 10 * int(bribe) if accepted == "true" else 0
        integrity = 10 if ruling == "false&2" else 0
        penalty = 10 if ruling == "true&1" else 0
        payouts = (100 + winner - payment - integrity, 100 - winner + penalty,
                   100 + payment + integrity - penalty)
    return (bribe, ruling), payouts


game = funded(players, 100, rules)
