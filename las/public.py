"""Reuse a suffix only after establishing that all earlier moves are public.

The compiler restricts this pass to scored LAS entries whose only effects
are direct single-player choices with delivery. Check the recipients at
run time. At the first divergence, the actor remembers a different answer
and every peer receives a different delivery before another request. Thus
two distinct histories cannot share a decision view, even when their
program states coincide. Multiplicities still count all histories.
"""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction

from . import limits, spaces
from .factored import Analysis, Optimum
from .kernel import Done, InvalidGame, Round, Show, Step, _initial, _outcome, equally_likely
from .values import key, public, require


@dataclass(slots=True)
class _Frame:
    pc: int
    env: dict
    program: Step


class _NeedsTree(Exception):
    """Run the ordinary audit for a private move or a full failure witness."""


def _fold(game, budget, leaf, branch):
    roles = set(game.players)
    initial = _initial(game)
    cache = {}

    def visit(frame, left):
        if isinstance(frame, Done):
            # ChoiceGame utilities depend only on the return and ledger.
            _, values = _outcome(game, frame, initial)
            return 1, leaf(values)
        if left < 2 or not isinstance(frame, _Frame):
            raise _NeedsTree
        step = frame.program
        if not isinstance(step.effect, Round) or len(step.effect.requests) != 1:
            raise _NeedsTree
        req, = step.effect.requests
        if req.player not in roles or getattr(req, "knowledge", ()) or callable(req.domain):
            raise _NeedsTree

        # Retain the loop cursors and every local except bindings overwritten
        # by this answer and absent from the request expression.
        dead = game.source.code[frame.pc].overwritten
        live = tuple((k, v) for k, v in frame.env.items() if k not in dead)
        state = left, frame.pc, key(public(live))
        if state in cache:
            return cache[state]

        budget.admit(spaces.search_size(req.domain.values))
        children = []
        histories = 0
        for answer in req.domain.values:
            after = step.resume((answer,))
            if not isinstance(after, Step) or not isinstance(after.effect, Show):
                raise _NeedsTree
            message = after.effect
            if (set(message.audience) | {req.player} != roles
                    or message.name != req.name or key(message.value) != key(answer)):
                raise _NeedsTree
            count, child = visit(after.resume(None), left - 2)
            histories += count
            budget.admit(histories)
            children.append((answer, req.player in message.audience, child))

        cache[state] = histories, branch(req, children)
        return cache[state]

    try:
        return visit(game.source.run(*game.source.params, checkpoint=_Frame), budget.steps)[1]
    except (_NeedsTree, InvalidGame, RecursionError):
        return None


def summarize(game, max_steps, outcomes, *, budget=None):
    from .audit import Summary

    def leaf(values):
        results = Counter({values: 1}) if outcomes else None
        return Summary(1, Counter(), Counter({(): 1}), results)

    def branch(req, children):
        decisions = Counter({req.player: 1})
        schedules = Counter()
        results = Counter() if outcomes else None
        current = ((req.player, req.name),)
        for _, _, child in children:
            decisions.update(child.decisions)
            for suffix, n in child.schedules.items():
                schedules[(current,) + suffix] += n
            if outcomes:
                results.update(child.outcomes)
        return Summary(schedules.total(), decisions, schedules, results)

    return _fold(game, budget or limits.Limits(max_steps, limits.current().histories), leaf, branch)


def uniform_scores(game):
    """Combine uniform outcome laws with local menu probabilities."""
    def leaf(values):
        return Counter({values: Fraction(1)})

    def branch(req, children):
        distribution = Counter()
        for _, _, child in children:
            for scores, probability in child.items():
                distribution[scores] += probability / len(children)
        return distribution

    return _fold(game, limits.current(), leaf, branch)


@dataclass(slots=True)
class _Plan:
    player: str
    prompt: str
    action: object
    children: dict


@dataclass(slots=True)
class _Values:
    histories: int
    baseline: tuple
    best: tuple
    plan: _Plan | None


def _against_uniform(root, actor):
    """Read only this player's transcript to recover the public position."""
    def policy(player, prompt, menu, view):
        if player != actor:
            return equally_likely(player, prompt, menu, view)
        plan = root
        events = iter(view)
        for kind, name, answer in events:
            require(plan is not None and plan.prompt == name and key(answer) in plan.children,
                    "unknown public history")
            own = plan.player == actor
            require(kind == ("answer" if own else "show"), "unexpected public event")
            shown, plan = plan.children[key(answer)]
            if own and shown:
                require(key(next(events, None)) == key(("show", name, answer)),
                        "missing public delivery")
        require(plan is not None and plan.player == actor and plan.prompt == prompt
                and tuple(plan.children) == tuple(map(key, menu)), "unexpected public request")
        return {plan.action: Fraction(1)}
    return policy


def analyze_uniform(game):
    """Uniform opponents use only the menu. A public state suffices for a best reply."""
    def leaf(payoffs):
        values = tuple(map(Fraction, payoffs))
        return _Values(1, values, values, None)

    def branch(req, children):
        i = game.players.index(req.player)
        n = len(children)
        baseline, best = [], []
        for j in range(len(game.players)):
            baseline.append(sum(c.baseline[j] for _, _, c in children) / n)
            best.append(sum(c.best[j] for _, _, c in children) / n)
        move, _, target = max(children, key=lambda item: item[2].best[i])
        best[i] = target.best[i]
        edges = {key(a): (shown, c.plan) for a, shown, c in children}
        plan = _Plan(req.player, req.name, move, edges)
        return _Values(sum(c.histories for _, _, c in children), tuple(baseline), tuple(best), plan)

    result = _fold(game, limits.current(), leaf, branch)
    if result is None:
        return None
    opts = {p: Optimum(result.baseline[i], result.best[i], _against_uniform(result.plan, p))
            for i, p in enumerate(game.players)}
    return Analysis(game, equally_likely, opts, result.histories)
