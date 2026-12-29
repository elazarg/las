"""First-order LAS data. None of the operations dispatches to user Python."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from numbers import Rational
from operator import add, floordiv, ge, gt, le, lt, mod, mul, sub
import ast

from . import spaces
from .kernel import Domain, InvalidGame
from .protocols import QUIT, Submission
from .staged import Pending, Resolution
from .vocabulary import Net, Payoff, answer


def require(ok, message):
    if not ok:
        raise InvalidGame(message)


def name(x):
    require(type(x) is str and x, "expected a nonempty name")
    return x


def integer(x):
    if type(x) is Fraction and x.denominator == 1:
        return x.numerator
    require(type(x) is int, "expected an integer")
    return x


def number(x):
    require(type(x) in (int, Fraction), "expected an exact number")
    return x


def reduced(x):
    """Equal exact numbers must also have the same endpoint representation."""
    return x.numerator if type(x) is Fraction and x.denominator == 1 else x


def boolean(x):
    require(type(x) is bool, "expected a Boolean")
    return x


def items(x):
    require(type(x) is tuple or spaces.compact(x), "expected a sequence")
    return x


def audience(xs):
    return (name(xs),) if type(xs) is str else tuple(map(name, items(xs)))


def public(x):
    """Allowed on a wire. Handles, requests, resolutions and payoffs stay inside."""
    if type(x) is tuple:
        for y in x:
            public(y)
    elif type(x) is Record:
        for _, y in x.fields:
            public(y)
    else:
        require(type(x) in (int, bool, str, Fraction, type(None), range), "expected public data")
    return x


def key(value):
    """A hash key with LAS equality, including nested False vs 0 and True vs 1."""
    # Integral rational values denote the same exact number as integers.
    if type(value) is int or type(value) in (str, Fraction, type(None), Record):
        return value
    if type(value) is tuple:
        return tuple(map(key, value))
    if type(value) is Submission:
        return (Submission, key(value.value))
    # Tag Booleans and foreign values such as floats from a Python endpoint.
    return (type(value), value)


def same(a, b):
    return key(a) == key(b)


@dataclass(frozen=True, slots=True, eq=False)
class Record:
    fields: tuple

    def __repr__(self):
        return "record(" + ", ".join(f"{k}={v!r}" for k, v in self.fields) + ")"

    def __eq__(self, other):
        return type(other) is Record and same(self.fields, other.fields)

    def __hash__(self):
        return hash(key(self.fields))


def record(**kwargs):
    return Record(tuple(sorted((k, public(v)) for k, v in kwargs.items())))


def field(value, attr):
    require(type(value) is Record, "only records have fields")
    for k, v in value.fields:
        if k == attr:
            return v
    raise InvalidGame(f"no field {attr!r} in record")


def index(seq, i):
    if type(seq) is Resolution:
        require(name(i) in seq, f"unknown participant {i!r}")
    else:
        i = integer(i)
        require(0 <= i < spaces.size(items(seq)), "index out of range")
    return seq[i]


def updated(seq, i, x):
    i = integer(i)
    index(items(seq), i)
    if type(seq) is not tuple:
        seq = tuple(seq)
    return seq[:i] + (x,) + seq[i + 1:]


class _Rationals(Domain):
    """One numeric domain containing integers and reduced nonintegral ratios."""

    def __post_init__(self):
        require(self.values and all(type(v) in (int, Fraction) for v in self.values),
                "a domain needs a nonempty, well-typed menu")
        require(len(set(self.values)) == len(self.values), "duplicate menu entry")


def menu(values):
    if spaces.compact(values):
        return spaces.IndexedDomain(type(values[0]), values)
    for v in items(values):
        public(v.value if type(v) is Submission else v)
    require(values, "a decision needs a nonempty menu")
    if any(type(v) is Fraction for v in values):
        return _Rationals(Rational, values)
    return Domain(type(values[0]), values)


def options(values):
    if type(values) is range:
        return spaces.Optional(values)
    require(None not in items(values), "options reserves None for refusal")
    return tuple(Submission(public(v)) for v in values) + (QUIT,)


def distribution(values, weights=None):
    """Exact relative weights allow a finite law without decimal rounding."""
    values = menu(values).values
    if weights is None:
        if spaces.compact(values):
            return spaces.Uniform(values)
        weights = (1,) * len(values)
    require(spaces.size(items(weights)) == spaces.size(values) and all(number(w) > 0 for w in weights),
            "expected one positive weight per alternative")
    total = sum(weights)
    return tuple((v, Fraction(w, total)) for v, w in zip(values, weights))


@dataclass(frozen=True, slots=True)
class Mixture:
    law: tuple


def mix(values, weights=None):
    return Mixture(distribution(values, weights))


def last(view, label):
    """Latest disclosure or own answer with this label, including a None payload."""
    name(label)
    for event in reversed(items(view)):
        require(type(event) is tuple and len(event) == 3, "expected a player history")
        if event[1] == label:
            return event[2]
    raise InvalidGame(f"no {label!r} in this view")


def action(menu, value, prompt):
    """Return the referee's copy of the selected alternative."""
    if type(menu) is range:
        if type(value) in (int, Fraction) and int(value) == value and int(value) in menu:
            return int(value)
        raise InvalidGame(f"illegal answer to {prompt!r}")
    if isinstance(menu, spaces.Indexed):
        return menu.match(value, action, prompt)
    expected = key(value)
    for entry in menu:
        if key(entry) == expected:
            return entry
    raise InvalidGame(f"illegal answer to {prompt!r}")


def law(result, alternatives):
    """Validate every proposed action, including nested types."""
    choices = result.law if type(result) is Mixture else ((result, Fraction(1)),)
    if isinstance(choices, spaces.Uniform):
        require(choices.fits(alternatives), "illegal action in uniform mixture")
        return spaces.UniformPolicy(choices)
    return _actions(choices, alternatives, "illegal action")


def _actions(pairs, alternatives, message):
    try:
        if spaces.compact(alternatives):
            return {action(alternatives, x, "strategy"): w for x, w in pairs}
        legal = {key(v): v for v in alternatives}
        return {legal[key(x)]: w for x, w in pairs}
    except (KeyError, TypeError, InvalidGame) as exc:
        raise InvalidGame(f"{message}, expected one of {alternatives!r}") from exc


def checked(profile):
    """Apply the same exact action and weight checks to external Python policies."""
    def policy(player, prompt, alternatives, view):
        result = profile(player, prompt, alternatives, view)
        message = f"invalid strategy at {player}.{prompt}"
        if isinstance(result, spaces.UniformPolicy):
            require(result.law.fits(alternatives), message)
            return result
        require(isinstance(result, Mapping)
                and all(type(w) in (int, Fraction) and w >= 0 for w in result.values())
                and sum(result.values()) == 1, message)
        return _actions(result.items(), alternatives, message)
    return policy


def indices(stop):
    stop = integer(stop)
    require(stop >= 0, "range expects a nonnegative integer")
    return spaces.small(range(stop))


def upto(limit):
    limit = integer(limit)
    require(limit >= 0, "upto expects a nonnegative integer")
    return indices(limit + 1)


def integers(low, high):
    return spaces.small(range(integer(low), integer(high) + 1))


def extrema(op, xs):
    require(items(xs), "expected a nonempty sequence of numbers")
    if type(xs) is range:
        return xs.start if op is min else xs.stop - 1
    return op(map(number, xs))


def total(xs):
    if type(xs) is range:
        return spaces.size(xs) * (xs.start + xs.stop - 1) // 2
    return reduced(sum(map(number, items(xs))))


def declined(result):
    require(isinstance(result, (Pending, Resolution)), "expected a commitment or its resolution")
    return tuple(sorted(result.declined))


def withheld(result):
    require(type(result) is Resolution, "expected an opened commitment")
    return tuple(sorted(result.withheld))


def payoff(**entries):
    return Payoff(tuple((p, number(x)) for p, x in entries.items()))


@dataclass(frozen=True, slots=True)
class Scores:
    stream: str

    def evaluate(self, players, funds, outcome):
        stream = name(self.stream)
        return tuple(outcome.score(p, stream) for p in players)


def divide(a, b):
    return Fraction(a, b)


def contains(a, b):
    if type(b) is range:
        return type(a) is int and a in b
    return any(same(a, v) for v in items(b))


ARITH = {ast.Add: add, ast.Sub: sub, ast.Mult: mul, ast.Div: divide,
         ast.FloorDiv: floordiv, ast.Mod: mod}
ORDER = {ast.Lt: lt, ast.LtE: le, ast.Gt: gt, ast.GtE: ge}
PURE = {
    "upto": upto, "range": indices, "integers": integers,
    "len": lambda xs: spaces.size(items(xs)), "sum": total,
    "min": lambda xs: extrema(min, xs), "max": lambda xs: extrema(max, xs),
    "all": lambda xs: all(map(boolean, items(xs))), "any": lambda xs: any(map(boolean, items(xs))),
    "updated": updated, "record": record, "last": last, "mix": mix,
    "options": options, "answer": answer, "declined": declined,
    "withheld": withheld, "payoff": payoff, "net": Net, "scores": Scores,
}
