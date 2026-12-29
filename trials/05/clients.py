"""Held-out clients. The delegated choice has the same financial principal."""

from las.handles import managed
from las.kernel import Domain, Request, Show, one
from las.protocols import QUIT, Submission, pot_game
from .agency import AGENT, decide


PROPOSER, RESPONDER = PLAYERS = ("Proposer", "Responder")
OFFERS = Domain(Submission, tuple(Submission(n) for n in range(201)) + (QUIT,))
ANSWERS = Domain(Submission, (Submission(True), Submission(False), QUIT))
ACCEPT = Request(RESPONDER, "accept", ANSWERS)


def bargain(mode):
    offer, = yield one(PROPOSER, "offer", OFFERS)
    yield Show(PLAYERS, "offer", offer.value)
    answer = yield from decide(ACCEPT, mode, briefing=offer.value)
    yield Show(PLAYERS, "accepted", answer.value)
    return offer.value, answer.value


def divide(result):
    amount, accepted = result
    if amount is None:
        share = 200
    elif accepted is None:
        share = 0
    else:
        share = amount if accepted else 100
    return {PROPOSER: 200 - share, RESPONDER: share}


def ultimatum(mode):
    deposits = dict.fromkeys(PLAYERS, 100)
    if mode == "principal":
        return managed(pot_game(deposits, lambda: bargain(mode), divide, asset="wei"))
    deposits[AGENT] = 0
    return managed(pot_game(deposits, lambda: bargain(mode),
                            lambda result: divide(result) | {AGENT: 0}, asset="wei"))


def fraud_witness():
    # The export stops on this fully specified legal prefix. No claim of
    # implementing the chance distribution or timeout branches of ClaimFraud.
    accident, claim, inflate = False, True, True
    inspect = Request("Inspector", "invest", Domain(bool, (False, True)))
    invest = yield from decide(inspect, "principal", briefing=(accident, claim, inflate))
    return claim and (not accident or inflate), invest


def fraud_award(result):
    fraud, invest = result
    assert fraud
    return {"Claimant": 70 if invest else 120, "Inspector": 130 if invest else 90}
