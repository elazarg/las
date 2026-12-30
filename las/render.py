"""Readable player and analyst output. No expansion of large moves."""

from fractions import Fraction

from . import spaces
from .protocols import Submission
from .values import Record


def value(x):
    if type(x) is Fraction:
        return str(x)
    if type(x) is tuple:
        entries = ", ".join(map(value, x)) + ("," if len(x) == 1 else "")
        return "(" + entries + ")"
    if type(x) is Submission:
        return "Quit" if x.value is None else value(x.value)
    if type(x) is Record:
        return "record(" + ", ".join(f"{k}={value(v)}" for k, v in x.fields) + ")"
    if spaces.compact(x):
        return menu(x)
    return repr(x)


def interval(xs):
    if type(xs) is range:
        return xs
    if (type(xs) is tuple and len(xs) > 20 and type(xs[0]) is int
            and all(type(n) is int and n == xs[0] + i for i, n in enumerate(xs))):
        return range(xs[0], xs[-1] + 1)
    return None


def menu(xs):
    bounds = interval(xs)
    if bounds is not None:
        if bounds.start == 0:
            return f"upto({bounds.stop-1})"
        return f"integers({bounds.start}, {bounds.stop-1})"
    if isinstance(xs, spaces.Vector):
        return f"vector({xs.length}, {menu(xs.entries)})"
    if isinstance(xs, spaces.Subsets):
        return f"subsets({xs.length}, {menu(xs.entries)})"
    if isinstance(xs, spaces.Restricted):
        params = "".join(f", {value(x)}" for x in xs.args)
        return f"where({menu(xs.base)}, {xs.rule.name}{params})"
    if isinstance(xs, spaces.Optional):
        return f"options({menu(xs.values)})"
    if isinstance(xs, spaces.Joint):
        return ", ".join(f"{table}.{name} {menu(m)}" for table, name, m in xs.fields)
    if type(xs) is tuple:
        return value(xs)
    return repr(xs)
