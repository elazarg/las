"""Development client from trial 01. Both the order and the award can vary."""

from las.kernel import Domain, Request
from las.protocols import commit_and_open, pot_game


PRODUCER, VALIDATOR, USERS = roles = ("Producer", "Validator", "Users")
YES_NO = Domain(bool, (True, False))


def attest(order):
    opened = yield from commit_and_open(
        Request(PRODUCER, "publication", YES_NO),
        Request(VALIDATOR, "attestation", YES_NO),
        open_in=order, audience=roles,
    )
    return opened[PRODUCER], opened[VALIDATOR]


def distribute(result):
    published, attested = result
    if published is None:
        shares = (50, 50, 200) if attested is None else (50, 125, 125)
    elif attested is None:
        shares = (125, 50, 125)
    elif published:
        shares = (130, 120, 50) if attested else (100, 90, 110)
    else:
        shares = (110, 50, 140) if attested else (70, 110, 120)
    return dict(zip(roles, shares, strict=True))


def game(order=(PRODUCER, VALIDATOR), award=distribute):
    return pot_game(dict.fromkeys(roles, 100), lambda: attest(order), award, asset="wei")
