"""Commit together, optionally interpose another decision, then open in order."""

from collections.abc import Mapping
from dataclasses import dataclass

from las.kernel import Domain, InvalidGame, Round, Show, Value, one
from las.protocols import QUIT, Submission, _commit_request


@dataclass(frozen=True)
class Openings(Mapping):
    """A hashable public result. Indexing gives the opened value or None."""

    entries: tuple[tuple[str, Value | None], ...]
    declined: frozenset[str]

    def __getitem__(self, player):
        for owner, value in self.entries:
            if owner == player:
                return value
        raise KeyError(player)

    def __iter__(self):
        return (player for player, _ in self.entries)

    def __len__(self):
        return len(self.entries)

    @property
    def withheld(self):
        return frozenset(p for p, v in self.entries if v is None and p not in self.declined)


class Pending:
    """Referee-local state for a single commitment round. Never publish the handle."""

    def __init__(self, sealed, audience):
        self._sealed = sealed
        self._audience = audience
        self._declined = frozenset(p for p, (_, reply) in sealed.items() if reply == QUIT)

    @property
    def declined(self):
        return self._declined

    def _consume(self):
        if self._sealed is None:
            raise InvalidGame("commitments already resolved")
        sealed, self._sealed = self._sealed, None
        return sealed

    def cancel(self):
        """Discard the commitments. The caller specifies how cancellation is announced."""
        self._consume()

    def open_in(self, order):
        sealed = self._consume()
        order = tuple(order)
        if len(order) != len(sealed) or set(order) != sealed.keys():
            raise InvalidGame("opening order must name each participant exactly once")
        result = {}
        for player in order:
            name, answer = sealed[player]
            choices = (QUIT,) if player in self.declined else (answer, QUIT)
            reply, = yield one(player, f"open {name}", Domain(Submission, choices))
            result[player] = reply.value
            yield Show(self._audience, name, (player, reply.value))
        # Index by the original roles, independent of the strategic opening order.
        return Openings(tuple((p, result[p]) for p in sealed), self.declined)


def commit(*requests, audience):
    """Announce participation to the audience without exposing committed values."""
    audience = tuple(audience)
    if any(r.player not in audience for r in requests):
        raise InvalidGame("all participants must see the public openings")
    replies = yield Round(tuple(_commit_request(r) for r in requests))
    sealed = {r.player: (r.name, a) for r, a in zip(requests, replies, strict=True)}
    pending = Pending(sealed, audience)
    yield Show(audience, "committed", tuple((p, p not in pending.declined) for p in sealed))
    return pending


def commit_and_open(*requests, open_in, audience):
    pending = yield from commit(*requests, audience=audience)
    return (yield from pending.open_in(open_in))
