"""The referee at one position. Taking a step never visits a sibling history."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from fractions import Fraction
from math import lcm
from random import Random

from . import spaces
from .api import FormGame, StreamGame
from .effects import Report, Tick
from .kernel import (Domain, Done, Draw, Game, Outcome, Position, Reward, Round, Step,
                     _choices, _effect_scope, _initial, _outcome, equally_likely)
from .values import Average, accepts, action, checked, name, number, public, record, require


def depth_first(visit, *root):
    """Stream a tree of successor arguments without recursing per game step."""
    stack = [visit(*root)]
    while stack:
        child = next(stack[-1], None)
        if child is None:
            stack.pop()
        else:
            stack.append(visit(*child))


def transitions(game, node, state, observe, decisions, draws=lambda effect: effect.law):
    """Shared stepping relation for execution, audits and extensive form.

    The original experimental kernel restricted rewards to integers. LAS
    records exact rational rewards with the same scope and delivery rules.
    """
    event = node.effect
    if isinstance(event, (Report, Tick)):
        updated = replace(state, trace=state.trace + ((event,),))
        return ((node.resume(None), updated, Fraction(1)),)
    if not isinstance(event, Reward):
        return _choices(game, node, state, observe, decisions, draws)
    _effect_scope(game, event, node.scope)
    number(event.amount)
    updated = replace(state, rewards=state.rewards + (event,), trace=state.trace + ((event,),))
    return ((node.resume(None), updated, Fraction(1)),)


def elapsed(state, table=()):
    """Count declared periods in a position or outcome, optionally at a named table."""
    return sum(e.periods for e, *_ in state.trace if isinstance(e, Tick) and e.table == table)


def reports(state, label):
    """All values with this label, in order, retaining table names in a product."""
    name(label)
    return tuple(record(table=e.table, value=e.value) if e.table else e.value
                 for e, *_ in state.trace if isinstance(e, Report) and e.name == label)


@dataclass(frozen=True, slots=True)
class Decision:
    player: str
    prompt: str
    menu: Sequence | spaces.Space
    view: tuple

    @property
    def size(self):
        """Exact number of alternatives when the game supplies a finite listing."""
        return spaces.cardinality(self.menu)

    def accepts(self, value):
        """Check legality without consuming the decision or disclosing any reply."""
        return accepts(self.menu, value)

    def distribution(self, profile=equally_likely):
        """Exact action probabilities for this player at this local view."""
        try:
            if profile is equally_likely:
                if self.size is None:
                    raise spaces.NoSampler(f"no uniform sampler for {self.menu!r}")
                return spaces.IndexedLaw(self.menu)
            law = checked(profile)(self.player, self.prompt, self.menu, self.view)
            if isinstance(law, spaces.IndexedPolicy):
                return law.items()
            return tuple((a, Fraction(w)) for a, w in law.items() if w)
        except spaces.NoSampler as exc:
            raise spaces.NoSampler(f"{self.player}.{self.prompt} has {exc}") from exc

    def sample(self, rng, profile=equally_likely):
        return sample_law(self.distribution(profile), rng)


@dataclass(frozen=True, slots=True)
class Result:
    outcome: Outcome
    utilities: tuple | None


@dataclass(frozen=True, slots=True)
class Progress:
    """An exact subtotal or completed-period average. It has no terminal status."""
    periods: int
    values: tuple | None


def conclude(game, node, state):
    if isinstance(game, FormGame):
        return Result(Outcome(public(node.value), tuple(sorted(state.balances.items())),
                              state.rewards, state.trace, tuple(state.views.items()), state.rounds),
                      None)
    return Result(*_outcome(game, node, state))


def sample_law(law, rng):
    """Sample an exact discrete law with one integer ticket."""
    if isinstance(law, spaces.IndexedLaw):
        return law.sample(rng)
    total = lcm(*(Fraction(w).denominator for _, w in law))
    ticket = rng.randrange(total)
    for value, w in law:
        ticket -= int(w * total)
        if ticket < 0:
            return value
    raise AssertionError("incomplete distribution")


_MISSING = object()


@dataclass(frozen=True, slots=True)
class Referee:
    """Trusted, branchable position. Give players only their own Decision."""

    game: Game = field(repr=False)
    _node: Step = field(repr=False)
    state: Position = field(repr=False)

    @property
    def event(self):
        return self._node.effect

    @property
    def source(self):
        return getattr(self._node, "site", "") or None

    @property
    def progress(self):
        """Evaluate a declared stream objective on this prefix without advancing."""
        if not isinstance(self.game, StreamGame):
            return None
        game = self.game
        rule = game.objective
        if isinstance(rule, Average):
            result = rule.mean(game.players, self.state)
        else:
            result = rule.evaluate(game.players, game.funds, self.state)
        return Progress(elapsed(self.state), result)

    @property
    def decisions(self):
        """All actors in one round receive views from the same position."""
        if not isinstance(self.event, Round):
            return ()
        result = []
        for r in self.event.requests:
            view = self.state.views[r.player]
            domain = r.domain(view) if callable(r.domain) else r.domain
            require(isinstance(domain, Domain), "a request must supply a domain")
            result.append(Decision(r.player, r.name, domain.values, view))
        return tuple(result)

    def advance(self, reply=_MISSING):
        """Supply a joint answer map, a chance value, or nothing for a forced event."""
        event = self.event
        if isinstance(event, Round):
            requests = self.decisions
            require(isinstance(reply, Mapping) and reply.keys() == {d.player for d in requests},
                    "expected exactly one answer per acting player")
            reply = tuple(action(d.menu, reply[d.player], d.prompt) for d in requests)
        elif isinstance(event, Draw):
            require(reply is not _MISSING, f"expected a draw for {event.name!r}")
            support = (event.law.values if isinstance(event.law, spaces.IndexedLaw)
                       else (x for x, _ in event.law))
            reply = action(support, reply, event.name)
        else:
            require(reply is _MISSING, "this event takes no answer")
        return self._advance(reply)

    def _advance(self, reply):
        ((node, state, _),) = transitions(self.game, self._node, self.state, lambda *_: None,
                                         lambda _: ((reply, 1),), lambda _: ((reply, 1),))
        return _position(self.game, node, state)

    def sample(self, rng, profile=equally_likely, *, record=None):
        """Take exactly one step under a profile. No search or strategy completion."""
        laws, reply = (), None
        if isinstance(self.event, Round):
            laws = tuple(d.distribution(profile) for d in self.decisions)
            reply = tuple(sample_law(law, rng) for law in laws)
        elif isinstance(self.event, Draw):
            reply = sample_law(self.event.law, rng)
        after = self._advance(reply)
        if record is not None:
            record(self, reply, laws)
        return after


def _position(game, node, state):
    if isinstance(node, Done):
        return conclude(game, node, state)
    _effect_scope(game, node.effect, node.scope)
    return Referee(game, node, state)


def begin(game):
    return _position(game, game.program, _initial(game))


def run(game, profile=equally_likely, *, rng=None, steps=None, observe=None, record=None):
    """Sample one play. A bounded prefix is resumable and has no terminal score.

    A trusted analyst may observe each transition as (before, after).
    The record callback receives (before, reply, player_laws) for replay.
    """
    require(steps is None or (type(steps) is int and steps >= 0), "expected nonnegative steps")
    rng = Random() if rng is None else rng
    position = begin(game)
    while isinstance(position, Referee) and steps != 0:
        before = position
        position = before.sample(rng, profile, record=record)
        if observe is not None:
            observe(before, position)
        if steps is not None:
            steps -= 1
    return position
