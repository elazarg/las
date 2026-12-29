"""ThreeWayLotteryBuggy. Preserve the source's winning rule and quit priority."""

from las.kernel import Domain, Request
from las.protocols import commit_and_open, pot_game


ISSUER, ALICE, BOB = roles = ("Issuer", "Alice", "Bob")
TICKETS = Domain(int, (1, 2, 3))


def tickets(order=roles, audience=roles):
    # Match the export's serialization of simultaneous choices. Openings still follow order.
    chosen = yield from commit_and_open(
        *(Request(player, "ticket", TICKETS) for player in sorted(roles)),
        open_in=order, audience=audience,
    )
    return chosen[ISSUER], chosen[ALICE], chosen[BOB]


def distribute(result):
    issuer, alice, bob = result
    if alice is None and bob is None:
        # This branch also wins precedence when all three quit.
        return {ISSUER: 34, ALICE: 1, BOB: 1}
    if None in result:
        survivors = {p for p, ticket in zip(roles, result, strict=True) if ticket is not None}
        prize, penalty = (34, 1) if len(survivors) == 1 else (17, 2)
        return {p: prize if p in survivors else penalty for p in roles}
    if alice == bob:
        winner = ISSUER
    else:
        winner = ALICE if (issuer + alice + bob) % 2 == 0 else BOB
    return {p: 24 if p == winner else 6 for p in roles}


def game(order=roles, award=distribute):
    return pot_game(dict.fromkeys(roles, 12), lambda: tickets(order), award, asset="wei")
