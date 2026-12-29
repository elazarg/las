"""Staged commitments with interpreter-owned contents. Use handles.managed on the game."""

from dataclasses import dataclass, field

from las.commitments import Openings
from las.handles import Handle, Store, Take
from las.kernel import Domain, InvalidGame, Round, Show, one
from las.protocols import QUIT, Submission, _commit_request


@dataclass(frozen=True)
class Resolution(Openings):
    """Referee result. A guard can force a non-opening without a voluntary refusal."""

    blocked: frozenset[str]

    @property
    def withheld(self):
        return super().withheld - self.blocked


@dataclass(frozen=True)
class Pending:
    _handle: Handle = field(repr=False)
    declined: frozenset[str]

    def cancel(self):
        """Use yield from to discard the submitted values without opening them."""
        yield Take(self._handle)

    def open_in(self, order, *, allow=None):
        """Each participant can open unless explicitly disallowed by a Boolean guard."""
        audience, submissions = yield Take(self._handle)
        sealed = {p: (name, answer) for p, name, answer in submissions}
        order = tuple(order)
        if len(order) != len(sealed) or set(order) != sealed.keys():
            raise InvalidGame("opening order must name each participant exactly once")
        allow = {} if allow is None else allow
        if not allow.keys() <= sealed.keys() or any(type(v) is not bool for v in allow.values()):
            raise InvalidGame("opening permissions must map participants to booleans")
        blocked = frozenset(p for p, ok in allow.items() if not ok) - self.declined
        result = {}
        for player in order:
            name, answer = sealed[player]
            forced = player in self.declined or player in blocked
            choices = (QUIT,) if forced else (answer, QUIT)
            reply, = yield one(player, f"open {name}", Domain(Submission, choices))
            result[player] = reply.value
            yield Show(audience, name, (player, reply.value))
        return Resolution(tuple((p, result[p]) for p in sealed), self.declined, blocked)


def commit(*requests, audience):
    audience = tuple(audience)
    if any(r.player not in audience for r in requests):
        raise InvalidGame("all participants must see the public openings")
    replies = yield Round(tuple(_commit_request(r) for r in requests))
    submissions = tuple((r.player, r.name, reply) for r, reply in zip(requests, replies, strict=True))
    declined = frozenset(p for p, _, reply in submissions if reply == QUIT)
    handle = yield Store((audience, submissions))
    yield Show(audience, "committed", tuple((r.player, r.player not in declined) for r in requests))
    return Pending(handle, declined)


def commit_and_open(*requests, open_in, audience, allow=None):
    pending = yield from commit(*requests, audience=audience)
    return (yield from pending.open_in(open_in, allow=allow))
