"""Read .las files. Python supplies indentation and expression parsing only."""

import ast
import inspect
import operator
from dataclasses import dataclass
from pathlib import Path

from las.factored import analyze, combine
from las.forms import procedure
from las.handles import managed
from las.kernel import Game, InvalidGame
from las.staged import Resolution
from las.together import Together
from las.vocabulary import EFFECTS, PURE, Net, Payoff


ARITH = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
         ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}
ORDER = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}


def _fail(node, message):
    raise InvalidGame(f"{node.file}:{node.lineno}: {message}")


def _expect(test, node, message):
    if not test:
        _fail(node, message)


def _typed(value, kind, node):
    _expect(type(value) is kind, node, f"expected {kind.__name__}, got {type(value).__name__}")
    return value


def _keywords(node):
    keys = [kw.arg for kw in node.keywords]
    _expect(None not in keys and len(keys) == len(set(keys)), node, "expected distinct names")
    return {kw.arg: kw.value for kw in node.keywords}


def _pattern(node):
    if isinstance(node, ast.Name):
        return (node.id,)
    if isinstance(node, ast.Tuple) and all(isinstance(item, ast.Name) for item in node.elts):
        names = tuple(item.id for item in node.elts)
        if names and len(names) == len(set(names)):
            return names
    _fail(node, "expected a name or distinct names in a tuple")


def _validate_expr(node, scope, calls, allow_effect=False):
    def pure(child):
        _validate_expr(child, scope, calls)

    if isinstance(node, ast.Constant) and type(node.value) in (int, bool, str, type(None)):
        return
    if isinstance(node, ast.Name):
        _expect(node.id in scope, node, f"unbound name {node.id}")
    elif isinstance(node, ast.Tuple):
        for item in node.elts:
            pure(item)
    elif isinstance(node, ast.Subscript):
        pure(node.value)
        pure(node.slice)
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.Not)):
        pure(node.operand)
    elif isinstance(node, ast.BinOp) and type(node.op) in ARITH:
        pure(node.left)
        pure(node.right)
    elif isinstance(node, ast.BoolOp):
        for item in node.values:
            pure(item)
    elif (isinstance(node, ast.Compare) and len(node.ops) == 1
          and type(node.ops[0]) in (*ORDER, ast.Eq, ast.NotEq, ast.In, ast.NotIn)):
        pure(node.left)
        pure(node.comparators[0])
    elif isinstance(node, ast.IfExp):
        for item in (node.test, node.body, node.orelse):
            pure(item)
    elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        name = node.func.id
        if name not in PURE:
            _expect(name in EFFECTS or name in calls, node, f"unknown procedure {name}")
            _expect(allow_effect, node, f"give {name} its own statement")
        if name in calls:
            _expect(len(node.args) == len(calls[name].params), node, f"wrong arity for {name}")
        _expect(not node.keywords or name == "payoff", node, "expected positional arguments")
        keywords = _keywords(node)
        if name not in calls:
            function = PURE[name] if name in PURE else EFFECTS[name]
            try:
                inspect.signature(function).bind(*node.args, **keywords)
            except TypeError as exc:
                _fail(node, f"{name}: {exc}")
        for item in (*node.args, *keywords.values()):
            pure(item)
    else:
        _fail(node, f"unsupported expression {type(node).__name__}")


def _validate(body, scope, calls):
    scope = set(scope)
    for node in body:
        if isinstance(node, (ast.Expr, ast.Return, ast.Assign)) and node.value is not None:
            _validate_expr(node.value, scope, calls, True)
            if isinstance(node, ast.Assign):
                _expect(len(node.targets) == 1, node, "expected one assignment target")
                scope.update(_pattern(node.targets[0]))
        elif isinstance(node, ast.If):
            _validate_expr(node.test, scope, calls)
            yes = _validate(node.body, scope, calls)
            no = _validate(node.orelse, scope, calls)
            scope.update(yes & no)
        elif isinstance(node, ast.For) and not node.orelse:
            _validate_expr(node.iter, scope, calls)
            _validate(node.body, scope.union(_pattern(node.target)), calls)
        else:
            _fail(node, f"unsupported statement {type(node).__name__}")
    return scope


def _same(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, tuple):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def _value(node, env):
    def read(child):
        return _value(child, env)

    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, ast.Tuple):
        return tuple(map(read, node.elts))
    if isinstance(node, ast.Subscript):
        seq, index = read(node.value), read(node.slice)
        if isinstance(seq, Resolution):
            _expect(index in seq, node, "unknown participant")
        else:
            _typed(seq, tuple, node)
            _expect(0 <= _typed(index, int, node) < len(seq), node, "index out of range")
        return seq[index]
    if isinstance(node, ast.IfExp):
        return read(node.body if _typed(read(node.test), bool, node) else node.orelse)
    if isinstance(node, ast.UnaryOp):
        if isinstance(node.op, ast.Not):
            return not _typed(read(node.operand), bool, node)
        return -_typed(read(node.operand), int, node)
    if isinstance(node, ast.BoolOp):
        test = all if isinstance(node.op, ast.And) else any
        return test(_typed(read(v), bool, v) for v in node.values)
    if isinstance(node, ast.BinOp):
        a, b = (_typed(read(x), int, x) for x in (node.left, node.right))
        if isinstance(node.op, (ast.FloorDiv, ast.Mod)):
            _expect(b != 0, node, "division by zero")
        return ARITH[type(node.op)](a, b)
    if isinstance(node, ast.Compare):
        a, b, op = read(node.left), read(node.comparators[0]), type(node.ops[0])
        if op in ORDER:
            return ORDER[op](_typed(a, int, node), _typed(b, int, node))
        if op in (ast.In, ast.NotIn):
            return any(_same(a, v) for v in _typed(b, tuple, node)) == (op is ast.In)
        return _same(a, b) == (op is ast.Eq)
    args = tuple(map(read, node.args))
    kwargs = {k: read(v) for k, v in _keywords(node).items()}
    try:
        return PURE[node.func.id](*args, **kwargs)
    except (InvalidGame, TypeError, AttributeError) as exc:
        _fail(node, str(exc))


def _rhs(node, env, calls):
    if not isinstance(node, ast.Call) or node.func.id in PURE:
        return _value(node, env)
    name = node.func.id
    args = tuple(_value(child, env) for child in node.args)
    if name in calls:
        return (yield from calls[name].run(*args))
    try:
        return (yield from EFFECTS[name](*args))
    except (InvalidGame, TypeError, AttributeError) as exc:
        _fail(node, str(exc))


def _bind(target, value, env):
    if isinstance(target, ast.Name):
        env[target.id] = value
    else:
        names = _pattern(target)
        _expect(type(value) is tuple and len(value) == len(names), target, "wrong tuple shape")
        env.update(zip(names, value))


@dataclass(frozen=True)
class _Return:
    value: object


def _block(body, env, calls):
    for node in body:
        if isinstance(node, ast.If):
            yes = _typed(_value(node.test, env), bool, node)
            result = yield from _block(node.body if yes else node.orelse, env, calls)
            if result is not None:
                return result
        elif isinstance(node, ast.For):
            items = _typed(_value(node.iter, env), tuple, node)
            for item in items:
                _bind(node.target, item, env)
                result = yield from _block(node.body, env, calls)
                if result is not None:
                    return result
        else:
            value = yield from _rhs(node.value, env, calls)
            if isinstance(node, ast.Return):
                return _Return(value)
            if isinstance(node, ast.Assign):
                _bind(node.targets[0], value, env)


@dataclass(frozen=True)
class Procedure:
    body: list
    params: tuple
    calls: dict
    players: tuple

    def run(self, *args):
        env = {p: p for p in self.players} | dict(zip(self.params, args, strict=True))
        result = yield from _block(self.body, env, self.calls)
        return None if result is None else result.value


@dataclass(frozen=True)
class Table:
    game: Game

    def analyze(self):
        return analyze(self.game)


@dataclass(frozen=True)
class Product:
    parts: dict
    seats: dict

    @property
    def game(self):
        return Together(seats=self.seats, **{k: t.game for k, t in self.parts.items()}).game

    def analyze(self):
        return combine(seats=self.seats, **{k: t.analyze() for k, t in self.parts.items()})


def _definition(node, symbols):
    sig = node.args
    _expect(not (node.returns or sig.posonlyargs or sig.kwonlyargs or sig.vararg or sig.kwarg
                 or sig.defaults or any(a.annotation for a in sig.args)
                 or getattr(node, "type_params", ())), node, "expected plain parameters")
    params = tuple(a.arg for a in sig.args)
    _expect(len(set(params)) == len(params), node, "duplicate parameter")
    players, funds = (), {}
    for i, d in enumerate(node.decorator_list):
        _expect(isinstance(d, ast.Call) and isinstance(d.func, ast.Name), d, "expected declaration")
        if not i:
            _expect(d.func.id == "game" and d.args and not d.keywords and not params
                    and all(isinstance(x, ast.Name) for x in d.args), d, "expected @game(roles)")
            players = tuple(x.id for x in d.args)
            _expect(len(set(players)) == len(players), d, "duplicate role")
        else:
            _expect(d.func.id == "fund" and len(d.args) == 1 and d.keywords, d, "expected @fund")
            asset = _literal(d.args[0], str)
            for owner, amount in _keywords(d).items():
                n = _literal(amount, int)
                _expect(n >= 0 and (asset, owner) not in funds, d, "invalid or repeated funding")
                funds[asset, owner] = n
    calls = {k: v for k, v in symbols.items() if isinstance(v, Procedure)}
    _validate(node.body, params + players, calls)
    proc = Procedure(node.body, params, calls, players)
    if not players:
        return proc

    def utility(outcome):
        _expect(isinstance(outcome.result, (Payoff, Net)), node, "return payoff(...) or net(asset)")
        return outcome.result.evaluate(players, funds, outcome)

    return Table(managed(Game(players, funds, procedure(proc.run), utility)))


def _literal(node, kind):
    _expect(isinstance(node, ast.Constant) and type(node.value) is kind
            and (kind is not str or node.value), node, f"expected literal {kind.__name__}")
    return node.value


def _product(node, symbols):
    _expect(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == "together" and not node.args and node.keywords,
            node, "expected together(table=game, ...)")
    parts, seats = {}, {}
    for label, slot in _keywords(node).items():
        _expect(label != "seats", slot, "reserved table name")
        target = slot
        if isinstance(slot, ast.Call) and not slot.args:
            target = slot.func
            seats[label] = {role: _literal(v, str) for role, v in _keywords(slot).items()}
        _expect(isinstance(target, ast.Name) and isinstance(symbols.get(target.id), (Table, Product)),
                slot, "expected a game with optional role assignments")
        parts[label] = symbols[target.id]
    return Product(parts, seats)


def load(path):
    """Resolve sibling .las imports in source order and return the exported definitions."""
    root = Path(path).resolve().parent
    modules, active = {}, set()

    def read(file):
        if file in modules:
            return modules[file]
        if file in active or file.parent != root or file.suffix != ".las":
            raise InvalidGame(f"cyclic or invalid LAS import: {file}")
        active.add(file)
        try:
            tree = ast.parse(file.read_text(), filename=str(file))
        except (SyntaxError, OSError) as exc:
            raise InvalidGame(str(exc)) from exc
        for child in ast.walk(tree):
            if hasattr(child, "lineno"):
                child.file = file.name
        symbols = {}

        def define(name, obj):
            _expect(name not in symbols and name not in PURE and name not in EFFECTS
                    and name != "together", node, f"duplicate or reserved name {name}")
            symbols[name] = obj

        for node in tree.body:
            if isinstance(node, ast.ImportFrom):
                _expect(not node.level and node.module and node.module.isidentifier(), node,
                        "import a sibling LAS module")
                other = read((root / (node.module + ".las")).resolve())
                for item in node.names:
                    _expect(item.name in other, node, f"unknown import {item.name}")
                    define(item.asname or item.name, other[item.name])
            elif isinstance(node, ast.FunctionDef):
                define(node.name, _definition(node, symbols))
            elif (isinstance(node, ast.Assign) and len(node.targets) == 1
                  and isinstance(node.targets[0], ast.Name)):
                define(node.targets[0].id, _product(node.value, symbols))
            else:
                _fail(node, "expected an import, procedure, game or composition")
        active.remove(file)
        modules[file] = symbols
        return symbols

    return read(Path(path).resolve())


def entry(path, name=None):
    name = name or Path(path).stem
    value = load(path).get(name)
    if not isinstance(value, (Table, Product)):
        raise InvalidGame(f"{path}: expected a game named {name}")
    return value
