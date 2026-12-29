"""Standalone translations of the selected Vegas games."""

from las.handles import managed
from las.kernel import Domain, Request, Show, one
from las.protocols import QUIT, Submission, pot_game
from las.staged import commit_and_open


def privacy_noise():
    roles = ("Owner", "Querier")
    option = Domain(Submission, (Submission(True), Submission(False), QUIT))
    forced = Domain(Submission, (QUIT,))

    def interact():
        query, = yield one("Querier", "query", option)
        yield Show(roles, "query", query.value)
        # A false query disables both ordinary replies. A quit triggers
        # the first fallback but the owner still has the ordinary menu.
        noise, = yield one("Owner", "noise", forced if query.value is False else option)
        return query.value, noise.value

    def award(result):
        query, noise = result
        if query is None:
            share = 0
        elif noise is None:
            share = 200
        else:
            share = 110 if noise else 150
        return {"Querier": share, "Owner": 200 - share}

    return pot_game(dict.fromkeys(roles, 100), interact, award, asset="wei")


def random_leader():
    roles = ("V1", "V2", "V3")
    bit = Domain(bool, (True, False))

    def interact():
        bits = (Request(p, "b", bit) for p in roles)
        return (yield from commit_and_open(*bits, open_in=roles, audience=roles))

    def award(opened):
        x, y, z = (opened[p] for p in roles)
        if None in (x, y, z):
            return {"V1": 50, "V2": 50, "V3": 200}
        odd = x ^ y ^ z
        return {"V1": 0 if odd else 150, "V2": 150 if odd else 0, "V3": 150}

    return managed(pot_game(dict.fromkeys(roles, 100), interact, award, asset="wei"))
