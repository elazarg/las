"""A single decision that can be delegated, exercised or allowed to expire.

Use managed(game) after composition. Callbacks are replayable generator
procedures. Delegating makes no disclosure unless the game specifies one.
"""

from collections.abc import Callable
from dataclasses import dataclass, field, replace

from las.handles import Handle, Store, Take
from las.kernel import InvalidGame, Request, Round


@dataclass(frozen=True)
class _Terms:
    request: Request
    resolve: Callable | None
    on_expire: Callable | None
    on_delegate: Callable | None


@dataclass(frozen=True)
class Right:
    _key: Handle = field(repr=False)

    def delegate(self, recipient):
        """Move the decision and invalidate every alias of the old right."""
        terms = yield Take(self._key)
        if terms.on_delegate is not None:
            yield from terms.on_delegate(terms.request.player, recipient)
        moved = replace(terms, request=replace(terms.request, player=recipient))
        return Right((yield Store(moved)))

    def exercise(self):
        """Ask the current holder and run the consequence fixed at issue time."""
        terms = yield Take(self._key)
        answer, = yield Round((terms.request,))
        if terms.resolve is None:
            return answer
        return (yield from terms.resolve(terms.request.player, answer))

    def expire(self):
        """Run the agreed expiration procedure without asking for an answer."""
        terms = yield Take(self._key)
        if terms.on_expire is None:
            raise InvalidGame("this decision cannot expire")
        return (yield from terms.on_expire(terms.request.player))


def grant(request, *, resolve=None, on_expire=None, on_delegate=None):
    """Issue a right. The original request supplies the initial holder and menu.

    The resolver receives (current holder, answer). Capture the principal in
    the resolver if the financial consequences stay with the original role.
    """
    if not isinstance(request, Request):
        raise InvalidGame("grant needs a request")
    terms = _Terms(request, resolve, on_expire, on_delegate)
    return Right((yield Store(terms)))
