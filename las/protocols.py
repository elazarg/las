"""Reusable interactions and settlement for finite mediated games."""

from dataclasses import dataclass

from las.kernel import (Domain, Game, InvalidGame, Request, Round, Settlement,
                        Show, Transfer, Value, one)
from las.procedural import build


@dataclass(frozen=True)
class Submission:
    """A typed action or a refusal. None is reserved for refusal."""

    value: Value | None

    def __repr__(self):
        return "Quit" if self.value is None else repr(self.value)


QUIT = Submission(None)


def _commit_request(request):
    def choices(view):
        d = request.domain(view) if callable(request.domain) else request.domain
        if not isinstance(d, Domain) or None in d.values:
            raise InvalidGame("a commitment needs a domain excluding None")
        return Domain(Submission, tuple(Submission(v) for v in d.values) + (QUIT,))

    return Request(request.player, f"commit {request.name}", choices)


def commit_and_open(*requests, open_in, audience):
    """Commit simultaneously, announce participation, then open or quit in order.

    Each opening is public to the audience before the next choice. A player who
    already quit has one forced reply. Return only opened values, keyed by role.
    """
    players = tuple(r.player for r in requests)
    order, audience = tuple(open_in), tuple(audience)
    if len(order) != len(players) or set(order) != set(players):
        raise InvalidGame("opening order must name each participant exactly once")
    if not set(players) <= set(audience):
        raise InvalidGame("all participants must see the public openings")
    answers = yield Round(tuple(_commit_request(r) for r in requests))
    sealed = {r.player: (r.name, a) for r, a in zip(requests, answers, strict=True)}
    yield Show(audience, "committed", tuple((p, a != QUIT) for p, a in zip(players, answers)))
    opened = {}
    for player in order:
        name, answer = sealed[player]
        options = (QUIT,) if answer == QUIT else (answer, QUIT)
        reveal, = yield one(player, f"open {name}", Domain(Submission, options))
        opened[player] = reveal.value
        yield Show(audience, name, (player, reveal.value))
    return opened


def pot_game(deposits, interaction, distribute, *, asset="Coin", pot="Pot"):
    """Run an interaction and distribute the entire pot by its returned result.

    All roles, including observers, occur in deposits. The utility of each role
    is the net change to its balance. The interaction is a generator procedure.
    """
    deposits = dict(deposits)
    players = tuple(deposits)
    if pot in deposits:
        raise InvalidGame("the pot must have a separate account")
    total = sum(deposits.values())
    funds = {(asset, player): amount for player, amount in deposits.items()}
    funds[asset, pot] = 0

    def run():
        yield Settlement(tuple(Transfer(asset, p, pot, d) for p, d in deposits.items()))
        result = yield from interaction()
        payouts = distribute(result)
        if (payouts.keys() != deposits.keys()
                or any(type(n) is not int or n < 0 for n in payouts.values())
                or sum(payouts.values()) != total):
            raise InvalidGame("distribute the full pot among the declared roles")
        yield Settlement(tuple(Transfer(asset, pot, p, payouts[p]) for p in players))
        return result

    def utility(outcome):
        return tuple(outcome.balance(asset, p) - deposits[p] for p in players)

    return Game(players, funds, build(run)(), utility)
