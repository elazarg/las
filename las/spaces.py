"""Finite menus with direct indexing, including intervals and products.

A referee needs one legal action at a time. Integer arithmetic suffices for
cardinalities and uniform sampling, even beyond Python's container lengths.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from math import prod

from .kernel import Domain, Draw, InvalidGame
from .protocols import QUIT, Submission


def size(xs):
    if type(xs) is range:
        # LAS constructs ascending intervals with unit stride.
        return max(0, xs.stop - xs.start)
    if isinstance(xs, Indexed):
        return xs.size
    return len(xs)


def sample(values, rng):
    return values[rng.randrange(size(values))]


class Indexed(Sequence):
    """Each subclass has a bijection between [0, size) and its entries."""

    def __len__(self):
        return self.size

    def __bool__(self):
        return self.size != 0

    def __getitem__(self, i):
        if i < 0:
            i += self.size
        if not 0 <= i < self.size:
            raise IndexError(i)
        return self.at(i)


def compact(xs):
    return type(xs) is range or isinstance(xs, Indexed)


def small(xs):
    # Keep the existing tuple representation for short menus.
    return tuple(xs) if size(xs) <= 1024 else xs


class IndexedDomain(Domain):
    """Constructors enforce types and injectivity without walking the menu."""

    def __post_init__(self):
        if not compact(self.values) or size(self.values) == 0:
            raise InvalidGame("expected a nonempty indexed domain")


@dataclass(frozen=True, slots=True)
class Optional(Indexed):
    values: object

    @property
    def size(self):
        return size(self.values) + 1

    def at(self, i):
        return QUIT if i == size(self.values) else Submission(self.values[i])

    def match(self, value, action, prompt):
        if type(value) is not Submission:
            raise InvalidGame(f"illegal answer to {prompt!r}")
        if value.value is None:
            return QUIT
        return Submission(action(self.values, value.value, prompt))


@dataclass(frozen=True, slots=True)
class Joint(Indexed):
    """A single actor can coordinate one field for each simultaneous table."""
    fields: tuple

    @property
    def size(self):
        return prod(size(m) for _, _, m in self.fields)

    def at(self, i):
        answer = []
        for table, prompt, menu in reversed(self.fields):
            i, j = divmod(i, size(menu))
            answer.append((table, prompt, menu[j]))
        return tuple(reversed(answer))

    def match(self, value, action, prompt):
        if type(value) is not tuple or len(value) != len(self.fields):
            raise InvalidGame(f"illegal answer to {prompt!r}")
        result = []
        for triple, (table, label, menu) in zip(value, self.fields, strict=True):
            if type(triple) is not tuple or len(triple) != 3 or triple[:2] != (table, label):
                raise InvalidGame(f"illegal answer to {prompt!r}")
            result.append((table, label, action(menu, triple[2], prompt)))
        return tuple(result)


@dataclass(frozen=True, slots=True)
class Uniform(Indexed):
    """The sequence of (alternative, probability) pairs of a uniform law."""
    values: object

    @property
    def size(self):
        return size(self.values)

    def at(self, i):
        return self.values[i], Fraction(1, self.size)

    def fits(self, menu):
        if type(self.values) is range and type(menu) is range:
            return menu.start <= self.values.start and self.values.stop <= menu.stop
        return self.values is menu or self.values == menu


class UniformDraw(Draw):
    def __post_init__(self):
        if type(self.law) is not Uniform or not self.law:
            raise InvalidGame("a uniform draw needs nonempty support")


class UniformPolicy(Mapping):
    def __init__(self, law):
        self.law = law

    def __len__(self):
        return self.law.size

    def __iter__(self):
        return iter(self.law.values)

    def __getitem__(self, x):
        from .values import action
        try:
            action(self.law.values, x, "mixture")
        except InvalidGame as exc:
            raise KeyError(x) from exc
        return Fraction(1, self.law.size)

    def items(self):
        return self.law
