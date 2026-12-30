"""Move descriptions. Membership, sampling and enumeration are separate.

A referee needs one legal action at a time. Integer arithmetic suffices for
cardinalities and uniform sampling, even beyond Python's container lengths.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from math import comb, lcm, prod
from sys import maxsize

from . import limits
from .kernel import Domain, Draw, InvalidGame
from .protocols import QUIT, Submission


class IllegalAction(InvalidGame):
    """A negative answer to a legality check, distinct from a broken rule."""


class NoSampler(Exception):
    """The position is playable, but the caller needs to supply a policy."""


class Space:
    """An intensional menu can check a proposed move without listing moves."""

    size = None

    def __contains__(self, value):
        from .values import accepts
        return accepts(self, value)


def cardinality(xs):
    """An exact known size, or None for a menu supplied by a legality rule."""
    if type(xs) is range:
        # LAS constructs ascending intervals with unit stride.
        return max(0, xs.stop - xs.start)
    if isinstance(xs, Space):
        return xs.size
    return len(xs)


def size(xs):
    n = cardinality(xs)
    if n is None:
        raise InvalidGame("this move space has no finite listing")
    return n


def search_size(xs):
    n = cardinality(xs)
    if n is None:
        raise limits.Inconclusive(f"no finite listing for {xs!r}")
    return n


def sample(values, rng):
    n = cardinality(values)
    if n is None:
        raise NoSampler(f"no uniform sampler for {values!r}")
    return values[rng.randrange(n)]


class Indexed(Space, Sequence):
    """A finite instance has a bijection between [0, size) and its entries."""

    def __len__(self):
        return size(self)

    def __bool__(self):
        return self.size != 0

    def __getitem__(self, i):
        n = size(self)
        if i < 0:
            i += n
        if not 0 <= i < n:
            raise IndexError(i)
        return self.at(i)


def compact(xs):
    return type(xs) is range or isinstance(xs, Space)


INLINE = 1024


def small(xs):
    # Keep the existing tuple representation for short menus.
    n = cardinality(xs)
    return tuple(xs) if n is not None and n <= INLINE else xs


def pack(xs):
    """Use the same representation for an interval written out as a tuple.

    A strict majority of entries must belong to a single interval. This
    makes the base unique even when some entries have been replaced.
    """
    if len(xs) <= INLINE:
        return xs
    offsets = Counter(x - i for i, x in enumerate(xs) if type(x) is int)
    if not offsets or 2 * max(offsets.values()) <= len(xs):
        return xs
    start = max(offsets, key=offsets.get)
    base = range(start, start + len(xs))
    edits = tuple((i, x) for i, x in enumerate(xs) if type(x) is not int or x != base[i])
    return Patched(base, edits) if edits else base


@dataclass(frozen=True, slots=True)
class Patched(Indexed):
    """An interval with a few local edits. Reads never construct the base."""
    base: range
    edits: tuple

    @property
    def size(self):
        return size(self.base)

    def at(self, i):
        for j, x in self.edits:
            if j == i:
                return x
        return self.base[i]

    def updated(self, i, x):
        edits = dict(self.edits)
        if type(x) is int and x == self.base[i]:
            edits.pop(i, None)
        else:
            edits[i] = x
        if not edits:
            return self.base
        if 2 * len(edits) >= self.size:
            return pack(tuple(edits.get(j, v) for j, v in enumerate(self.base)))
        return Patched(self.base, tuple(sorted(edits.items())))

    def remaining(self, x):
        return (type(x) is int and x in self.base
                and all(x != self.base[i] for i, _ in self.edits))

    def match(self, value, action, prompt):
        if type(value) is Fraction and value.denominator == 1:
            value = value.numerator
        if self.remaining(value):
            return value
        return action((x for _, x in self.edits), value, prompt)


def concatenate(left, right):
    """Join data, retaining a shared interval and sparse edits when possible."""
    if not left or not right:
        return left or right
    width = size(left)
    n = width + size(right)
    if type(left) is not tuple or type(right) is not tuple:
        # A short prefix/suffix only contributes its own exceptions. Two
        # aligned intervals agree on the origin even if either has edits.
        parts = ((0, left), (width, right))
        starts = {(xs.base if type(xs) is Patched else xs).start - offset
                  for offset, xs in parts if type(xs) is not tuple}
        if len(starts) == 1:
            start, = starts
            edits = []
            for offset, xs in parts:
                if type(xs) is range:
                    continue
                entries = xs.edits if type(xs) is Patched else enumerate(xs)
                edits.extend((offset + i, x) for i, x in entries
                             if type(x) is not int or x != start + offset + i)
            base = range(start, start + n)
            if not edits:
                return base
            if 2 * len(edits) < n:
                return Patched(base, tuple(edits))
    limits.iteration(n, "concatenation")
    if n > maxsize:
        raise InvalidGame("this concatenation cannot fit in a materialized tuple")
    return pack(tuple(left) + tuple(right))


class DescribedDomain(Domain):
    """Legality is checked by the description without walking the menu."""

    def __post_init__(self):
        if not compact(self.values) or cardinality(self.values) == 0:
            raise InvalidGame("expected a nonempty move space")


@dataclass(frozen=True, slots=True)
class Scalar(Space):
    kind: str
    low: int | Fraction | None = None
    high: int | Fraction | None = None

    def __repr__(self):
        bounds = ", ".join(map(str, (x for x in (self.low, self.high) if x is not None)))
        return f"{self.kind}({bounds})"

    def match(self, value, action, prompt):
        if self.kind == "strings":
            if type(value) is str:
                return value
        elif type(value) in (int, Fraction):
            if type(value) is Fraction and value.denominator == 1:
                value = value.numerator
            if ((self.kind == "rationals" or type(value) is int)
                    and (self.low is None or self.low <= value)
                    and (self.high is None or value <= self.high)):
                return value
        raise IllegalAction(f"illegal answer to {prompt!r}, expected {self!r}")


@dataclass(frozen=True, slots=True)
class Restricted(Space):
    """Only a named pure procedure and explicitly supplied data can test a move."""
    base: object
    rule: object = field(repr=False)
    args: tuple

    def __repr__(self):
        params = "".join(f", {x!r}" for x in self.args)
        return f"where({self.base!r}, {self.rule.name}{params})"

    def match(self, value, action, prompt):
        from .values import boolean
        candidate = action(self.base, value, prompt)
        if not boolean(self.rule.value(candidate, *self.args)):
            raise IllegalAction(f"illegal answer to {prompt!r}, failed {self.rule.name}")
        return candidate


@dataclass(frozen=True, slots=True)
class Vector(Indexed):
    length: int
    entries: object

    def __repr__(self):
        return f"vector({self.length}, {self.entries!r})"

    @property
    def size(self):
        n = cardinality(self.entries)
        return n ** self.length if n is not None else None

    def at(self, i):
        radix = size(self.entries)
        result = []
        for _ in range(self.length):
            i, j = divmod(i, radix)
            result.append(self.entries[j])
        return tuple(reversed(result))

    def match(self, value, action, prompt):
        if type(value) is not tuple or len(value) != self.length:
            raise IllegalAction(f"expected {self.length} entries for {prompt!r}")
        return tuple(action(self.entries, x, prompt) for x in value)


@dataclass(frozen=True, slots=True)
class Subsets(Indexed):
    """Choose distinct entries in source order. Each subset has one ticket."""
    length: int
    entries: object

    def __repr__(self):
        return f"subsets({self.length}, {self.entries!r})"

    @property
    def size(self):
        return comb(size(self.entries), self.length)

    def at(self, i):
        # Of C(n-start, k) suffixes, C(n-j, k) start at j or later.
        # Skip whole blocks of combinations, even on a very long interval.
        n, start = size(self.entries), 0
        if n == self.length:
            return self.entries
        result = []
        for k in range(self.length, 0, -1):
            target = comb(n - start, k) - i
            lo, hi = start, n - k + 1
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if comb(n - mid, k) >= target:
                    lo = mid
                else:
                    hi = mid
            i = comb(n - lo, k) - target
            result.append(self.entries[lo])
            start = lo + 1
        return tuple(result)

    def _whole(self, value, prompt):
        from .values import same
        if self.length != size(self.entries):
            return False
        if not same(self.entries, value):
            raise IllegalAction(f"expected the complete sequence for {prompt!r}")
        return True

    def _positions(self, value, prompt):
        from .values import index_of
        if (type(value) not in (tuple, range, Patched)
                or (type(value) is range and value.step != 1) or size(value) != self.length):
            raise IllegalAction(f"expected {self.length} entries for {prompt!r}")
        indices = tuple(index_of(self.entries, x) for x in value)
        if any(i >= j for i, j in zip(indices, indices[1:])):
            raise IllegalAction(f"expected distinct entries in source order for {prompt!r}")
        return indices

    def match(self, value, action, prompt):
        if self._whole(value, prompt):
            return self.entries
        return tuple(self.entries[i] for i in self._positions(value, prompt))

    def index(self, value, start=0, stop=None):
        """Inverse of at, also used by weighted policies."""
        n, first, ticket = size(self.entries), 0, 0
        positions = () if self._whole(value, "subset") else self._positions(value, "subset")
        for offset, i in enumerate(positions):
            k = self.length - offset
            ticket += comb(n - first, k) - comb(n - i, k)
            first = i + 1
        if ticket not in range(*slice(start, stop).indices(self.size)):
            raise ValueError(value)
        return ticket


@dataclass(frozen=True, slots=True)
class Optional(Indexed):
    values: object

    @property
    def size(self):
        n = cardinality(self.values)
        return None if n is None else n + 1

    def at(self, i):
        return QUIT if i == size(self.values) else Submission(self.values[i])

    def match(self, value, action, prompt):
        if type(value) is not Submission:
            raise IllegalAction(f"illegal answer to {prompt!r}")
        if value.value is None:
            return QUIT
        return Submission(action(self.values, value.value, prompt))


@dataclass(frozen=True, slots=True)
class Joint(Indexed):
    """A single actor can coordinate one field for each simultaneous table."""
    fields: tuple

    @property
    def size(self):
        widths = [cardinality(m) for _, _, m in self.fields]
        return None if None in widths else prod(widths)

    def at(self, i):
        answer = []
        for table, prompt, menu in reversed(self.fields):
            i, j = divmod(i, size(menu))
            answer.append((table, prompt, menu[j]))
        return tuple(reversed(answer))

    def match(self, value, action, prompt):
        if type(value) is not tuple or len(value) != len(self.fields):
            raise IllegalAction(f"illegal answer to {prompt!r}")
        result = []
        for triple, (table, label, menu) in zip(value, self.fields, strict=True):
            if type(triple) is not tuple or len(triple) != 3 or triple[:2] != (table, label):
                raise IllegalAction(f"illegal answer to {prompt!r}")
            result.append((table, label, action(menu, triple[2], prompt)))
        return tuple(result)


@dataclass(frozen=True, slots=True)
class IndexedLaw(Indexed):
    """Uniform or interval weights. Sample by prefix mass without listing actions."""
    values: object
    weights: range | Patched | None = None

    def __post_init__(self):
        from .values import extrema
        if (not self.size or (self.weights is not None and
                (not isinstance(self.weights, (range, Patched))
                 or size(self.weights) != self.size or extrema(min, self.weights) <= 0))):
            raise InvalidGame("expected one positive weight per alternative")

    @property
    def size(self):
        return size(self.values)

    def at(self, i):
        p = (Fraction(1, self.size) if self.weights is None
             else Fraction(self.weights[i], self.prefix(self.size)))
        return self.values[i], p

    def prefix(self, n):
        """Total relative weight strictly before index n."""
        base = self.weights
        adjustment = 0
        if isinstance(base, Patched):
            adjustment = sum(x - base.base[i] for i, x in base.edits if i < n)
            base = base.base
        return n * (2 * base.start + n - 1) // 2 + adjustment

    def sample(self, rng):
        if self.weights is None:
            return sample(self.values, rng)
        scale = 1
        if isinstance(self.weights, Patched):
            scale = lcm(*(x.denominator for _, x in self.weights.edits))
        ticket = rng.randrange(int(scale * self.prefix(self.size)))
        lo, hi = 0, self.size
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if self.prefix(mid) * scale <= ticket:
                lo = mid
            else:
                hi = mid
        return self.values[lo]

    def fits(self, menu):
        from .values import same
        if type(self.values) is range and type(menu) is range:
            return menu.start <= self.values.start and self.values.stop <= menu.stop
        if type(self.values) is range and isinstance(menu, Scalar):
            return self.values[0] in menu and self.values[-1] in menu
        return self.values is menu or same(self.values, menu)


class IndexedDraw(Draw):
    def __post_init__(self):
        if type(self.law) is not IndexedLaw or not self.law:
            raise InvalidGame("a draw needs nonempty support")


class IndexedPolicy(Mapping):
    def __init__(self, law):
        self.law = law

    def __len__(self):
        return self.law.size

    def __bool__(self):
        return True

    def __iter__(self):
        return iter(self.law.values)

    def __getitem__(self, x):
        from .values import action
        try:
            value = action(self.law.values, x, "mixture")
        except InvalidGame as exc:
            raise KeyError(x) from exc
        if self.law.weights is None:
            return Fraction(1, self.law.size)
        return self.law[self.law.values.index(value)][1]

    def items(self):
        return self.law
