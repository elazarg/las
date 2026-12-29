"""Finite reference semantics shared by the experimental languages."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import product
from math import lcm
from random import Random
from typing import Callable, Generic, Hashable, TypeVar


Value = Hashable
View = tuple[tuple[str, str, Value], ...]
A = TypeVar("A", bound=Hashable)
Profile = Callable[[str, str, tuple[Value, ...], View], dict[Value, Fraction]]


class InvalidGame(ValueError):
    """A source program violates the finite game contract."""


@dataclass(frozen=True)
class Domain(Generic[A]):
    kind: type[A]
    values: tuple[A, ...]

    def __post_init__(self):
        if not self.values or any(type(x) is not self.kind for x in self.values):
            raise InvalidGame("a domain needs a nonempty, well-typed menu")
        if len(set(self.values)) != len(self.values):
            raise InvalidGame("duplicate menu entry")


@dataclass(frozen=True)
class Draw:
    name: str
    law: tuple[tuple[Value, Fraction], ...]

    def __post_init__(self):
        if (any(type(p) not in (int, Fraction) or p <= 0 for _, p in self.law)
                or sum(p for _, p in self.law) != 1
                or len({v for v, _ in self.law}) != len(self.law)):
            raise InvalidGame("a draw needs distinct values with positive rational weights summing to one")


@dataclass(frozen=True)
class Request(Generic[A]):
    player: str
    name: str
    domain: Domain[A] | Callable[[View], Domain[A]]


@dataclass(frozen=True)
class Round:
    requests: tuple[Request, ...]

    def __post_init__(self):
        if not self.requests or len({r.player for r in self.requests}) != len(self.requests):
            raise InvalidGame("a round needs exactly one request per participating player")


@dataclass(frozen=True)
class Show:
    audience: tuple[str, ...]
    name: str
    value: Value

    def __post_init__(self):
        if not self.audience or len(set(self.audience)) != len(self.audience):
            raise InvalidGame("a disclosure needs distinct recipients")


@dataclass(frozen=True)
class Transfer:
    asset: str
    source: str
    target: str
    amount: int


@dataclass(frozen=True)
class Settlement:
    transfers: tuple[Transfer, ...]


@dataclass(frozen=True)
class Reward:
    player: str
    stream: str
    amount: int


@dataclass(frozen=True)
class Done:
    value: Value


@dataclass(frozen=True)
class Step:
    effect: Draw | Round | Show | Transfer | Settlement | Reward | Parallel
    resume: Callable[[Value], Program]
    scope: Branch | None = None


Program = Done | Step


@dataclass(frozen=True)
class Branch:
    players: tuple[str, ...]
    accounts: tuple[str, ...]
    program: Program


@dataclass(frozen=True)
class Parallel:
    branches: tuple[Branch, ...]

    def __post_init__(self):
        for field in ("players", "accounts"):
            assigned = [x for branch in self.branches for x in getattr(branch, field)]
            if len(assigned) != len(set(assigned)):
                raise InvalidGame(f"parallel branches share {field}")
        if not self.branches:
            raise InvalidGame("parallel requires a branch")


def pure(value=None):
    return Done(value)


def perform(effect):
    return Step(effect, pure)


def bind(program, continuation):
    if isinstance(program, Done):
        return continuation(program.value)
    return replace(program, resume=lambda value: bind(program.resume(value), continuation))


def one(player, name, domain):
    return Round((Request(player, name, domain),))


def uniform_draw(name, values):
    return Draw(name, tuple((v, Fraction(1, len(values))) for v in values))


@dataclass
class Position:
    views: dict[str, View]
    balances: dict[tuple[str, str], int]
    trace: tuple = ()
    rewards: tuple[Reward, ...] = ()
    rounds: int = 0


@dataclass(frozen=True)
class Outcome:
    result: Value
    balances: tuple
    rewards: tuple[Reward, ...]
    trace: tuple
    views: tuple[tuple[str, View], ...]
    rounds: int = 0

    def balance(self, asset, account):
        return dict(self.balances).get((asset, account), 0)

    def score(self, player, stream):
        return sum(r.amount for r in self.rewards if (r.player, r.stream) == (player, stream))


@dataclass(frozen=True)
class Game:
    players: tuple[str, ...]
    funds: dict[tuple[str, str], int]
    program: Program
    utility: Callable[[Outcome], tuple[int | Fraction, ...]]

    def __post_init__(self):
        if not self.players or len(set(self.players)) != len(self.players):
            raise InvalidGame("declare a nonempty set of distinct players")
        if any(type(q) is not int or q < 0 for q in self.funds.values()):
            raise InvalidGame("initial amounts must be nonnegative integers")


def equally_likely(player, name, menu, view):
    return dict.fromkeys(menu, Fraction(1, len(menu)))


def _restrict(program, branch):
    if isinstance(program, Done):
        return program
    if program.scope is not None:
        raise InvalidGame("the same branch cannot be scoped twice")
    return replace(program, scope=branch, resume=lambda v: _restrict(program.resume(v), branch))


def _parallel(branches, results=()):
    if not branches:
        return Done(results)
    branch, *remaining = branches
    return bind(_restrict(branch.program, branch), lambda value: _parallel(remaining, results + (value,)))


def _effect_scope(game, effect, scope):
    players = game.players if scope is None else scope.players
    accounts = {account for _, account in game.funds} if scope is None else scope.accounts
    if isinstance(effect, Round) and any(r.player not in players for r in effect.requests):
        raise InvalidGame("request outside player scope")
    if isinstance(effect, Show) and not set(effect.audience) <= set(players):
        raise InvalidGame("disclosure outside player scope")
    if isinstance(effect, Reward) and effect.player not in players:
        raise InvalidGame("reward outside player scope")
    if isinstance(effect, Transfer) and not {effect.source, effect.target} <= set(accounts):
        raise InvalidGame("transfer outside funded account scope")
    if isinstance(effect, Settlement):
        for transfer in effect.transfers:
            _effect_scope(game, transfer, scope)
    if isinstance(effect, Parallel):
        for branch in effect.branches:
            if not set(branch.players) <= set(players) or not set(branch.accounts) <= set(accounts):
                raise InvalidGame("parallel branch exceeds its scope")


def _settle(game, state, transfers):
    balances = state.balances.copy()
    assets = {asset for asset, _ in game.funds}
    for transfer in transfers:
        source = (transfer.asset, transfer.source)
        target = (transfer.asset, transfer.target)
        amount = transfer.amount
        if (type(amount) is not int or amount < 0 or transfer.asset not in assets
                or balances.get(source, 0) < amount):
            raise InvalidGame(f"unfunded or invalid transfer {transfer}")
        balances[source] = balances.get(source, 0) - amount
        balances[target] = balances.get(target, 0) + amount
    return replace(state, balances=balances, trace=state.trace + tuple((t,) for t in transfers))


def _choices(game, node, state, observe, decisions, draws=lambda effect: effect.law):
    effect = node.effect
    _effect_scope(game, effect, node.scope)
    if isinstance(effect, Parallel):
        yield bind(_parallel(effect.branches), node.resume), state, Fraction(1)
        return
    if isinstance(effect, Round):
        requests = []
        for request in effect.requests:
            view = state.views[request.player]
            domain = request.domain(view) if callable(request.domain) else request.domain
            if not isinstance(domain, Domain):
                raise InvalidGame("a request must supply a Domain")
            observe(request.player, view, ("request", request.name, domain))
            requests.append((request, domain.values, view))
        answers = decisions(requests)
        for reply, weight in answers:
            views = state.views.copy()
            trace = state.trace
            for (request, _, view), value in zip(requests, reply, strict=True):
                event = ("answer", request.name, value)
                views[request.player] = view + (event,)
                trace += ((request.player, *event),)
            yield node.resume(reply), replace(
                state, views=views, trace=trace, rounds=state.rounds + 1
            ), weight
        return
    if isinstance(effect, Draw):
        for value, weight in draws(effect):
            yield node.resume(value), replace(
                state, trace=state.trace + (("draw", effect.name, value),)
            ), Fraction(weight)
        return
    if isinstance(effect, Show):
        views = state.views.copy()
        for player in effect.audience:
            observe(player, views[player], ("show", effect.name))
            views[player] += (("show", effect.name, effect.value),)
        state = replace(state, views=views, trace=state.trace + ((effect,),))
    elif isinstance(effect, Transfer):
        state = _settle(game, state, (effect,))
    elif isinstance(effect, Settlement):
        state = _settle(game, state, effect.transfers)
    elif isinstance(effect, Reward):
        if type(effect.amount) is not int:
            raise InvalidGame("reward needs an integer")
        state = replace(state, rewards=state.rewards + (effect,), trace=state.trace + ((effect,),))
    else:
        raise InvalidGame(f"unknown effect {effect!r}")
    yield node.resume(None), state, Fraction(1)


def _initial(game):
    return Position({p: () for p in game.players}, game.funds.copy())


def _outcome(game, node, state):
    outcome = Outcome(node.value, tuple(sorted(state.balances.items())), state.rewards,
                      state.trace, tuple(state.views.items()), state.rounds)
    utilities = game.utility(outcome)
    if len(utilities) != len(game.players) or any(type(u) not in (int, Fraction) for u in utilities):
        raise InvalidGame("each player needs a numeric terminal utility")
    return outcome, utilities


def _policies(requests, profile):
    if profile is None:
        return ((reply, Fraction(1)) for reply in product(*(menu for _, menu, _ in requests)))
    laws = []
    for r, menu, view in requests:
        law = profile(r.player, r.name, menu, view)
        if (any(not any(type(a) is type(m) and a == m for m in menu)
                or type(w) not in (int, Fraction) or w < 0 for a, w in law.items())
                or sum(law.values()) != 1):
            raise InvalidGame(f"invalid strategy at {r.player}'s {r.name}")
        laws.append([(a, Fraction(p)) for a, p in law.items() if p])

    def weight(entries):
        result = Fraction(1)
        for _, p in entries:
            result *= p
        return result

    return ((tuple(a for a, _ in entries), weight(entries)) for entries in product(*laws))


def explore(game, profile=None, max_steps=256):
    """Return terminal branches. With no profile only chance contributes weight."""
    checkpoints = {}
    terminal = []

    def observe(player, view, event):
        previous = checkpoints.setdefault((player, view), event)
        if previous != event:
            raise InvalidGame(f"{player}'s view {view!r} permits different next events: "
                              f"{previous!r} / {event!r}")

    def visit(node, state, weight, remaining):
        if isinstance(node, Done):
            for player, view in state.views.items():
                observe(player, view, ("end",))
            outcome, utility = _outcome(game, node, state)
            terminal.append((outcome, utility, weight))
            return
        if remaining == 0:
            raise InvalidGame("bounded explorer exhausted its step limit")
        for successor, current, probability in _choices(
            game, node, state, observe, lambda requests: _policies(requests, profile)
        ):
            visit(successor, current, weight * probability, remaining - 1)

    visit(game.program, _initial(game), Fraction(1), max_steps)
    return terminal


def law(game, profile=equally_likely):
    result = defaultdict(Fraction)
    for outcome, utility, weight in explore(game, profile):
        result[outcome, utility] += weight
    return dict(result)


def play(game, choose, rng=None, max_steps=256):
    """Run one certified game, giving a local callback only the role's view."""
    rng = Random() if rng is None else rng
    state = _initial(game)
    node = game.program

    def decide(requests):
        reply = []
        for request, menu, view in requests:
            value = choose(request.player, request.name, menu, view)
            if not any(type(value) is type(a) and value == a for a in menu):
                raise InvalidGame(f"illegal reply for {request.player}")
            reply.append(value)
        return [(tuple(reply), Fraction(1))]

    def draw(effect):
        denominator = lcm(*(Fraction(p).denominator for _, p in effect.law))
        ticket = rng.randrange(denominator)
        for value, weight in effect.law:
            ticket -= int(weight * denominator)
            if ticket < 0:
                return [(value, Fraction(1))]
        raise AssertionError("validated distribution did not cover the draw")

    for _ in range(max_steps + 1):
        if isinstance(node, Done):
            return _outcome(game, node, state)
        ((node, state, _),) = _choices(game, node, state, lambda *_: None, decide, draw)
    raise InvalidGame("play exceeded step limit")
