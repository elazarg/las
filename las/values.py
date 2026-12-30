"""First-order LAS data. None of the operations dispatches to user Python."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from numbers import Rational
from operator import floordiv, ge, gt, le, lt, mod, mul, sub
import ast

from . import limits, spaces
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
    require(type(x) is tuple or (spaces.compact(x) and spaces.cardinality(x) is not None),
            "expected a sequence with a finite listing")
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
    elif type(x) is spaces.Patched:
        for _, y in x.edits:
            public(y)
    else:
        require(type(x) in (int, bool, str, Fraction, type(None), range), "expected public data")
    return x


def description(x):
    """A constant may also describe moves. A descriptor is never wire data."""
    if isinstance(x, (spaces.Scalar, spaces.Restricted, spaces.Vector, spaces.Subsets)):
        return x
    return public(x)


def key(value):
    """A hash key with LAS equality, including nested False vs 0 and True vs 1."""
    # Integral rational values denote the same exact number as integers.
    if type(value) is int or type(value) in (str, Fraction, type(None), Record):
        return value
    if type(value) is tuple:
        if len(value) > spaces.INLINE:
            packed = spaces.pack(value)
            if packed is not value:
                return key(packed)
        return tuple(map(key, value))
    if type(value) is Submission:
        return (Submission, key(value.value))
    if type(value) is spaces.Patched:
        return (spaces.Patched, value.base, key(value.edits))
    if type(value) in (spaces.Vector, spaces.Subsets):
        return (type(value), value.length, key(value.entries))
    if type(value) is spaces.Optional:
        return (spaces.Optional, key(value.values))
    if type(value) is spaces.Joint:
        return (spaces.Joint, key(value.fields))
    if type(value) is spaces.Restricted:
        return (spaces.Restricted, value.rule, key(value.base), key(value.args))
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


def length(seq):
    return len(seq) if type(seq) is str else spaces.size(items(seq))


def index(seq, i):
    if type(seq) is Resolution:
        require(name(i) in seq, f"unknown participant {i!r}")
    else:
        i = integer(i)
        require(0 <= i < length(seq), "index out of range")
    return seq[i]


def index_of(seq, value):
    """First matching position in ordinary data, preserving LAS equality."""
    if type(seq) is tuple:
        expected = key(value)
        for i, entry in enumerate(seq):
            if key(entry) == expected:
                return i
    elif type(seq) in (range, spaces.Patched):
        base = seq if type(seq) is range else seq.base
        edits = () if type(seq) is range else seq.edits
        value = reduced(value)
        if type(value) is int and value in base:
            i = value - base.start
            if all(j != i for j, _ in edits):
                return next((j for j, x in edits if j < i and same(value, x)), i)
        for j, x in edits:
            if same(value, x):
                return j
    else:
        raise InvalidGame("index_of expects a data sequence")
    raise spaces.IllegalAction("value is absent from the sequence")


def updated(seq, i, x):
    i = integer(i)
    index(items(seq), i)
    if type(seq) is range:
        seq = spaces.Patched(seq, ())
    if type(seq) is spaces.Patched:
        return seq.updated(i, x)
    require(type(seq) is tuple, "updated expects data, not a move descriptor")
    return spaces.pack(seq[:i] + (x,) + seq[i + 1:])


class _Rationals(Domain):
    """One numeric domain containing integers and reduced nonintegral ratios."""

    def __post_init__(self):
        require(self.values and all(type(v) in (int, Fraction) for v in self.values),
                "a domain needs a nonempty, well-typed menu")
        require(len(set(self.values)) == len(self.values), "duplicate menu entry")


def menu(values):
    if type(values) is spaces.Patched:
        edits = [number(x) for _, x in values.edits]
        require(len(set(edits)) == len(edits) and not any(values.remaining(x) for x in edits),
                "duplicate menu entry")
    if spaces.compact(values):
        kind = (int if type(values) is range else
                Submission if isinstance(values, spaces.Optional) else
                tuple if isinstance(values, (spaces.Joint, spaces.Vector, spaces.Subsets)) else object)
        return spaces.DescribedDomain(kind, values)
    for v in items(values):
        public(v.value if type(v) is Submission else v)
    require(values, "a decision needs a nonempty menu")
    if any(type(v) is Fraction for v in values):
        return _Rationals(Rational, values)
    return Domain(type(values[0]), values)


def options(values):
    if spaces.compact(values):
        menu(description(values))
        require(not accepts(values, None), "options reserves None for refusal")
        return spaces.Optional(values)
    require(None not in items(values), "options reserves None for refusal")
    return tuple(Submission(public(v)) for v in values) + (QUIT,)


def distribution(values, weights=None):
    """Exact relative weights allow a finite law without decimal rounding."""
    values = menu(values).values
    if spaces.cardinality(values) is None:
        raise spaces.NoSampler(f"no uniform sampler for {values!r}, supply an explicit support")
    if weights is None:
        if spaces.compact(values):
            return spaces.IndexedLaw(values)
        weights = (1,) * len(values)
    if isinstance(weights, (range, spaces.Patched)):
        return spaces.IndexedLaw(values, weights)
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
        raise spaces.IllegalAction(f"illegal answer to {prompt!r}")
    if isinstance(menu, spaces.Space):
        return menu.match(value, action, prompt)
    expected = key(value)
    for entry in menu:
        if key(entry) == expected:
            return entry
    raise spaces.IllegalAction(f"illegal answer to {prompt!r}")


def accepts(menu, value):
    try:
        action(menu, value, "move")
        return True
    except spaces.IllegalAction:
        return False


def law(result, alternatives):
    """Validate every proposed action, including nested types."""
    choices = result.law if type(result) is Mixture else ((result, Fraction(1)),)
    if isinstance(choices, spaces.IndexedLaw):
        require(choices.fits(alternatives), "illegal action in mixture")
        return spaces.IndexedPolicy(choices)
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
        if isinstance(result, spaces.IndexedPolicy):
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


_MISSING = object()


def integers(low=_MISSING, high=_MISSING):
    if high is _MISSING:
        return spaces.Scalar("integers", None if low is _MISSING else integer(low))
    return spaces.small(range(integer(low), integer(high) + 1))


def rationals(low=_MISSING, high=_MISSING):
    if high is _MISSING:
        return spaces.Scalar("rationals", None if low is _MISSING else number(low))
    require(number(low) <= number(high), "empty rational interval")
    return (low,) if low == high else spaces.Scalar("rationals", low, high)


def vector(n, values):
    n = integer(n)
    require(n >= 0, "expected a nonnegative vector length")
    entries = menu(description(values)).values
    return spaces.Vector(n, entries) if n else ((),)


def subsets(n, values):
    n = integer(n)
    require(type(values) in (tuple, range, spaces.Patched), "subsets expects a data sequence")
    require(0 <= n <= spaces.size(values), "invalid subset size")
    if values:
        menu(public(values))
    return spaces.Subsets(n, values)


def restricted(values, rule, *args):
    return spaces.Restricted(menu(description(values)).values, rule, public(args))


def extrema(op, xs):
    require(items(xs), "expected a nonempty sequence of numbers")
    if type(xs) is range:
        return xs.start if op is min else xs.stop - 1
    if type(xs) is spaces.Patched:
        base = xs.base if op is min else reversed(xs.base)
        edited = {xs.base[i] for i, _ in xs.edits}
        first = next(v for v in base if v not in edited)
        return op(first, *(number(v) for _, v in xs.edits))
    return op(map(number, xs))


def total(xs):
    if type(xs) is range:
        return spaces.size(xs) * (xs.start + xs.stop - 1) // 2
    if type(xs) is spaces.Patched:
        return reduced(total(xs.base) + sum(number(x) - xs.base[i] for i, x in xs.edits))
    return reduced(sum(map(number, items(xs))))


def declined(result):
    require(isinstance(result, (Pending, Resolution)), "expected a commitment or its resolution")
    return tuple(sorted(result.declined))


def withheld(result):
    require(type(result) is Resolution, "expected an opened commitment")
    return tuple(sorted(result.withheld))


def roles(prefix, count):
    name(prefix)
    count = integer(count)
    require(count >= 0, "roles expects a nonnegative count")
    limits.iteration(count, "roles")
    return tuple(f"{prefix}{i + 1}" for i in range(count))


def allocations(owners, amounts):
    """Assign one amount to each named owner, in the given order."""
    require(type(owners) is tuple, "expected a tuple of names")
    names = tuple(map(name, owners))
    require(len(set(names)) == len(names), "duplicate owner")
    if type(amounts) in (int, Fraction):
        return dict.fromkeys(names, amounts)
    require(spaces.size(items(amounts)) == len(names), "expected one amount per owner")
    return dict(zip(names, amounts, strict=True))


def payoff(*roster, **entries):
    if roster:
        require(len(roster) == 2, "expected payoff(roles, amounts)")
        group = allocations(*roster)
        require(group.keys().isdisjoint(entries), "duplicate payoff")
        entries = group | entries
    return Payoff(tuple((p, number(x)) for p, x in entries.items()))


@dataclass(frozen=True, slots=True)
class Scores:
    stream: str
    discount: int | Fraction = 1

    def __post_init__(self):
        name(self.stream)
        require(0 <= number(self.discount) <= 1, "discount must be between 0 and 1")

    def evaluate(self, players, funds, outcome):
        from .effects import Tick
        from .kernel import Reward
        totals = dict.fromkeys(players, 0)
        if self.discount == 1:
            for reward in outcome.rewards:
                if reward.stream == self.stream:
                    totals[reward.player] += reward.amount
            return tuple(reduced(totals[p]) for p in players)
        elapsed = 0
        for event, *_ in outcome.trace:
            if isinstance(event, Tick) and not event.table:
                elapsed += event.periods
            elif isinstance(event, Reward) and event.stream == self.stream:
                totals[event.player] += event.amount * self.discount ** elapsed
        return tuple(reduced(totals[p]) for p in players)


@dataclass(frozen=True, slots=True)
class Average:
    """Mean reward per completed period. Infinite plays use the lower limit."""
    stream: str

    def __post_init__(self):
        name(self.stream)

    def mean(self, players, state, *, final=False):
        from .effects import Tick
        from .kernel import Reward
        totals = dict.fromkeys(players, 0)
        elapsed = 0
        pending = []
        for event, *_ in state.trace:
            if isinstance(event, Reward) and event.stream == self.stream:
                pending.append(event)
            elif isinstance(event, Tick) and not event.table:
                for reward in pending:
                    totals[reward.player] += reward.amount
                pending.clear()
                elapsed += event.periods
        if final:
            require(elapsed, "average needs at least one period closed by tick()")
            require(not pending, "close the final reward period with tick() before taking an average")
        if not elapsed:
            return None
        return tuple(reduced(Fraction(totals[p], elapsed)) for p in players)

    def evaluate(self, players, funds, outcome):
        return self.mean(players, outcome, final=True)


def divide(a, b):
    return Fraction(a, b)


def plus(a, b):
    if type(a) is str and type(b) is str:
        return a + b
    if type(a) in (tuple, range, spaces.Patched) and type(b) in (tuple, range, spaces.Patched):
        return spaces.concatenate(a, b)
    return reduced(number(a) + number(b))


def contains(a, b):
    if spaces.compact(b):
        return accepts(b, a)
    return any(same(a, v) for v in items(b))


ARITH = {ast.Add: plus, ast.Sub: sub, ast.Mult: mul, ast.Div: divide,
         ast.FloorDiv: floordiv, ast.Mod: mod}
ORDER = {ast.Lt: lt, ast.LtE: le, ast.Gt: gt, ast.GtE: ge}
PURE = {
    "upto": upto, "range": indices, "integers": integers,
    "rationals": rationals, "strings": lambda: spaces.Scalar("strings"), "vector": vector,
    "subsets": subsets, "index_of": index_of,
    "abs": lambda x: abs(number(x)), "roles": roles,
    "len": length, "sum": total,
    "min": lambda xs: extrema(min, xs), "max": lambda xs: extrema(max, xs),
    "all": lambda xs: all(map(boolean, items(xs))), "any": lambda xs: any(map(boolean, items(xs))),
    "updated": updated, "record": record, "last": last, "mix": mix,
    "options": options, "answer": answer, "declined": declined,
    "withheld": withheld, "payoff": payoff, "net": Net, "scores": Scores, "average": Average,
}
