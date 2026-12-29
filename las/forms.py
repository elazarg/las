"""Lowering for seven embedded forms. The textual form is in las.owned."""

from dataclasses import dataclass
from typing import Callable

from las.kernel import Branch, Done, InvalidGame, Parallel, Request, Round, Show, Step, bind, perform


def procedure(body, *args):
    """Replay a pure generator to make suspended procedures branchable."""
    def resume(history):
        program = body(*args)
        try:
            effect = next(program)
            for value in history:
                effect = program.send(value)
        except StopIteration as finished:
            return Done(finished.value)
        return Step(effect, lambda value: resume(history + (value,)))

    return resume(())


@dataclass(frozen=True)
class Expression:
    program: object

    @classmethod
    def value(cls, value):
        return cls(Done(value))

    @classmethod
    def effect(cls, effect):
        return cls(perform(effect))

    def let(self, continuation):
        return Expression(bind(self.program, lambda value: continuation(value).program))

    def then(self, continuation):
        return self.let(lambda _: continuation())


@dataclass(frozen=True)
class Transition:
    effect: object
    advance: Callable


def machine(initial, dispatch):
    if isinstance(initial, Done):
        return initial
    phase, data = initial
    transition = dispatch[phase](data)
    return Step(transition.effect, lambda reply: machine(transition.advance(reply), dispatch))


@dataclass(frozen=True)
class Rule:
    name: str
    when: Callable
    effect: Callable
    update: Callable = lambda facts, value: {}


def rules(facts, clauses):
    enabled = [clause for clause in clauses if clause.when(facts)]
    if len(enabled) != 1:
        raise InvalidGame(f"expected exactly one enabled rule for {facts!r}: {[r.name for r in enabled]}")
    rule = enabled[0]
    effect = rule.effect(facts)
    if isinstance(effect, Done):
        return effect
    return Step(effect, lambda reply: rules(facts | rule.update(facts, reply), clauses))


@dataclass(frozen=True)
class Party:
    name: str

    def sends(self, name, domain):
        return Request(self.name, name, domain)

    def learns(self, name, located):
        return Show((self.name,), name, located.value)


@dataclass(frozen=True)
class Located:
    value: object
    readers: frozenset[str]

    def at(self, party):
        if party.name not in self.readers:
            raise InvalidGame(f"{party.name} cannot read this located value")
        return self.value


def at_referee(effect, receiver="Referee"):
    return bind(perform(effect), lambda value: Done(Located(value, frozenset({receiver}))))


def gather(*requests):
    def locate(values):
        return Done(tuple(Located(v, frozenset({"Referee", r.player}))
                          for r, v in zip(requests, values, strict=True)))
    return bind(perform(Round(requests)), locate)


@dataclass(frozen=True)
class Task:
    name: str
    inputs: tuple[str, ...]
    run: Callable


def dataflow(tasks, result, values=None):
    """Dependency-driven evaluation with a stable source-order tie breaker."""
    values = {} if values is None else values.copy()
    names = tuple(task.name for task in tasks)
    if len(set(names)) != len(names):
        raise InvalidGame("duplicate dataflow task")
    if set(names) & values.keys():
        raise InvalidGame("a task overwrites an input")
    if not tasks:
        return Done(result(values))
    task = next((candidate for candidate in tasks if set(candidate.inputs) <= values.keys()), None)
    if task is None:
        raise InvalidGame("dataflow dependencies are cyclic or unavailable")
    remaining = [candidate for candidate in tasks if candidate is not task]
    outputs = task.run(*(values[k] for k in task.inputs))
    program = outputs if isinstance(outputs, (Step, Done)) else perform(outputs)
    return bind(program, lambda value: dataflow(remaining, result, values | {task.name: value}))


@dataclass(frozen=True)
class Component:
    build: Callable

    def __call__(self, parameters):
        return self.build(parameters)

    def then(self, downstream):
        return Component(lambda parameters: bind(
            self(parameters), lambda output: downstream(output)
        ))

    @classmethod
    def operation(cls, effect):
        return cls(lambda parameters: perform(effect(parameters)))

    @classmethod
    def function(cls, function):
        return cls(lambda parameters: Done(function(parameters)))

    @classmethod
    def parallel(cls, *scoped):
        return cls(lambda parameters: perform(Parallel(tuple(
            Branch(players, accounts, component(parameters))
            for players, accounts, component in scoped
        ))))
