"""Runtime constructs for the procedural surface experiments."""

from contextlib import contextmanager
from dataclasses import dataclass

from las.forms import procedure
from las.kernel import (Branch, InvalidGame, Parallel, Request, Round, Settlement,
                        Show, Transfer, one, uniform_draw)


def build(body):
    return lambda *args: procedure(body, *args)


@dataclass(frozen=True)
class Table:
    """Immediate publication is the default for a table decision."""

    players: tuple[str, ...]

    def ask(self, player, prompt, domain, *, publish=True, label=None, to=None):
        answer, = yield one(player, prompt, domain)
        if publish:
            yield Show(self.players if to is None else to, label or prompt, answer)
        return answer

    def round(self, label, *requests, publish=True):
        answers = yield Round(requests)
        if publish:
            yield Show(self.players, label, answers)
        return answers

    def deal(self, player, label, values, *, as_):
        value = yield uniform_draw(label, values)
        yield Show((player,), as_, value)
        return value


@dataclass(frozen=True)
class Sealed:
    _values: tuple

    def resolve(self, referee):
        """Run deterministic referee logic on the sealed values."""
        return referee(*self._values)

    def open(self, audience, name):
        return Show(audience, name, self._values)


def seal(*requests):
    answers = yield Round(requests)
    return Sealed(answers)


@dataclass(frozen=True)
class Player:
    """Build a menu by decoding this recipient's authorized observation history."""

    name: str

    def sees(self, label, value):
        return Show((self.name,), label, value)

    def request(self, prompt, menu_from_view):
        return Request(self.name, prompt, menu_from_view)

    def choose(self, prompt, menu_from_view):
        answer, = yield Round((self.request(prompt, menu_from_view),))
        return answer


class Audience:
    """A procedure-local stack of default observation recipients."""

    def __init__(self, players):
        self.players = players

    @contextmanager
    def to(self, *players):
        previous = self.players
        if not players or not set(players) <= set(previous):
            raise InvalidGame("nested audience must narrow its enclosing audience")
        self.players = players
        try:
            yield
        finally:
            self.players = previous

    def show(self, name, value):
        return Show(self.players, name, value)

    def draw(self, name, values, *, as_=None):
        value = yield uniform_draw(name, values)
        yield self.show(as_ or name, value)
        return value


@dataclass(frozen=True)
class Asset:
    kind: str
    unique: bool = False

    def move(self, source, target, amount=1):
        if self.unique and (type(amount) is not int or amount != 1):
            raise InvalidGame("a unique item moves as a single unit")
        return Transfer(self.kind, source, target, amount)


class Payments:
    """Build a settlement without changing world state until its execution."""

    def __init__(self):
        self.transfers = []

    def move(self, asset, source, target, amount=1):
        self.transfers.append(asset.move(source, target, amount))

    def settle(self):
        return Settlement(tuple(self.transfers))


@dataclass(frozen=True)
class Task:
    players: tuple[str, ...]
    accounts: tuple[str, ...]
    body: object
    args: tuple = ()

    def branch(self):
        return Branch(self.players, self.accounts, procedure(self.body, *self.args))


def join(*tasks):
    return Parallel(tuple(task.branch() for task in tasks))
