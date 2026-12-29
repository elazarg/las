"""Two clients from the held-out sample and the experimental intervening rule."""

from dataclasses import dataclass

from las.commitments import Openings, commit, commit_and_open
from las.kernel import Domain, Request, Show, one
from las.protocols import QUIT, Submission, pot_game


OBSERVER = "Observer"
DIAL = ("P1", "P2")
RUMOR = ("A", "B", "C")
BOOL = Domain(bool, (True, False))


def dial(protocol):
    return (yield from protocol(
        *(Request(p, "rotation", Domain(int, (0, 1, 2, 3))) for p in DIAL),
        open_in=DIAL, audience=DIAL))


def dial_award(result):
    a, b = result["P1"], result["P2"]
    if a is None or b is None:
        bonus = 0 if a == b else (-50 if a is None else 50)
    else:
        bonus = 20 if (a + b) % 2 == 0 else -20
    return {"P1": 100 + bonus, "P2": 100 - bonus}


@dataclass(frozen=True)
class Rumor:
    sent: bool | None
    forwarding: Openings

    @property
    def declined(self):
        return self.forwarding.declined


def send():
    choices = Domain(Submission, (Submission(True), Submission(False), QUIT))
    reply, = yield one("A", "send", choices)
    yield Show(RUMOR, "sent", reply.value)
    return reply.value


def rumor(protocol):
    sent = yield from send()
    # The frozen API has no opening guard for C when sent is False.
    result = yield from protocol(Request("B", "forward", BOOL), Request("C", "forward", BOOL),
                                 open_in=("B", "C"), audience=RUMOR)
    return None if result is None else Rumor(sent, result)


def rumor_award(result):
    b, c = result.forwarding["B"], result.forwarding["C"]
    if result.sent is None:
        shares = 0, 150, 150
    elif not result.sent or (b is None and c is None):
        shares = 100, 100, 100
    elif b is None:
        shares = 125, 50, 125
    elif c is None:
        shares = 125, 125, 50
    elif b and c:
        shares = 120, 90, 90
    elif b:
        shares = 110, 120, 70
    elif c:
        shares = 110, 70, 120
    else:
        shares = 95, 100, 105
    return dict(zip(RUMOR, shares, strict=True))


def supervised(*requests, open_in, audience):
    audience = (*audience, OBSERVER)
    pending = yield from commit(*requests, audience=audience)
    if pending.declined:
        cancel, = yield one(OBSERVER, "cancel", BOOL)
        yield Show(audience, "cancelled", cancel)
        if cancel:
            pending.cancel()
            return None
    return (yield from pending.open_in(open_in))


def match(players, interaction, award, *, refund_declines=False, intervene=False):
    stakes = dict.fromkeys(players, 100)
    protocol = supervised if intervene else commit_and_open
    if intervene:
        stakes[OBSERVER] = 0

    def distribute(result):
        if result is None or (refund_declines and result.declined):
            return stakes
        payments = award(result)
        if intervene:
            payments[OBSERVER] = 0
        return payments

    return pot_game(stakes, lambda: interaction(protocol), distribute, asset="wei")
