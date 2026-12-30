"""Funding summaries and exact contracts for closed finite game clients."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from . import api
from .audit import View, check
from .effects import Tick
from .kernel import InvalidGame, Reward, Transfer, equally_likely
from .values import checked, key, require


@dataclass(frozen=True, slots=True)
class Demand:
    """Minimum entry amount and signed debit on one fixed account."""
    peak: int = 0
    debit: int = 0

    def __post_init__(self):
        require(type(self.peak) is int and type(self.debit) is int
                and self.peak >= max(0, self.debit), "invalid account demand")

    def required(self, reserve):
        """Minimum entry amount when the continuation must have reserve left."""
        require(type(reserve) is int and reserve >= 0, "expected a nonnegative reserve")
        return max(self.peak, self.debit + reserve)

    def then(self, other):
        return Demand(self.required(other.peak), self.debit + other.debit)

    def join(self, other):
        return Demand(max(self.peak, other.peak), max(self.debit, other.debit))


def receipt(trace):
    """Compose debits in actual order. Even a self-payment must first be funded."""
    result = {}
    for event in trace:
        op = event[0]
        if isinstance(op, Transfer):
            src, dst = (op.asset, op.source), (op.asset, op.target)
            result[src] = result.get(src, Demand()).then(Demand(op.amount, op.amount))
            result[dst] = result.get(dst, Demand()).then(Demand(0, -op.amount))
    return result


@dataclass(frozen=True)
class Funding:
    histories: int
    demands: dict
    changes: dict


def funding(game, *, classify=lambda o: None):
    """Group by a referee exit, retaining peak and net, without announcing it."""
    demands, changes = {}, {}
    accounts = {(a, p) for a, _ in game.funds for _, p in game.funds}

    def terminal(outcome, utilities, chance, rounds):
        group = classify(outcome)
        bill = receipt(outcome.trace)
        bound = demands.setdefault(group, {})
        deltas = changes.setdefault(group, {})
        for account in accounts:
            d = bill.get(account, Demand())
            bound[account] = bound[account].join(d) if account in bound else d
            deltas.setdefault(account, set()).add(-d.debit)

    report = check(game, terminal=terminal)
    return Funding(report.histories, demands, changes)


@dataclass(frozen=True)
class Result:
    """Every policy factor on a leaf is recoverable from the views and menus."""
    views: tuple
    balances: tuple
    utilities: tuple | None
    rounds: tuple
    returned: View = View()
    peaks: tuple = ()
    timeline: tuple = ()

    @property
    def rewards(self):
        return tuple((n, event) for n, event in self.timeline if isinstance(event, Reward))


@dataclass(frozen=True)
class Contract:
    players: tuple
    funds: dict
    menus: dict
    law: Counter
    histories: int

    def distribution(self, profile=equally_likely):
        """The exact joint distribution under a complete local strategy profile.

        All policies are checked, including decisions off their paths. No
        private draws, interpreter frames or additional executions are needed.
        """
        policy = checked(profile)
        probabilities = {(p, view): policy(p, prompt, menu, view)
                         for (p, view), (prompt, menu) in self.menus.items()}
        result = {}
        for row, chance in self.law.items():
            mass = chance
            for p, view in row.views:
                for i, (kind, _, action) in enumerate(view):
                    if kind == "answer":
                        mass *= probabilities[p, View(view[:i])].get(action, 0)
            if mass:
                result[row] = mass
        require(sum(result.values()) == 1, "incomplete probability distribution")
        return result

    def difference(self, other):
        """A sufficient test for every behavioral profile on these interfaces."""
        if self.players != other.players:
            return f"roles changed from {self.players!r} to {other.players!r}"
        if self.funds != other.funds:
            return f"opening funds changed from {self.funds!r} to {other.funds!r}"
        for p, view in _union(self.menus, other.menus):
            before = self.menus.get((p, view))
            after = other.menus.get((p, view))
            if key(before) != key(after):
                return f"{p} after {tuple(view)!r}: request changed from {before!r} to {after!r}"
        for row in _union(self.law, other.law):
            old, new = self.law[row], other.law[row]
            if old != new:
                detail = [f"chance weight changed from {old} to {new} for these choices"]
                detail.extend(f"  {p} sees {tuple(view)!r}" for p, view in row.views)
                detail.append(f"  rounds {row.rounds!r}")
                if row.utilities is None:
                    detail.append(f"  returns {row.returned[0]!r}")
                    if row.peaks:
                        detail.append(f"  funding {dict(row.peaks)!r}")
                else:
                    scores = ", ".join(f"{p}={x}" for p, x in zip(self.players, row.utilities))
                    detail.append(f"  payoffs {scores}")
                if row.balances:
                    detail.append(f"  balances {dict(row.balances)!r}")
                if row.timeline:
                    detail.append(f"  rewards and game time {row.timeline!r}")
                return "\n".join(detail)
        return None

    def require(self, other):
        message = self.difference(other)
        if message is not None:
            raise InvalidGame(f"game contract changed: {message}")


def _union(left, right):
    yield from left
    yield from (k for k in right if k not in left)


def project(outcome, utility, rounds):
    """The row key shared by the finite comparison and the proof experiment."""
    views = tuple((p, View(history)) for p, history in outcome.views)
    # Order within a simultaneous request is internal. The timing of
    # decisions, and the order of each endpoint's deliveries, are retained.
    phases = tuple(tuple(sorted(phase)) for phase in rounds)
    balances = tuple((k, n) for k, n in outcome.balances if n)
    # Index each analyst event by the number of completed decision rounds.
    index, answers = 0, 0
    entries = []
    for event in outcome.trace:
        if len(event) == 4 and event[1] == "answer":
            answers += 1
            if answers == len(rounds[index]):
                index += 1
                answers = 0
        elif isinstance(event[0], (Reward, Tick)):
            entries.append((index, event[0]))
    timeline = tuple(entries)
    if utility is None:
        peaks = tuple(sorted((k, d.peak) for k, d in receipt(outcome.trace).items() if d.peak))
        return Result(views, balances, None, phases, View((outcome.result,)), peaks, timeline)
    return Result(views, balances, tuple(map(Fraction, utility)), phases, timeline=timeline)


def contract(game):
    """Hidden chance branches can merge. Player choices contribute no probability."""
    menus, law = {}, Counter()

    def decision(player, prompt, menu, view):
        menus[player, view] = prompt, menu

    def terminal(outcome, utility, chance, rounds):
        law[project(outcome, utility, rounds)] += chance

    summary = check(game, decision=decision, terminal=terminal)
    return Contract(game.players, dict(game.funds), menus, law, summary.histories)


def relink(client, old, new, name=None, *, parameters=None):
    """Check the same named client with one transitive import redirected."""
    if Path(old).resolve() == Path(client).resolve():
        raise InvalidGame("relink replaces an imported library, use compare for whole games")
    before = contract(api.entry(client, name, parameters=parameters).game)
    after = contract(api.entry(client, name, replacement=(old, new), parameters=parameters).game)
    before.require(after)
    return before, after
