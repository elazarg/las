"""Post-trial probe. Can one bit replace a full briefing if the outside option changes?"""

from fractions import Fraction

from las.handles import managed
from las.kernel import Show, equally_likely, explore, one
from las.protocols import pot_game
from las.rights import grant
from .agency import AGENT
from .clients import ACCEPT, OFFERS, PLAYERS, PROPOSER, RESPONDER, divide
from .measure import optimum


def advised(refund, message):
    def negotiate():
        offer, = yield one(PROPOSER, "offer", OFFERS)
        amount = offer.value
        yield Show(PLAYERS, "offer", amount)

        def brief(principal, agent):
            # The principal has received the offer before delegating.
            yield Show((agent,), "briefing", message(amount))

        decision = yield from grant(ACCEPT, on_delegate=brief)
        agent = yield from decision.delegate(AGENT)
        answer = yield from agent.exercise()
        yield Show(PLAYERS, "accepted", answer.value)
        return amount, answer.value

    def payout(result):
        amount, accepted = result
        if accepted is False and amount is not None:
            return {PROPOSER: 200 - refund, RESPONDER: refund, AGENT: 0}
        return divide(result) | {AGENT: 0}

    return managed(pot_game({PROPOSER: 100, RESPONDER: 100, AGENT: 0},
                            negotiate, payout, asset="wei"))


def threshold(cut):
    return lambda offer: offer is not None and offer >= cut


def follow(player, name, menu, view):
    if player != AGENT:
        return equally_likely(player, name, menu, view)
    ((kind, label, yes),) = view
    assert (kind, label) == ("show", "briefing") and type(yes) is bool
    return {next(option for option in menu if option.value is yes): 1}


def test(refund):
    full, views = optimum(advised(refund, lambda x: x), AGENT, RESPONDER, "accept")
    assert len(views) == 202
    old, views = optimum(advised(refund, threshold(100)), AGENT, RESPONDER, "accept")
    assert len(views) == 2
    new = advised(refund, threshold(refund))
    score = sum(utility[1] * mass for _, utility, mass in explore(new, follow))
    assert score == full
    print(f"Rejection pays {refund}: full offer {full}, old bit {old},"
          f" current bit {score}, loss with old bit {full - old}")
    return full - old


if __name__ == "__main__":
    assert test(100) == 0
    assert test(120) == Fraction(105, 101)
