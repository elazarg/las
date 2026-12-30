"""Public driver for .las games and libraries, including dependency substitution."""

from __future__ import annotations

import ast
from dataclasses import dataclass, replace
from fractions import Fraction
from functools import cached_property
from pathlib import Path

from . import limits
from .compiler import Compiler, RESERVED, arguments, expect, keywords, named_call, site
from .effects import SourceError, fail
from .handles import managed
from .kernel import Game, InvalidGame
from .machine import Function
from .ownership import Ownership
from .syntax import parse
from .tables import Tables
from .values import Scores, description, integer, law, public, reduced
from .vocabulary import Net, Payoff


@dataclass(frozen=True)
class Strategy:
    function: Function

    def __call__(self, player, prompt, menu, view):
        try:
            # A play supplies a longer view each turn. Retaining every prefix
            # as a memo key would make the policy's live storage quadratic.
            result = self.function.run(player, prompt, menu, tuple(view))
            return law(result.value, menu)
        except InvalidGame as exc:
            raise InvalidGame(f"{self.function.site}: strategy for {player}.{prompt} "
                              f"after {view!r}: {exc}") from exc


class FormGame(Game):
    """A public referee result without preferences. No artificial zero scores."""


@dataclass(frozen=True)
class ChoiceGame(Game):
    """The compiler found only direct choices and pure calculations."""
    source: Function


@dataclass(frozen=True)
class CombinedGame(Game):
    """Keep components available for timing and information audits on demand."""
    components: tuple


@dataclass(frozen=True)
class Parameter:
    name: str
    default: object
    value: object
    source: str


@dataclass(frozen=True)
class Table:
    function: Function
    funds: dict
    form: bool = False
    valuation: Function | None = None
    parameters: tuple[Parameter, ...] = ()

    @cached_property
    def game(self):
        players = self.function.params

        def utility(outcome):
            if self.form:
                raise InvalidGame("a game form needs a valuation for analysis")
            value = outcome.result
            if self.valuation is not None:
                value = self.valuation.value(public(value))
            if not isinstance(value, (Payoff, Net, Scores)):
                fail((self.valuation or self.function).site,
                     "return payoff(...), net(asset) or scores(stream)")
            try:
                return value.evaluate(players, self.funds, outcome)
            except InvalidGame as exc:
                message = str(exc)
                if isinstance(value, Net) and type(value.asset) is str:
                    for (asset, owner), end in outcome.balances:
                        start = self.funds.get((asset, owner), 0)
                        if asset == value.asset and owner not in players and start != end:
                            message += f"\n  {asset} {owner} opened with {start}, closed with {end}"
                fail((self.valuation or self.function).site, message)

        if self.function.only_choices and not self.form:
            return ChoiceGame(players, self.funds, self.function.run(*players), utility, self.function)
        kind = FormGame if self.form else Game
        return managed(kind(players, self.funds, self.function.run(*players), utility))

    @limits.exact
    def analyze(self, *, timing=False):
        from .audit import analyze
        return analyze(self.game, timing=timing)


@dataclass(frozen=True)
class Product:
    parts: dict
    seats: dict
    parameters: tuple[Parameter, ...] = ()

    @cached_property
    def _tables(self):
        games = {label: part.game for label, part in self.parts.items()}
        return Tables(seats=self.seats, **games)

    @cached_property
    def game(self):
        product = self._tables.game
        return CombinedGame(product.players, product.funds, product.program, product.utility,
                            tuple(self._tables.tables.values()))

    @limits.exact
    def analyze(self, *, timing=False):
        # Synchronized tables need predictable local event times even
        # when a caller is analyzing the product without a visible clock.
        parts = {k: t.analyze(timing=True) for k, t in self.parts.items()}
        return self._tables.combine(self.game, parts)


def _literal(node, kind):
    expect(isinstance(node, ast.Constant) and type(node.value) is kind
           and (kind is not str or node.value), node, f"expected literal {kind.__name__}")
    return node.value


def _constant(expr, symbols, convert=description):
    try:
        return convert(Compiler(symbols).expression(expr, set())({}))
    except SourceError:
        raise
    except (InvalidGame, ZeroDivisionError) as exc:
        fail(site(expr), exc)


def _product(node, symbols):
    expect(named_call(node) == "together" and not node.args and node.keywords, node,
           "expected together(table=game, ...)")
    parts, seats = {}, {}
    for label, slot in keywords(node).items():
        expect(label != "seats", slot, "reserved table name")
        target = slot
        if isinstance(slot, ast.Call) and not slot.args:
            target = slot.func
            seats[label] = {role: _literal(val, str) for role, val in keywords(slot).items()}
        expect(isinstance(target, ast.Name) and isinstance(symbols.get(target.id), (Table, Product)),
               slot, "expected a game with optional role assignments")
        expect(not getattr(symbols[target.id], "form", False), slot,
               "attach a valuation before combining games")
        parts[label] = symbols[target.id]
    return Product(parts, seats)


def _valued(node, symbols, ownership):
    expect(len(node.args) == 2 and not node.keywords
           and all(isinstance(x, ast.Name) for x in node.args), node,
           "expected value(form, valuation)")
    form, fn = (symbols.get(x.id) for x in node.args)
    expect(isinstance(form, Table) and form.form, node, "expected a game form")
    expect(isinstance(fn, Function) and fn.pure and len(fn.params) == 1, node,
           "expected a pure valuation of one result")
    ownership.root(fn, node)
    return Table(form.function, form.funds, valuation=fn)


def _definition(node, symbols, ownership):
    params = arguments(node)
    strategy, form, players, funds = False, False, (), {}
    for i, decl in enumerate(node.decorator_list):
        if i == 0 and isinstance(decl, ast.Name) and decl.id == "strategy":
            expect(len(params) == 4 and len(node.decorator_list) == 1, node,
                   "@strategy requires (player, prompt, menu, view)")
            strategy = True
        elif i == 0:
            kind = named_call(decl)
            expect(kind in ("game", "form") and decl.args and not decl.keywords and not params
                   and all(isinstance(x, ast.Name) for x in decl.args), decl,
                   "expected @game(roles) or @form(roles)")
            form = kind == "form"
            players = tuple(x.id for x in decl.args)
            expect(len(set(players)) == len(players), decl, "duplicate role")
        else:
            expect(named_call(decl) == "fund" and len(decl.args) == 1 and decl.keywords,
                   decl, "expected @fund(asset, ...)")
            asset = _literal(decl.args[0], str)
            for owner, amount in keywords(decl).items():
                n = _constant(amount, symbols, integer)
                expect(n >= 0 and (asset, owner) not in funds, decl, "invalid or repeated funding")
                funds[asset, owner] = n

    compiler = Compiler(symbols)
    fn = compiler.compile(node, players or params)
    ownership.define(fn, node, compiler.functions)
    if strategy:
        expect(fn.pure, node, "a strategy must be pure")
        ownership.root(fn, node)
        return Strategy(fn)
    if players:
        ownership.root(fn, node)
        return Table(fn, funds, form=form)
    return fn


class Modules:
    """A fresh import graph per build. Resolve each sibling once, before use."""

    def __init__(self, replacement=None, parameters=None):
        self.loaded = {}
        self.active = set()
        self.ownership = Ownership()
        self.redirect = {}
        self.changed = False
        self.settings = dict(parameters or {})
        self.parameters = {}
        if replacement is not None:
            old, new = (Path(p).resolve() for p in replacement)
            self.redirect[old] = new

    def parameter(self, node, symbols, module):
        local = node.targets[0].id
        name = f"{module}.{local}" if module else local
        default = _constant(node.value, symbols)
        expect(type(default) in (int, Fraction, bool, str), node,
               "expected a scalar parameter default")
        value = reduced(self.settings.pop(name, default))
        expect(type(value) is type(default) or (type(default) is Fraction and type(value) is int),
               node, f"wrong type for parameter {name}, default is {default!r}")
        self.parameters[name] = Parameter(name, default, value, site(node))
        return value

    def read(self, path, module=None):
        path = path.resolve()
        if path in self.loaded:
            return self.loaded[path]
        if path.suffix != ".las" or path in self.active:
            raise InvalidGame(f"cyclic or invalid LAS import: {path.name}")
        self.active.add(path)
        try:
            tree = parse(path.read_text(encoding="utf-8"), path.name)
        except (SyntaxError, OSError, UnicodeError) as exc:
            raise InvalidGame(f"cannot read {path.name}: {exc}") from exc
        symbols = {}

        def define(name, value):
            expect(name not in symbols and name not in RESERVED, node,
                   f"duplicate or reserved name {name}")
            symbols[name] = value

        for node in tree.body:
            if isinstance(node, ast.ImportFrom):
                expect(not node.level and node.module and node.module.isidentifier(), node,
                       "import a sibling LAS module")
                source = path.with_name(node.module + ".las").resolve()
                expect(source.parent == path.parent, node, "import escapes sibling directory")
                if source in self.redirect:
                    source = self.redirect[source]
                    self.changed = True
                other = self.read(source, node.module)
                for item in node.names:
                    expect(item.name in other, node, f"unknown import {item.name}")
                    define(item.asname or item.name, other[item.name])
            elif isinstance(node, ast.FunctionDef):
                define(node.name, _definition(node, symbols, self.ownership))
            elif (isinstance(node, ast.Assign) and len(node.targets) == 1
                  and isinstance(node.targets[0], ast.Name)):
                expr = node.value
                if getattr(node, "parameter", False):
                    value = self.parameter(node, symbols, module)
                elif isinstance(expr, ast.Call) and named_call(expr) == "together":
                    value = _product(expr, symbols)
                elif isinstance(expr, ast.Call) and named_call(expr) == "value":
                    value = _valued(expr, symbols, self.ownership)
                else:
                    value = _constant(expr, symbols)
                define(node.targets[0].id, value)
            else:
                fail(site(node), "expected a sibling import, constant, procedure, strategy or game")
        self.active.remove(path)
        self.loaded[path] = symbols
        return symbols


def load(path, *, replacement=None, parameters=None):
    """Compile one entry file and its imports. A replacement is an (old, new) path pair."""
    modules = Modules(replacement, parameters)
    result = modules.read(Path(path))
    if replacement and not modules.changed:
        raise InvalidGame(f"{Path(replacement[0]).name} is not imported by {Path(path).name}")
    if modules.settings:
        raise InvalidGame(f"unknown parameter {next(iter(modules.settings))!r}")
    if modules.parameters:
        settings = tuple(modules.parameters.values())
        return {name: replace(obj, parameters=settings) if isinstance(obj, (Table, Product)) else obj
                for name, obj in result.items()}
    return result


def select(symbols, name):
    value = symbols.get(name)
    if not isinstance(value, (Table, Product)):
        raise InvalidGame(f"expected a game named {name!r}")
    return value


def entry(path, name=None, *, replacement=None, parameters=None):
    module = load(path, replacement=replacement, parameters=parameters)
    return select(module, name or Path(path).stem)
