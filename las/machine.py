"""Branchable execution. Ordinary instructions run up to the next referee effect."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Callable

from . import limits
from .effects import Located, Query, SourceError, fail
from .kernel import Done, InvalidGame, Round, bind
from .spaces import size
from .values import boolean, items, key, public


@dataclass(frozen=True, slots=True)
class Evaluate:
    read: Callable
    target: Callable | None   # None for return, a no-op for a discarded value
    effectful: bool
    site: str
    overwritten: tuple = ()


@dataclass(frozen=True, slots=True)
class Test:
    read: Callable
    otherwise: int
    site: str


@dataclass(frozen=True, slots=True)
class Check:
    read: Callable
    message: str
    site: str


@dataclass(frozen=True, slots=True)
class Loop:
    read: Callable
    target: Callable
    end: int
    site: str


@dataclass(frozen=True, slots=True)
class Jump:
    pc: int


@dataclass(frozen=True, slots=True)
class Function:
    params: tuple
    code: tuple
    pure: bool
    site: str
    only_choices: bool = False
    name: str = ""
    sites: tuple = ()
    uses: tuple = field(default=(), repr=False)
    definition: str = field(default="", repr=False, compare=False)
    constants: tuple = field(default=(), repr=False, compare=False)
    _memo: dict = field(default_factory=dict, repr=False, compare=False)

    def run(self, *args, checkpoint=None):
        return self._run(0, dict(zip(self.params, args, strict=True)), checkpoint)

    def value(self, *args):
        """Share pure calculations on ordinary data across different histories."""
        # Large boards and long histories passed to helpers are poor cache
        # keys. Avoid retaining all their intermediate versions.
        if any(type(arg) is tuple and len(arg) > 64 for arg in args):
            return self.run(*args).value
        try:
            public(args)
        except InvalidGame:  # An opaque capability or a request is never a cache key.
            return self.run(*args).value
        inputs = key(args)
        if inputs not in self._memo:
            result = self.run(*args).value
            if len(self._memo) >= 8192:
                self._memo.clear()
            self._memo[inputs] = result
        return self._memo[inputs]

    def _run(self, pc, env, checkpoint):
        # This invocation owns env until it suspends. A loop cursor is an
        # immutable (sequence, index) held under the instruction's integer PC.
        iterations = 0
        while pc < len(self.code):
            op = self.code[pc]
            try:
                if isinstance(op, Jump):
                    if op.pc < pc:
                        iterations += 1
                        limits.iteration(iterations, self.code[op.pc].site)
                    pc = op.pc
                    continue
                if isinstance(op, Test):
                    if not boolean(op.read(env)):
                        pc = op.otherwise
                        continue
                elif isinstance(op, Check):
                    if not boolean(op.read(env)):
                        fail(op.site, op.message)
                elif isinstance(op, Loop):
                    if pc in env:
                        seq, i = env[pc]
                    else:
                        seq, i = items(op.read(env)), 0
                    if i == size(seq):
                        env.pop(pc, None)
                        pc = op.end
                        continue
                    op.target(env, seq[i])
                    env[pc] = (seq, i + 1)
                else:
                    value = op.read(env)
                    if op.effectful:
                        if op.target is None:
                            return value
                        if not isinstance(value, Done):
                            # This frame never mutates again. Each child gets
                            # its own dictionary, including at a joint request.
                            def resume(reply):
                                child = env.copy()
                                op.target(child, reply)
                                return self._run(pc + 1, child, checkpoint)
                            program = bind(value, resume)
                            if checkpoint is not None:
                                return checkpoint(pc, env, program)
                            return program
                        value = value.value
                    if op.target is None:
                        return Done(value)
                    op.target(env, value)
            except SourceError:
                raise
            except (InvalidGame, ZeroDivisionError) as exc:
                fail(op.site, exc)
            pc += 1
        return Done(None)


@dataclass(frozen=True, slots=True)
class Group:
    """One scheduler. A phase names each active branch and optional prompt tuple."""
    mode: str
    names: tuple[str, ...]
    phases: tuple
    site: str

    def start(self, tasks):
        return self._advance(tasks, tuple(range(len(tasks))), 0)

    def _advance(self, tasks, order, index):
        # Run everything before the next barrier, in the caller's order.
        # A task whose next decision comes later still issues its disclosures
        # and payments immediately after it receives the previous answer.
        for pos, i in enumerate(order):
            node = tasks[i]
            if isinstance(node, Done) or isinstance(node.effect, Round):
                continue

            def advance(value):
                updated = tasks[:i] + (node.resume(value),) + tasks[i+1:]
                return self._advance(updated, order[pos:], index)
            return replace(node, resume=advance)

        active = tuple(i for i, node in enumerate(tasks) if not isinstance(node, Done))
        if self.mode == "schedule":
            if index == len(self.phases):
                if active:
                    missing = ", ".join(self.names[i] for i in active)
                    fail(self.site, f"schedule ends before {missing} finished")
                return Done(tuple(t.value for t in tasks))
            phase = self.phases[index]
        else:
            if self.mode == "simultaneous":
                if not index and len(active) != len(tasks):
                    fail(self.site, "a simultaneous branch returned before asking for a decision")
                if index and active:
                    fail(self.site, "a simultaneous branch asked for a second round")
            if not active:
                return Done(tuple(t.value for t in tasks))
            phase = tuple((i, None) for i in active)

        prefix = f"{self.mode} round {index + 1}"
        requests, owners, slices = [], set(), {}
        for i, expected in phase:
            if i not in active:
                fail(self.site, f"{prefix}: {self.names[i]} already returned")
            batch = tasks[i].effect.requests
            labels = tuple(r.name for r in batch)
            if expected is not None and expected != labels:
                fail(self.site, f"{prefix}: {self.names[i]} expected {expected!r}, got {labels!r}")
            start = len(requests)
            for r in batch:
                if r.player in owners:
                    fail(self.site, f"{prefix}: multiple decisions for {r.player}")
                owners.add(r.player)
                if isinstance(r, Query) and not r.site:
                    r = replace(r, site=getattr(tasks[i], "site", self.site))
                requests.append(r)
            slices[i] = slice(start, len(requests))

        def respond(replies):
            next_tasks = list(tasks)
            for i, part in slices.items():
                next_tasks[i] = tasks[i].resume(replies[part])
            return self._advance(tuple(next_tasks), tuple(slices), index + 1)

        return Located(Round(tuple(requests)), respond, site=self.site)
