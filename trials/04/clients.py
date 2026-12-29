"""Literal payouts for the two selected Vegas games, including the funding error."""

from dataclasses import dataclass

from las.handles import managed
from las.kernel import Domain, Request
from las.protocols import pot_game
from .composition import CHAIR, Protocol


YES_NO = Domain(bool, (True, False))


@dataclass(frozen=True)
class Match:
    roles: tuple
    requests: tuple
    distribute: object

    @property
    def order(self):
        return tuple(r.player for r in self.requests)

    def game(self, *, separate=False, chair=False):
        protocol = Protocol(separate, chair)
        deposits = dict.fromkeys(self.roles, 100)
        if chair:
            deposits[CHAIR] = 0

        def interact():
            return (yield from protocol(*self.requests, open_in=self.order, audience=self.roles))

        def award(result):
            if result is None:
                return deposits
            payouts = self.distribute(result)
            if chair:
                payouts[CHAIR] = 0
            return payouts

        return managed(pot_game(deposits, interact, award, asset="wei"))


def channel_award(result):
    amount, signed = result["Sender"], result["Receiver"]
    if amount is None:
        payment = 100 if signed is None else 150
    elif signed is None:
        payment = 50
    elif signed:
        payment = 10 * amount
    else:
        payment = 40
    return {"Sender": 200 - payment, "Receiver": payment}


channel = Match(("Sender", "Receiver"),
                (Request("Sender", "amount", Domain(int, tuple(range(11)))),
                 Request("Receiver", "sign", YES_NO)),
                channel_award)


def staking_award(result):
    cheat, monitor = result["Validator"], result["Watcher"]
    if cheat is None:
        payouts = (50, 50, 200) if monitor is None else (50, 125, 125)
    elif monitor is None:
        payouts = 125, 50, 125
    elif cheat:
        payouts = (50, 140, 110) if monitor else (150, 100, 50)
    else:
        payouts = 120, (90 if monitor else 100), 90
    return dict(zip(("Validator", "Watcher", "Protocol"), payouts, strict=True))


staking = Match(("Validator", "Watcher", "Protocol"),
                (Request("Validator", "cheat", YES_NO), Request("Watcher", "monitor", YES_NO)),
                staking_award)
