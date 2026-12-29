"""Explicit schedules for existing one- or multi-round LAS procedures."""

import ast
from dataclasses import dataclass
from pathlib import Path

from las.kernel import InvalidGame, Round
from las.language import _Modules, _Schedules
from las.source import Procedure, Product, Table, _definition, _expect, _fail


@dataclass(frozen=True)
class _Plan(Procedure):
    names: tuple
    phases: tuple
    members: tuple
    site: ast.Call

    def run(self, *args):
        tasks = {k: f(*xs) for k, f, xs in zip(self.names, self.members, args, strict=True)}
        pending, results = {}, {}

        def advance(name, answers):
            # Run consequences immediately, even if this branch next acts much later.
            task = tasks[name]
            try:
                effect = task.send(answers)
                while not isinstance(effect, Round):
                    effect = task.send((yield effect))
            except StopIteration as finished:
                results[name] = finished.value
            else:
                pending[name] = effect.requests

        for name in self.names:
            yield from advance(name, None)
        for i, phase in enumerate(self.phases, 1):
            requests, owners, slices = [], set(), {}
            for name in phase:
                if name not in pending:
                    _fail(self.site, f"round {i}: {name} already returned")
                start = len(requests)
                for r in pending.pop(name):
                    if r.player in owners:
                        _fail(self.site, f"round {i}: multiple decisions for {r.player}")
                    owners.add(r.player)
                    requests.append(r)
                slices[name] = slice(start, len(requests))
            replies = yield Round(tuple(requests))
            for name in phase:
                yield from advance(name, replies[slices[name]])
        if pending:
            _fail(self.site, f"schedule ends before {', '.join(pending)} finished")
        return tuple(results[k] for k in self.names)


class _Timed(_Schedules):
    def visit_Call(self, node):
        if not isinstance(node.func, ast.Name) or node.func.id != "schedule":
            return super().visit_Call(node)
        names = tuple(kw.arg for kw in node.keywords)
        _expect(len(names) >= 2 and None not in names and len(set(names)) == len(names),
                node, "schedule requires distinct named branches")
        _expect(len(node.args) == 1 and isinstance(node.args[0], ast.Tuple)
                and node.args[0].elts, node, "supply an explicit tuple of rounds")
        phases = []
        for phase in node.args[0].elts:
            entries = phase.elts if isinstance(phase, ast.Tuple) else [phase]
            _expect(entries and all(isinstance(k, ast.Name) and k.id in names for k in entries),
                    phase, "each round must name existing branches")
            keys = tuple(k.id for k in entries)
            _expect(len(set(keys)) == len(keys), phase, "repeated branch in one round")
            phases.append(keys)
        # Reuse ordinary call resolution, static argument checks and lexical bindings.
        group = ast.copy_location(ast.Call(func=ast.Name(id="simultaneous", ctx=ast.Load()),
                                           args=[kw.value for kw in node.keywords], keywords=[]), node)
        group.file = node.file
        call = super().visit_Call(group)
        batch = self.scope[call.func.id]
        self.scope[call.func.id] = _Plan([], batch.params, {}, (), names, tuple(phases),
                                        batch.members, node)
        return call


class _ScheduledModules(_Modules):
    def declarations(self, node, scope):
        if isinstance(node, ast.FunctionDef):
            compiler = _Timed(scope)
            compiler.visit(node)
            result = [(node.name, _definition(node, compiler.scope))]
        else:
            result = super().declarations(node, scope)
        for name, obj in result:
            _expect(name != "schedule", node, "reserved name schedule")
            yield name, obj


def load(path):
    file = Path(path).resolve()
    return _ScheduledModules(file.parent).read(file)


def entry(path, name=None):
    name = name or Path(path).stem
    table = load(path).get(name)
    if not isinstance(table, (Table, Product)):
        raise InvalidGame(f"{path}: expected a game named {name}")
    return table
