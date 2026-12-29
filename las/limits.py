"""Budgets belong to a particular analysis. They are absent from a game description."""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from functools import wraps

from .kernel import InvalidGame


class Inconclusive(Exception):
    """An exact analysis stopped without a result or a counterexample."""


@dataclass(frozen=True, slots=True)
class Limits:
    steps: int = 256
    histories: int = 1_000_000
    iterations: int = 1_000_000

    def __post_init__(self):
        if type(self.steps) is not int or self.steps < 0:
            raise InvalidGame("expected a nonnegative step limit")
        if type(self.histories) is not int or self.histories < 1:
            raise InvalidGame("expected a positive history limit")
        if type(self.iterations) is not int or self.iterations < 1:
            raise InvalidGame("expected a positive iteration limit")

    def admit(self, count):
        if count > self.histories:
            raise Inconclusive(f"history limit {self.histories} exceeded")


DEFAULT = Limits()
_current = ContextVar("search_limits", default=None)


def current():
    return _current.get() or DEFAULT


def iteration(count, site):
    """Only search limits quiet computation between referee events."""
    active = _current.get()
    if active is not None and count > active.iterations:
        raise Inconclusive(f"{site} exceeded the iteration limit {active.iterations}")


@contextmanager
def search(*, steps=DEFAULT.steps, histories=DEFAULT.histories, iterations=DEFAULT.iterations):
    """Set limits for nested analyses, including imported games and table products."""
    token = _current.set(Limits(steps, histories, iterations))
    try:
        yield
    finally:
        _current.reset(token)


def exact(fn):
    """Provide the default budget on direct library calls to an analysis."""
    @wraps(fn)
    def bounded(*args, **kwargs):
        if _current.get() is not None:
            return fn(*args, **kwargs)
        with search():
            return fn(*args, **kwargs)
    return bounded
