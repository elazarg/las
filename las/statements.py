"""A procedural language with Python-shaped syntax and a closed set of effects."""

import ast
import operator
from dataclasses import dataclass

from las.forms import procedure
from las.kernel import Domain, InvalidGame, Request, Reward, Round, Show, Transfer, one, uniform_draw


def _pick(player, label, domain):
    reply, = yield one(player, label, domain)
    return reply


def _effect(command):
    return (yield command)


def _menu(maximum):
    if type(maximum) is not int or not 0 <= maximum <= 256:
        raise InvalidGame("menu upper bound must be an integer between 0 and 256")
    return Domain(int, tuple(range(maximum + 1)))


EFFECTS = {
    "pick": _pick,
    "collect": lambda *requests: _effect(Round(requests)),
    "sample": lambda name, values: _effect(uniform_draw(name, values)),
    "tell": lambda audience, name, value: _effect(Show(audience, name, value)),
    "pay": lambda asset, source, target, amount: _effect(Transfer(asset, source, target, amount)),
    "reward": lambda player, stream, amount: _effect(Reward(player, stream, amount)),
}
PURE = {"request": Request, "menu": _menu}
BINARY = {ast.Sub: operator.sub}
COMPARE = {ast.Eq: operator.eq, ast.GtE: operator.ge}


def _error(node, message):
    raise InvalidGame(f"line {node.lineno}: {message}")


def _validate_expr(node, effects=False):
    if isinstance(node, ast.Constant) and type(node.value) in (bool, int, str):
        return
    if isinstance(node, ast.Name):
        return
    if isinstance(node, ast.Tuple):
        for child in node.elts:
            _validate_expr(child)
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        _validate_expr(node.operand)
    elif isinstance(node, ast.BinOp) and type(node.op) in BINARY:
        _validate_expr(node.left)
        _validate_expr(node.right)
    elif isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in COMPARE:
        _validate_expr(node.left)
        _validate_expr(node.comparators[0])
    elif isinstance(node, ast.IfExp):
        for child in (node.test, node.body, node.orelse):
            _validate_expr(child)
    elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
        if node.func.id not in PURE and not (effects and node.func.id in EFFECTS):
            _error(node, f"unavailable call {node.func.id!r} in this expression")
        for child in node.args:
            _validate_expr(child)
    else:
        _error(node, f"unsupported expression {type(node).__name__}")


def _pattern(node):
    if isinstance(node, ast.Name):
        return (node.id,)
    if isinstance(node, ast.Tuple) and all(isinstance(n, ast.Name) for n in node.elts):
        names = tuple(n.id for n in node.elts)
        if names and len(names) == len(set(names)):
            return names
    _error(node, "expected a name or a tuple of distinct names")


def _validate_block(body):
    for node in body:
        if isinstance(node, ast.Return) and node.value is not None:
            _validate_expr(node.value)
        elif isinstance(node, ast.Expr):
            _validate_expr(node.value, effects=True)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            _pattern(node.targets[0])
            _validate_expr(node.value, effects=True)
        elif isinstance(node, ast.If):
            _validate_expr(node.test)
            _validate_block(node.body)
            _validate_block(node.orelse)
        elif isinstance(node, ast.For) and not node.orelse:
            _pattern(node.target)
            _validate_expr(node.iter)
            _validate_block(node.body)
        else:
            _error(node, f"unsupported statement {type(node).__name__}")


def _value(node, env):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id not in env:
            _error(node, f"unbound name {node.id!r}")
        return env[node.id]
    if isinstance(node, ast.Tuple):
        return tuple(_value(child, env) for child in node.elts)
    if isinstance(node, ast.UnaryOp):
        return -_integer(node.operand, env)
    if isinstance(node, ast.BinOp):
        return BINARY[type(node.op)](_integer(node.left, env), _integer(node.right, env))
    if isinstance(node, ast.Compare):
        left, right = _value(node.left, env), _value(node.comparators[0], env)
        if isinstance(node.ops[0], ast.GtE) and (type(left) is not int or type(right) is not int):
            _error(node, "ordered comparison requires integer operands")
        return type(left) is type(right) and COMPARE[type(node.ops[0])](left, right)
    if isinstance(node, ast.IfExp):
        return _value(node.body if _condition(node.test, env) else node.orelse, env)
    return PURE[node.func.id](*(_value(child, env) for child in node.args))


def _integer(node, env):
    value = _value(node, env)
    if type(value) is not int:
        _error(node, "arithmetic requires integer operands")
    return value


def _condition(node, env):
    value = _value(node, env)
    if type(value) is not bool:
        _error(node, "condition requires a Boolean")
    return value


def _rhs(node, env):
    if isinstance(node, ast.Call) and node.func.id in EFFECTS:
        return (yield from EFFECTS[node.func.id](*(_value(child, env) for child in node.args)))
    return _value(node, env)


def _assign(target, value, env):
    if isinstance(target, ast.Name):
        env[target.id] = value
    else:
        names = _pattern(target)
        if not isinstance(value, tuple) or len(value) != len(names):
            _error(target, "tuple assignment has the wrong shape")
        env.update(zip(names, value))


@dataclass(frozen=True)
class Return:
    value: object


def _block(body, env):
    for node in body:
        if isinstance(node, ast.Return):
            return Return(_value(node.value, env))
        if isinstance(node, ast.Assign):
            value = yield from _rhs(node.value, env)
            _assign(node.targets[0], value, env)
        elif isinstance(node, ast.Expr):
            yield from _rhs(node.value, env)
        elif isinstance(node, ast.If):
            result = yield from _block(node.body if _condition(node.test, env) else node.orelse, env)
            if result is not None:
                return result
        elif isinstance(node, ast.For):
            items = _value(node.iter, env)
            if not isinstance(items, tuple) or len(items) > 256:
                _error(node, "for requires a finite tuple of at most 256 values")
            for item in items:
                _assign(node.target, item, env)
                result = yield from _block(node.body, env)
                if result is not None:
                    return result
    return None


def compile_procedures(source, names):
    """Validate source once and return callable procedure entry points."""
    constants = dict(names)
    procedures = {}
    for definition in ast.parse(source).body:
        if not isinstance(definition, ast.FunctionDef):
            _error(definition, "expected a procedure definition")
        signature = definition.args
        if (definition.decorator_list or definition.returns or signature.posonlyargs
                or signature.defaults or signature.kwonlyargs or signature.vararg or signature.kwarg
                or any(arg.annotation for arg in signature.args)):
            _error(definition, "expected plain procedure parameters")
        if definition.name in procedures:
            _error(definition, "duplicate procedure")
        _validate_block(definition.body)
        parameters = tuple(arg.arg for arg in signature.args)
        if len(parameters) != len(set(parameters)):
            _error(definition, "duplicate parameter")

        def execute(*args, body=definition.body, params=parameters):
            if len(args) != len(params):
                _error(body[0], "wrong number of procedure arguments")
            result = yield from _block(body, constants | dict(zip(params, args)))
            if result is None:
                _error(body[0], "play reached the end without a return")
            return result.value

        procedures[definition.name] = lambda *args, body=execute: procedure(body, *args)
    return procedures
