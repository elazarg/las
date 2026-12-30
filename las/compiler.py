"""Compile the LAS statement and expression grammar. No host evaluation."""

from __future__ import annotations

import ast
import inspect
from dataclasses import replace

from . import limits, spaces, values as v
from .effects import EFFECTS, Query, SourceError, fail, locate, request
from .kernel import InvalidGame
from .machine import Check, Evaluate, Function, Group, Jump, Loop, Test

PURE = v.PURE | {"request": request}
GROUPS = {"simultaneous", "lockstep", "schedule"}
RESERVED = PURE.keys() | EFFECTS.keys() | GROUPS | {"together", "value", "where"}


def site(node):
    return f"{node.file}:{node.lineno}"


def expect(test, node, message):
    if not test:
        fail(site(node), message)


def named_call(node):
    expect(isinstance(node, ast.Call) and isinstance(node.func, ast.Name), node,
           "expected a named call")
    return node.func.id


def keywords(node):
    result = {k.arg: k.value for k in node.keywords}
    expect(None not in result and len(result) == len(node.keywords), node,
           "expected distinct named arguments")
    return result


def pattern(target):
    if isinstance(target, ast.Name):
        return (target.id,)
    expect(isinstance(target, ast.Tuple) and target.elts
           and all(isinstance(e, ast.Name) for e in target.elts), target,
           "expected a name or tuple of names")
    names = tuple(e.id for e in target.elts)
    expect(len(names) == len(set(names)), target, "duplicate name in tuple")
    return names


def setter(target):
    names = pattern(target)
    if isinstance(target, ast.Name):
        return lambda env, x: env.__setitem__(names[0], x)

    def unpack(env, xs):
        expect(type(xs) is tuple and len(xs) == len(names), target,
               f"expected {len(names)} values to unpack")
        env.update(zip(names, xs))

    return unpack


def arguments(node):
    args = node.args
    expect(not (node.returns or args.posonlyargs or args.kwonlyargs or args.vararg
                or args.kwarg or args.defaults or any(a.annotation for a in args.args)
                or getattr(node, "type_params", ())), node, "expected plain parameters")
    params = tuple(a.arg for a in args.args)
    expect(len(set(params)) == len(params), node, "duplicate parameter")
    return params


def _phases(node, names):
    """left, left.bid and left["bid", "reserve"] all select the left branch."""
    expect(isinstance(node, ast.Tuple) and node.elts, node, "expected a nonempty tuple of rounds")
    phases = []
    for raw in node.elts:
        entries = raw.elts if isinstance(raw, ast.Tuple) else [raw]
        expect(entries, raw, "empty decision round")
        phase = []
        for ref in entries:
            prompts = None
            base = ref
            if isinstance(ref, ast.Attribute):
                base, prompts = ref.value, (ref.attr,)
            elif isinstance(ref, ast.Subscript):
                base = ref.value
                labels = ref.slice.elts if isinstance(ref.slice, ast.Tuple) else [ref.slice]
                expect(labels and all(isinstance(x, ast.Constant) and type(x.value) is str
                                      and x.value for x in labels), ref, "expected prompt names")
                prompts = tuple(x.value for x in labels)
            expect(isinstance(base, ast.Name) and base.id in names, ref,
                   "each round must name existing branches")
            i = names.index(base.id)
            expect(all(k != i for k, _ in phase), ref, "repeated branch in one round")
            phase.append((i, prompts))
        phases.append(tuple(phase))
    return tuple(phases)


class Compiler:
    def __init__(self, symbols):
        self.functions = {k: x for k, x in symbols.items() if isinstance(x, Function)}
        self.constants = {k: x for k, x in symbols.items()
                          if type(x) in (int, bool, str, tuple, range, type(None), v.Fraction, v.Record)
                          or isinstance(x, spaces.Space)}
        self.code = []
        self.pure = True
        self.only_choices = True
        self.sites = []
        self.uses = {}
        self.read_constants = {}

    def expression(self, node, scope):
        """Build a pure reader of a frame. Effects have no evaluation order here."""
        def read(child):
            return self.expression(child, scope)

        if isinstance(node, ast.Constant):
            x = node.value
            expect(type(x) in (int, bool, str, type(None)), node,
                   "use integers or exact division for numbers")
            return lambda env: x
        if isinstance(node, ast.Name):
            ident = node.id
            if ident in scope:
                return lambda env: env[ident]
            expect(ident in self.constants, node, f"unbound name {ident}")
            x = self.constants[ident]
            self.read_constants[ident] = x
            return lambda env: x
        if isinstance(node, ast.Tuple):
            parts = tuple(map(read, node.elts))
            return lambda env: spaces.pack(tuple(f(env) for f in parts))
        if isinstance(node, ast.ListComp):
            generators = []
            local = scope
            for gen in node.generators:
                expect(not gen.is_async, node, "expected a finite generator")
                values = self.expression(gen.iter, local)
                local = local.union(pattern(gen.target))
                tests = tuple(self.expression(cond, local) for cond in gen.ifs)
                generators.append((values, setter(gen.target), tests))
            result = self.expression(node.elt, local)
            at = site(node)

            def build(env):
                out, iterations = [], 0

                def visit(i, parent):
                    nonlocal iterations
                    values, put, tests = generators[i]
                    child = parent.copy()
                    for val in v.items(values(parent)):
                        iterations += 1
                        limits.iteration(iterations, at)
                        put(child, val)
                        if all(v.boolean(test(child)) for test in tests):
                            if i + 1 == len(generators):
                                out.append(result(child))
                            else:
                                visit(i + 1, child)

                visit(0, env)
                return spaces.pack(tuple(out))

            return build
        if isinstance(node, ast.Subscript):
            seq, i = read(node.value), read(node.slice)
            return lambda env: v.index(seq(env), i(env))
        if isinstance(node, ast.Attribute):
            obj, attr = read(node.value), node.attr
            return lambda env: v.field(obj(env), attr)
        if isinstance(node, ast.IfExp):
            cond, yes, no = read(node.test), read(node.body), read(node.orelse)
            return lambda env: yes(env) if v.boolean(cond(env)) else no(env)
        if isinstance(node, ast.UnaryOp):
            part = read(node.operand)
            if isinstance(node.op, ast.Not):
                return lambda env: not v.boolean(part(env))
            if isinstance(node.op, ast.USub):
                return lambda env: -v.number(part(env))
        if isinstance(node, ast.BoolOp):
            parts = tuple(map(read, node.values))
            combine = all if isinstance(node.op, ast.And) else any
            return lambda env: combine(v.boolean(f(env)) for f in parts)
        if isinstance(node, ast.BinOp) and type(node.op) in v.ARITH:
            op = v.ARITH[type(node.op)]
            numeric = v.integer if isinstance(node.op, (ast.FloorDiv, ast.Mod)) else v.number
            a, b = read(node.left), read(node.right)
            if isinstance(node.op, ast.Add):
                return lambda env: op(a(env), b(env))
            return lambda env: v.reduced(op(numeric(a(env)), numeric(b(env))))
        if isinstance(node, ast.Compare):
            first = read(node.left)
            pairs = tuple((type(op), read(rhs)) for op, rhs in zip(node.ops, node.comparators))
            expect(all(k in v.ORDER or k in (ast.In, ast.NotIn, ast.Eq, ast.NotEq)
                       for k, _ in pairs), node, "unsupported comparison")

            def compare(env):
                a = first(env)
                for kind, rhs in pairs:
                    b = rhs(env)
                    if kind in v.ORDER:
                        matches = v.ORDER[kind](v.number(a), v.number(b))
                    else:
                        op = v.contains if kind in (ast.In, ast.NotIn) else v.same
                        matches = op(a, b) == (kind in (ast.In, ast.Eq))
                    if not matches:
                        return False
                    a = b
                return True

            return compare
        if isinstance(node, ast.Call):
            reader, effectful = self.call(node, scope)
            expect(not effectful, node, f"give {node.func.id} its own statement")
            return reader
        fail(site(node), f"unsupported expression {type(node).__name__}")

    def call(self, node, scope):
        label = named_call(node)
        named = keywords(node)
        at = site(node)
        if label in GROUPS:
            self.sites.append((at, label, ast.unparse(node.args[0])
                               if label == "schedule" and node.args else "", ()))
            if label == "schedule":
                names = tuple(named)
                expect(len(names) >= 2 and len(node.args) == 1, node,
                       "schedule expects a plan and two or more named calls")
                group = Group(label, names, _phases(node.args[0], names), at)
                children = named.values()
            else:
                expect(len(node.args) >= 2 and not named, node,
                       f"{label} expects two or more positional calls")
                group = Group(label, tuple(str(i+1) for i in range(len(node.args))), (), at)
                children = node.args
            tasks = []
            for child in children:
                read, effectful = self.call(child, scope)
                expect(effectful, child, "a scheduled call must be an effectful procedure")
                tasks.append(read)
            return lambda env: group.start(tuple(task(env) for task in tasks)), True

        primitive = label not in self.functions
        if label == "where":
            expect(not named and len(node.args) >= 2 and isinstance(node.args[1], ast.Name),
                   node, "expected where(moves, predicate, ...)")
            base, ref, *params = node.args
            rule = self.functions.get(ref.id)
            expect(rule is not None and rule.pure and len(rule.params) == 1 + len(params),
                   ref, "expected a pure legality rule with the move as its first argument")
            self.uses[ref.id] = rule
            self.sites.append((at, label, ast.unparse(node),
                               (("moves", ast.unparse(base)), ("predicate", ref.id))))
            fn = lambda values, *args: v.restricted(values, rule, *args)
            effectful = False
        elif primitive:
            fn = PURE.get(label) or EFFECTS.get(label)
            expect(fn is not None, node, f"unknown procedure {label}")
            expect(not named or label in ("payoff", "record", "choose", "request", "draw", "scores"),
                   node, f"{label} expects positional arguments")
            if label == "scores":
                expect(named.keys() <= {"discount"}, node, "unknown named argument to scores")
            if label == "payoff":
                expect(len(node.args) in (0, 2), node, "expected payoff(roles, amounts) or named payoffs")
            if label in ("choose", "request", "draw"):
                allowed = {"to", "weights"} if label == "draw" else {"knows", "possible"}
                if label == "choose":
                    allowed.add("to")
                expect(named.keys() <= allowed, node, f"unknown named argument to {label}")
            try:
                bound = inspect.signature(fn).bind(*node.args, **named)
            except TypeError as exc:
                fail(at, f"{label} {exc}")
            effectful = label in EFFECTS
            if effectful or label in {"request", "payoff", "scores", "average", "net"}:
                args = named if label == "payoff" else bound.arguments
                if label == "payoff" and node.args:
                    args = {"*roles": node.args[0], "*amounts": node.args[1], **named}
                terms = tuple((k, ast.unparse(x)) for k, x in args.items()
                              if isinstance(x, ast.expr))
                self.sites.append((at, label, ast.unparse(node), terms))
        else:
            callee = self.functions[label]
            self.uses[label] = callee
            terms = tuple((k, ast.unparse(x)) for k, x in zip(callee.params, node.args))
            self.sites.append((at, "call", ast.unparse(node), terms))
            expect(not named and len(node.args) == len(callee.params), node,
                   f"{label} expects {len(callee.params)} positional arguments")
            effectful = not callee.pure
            fn = callee.run if effectful else callee.value
        inputs = (base, *params) if label == "where" else node.args
        args = tuple(self.expression(x, scope) for x in inputs)
        kwargs = {k: self.expression(x, scope) for k, x in named.items()}

        def invoke(env):
            try:
                result = fn(*(arg(env) for arg in args), **{k: f(env) for k, f in kwargs.items()})
                if primitive and effectful:
                    return locate(result, at)
                if isinstance(result, Query):
                    return replace(result, site=at)
                return result
            except SourceError:
                raise
            except (InvalidGame, ZeroDivisionError) as exc:
                fail(at, exc)

        return invoke, effectful

    def block(self, body, names):
        scope = set(names)
        continues = True
        for node in body:
            pc = len(self.code)
            at = site(node)
            if isinstance(node, ast.If):
                test = self.expression(node.test, scope)
                self.code.append(None)
                yes, left = self.block(node.body, scope)
                jump = len(self.code)
                self.code.append(None)
                self.code[pc] = Test(test, jump+1, at)
                no, right = self.block(node.orelse, scope)
                self.code[jump] = Jump(len(self.code))
                # Only a branch that reaches the join owes it a binding.
                if left and right:
                    scope.update(yes & no)
                elif left or right:
                    scope.update(yes if left else no)
                else:
                    continues = False
            elif isinstance(node, ast.For) and not node.orelse:
                self.sites.append((at, "for", f"for {ast.unparse(node.target)} in {ast.unparse(node.iter)}", ()))
                seq = self.expression(node.iter, scope)
                self.code.append(None)
                self.block(node.body, scope.union(pattern(node.target)))
                self.code.append(Jump(pc))
                self.code[pc] = Loop(seq, setter(node.target), len(self.code), at)
            elif isinstance(node, ast.While) and not node.orelse:
                self.sites.append((at, "while", "while " + ast.unparse(node.test), ()))
                test = self.expression(node.test, scope)
                self.code.append(None)
                self.block(node.body, scope)
                self.code.append(Jump(pc))
                self.code[pc] = Test(test, len(self.code), at)
            elif isinstance(node, ast.Assert):
                msg = f"assertion failed ({ast.unparse(node.test)})"
                if node.msg is not None:
                    expect(isinstance(node.msg, ast.Constant) and type(node.msg.value) is str,
                           node, "expected a literal assertion message")
                    msg += f" {node.msg.value}"
                self.code.append(Check(self.expression(node.test, scope), msg, at))
            elif isinstance(node, (ast.Assign, ast.Expr, ast.Return)):
                expr = node.value
                if isinstance(expr, ast.Call):
                    read, effectful = self.call(expr, scope)
                elif expr is not None:
                    read, effectful = self.expression(expr, scope), False
                else:
                    read, effectful = lambda env: None, False
                if effectful:
                    self.pure = False
                    self.only_choices &= (named_call(expr) == "choose"
                                          and set(keywords(expr)) == {"to"}
                                          and not isinstance(node, ast.Return))
                put = None
                overwritten = ()
                if isinstance(node, ast.Assign):
                    expect(len(node.targets) == 1, node, "expected a single assignment")
                    put = setter(node.targets[0])
                    names = pattern(node.targets[0])
                    scope.update(names)
                    if effectful:
                        # A previous binding cannot affect this call or its
                        # continuation if it is overwritten without being read.
                        reads = {n.id for n in ast.walk(expr) if isinstance(n, ast.Name)}
                        overwritten = tuple(k for k in names if k not in reads)
                elif isinstance(node, ast.Expr):
                    expect(effectful, node, "expected an effect or assignment")
                    put = lambda env, val: None
                else:
                    continues = False
                self.code.append(Evaluate(read, put, effectful, at, overwritten))
            else:
                fail(at, f"unsupported statement {type(node).__name__}")
        return scope, continues

    def compile(self, node, params):
        self.block(node.body, params)
        return Function(params, tuple(self.code), self.pure, site(node),
                        only_choices=self.only_choices and not self.pure, name=node.name,
                        sites=tuple(self.sites), uses=tuple(self.uses.items()),
                        definition=node.definition, constants=tuple(self.read_constants.items()))
