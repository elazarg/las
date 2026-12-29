"""One exhaustive pass over the legal game, independently of any strategy.

Only nature contributes weight. A player indexes their next event by their
own answers and disclosures. Every request is checked *before* any answer
in that round. Observers receive a new decision once and every terminal.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from math import prod

from . import limits, spaces
from .api import ChoiceGame, CombinedGame, FormGame
from .effects import SourceError
from .factored import Analysis, Optimum
from .kernel import (Done, InvalidGame, Round, Show, Transfer, _initial,
                     equally_likely)
from .participation import Interface, _Cell, _Decision
from .runtime import conclude, depth_first, transitions
from .values import checked, key


class View(tuple):
    """Tuple-compatible keys that distinguish a Boolean from an integer."""
    __hash__ = tuple.__hash__

    def __eq__(self, other):
        return isinstance(other, tuple) and key(tuple(self)) == key(tuple(other))

    def __ne__(self, other):
        return not self == other


class Decisions(Interface):
    """All the decision views, with LAS value semantics at the policy boundary."""

    def against(self, profile=equally_likely, *, at=None):
        if profile is not equally_likely:
            profile = checked(profile)
        return super().against(profile, at=at)


@dataclass(frozen=True)
class Summary:
    histories: int
    decisions: Counter
    schedules: Counter
    outcomes: Counter | None = None


def _trail(trace):
    parts = []
    for event in trace:
        if len(event) == 3 and event[0] == "draw":
            parts.append(f"{event[1]}={event[2]!r}")
        elif len(event) == 4 and event[1] == "answer":
            parts.append(f"{event[0]}.{event[2]}={event[3]!r}")
    return ", ".join(parts[-10:])


class _Views:
    """A trie per player. Each prefix determines a single next event shape.

    Its children can consequently be indexed by just the typed payload.
    Prefix IDs are private to this traversal and never reach a player.
    """

    def __init__(self, players, timing, decision):
        self.roots = {p: i for i, p in enumerate(players)}
        self.edges = {}
        self.expected = [None] * len(players)
        self.counts = Counter()
        self.claims = {}
        self.times = {} if timing else None
        self.decision = decision

    def child(self, parent, value):
        result = self.edges.setdefault((parent, key(value)), len(self.expected))
        if result == len(self.expected):
            self.expected.append(None)
        return result

    def event(self, owner, prefix, state, shape):
        old = self.expected[prefix]
        if old is not None and old != shape:
            raise InvalidGame(f"{owner}'s view {state.views[owner]!r} permits different next "
                              f"events: {old!r} / {shape!r}")
        if self.times is not None and shape != ("end",):
            if self.times.setdefault(prefix, state.rounds) != state.rounds:
                raise InvalidGame(f"{owner}'s next event has hidden timing at {state.views[owner]!r}")
        if old is None:
            self.expected[prefix] = shape
        return old is None

    def ask(self, req, menu, state, prefix, site):
        player, prompt = req.player, req.name
        at = getattr(req, "site", "") or site
        try:
            # The descriptor itself is visible. A vector and a written-out
            # menu with the same answers must not covertly encode a secret.
            fresh = self.event(player, prefix, state, ("request", View((prompt, menu))))
        except InvalidGame as exc:
            if at:
                raise SourceError(f"{at}: {exc}") from exc
            raise
        view = state.views[player]
        if fresh:
            self.counts[player] += 1
            if self.decision is not None:
                self.decision(player, prompt, menu, View(view))
        claims = getattr(req, "knowledge", ())
        if not claims and prefix not in self.claims:
            return
        context = (f"{at}: " if at else "") + f"{player}.{prompt} after {view!r}"
        if fresh:
            self.claims[prefix] = tuple((context, c.expected, {}) for c in claims)
        saved = self.claims.get(prefix, ())
        if len(saved) != len(claims):
            raise SourceError(f"{context}: knowledge claim missing on some histories")
        for (_, expected, seen), claim in zip(saved, claims, strict=True):
            seen[key(claim.value)] = claim.value
            allowed = set(map(key, expected))
            if allowed != set(map(key, claim.expected)) or key(claim.value) not in allowed:
                if claim.known and len(seen) > 1:
                    raise SourceError(f"{context}: knows requires one value, "
                                      f"found possible values {tuple(seen.values())!r}")
                raise SourceError(f"{context}: expected possible values {expected!r}, "
                                  f"encountered {tuple(seen.values())!r} with claim {claim.expected!r}")

    def finish(self):
        for group in self.claims.values():
            for context, expected, seen in group:
                if seen.keys() != set(map(key, expected)):
                    raise InvalidGame(f"{context}: expected possible values {expected!r}, "
                                      f"got {tuple(seen.values())!r}")


@limits.exact
def check(game, *, decision=None, terminal=None, timing=False, max_steps=None,
          max_histories=None, outcomes=False):
    """Stream every legal leaf. Do not use partial output if the audit fails."""
    default = limits.current()
    budget = limits.Limits(default.steps if max_steps is None else max_steps,
                           default.histories if max_histories is None else max_histories,
                           default.iterations)
    if isinstance(game, CombinedGame):
        for part in game.components:
            check(part, timing=True, max_steps=budget.steps, max_histories=budget.histories)
    if isinstance(game, ChoiceGame) and decision is None and terminal is None:
        from .public import summarize
        summary = summarize(game, budget.steps, outcomes, budget=budget)
        if summary is not None:
            return summary
    views = _Views(game.players, timing, decision)
    schedules = Counter()
    scores = Counter() if outcomes else None
    complete = 0

    def visit(node, state, prefixes, mass, rounds, remaining):
        nonlocal complete
        attempt = None
        try:
            if isinstance(node, Done):
                complete += 1
                budget.admit(complete)
                for player, prefix in prefixes.items():
                    views.event(player, prefix, state, ("end",))
                result = conclude(game, node, state)
                outcome, utilities = result.outcome, result.utilities
                if terminal is not None:
                    terminal(outcome, utilities, mass, rounds)
                if outcomes:
                    scores[utilities if utilities is not None else View((outcome.result,))] += 1
                schedules[rounds] += 1
                return
            if not remaining:
                raise limits.Inconclusive(f"step limit {budget.steps} exceeded")
            effect = node.effect
            if isinstance(effect, Round):
                rounds += (tuple((r.player, r.name) for r in effect.requests),)

            def decide(requests):
                nonlocal attempt
                budget.admit(complete + prod(spaces.search_size(m) for _, m, _ in requests))
                for req, menu, _ in requests:
                    for claim in getattr(req, "knowledge", ()):
                        budget.admit(spaces.size(claim.expected))
                    views.ask(req, menu, state, prefixes[req.player], getattr(node, "site", ""))
                for answers in product(*(m for _, m, _ in requests)):
                    attempt = answers
                    yield answers, 1

            def draws(draw):
                nonlocal attempt
                budget.admit(complete + spaces.size(draw.law))
                for value, weight in draw.law:
                    attempt = (value,)
                    yield value, weight

            for child, updated, chance in transitions(game, node, state, _ignore, decide, draws):
                ids = prefixes
                if isinstance(effect, Round):
                    ids = prefixes.copy()
                    for r in effect.requests:
                        p = r.player
                        ids[p] = views.child(prefixes[p], updated.views[p][-1][2])
                elif isinstance(effect, Show):
                    ids = prefixes.copy()
                    for p in effect.audience:
                        views.event(p, prefixes[p], state, ("show", effect.name))
                        ids[p] = views.child(prefixes[p], effect.value)
                yield child, updated, ids, mass if chance == 1 else mass * chance, rounds, remaining-1
        except InvalidGame as exc:
            at = getattr(node, "site", "") if not isinstance(exc, SourceError) else ""
            # A failure inside resume happens before the kernel yields the
            # updated state. Retain the choice that actually triggered it.
            events = state.trace
            if attempt is not None:
                if isinstance(node.effect, Round):
                    events += tuple((r.player, "answer", r.name, a)
                                    for r, a in zip(node.effect.requests, attempt))
                else:
                    events += (("draw", node.effect.name, attempt[0]),)
            trace = _trail(events)
            detail = str(exc)
            effect = getattr(node, "effect", None)
            if isinstance(effect, Transfer) and type(effect.amount) is int:
                balance = state.balances.get((effect.asset, effect.source), 0)
                if balance < effect.amount:
                    detail += (f"\n  {effect.asset} {effect.source} has {balance}, "
                               f"short by {effect.amount - balance}")
            raise InvalidGame((f"{at}: " if at else "") + detail
                              + (f"\n  path: {trace}" if trace else "")) from exc

    depth_first(visit, game.program, _initial(game), views.roots, Fraction(1), (), budget.steps)
    views.finish()
    return Summary(schedules.total(), views.counts, schedules, scores)


def _ignore(*args):
    pass


def export(game, *, timing=False):
    """Collect the existing sequence-form solver's inputs without replaying the game."""
    if isinstance(game, FormGame):
        raise InvalidGame("attach a valuation with value(form, rule) before analysis")
    ids, decisions, totals = {}, [], {}

    def last(player, view):
        for i in range(len(view)-1, -1, -1):
            kind, _, value = view[i]
            if kind == "answer":
                return ids[player, View(view[:i]), key(value)]
        return 0

    def decision(player, prompt, menu, view):
        start = 1 + len(ids)
        children = tuple(range(start, start + len(menu)))
        decisions.append(_Decision(player, prompt, view, menu, last(player, view), children))
        for action, seq in zip(menu, children, strict=True):
            ids[player, view, key(action)] = seq

    def terminal(outcome, payoffs, chance, rounds):
        seq = tuple(last(p, history) for p, history in outcome.views)
        row = totals.setdefault(seq, [Fraction()] * (len(payoffs) + 1))
        row[0] += chance
        for i, u in enumerate(payoffs, 1):
            row[i] += chance * u

    result = check(game, decision=decision, terminal=terminal, timing=timing)
    cells = tuple(_Cell(seq, row[0], tuple(row[1:])) for seq, row in totals.items())
    return Decisions(game.players, tuple(decisions), cells, result.histories)


@limits.exact
def analyze(game, profile=equally_likely, *, timing=False):
    if isinstance(game, ChoiceGame) and profile is equally_likely:
        from .public import analyze_uniform
        result = analyze_uniform(game)
        if result is not None:
            return result
    interface = export(game, timing=timing)
    replies = interface.against(profile, at=None).replies
    opts = {p: Optimum(r.baseline, r.value, r.against(profile)) for p, r in replies.items()}
    return Analysis(game, profile, opts, interface.histories)
