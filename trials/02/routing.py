"""CongestionRouting. Each sender decides whether to take the shared route."""

from las.kernel import Domain, Request
from las.protocols import commit_and_open, pot_game


S1, S2 = roles = ("S1", "S2")
STAKE = 100
USE_SHARED = Domain(bool, (True, False))


def routes(order=roles, audience=roles):
    chosen = yield from commit_and_open(
        *(Request(sender, "use shared route", USE_SHARED) for sender in roles),
        open_in=order, audience=audience,
    )
    return chosen[S1], chosen[S2]


def advantage(own, other):
    if own == other:
        return 0
    if own is None:
        return -50
    if other is None:
        return 50
    return 15 if own else -15


def distribute(result):
    first, second = result
    return {S1: STAKE + advantage(first, second), S2: STAKE + advantage(second, first)}


def game(order=roles, award=distribute):
    return pot_game(dict.fromkeys(roles, STAKE), lambda: routes(order), award, asset="wei")
