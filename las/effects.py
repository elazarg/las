"""Game effects and the library operations built from them."""

from dataclasses import dataclass, replace
from functools import partial

from . import spaces, staged
from .forms import procedure
from .kernel import Done, Draw, InvalidGame, Request, Reward, Round, Show, Step, Transfer, perform
from .rights import Right, grant
from .values import (audience, description, distribution, integer, items, key, menu, name,
                     number, public, require)


class SourceError(InvalidGame):
    """Already located at the offending source operation."""


def fail(site, message):
    raise SourceError(f"{site}: {message}")


@dataclass(frozen=True)
class Located(Step):
    site: str = ""


def locate(program, site):
    """Carry the origin through a multi-step primitive, including later resumes."""
    if isinstance(program, Done):
        return program

    def resume(reply):
        try:
            return locate(program.resume(reply), site)
        except SourceError:
            raise
        except InvalidGame as error:
            fail(site, error)

    return Located(program.effect, resume, program.scope, site)


@dataclass(frozen=True)
class Claim:
    value: object
    expected: tuple
    known: bool = False


@dataclass(frozen=True)
class Query(Request):
    """Checks for the analyst only. No claim or source location is sent to a player."""
    knowledge: tuple
    site: str = ""


_MISSING = object()


def request(player, label, values, *, knows=_MISSING, possible=_MISSING):
    claims = []
    if knows is not _MISSING:
        claims.append(Claim(public(knows), (knows,), known=True))
    if possible is not _MISSING:
        require(spaces.size(items(possible)) == 2, "possible expects (fact, possible values)")
        fact, domain = possible
        if spaces.compact(domain):
            menu(public(domain))
        else:
            require(items(domain) and len(set(map(key, public(domain)))) == len(domain),
                    "expected distinct possible values")
        claims.append(Claim(public(fact), domain))
    args = (name(player), name(label), menu(values))
    return Query(*args, tuple(claims))


def show(players, label, value):
    return perform(Show(audience(players), name(label), public(value)))


def announce(to, label, value):
    if to is _MISSING:
        return Done(value)
    return Step(Show(audience(to), label, public(value)), lambda _: Done(value))


def draw(label, values, *, weights=None, to=_MISSING):
    try:
        law = distribution(description(values), weights)
    except spaces.NoSampler as exc:
        raise InvalidGame(f"draw needs an explicit probability law, {exc}") from exc
    kind = spaces.IndexedDraw if isinstance(law, spaces.IndexedLaw) else Draw
    return Step(kind(name(label), law), partial(announce, to, label))


def choose(player, label, values, *, to=_MISSING, knows=_MISSING, possible=_MISSING):
    req = request(player, label, values, knows=knows, possible=possible)
    return Step(Round((req,)), lambda reply: announce(to, label, reply[0]))


def requests(xs):
    require(all(isinstance(r, Request) for r in items(xs)), "expected a sequence of requests")
    return xs


def collect(*entries):
    if len(entries) == 1 and type(entries[0]) is tuple:
        entries = entries[0]
    return perform(Round(requests(entries)))


def pay(asset, sender, recipient, amount):
    return perform(Transfer(name(asset), name(sender), name(recipient), integer(amount)))


def reward(player, label, amount):
    """A reward is an analyst event. A player learns it only via a separate delivery."""
    return perform(Reward(name(player), name(label), number(amount)))


@dataclass(frozen=True, slots=True)
class Report:
    name: str
    value: object
    table: tuple = ()


def report(label, value):
    """A private referee measurement. No delivery, score or advance in game time."""
    return perform(Report(name(label), public(value)))


@dataclass(frozen=True, slots=True)
class Tick:
    periods: int
    table: tuple = ()


def tick(periods=1):
    """Only the designer advances game time. Table clocks are independent."""
    periods = integer(periods)
    require(periods > 0, "tick expects a positive number of periods")
    return perform(Tick(periods))


# Only these short, existing resource primitives use generator replay. The
# caller and its local environment have already been saved by the machine.
def commit(entries, players):
    actors = audience(players)
    program = procedure(lambda: staged.commit(*requests(entries), audience=actors))
    # The staged library adds a refusal to the menu and prefixes the prompt.
    # A claim still belongs to the same player's pre-commitment view.
    sealed = []
    for r, old in zip(program.effect.requests, entries, strict=True):
        domain = r.domain
        if not callable(old.domain) and spaces.compact(old.domain.values):
            domain = menu(spaces.Optional(old.domain.values))
        if isinstance(old, Query):
            r = Query(r.player, r.name, domain, old.knowledge, old.site)
        sealed.append(r)
    return replace(program, effect=Round(tuple(sealed)))


def open_in(token, order, blocked=()):
    require(isinstance(token, staged.Pending), "expected a pending commitment")
    allowed = dict.fromkeys(audience(blocked), False)
    return procedure(lambda: token.open_in(audience(order), allow=allowed))


def cancel(token):
    require(isinstance(token, staged.Pending), "expected a pending commitment")
    return procedure(token.cancel)


def delegate(token, recipient):
    require(isinstance(token, Right), "expected a decision right")
    return procedure(token.delegate, name(recipient))


def exercise(token):
    require(isinstance(token, Right), "expected a decision right")
    return procedure(token.exercise)


EFFECTS = {
    "draw": draw, "choose": choose, "show": show, "pay": pay, "reward": reward, "tick": tick,
    "collect": collect, "report": report,
    "commit": commit, "cancel": cancel, "open_in": open_in,
    "grant": lambda req: procedure(grant, req), "delegate": delegate, "exercise": exercise,
}
