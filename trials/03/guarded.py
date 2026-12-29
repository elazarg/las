"""Post-trial experiment. A local handler can narrow an opening to forced Quit."""

from dataclasses import replace

from las.kernel import Domain, Game, InvalidGame, Request, Round, explore, uniform_draw
from las.procedural import build
from las.protocols import QUIT, Submission
from .check import HERE, changes
from .clients import BOOL, RUMOR, Rumor, match, rumor_award, send
from .oracle import compare


def guard_opening(body, request, *, allowed):
    """Interpret just the named opening inside body. Forward other effects unchanged."""
    if type(allowed) is not bool:
        raise InvalidGame("an opening guard must be boolean")
    if allowed:
        return (yield from body)

    def narrow(r):
        if (r.player, r.name) != (request.player, f"open {request.name}"):
            return r
        if not isinstance(r.domain, Domain) or QUIT not in r.domain.values:
            raise InvalidGame("opening must already permit quitting")
        return replace(r, domain=Domain(Submission, (QUIT,)))

    reply = None
    while True:
        try:
            effect = body.send(reply)
        except StopIteration as done:
            return done.value
        if isinstance(effect, Round):
            effect = Round(tuple(narrow(r) for r in effect.requests))
        reply = yield effect


def rumor_guarded(protocol):
    sent = yield from send()
    b, c = Request("B", "forward", BOOL), Request("C", "forward", BOOL)
    forwarding = protocol(b, c, open_in=("B", "C"), audience=RUMOR)
    # Vegas discharges a guard on a missing field when A quits.
    opened = yield from guard_opening(forwarding, c, allowed=sent is not False)
    return None if opened is None else Rumor(sent, opened)


def guarded(**options):
    return match(RUMOR, rumor_guarded, rumor_award, **options)


def reject_secret_guard():
    from las.commitments import commit_and_open

    def game():
        secret = yield uniform_draw("permission", (True, False))
        c = Request("C", "forward", BOOL)
        body = commit_and_open(c, open_in=("C",), audience=("C",))
        return (yield from guard_opening(body, c, allowed=secret))

    try:
        explore(Game(("C",), {}, build(game)(), lambda _: (0,)))
    except InvalidGame as error:
        assert "different next events" in str(error)
    else:
        raise AssertionError("the menu leaked an unannounced permission")


if __name__ == "__main__":
    print("RumorForwarding with guard:", compare(guarded(), HERE / "RumorForwarding.efg", ("A",)))
    changes(guarded, RUMOR)
    reject_secret_guard()
