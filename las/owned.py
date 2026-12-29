"""A small textual language of owned binders, facts, and continuation expressions."""

import re
from fractions import Fraction

from las.kernel import (Done, Domain, Draw, InvalidGame, Request, Reward, Round,
                        Show, Step, Transfer, uniform_draw)


def parse(text):
    tokens = iter(re.findall(r"[^\s()]+|[()]", text))

    def read(token):
        if token == ")":
            raise InvalidGame("unexpected closing parenthesis")
        if token == "(":
            elements = []
            for child in tokens:
                if child == ")":
                    return elements
                elements.append(read(child))
            raise InvalidGame("unclosed form")
        return int(token) if token.lstrip("-").isdigit() else token

    return tuple(read(token) for token in tokens)


def evaluate(expression, env):
    if not isinstance(expression, list):
        if isinstance(expression, int):
            return expression
        return env[expression[1:]] if expression.startswith("$") else expression
    operator, *args = expression
    if operator == "if":
        test, yes, no = args
        return evaluate(yes if evaluate(test, env) else no, env)
    values = [evaluate(arg, env) for arg in args]
    operators = {
        "tuple": lambda: tuple(values),
        "eq": lambda: type(values[0]) is type(values[1]) and values[0] == values[1],
        "ge": lambda: values[0] >= values[1],
        "min": lambda: min(values),
        "neg": lambda: -values[0],
        "sub": lambda: values[0] - values[1],
        "range": lambda: tuple(range(values[0], values[1] + 1)),
    }
    if operator not in operators:
        raise InvalidGame(f"unknown expression {operator}")
    return operators[operator]()


def elaborate(forms, env):
    if not forms:
        raise InvalidGame("owned input script needs a return")
    (operator, *args), *tail = forms

    def value(expression):
        return evaluate(expression, env)

    def bind_values(names, answers):
        return elaborate(tail, env | dict(zip(names, answers, strict=True)))

    if operator == "return":
        if tail:
            raise InvalidGame("forms after return")
        return Done(value(args[0]))
    if operator == "let":
        name, expression = args
        return bind_values((name,), (value(expression),))
    if operator == "when":
        test, *commands = args
        return elaborate((commands if value(test) else []) + tail, env)
    if operator == "for":
        name, items, *commands = args
        expanded = []
        for item in value(items):
            expanded.extend([["let", name, item], *commands])
        return elaborate(expanded + tail, env)
    if operator in ("nature", "weighted"):
        name, label, *values = args
        if operator == "nature":
            draw = uniform_draw(label, tuple(map(value, values)))
        else:
            draw = Draw(label, tuple((value(alternative), Fraction(value(n), value(d)))
                                     for alternative, n, d in values))
        return Step(draw, lambda reply: bind_values((name,), (reply,)))
    if operator in ("owned", "independent"):
        declarations = [args] if operator == "owned" else args
        names, requests = [], []
        for name, owner, label, *alternatives in declarations:
            if (len(alternatives) == 1 and isinstance(alternatives[0], list)
                    and alternatives[0][:1] == ["range"]):
                options = value(alternatives[0])
            else:
                options = tuple(map(value, alternatives))
            if not options:
                raise InvalidGame("owned binder requires a finite domain")
            names.append(name)
            requests.append(Request(value(owner), label, Domain(type(options[0]), options)))
        return Step(Round(tuple(requests)), lambda reply: bind_values(names, reply))
    operations = {"fact": Show, "transfer": Transfer, "reward": Reward}
    if operator not in operations:
        raise InvalidGame(f"unknown statement {operator}")
    return Step(operations[operator](*map(value, args)), lambda _: elaborate(tail, env))


def script(text, **context):
    return elaborate(parse(text), context)
