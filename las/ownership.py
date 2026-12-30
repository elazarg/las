"""Infer linear inputs and outputs at calls from each game.

An ordinary value has shape None. A pair with no owners is ordinary too.
A moved variable stays unavailable until explicitly assigned again.
"""

import ast
from dataclasses import dataclass, field

from .compiler import GROUPS, expect, pattern


PENDING = "pending commitment"
RIGHT = "decision right"
MOVED = "already moved"
CONSUMES = {"cancel": PENDING, "open_in": PENDING, "exercise": RIGHT, "delegate": RIGHT}
PRODUCES = {"commit": PENDING, "grant": RIGHT, "delegate": RIGHT}


def _pack(values):
    shape = tuple(values)
    return shape if any(shape) else None


def _live(env):
    return {k: x for k, x in env.items() if x != MOVED}


def _closed(env, node):
    remaining = ", ".join(_live(env))
    expect(not remaining, node, f"unresolved owner at return: {remaining}")


def _join(left, right, node):
    if left is None:
        return right
    if right is None:
        return left
    expect(_live(left) == _live(right), node, "branches disagree on live owners")
    return left | right


def _assign(target, shape, env):
    names = pattern(target)
    if isinstance(target, ast.Name):
        parts = (shape,)
    elif shape:
        expect(isinstance(shape, tuple) and len(shape) == len(names), target,
               "unpack the entire tuple of owners")
        parts = shape
    else:
        parts = (None,) * len(names)
    for k, item in zip(names, parts):
        expect(k not in _live(env), target, f"overwriting live owner {k}")
        if item:
            env[k] = item
        else:
            env.pop(k, None)


@dataclass
class Ownership:
    definitions: dict = field(default_factory=dict)
    known: dict = field(default_factory=dict)

    def define(self, fn, node, functions):
        self.definitions[id(fn)] = (node, functions)

    def check(self, fn, args):
        key = id(fn), args
        if key not in self.known:
            node, functions = self.definitions[id(fn)]
            checker = _Body(self, functions)
            env = {k: x for k, x in zip(fn.params, args, strict=True) if x}
            tail = checker.block(node.body, env)
            if tail is not None:
                _closed(tail, node)
                checker.exits.add(None)
            expect(len(checker.exits) == 1, node, "return paths disagree on ownership")
            self.known[key] = checker.exits.pop()
        return self.known[key]

    def root(self, fn, node):
        result = self.check(fn, (None,) * len(fn.params))
        expect(not result, node, "cannot return an owner from a game or strategy")


@dataclass
class _Body:
    context: Ownership
    calls: dict
    exits: set = field(default_factory=set)

    def plain(self, node, env):
        shape = self.move(node, env)
        expect(not shape, node, f"expected ordinary data, found {shape}")

    def move(self, node, env):
        """Evaluate one expression for its transfers of ownership."""
        if isinstance(node, ast.Name):
            shape = env.get(node.id)
            expect(shape != MOVED, node, f"{node.id} was already moved")
            if shape:
                env[node.id] = MOVED
            return shape
        if isinstance(node, ast.Tuple):
            return _pack(self.move(e, env) for e in node.elts)
        if isinstance(node, ast.ListComp):
            local = env.copy()
            for gen in node.generators:
                self.plain(gen.iter, local)
                _assign(gen.target, None, local)
                for cond in gen.ifs:
                    self.plain(cond, local)
            self.plain(node.elt, local)
            expect(_live(local) == _live(env), node, "cannot move an owner in a comprehension")
            return None
        if isinstance(node, ast.Call):
            name = node.func.id
            if name in GROUPS:
                children = (k.value for k in node.keywords) if name == "schedule" else node.args
                return _pack(self.move(arg, env) for arg in children)
            if name in self.calls:
                args = tuple(self.move(a, env) for a in node.args)
                return self.context.check(self.calls[name], args)
            if name == "declined" and isinstance(node.args[0], ast.Name):
                # A participant list is a read-only observation of a live handle.
                value = node.args[0]
                expect(env.get(value.id) in (None, PENDING), value,
                       f"cannot read {value.id} as a pending commitment")
                return None
            first = 0
            if name in CONSUMES:
                shape = self.move(node.args[0], env)
                expect(shape == CONSUMES[name], node, f"{name} requires a {CONSUMES[name]}")
                first = 1
            for arg in node.args[first:]:
                self.plain(arg, env)
            for kw in node.keywords:
                self.plain(kw.value, env)
            return PRODUCES.get(name)
        # Arithmetic, field selection, conditions and indexing consume no owners.
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.expr):
                self.plain(child, env)
        return None

    def block(self, body, env):
        for node in body:
            if env is None:
                break
            if isinstance(node, ast.Return):
                self.exits.add(None if node.value is None else self.move(node.value, env))
                _closed(env, node)
                return None
            if isinstance(node, ast.If):
                self.plain(node.test, env)
                env = _join(self.block(node.body, env.copy()),
                            self.block(node.orelse, env.copy()), node)
            elif isinstance(node, ast.For):
                self.plain(node.iter, env)
                inner = env.copy()
                _assign(node.target, None, inner)
                tail = self.block(node.body, inner)
                # The same environment must cover zero iterations and each back edge.
                env = _join(env, tail, node)
            elif isinstance(node, ast.While):
                self.plain(node.test, env)
                env = _join(env, self.block(node.body, env.copy()), node)
            elif isinstance(node, ast.Assign):
                _assign(node.targets[0], self.move(node.value, env), env)
            elif isinstance(node, ast.Assert):
                self.plain(node.test, env)
            else:
                self.plain(node.value, env)
        return env
