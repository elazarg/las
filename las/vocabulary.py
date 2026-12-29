"""Operations available to a .las procedure. No host callbacks in source."""

from dataclasses import dataclass

from las import staged
from las.kernel import Domain, InvalidGame, Request, Round, Show, Transfer, uniform_draw
from las.protocols import QUIT, Submission
from las.rights import Right, grant


def _require(ok, message):
    if not ok:
        raise InvalidGame(message)


def _name(s):
    _require(type(s) is str and s, "expected a nonempty name")
    return s


def _audience(players):
    if type(players) is str:
        players = (players,)
    _require(type(players) is tuple, "expected a player or tuple of players")
    return tuple(map(_name, players))


def _data(value):
    if type(value) is tuple:
        for v in value:
            _data(v)
    else:
        _require(type(value) in (bool, int, str, type(None)), "expected public data")
    return value


def _menu(values):
    _require(type(values) is tuple and values, "expected a nonempty tuple of alternatives")
    for value in values:
        if isinstance(value, Submission):
            value = value.value
        _data(value)
    return Domain(type(values[0]), values)


def upto(limit):
    _require(type(limit) is int and 0 <= limit <= 256, "upto expects an integer in 0..256")
    return tuple(range(limit + 1))


def options(values):
    """Add an explicit refusal to the menu. Refusing and choosing False differ."""
    _require(type(values) is tuple and None not in values, "options expects values excluding None")
    return tuple(Submission(_data(v)) for v in values) + (QUIT,)


def answer(submission):
    _require(isinstance(submission, Submission), "answer expects a choice from options")
    return submission.value


@dataclass(frozen=True)
class Payoff:
    entries: tuple

    def evaluate(self, players, funds, outcome):
        values = dict(self.entries)
        _require(values.keys() == set(players), "payoff must name every role exactly once")
        return tuple(values[p] for p in players)


@dataclass(frozen=True)
class Net:
    asset: str

    def evaluate(self, players, funds, outcome):
        asset = _name(self.asset)
        _require(any(a == asset for a, _ in funds), f"unknown asset {asset}")
        def delta(p):
            return outcome.balance(asset, p) - funds.get((asset, p), 0)
        owners = {p for _, p in funds}
        _require(all(delta(p) == 0 for p in owners - set(players)),
                 "net requires non-player accounts to close at their opening balance")
        return tuple(map(delta, players))


def request(player, label, values):
    return Request(_name(player), _name(label), _menu(values))


def choose(player, label, values):
    reply, = yield Round((request(player, label, values),))
    return reply


def _requests(items):
    _require(type(items) is tuple and all(isinstance(r, Request) for r in items),
             "expected a tuple of requests")
    return items


def collect(*items):
    return (yield Round(_requests(items)))


def draw(label, values):
    _menu(_data(values))
    return (yield uniform_draw(_name(label), values))


def show(players, label, value):
    yield Show(_audience(players), _name(label), _data(value))


def pay(asset, sender, recipient, amount):
    yield Transfer(_name(asset), _name(sender), _name(recipient), amount)


def commit(items, audience):
    return (yield from staged.commit(*_requests(items), audience=_audience(audience)))


def _pending(token):
    _require(isinstance(token, staged.Pending), "expected a pending commitment")
    return token


def open_in(token, order, blocked=()):
    allowed = {p: False for p in _audience(blocked)}
    return (yield from _pending(token).open_in(_audience(order), allow=allowed))


def _right(token):
    _require(isinstance(token, Right), "expected a decision right")
    return token


PURE = {"upto": upto, "options": options, "answer": answer, "request": request,
        "net": Net, "payoff": lambda **values: Payoff(tuple(values.items())),
        "declined": lambda result: tuple(sorted(result.declined)),
        "withheld": lambda result: tuple(sorted(result.withheld))}
EFFECTS = {"choose": choose, "collect": collect, "draw": draw, "show": show, "pay": pay,
           "commit": commit, "cancel": lambda t: _pending(t).cancel(),
           "open_in": open_in,
           "grant": grant, "delegate": lambda t, p: _right(t).delegate(_name(p)),
           "exercise": lambda t: _right(t).exercise()}
