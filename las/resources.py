"""Finite contracts for referee procedures. All evidence stays on the referee side."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Callable

from las.kernel import Game, InvalidGame, Outcome, Show, Transfer, Value, bind, explore


Account = tuple[str, str]


@dataclass(frozen=True)
class DisclosureRight:
    """Each delivery under the protected label consumes one paid use per recipient."""

    asset: str
    label: str
    used: str = "Used"
    expired: str = "Expired"

    def give(self, owner, recipient):
        return Transfer(self.asset, owner, recipient, 1)

    def reveal(self, owner, value):
        yield self.give(owner, self.used)
        yield Show((owner,), self.label, value)

    def expire(self, owner):
        return self.give(owner, self.expired)

    def check(self, outcome):
        pending = Counter()
        for event in outcome.trace:
            op = event[0]
            if isinstance(op, Transfer) and op.asset == self.asset:
                if op.source in (self.used, self.expired):
                    raise InvalidGame(f"cannot reclaim a closed {self.asset} right")
                if op.target == self.used:
                    pending[op.source] += op.amount
            if isinstance(op, Show) and op.name == self.label:
                for player in op.audience:
                    if not pending[player]:
                        raise InvalidGame(f"{player} lacks a paid {self.asset} right")
                    pending[player] -= 1
        if any(pending.values()):
            raise InvalidGame(f"undelivered {self.label} after payment")


@dataclass(frozen=True)
class Bound:
    amount: int
    exact: bool

    def __post_init__(self):
        if type(self.amount) is not int or self.amount < 0:
            raise InvalidGame("a resource bound needs a nonnegative integer")

    def __str__(self):
        return f"{'exact' if self.exact else 'at_most'} {self.amount}"

    def check(self, name, actual):
        if actual > self.amount or (self.exact and actual != self.amount):
            raise InvalidGame(f"{name} promised {self}, observed {actual}")


def exact(amount):
    return Bound(amount, True)


def at_most(amount):
    return Bound(amount, False)


def infer(values):
    amounts = set(values)
    return Bound(max(amounts), len(amounts) == 1)


@dataclass(frozen=True)
class Receipt:
    rounds: Bound
    changes: dict[Account, frozenset[int]]
    possibilities: dict[str, dict[str, frozenset[int]]]

    def delta(self, asset, owner):
        """A caller can rely on an exact change only if the exit determines it."""
        amounts = self.changes.get((asset, owner), {0})
        if len(amounts) != 1:
            raise InvalidGame(f"exit does not determine {owner}'s change in {asset}")
        return next(iter(amounts))


@dataclass(frozen=True)
class Review:
    game: Game
    histories: int
    usage: dict[str, Bound]
    requires: dict[Account, int]
    knows: dict[str, frozenset[str]]
    receipts: dict[Value, Receipt]
    classify: Callable[[Value], Value]

    def then(self, continuation):
        """Run this very program and supply its checked exit receipt to the caller."""
        def resume(result):
            return continuation(result, self.receipts[self.classify(result)])
        return bind(self.game.program, resume)

    def describe(self):
        yield f"{self.histories} legal complete histories"
        for metric, bound in self.usage.items():
            yield f"  {metric} {bound}"
        for (asset, owner), amount in sorted(self.requires.items()):
            yield f"  requires {owner} {amount} {asset}"
        for fact, players in self.knows.items():
            if players:
                yield f"  {fact} always known by {', '.join(sorted(players))}"
            else:
                yield f"  no player knows {fact} on every exit"
        for exit_, receipt in self.receipts.items():
            changes = []
            for (asset, owner), amounts in sorted(receipt.changes.items()):
                if amounts != {0}:
                    values = '/'.join(f"{n:+}" for n in sorted(amounts))
                    changes.append(f"{owner} {values} {asset}")
            yield f"  on {exit_!r}  rounds {receipt.rounds}  {', '.join(changes)}".rstrip()
            for name, by_player in receipt.possibilities.items():
                if len(self.knows[name]) < len(self.game.players):
                    counts = (f"{p} {'/'.join(map(str, sorted(sizes)))}" for p, sizes in by_player.items())
                    yield f"    possible values of {name}  {', '.join(counts)}"


def _account(outcome):
    # A debit requires funding before any credit, even in an atomic settlement.
    net, need = Counter(), Counter()
    counts = Counter(rounds=outcome.rounds, draws=0)
    for event in outcome.trace:
        op = event[0]
        if isinstance(op, Transfer):
            key = op.asset, op.source
            net[key] -= op.amount
            need[key] = max(need[key], -net[key])
            net[op.asset, op.target] += op.amount
        elif len(event) == 4 and event[1] == "answer":
            counts[f"decisions {op}"] += 1
        elif op == "draw":
            counts["draws"] += 1
    return counts, need, net


def _possibilities(outcomes, fact):
    """Group by local view before considering any referee-only exit tag."""
    possible = defaultdict(set)
    for outcome in outcomes:
        value = fact(outcome)
        for key in outcome.views:
            possible[key].add(value)
    return {key: len(values) for key, values in possible.items()}


def review(game: Game, *, classify=lambda result: "done", limits=None, requires=None,
           changes=None, facts: dict[str, Callable[[Outcome], Value]] | None = None,
           knows=None, rights=()) -> Review:
    """Infer over all legal paths. An explicit funding or change map is closed."""
    outcomes = [outcome for outcome, _, _ in explore(game)]
    metrics = ["rounds", "draws", *(f"decisions {p}" for p in game.players)]
    for metric in limits or {}:
        if metric not in metrics:
            raise InvalidGame(f"unknown resource {metric}")
    needs = Counter()
    usage = []
    groups = defaultdict(list)
    for outcome in outcomes:
        for right in rights:
            right.check(outcome)
        counts, need, net = _account(outcome)
        for metric, bound in (limits or {}).items():
            bound.check(metric, counts[metric])
        needs |= need
        usage.append(counts)
        exit_ = classify(outcome.result)
        if changes is not None and net != Counter(changes(exit_)):
            raise InvalidGame(f"unexpected balance changes on {exit_!r}: {net}")
        groups[exit_].append((outcome, net))

    if requires is not None:
        for key, amount in needs.items():
            if amount > requires.get(key, 0):
                raise InvalidGame(f"{key} requires {amount}, promised {requires.get(key, 0)}")
    sizes = {name: _possibilities(outcomes, fact) for name, fact in (facts or {}).items()}
    known = {name: frozenset(game.players) - {p for (p, _), n in counts.items() if n > 1}
             for name, counts in sizes.items()}
    receipts = {}
    for exit_, paths in groups.items():
        keys = {key for _, net in paths for key in net}
        possibilities = {}
        for name, counts in sizes.items():
            by_player = defaultdict(set)
            for outcome, _ in paths:
                for player, view in outcome.views:
                    by_player[player].add(counts[player, view])
            possibilities[name] = {p: frozenset(ns) for p, ns in by_player.items()}
        required = knows(exit_) if callable(knows) else knows
        for name, players in (required or {}).items():
            if name not in sizes or any(possibilities[name].get(p) != {1} for p in players):
                raise InvalidGame(f"{name} must be known by {players} on {exit_!r}")
        receipts[exit_] = Receipt(
            infer(o.rounds for o, _ in paths),
            {key: frozenset(net[key] for _, net in paths) for key in keys},
            possibilities,
        )
    return Review(game, len(outcomes), {k: infer(c[k] for c in usage) for k in metrics},
                  dict(needs), known, receipts, classify)
