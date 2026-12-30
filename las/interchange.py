"""Lossless JSON data for LAS values, move descriptions and private play records."""

from fractions import Fraction
import json

from . import runtime, spaces, values
from .effects import Report, Tick
from .kernel import Draw, InvalidGame, Reward, Round, Settlement, Show, Transfer, equally_likely
from .protocols import Submission
from .values import Record, require


def data(x):
    """Keep numbers exact even for readers with only binary64 JSON numbers."""
    if type(x) is int and abs(x) >= 2**53:
        return {"integer": str(x)}
    if type(x) in (int, bool, str, type(None)):
        return x
    if type(x) is Fraction:
        return data(x.numerator) if x.denominator == 1 else {"rational": str(x)}
    if type(x) is tuple:
        return [data(y) for y in x]
    if type(x) is Record:
        return {"record": {k: data(v) for k, v in x.fields}}
    if type(x) is Submission:
        return {"submission": data(x.value)}
    if type(x) is range:
        return {"interval": [data(x.start), data(x.stop - 1)]}
    if isinstance(x, spaces.Patched):
        return data(x.base) | {"updates": data(x.edits)}
    raise TypeError(f"unexpected LAS value type {type(x).__name__}")


def read(x):
    """Decode a value, never source code or an executable policy."""
    if type(x) in (int, bool, str, type(None)):
        return x
    if type(x) is list:
        return tuple(map(read, x))
    if type(x) is dict:
        if x.keys() == {"integer"} and type(x["integer"]) is str:
            return int(x["integer"])
        if x.keys() == {"rational"} and type(x["rational"]) is str:
            return values.reduced(Fraction(x["rational"]))
        if x.keys() == {"record"} and isinstance(x["record"], dict):
            return values.record(**{k: read(v) for k, v in x["record"].items()})
        if x.keys() == {"submission"}:
            return Submission(read(x["submission"]))
        if x.keys() in ({"interval"}, {"interval", "updates"}):
            lo, hi = read(x["interval"])
            seq = values.integers(lo, hi)
            for i, v in read(x.get("updates", [])):
                seq = values.updated(seq, i, v)
            return seq
    raise InvalidGame("malformed LAS value")


def menu(xs):
    """A descriptor contains no implementation continuation or private bindings."""
    info = {"size": data(spaces.cardinality(xs))}
    if isinstance(xs, spaces.Scalar):
        return info | {"kind": xs.kind, "low": data(xs.low), "high": data(xs.high)}
    if isinstance(xs, (spaces.Vector, spaces.Subsets)):
        kind = "vector" if isinstance(xs, spaces.Vector) else "subsets"
        return info | {"kind": kind, "length": data(xs.length), "entries": menu(xs.entries)}
    if isinstance(xs, spaces.Restricted):
        return info | {"kind": "where", "base": menu(xs.base), "predicate": xs.rule.name,
                       "parameters": data(xs.args)}
    if isinstance(xs, spaces.Optional):
        return info | {"kind": "options", "base": menu(xs.values)}
    if isinstance(xs, spaces.Joint):
        return info | {"kind": "tables", "fields": [
            {"table": k, "prompt": label, "menu": menu(values)}
            for k, label, values in xs.fields]}
    return info | {"kind": "finite", "values": data(xs)}


def decision(choice):
    """Only the four fields of a player's actual interface."""
    return {"player": choice.player, "prompt": choice.prompt,
            "menu": menu(choice.menu), "view": data(tuple(choice.view))}


def law(pairs):
    if isinstance(pairs, spaces.IndexedLaw):
        if pairs.weights is None:
            return {"uniform": menu(pairs.values)}
        return {"menu": menu(pairs.values), "weights": data(pairs.weights)}
    return {"probabilities": [[data(a), data(w)] for a, w in pairs]}


def _claim(c):
    if c.known:
        return {"knows": data(c.value)}
    return {"possible": [data(c.value), data(c.expected)]}


def _transfer(t):
    return {"asset": t.asset, "from": t.source, "to": t.target, "amount": data(t.amount)}


def event(position):
    """Referee information, including assertions that must stay out of decision()."""
    e = position.event
    row = {"source": position.source}
    if isinstance(e, Round):
        requests = []
        for r, d in zip(e.requests, position.decisions, strict=True):
            request = decision(d)
            request["source"] = getattr(r, "site", None) or position.source
            request["claims"] = [_claim(c) for c in getattr(r, "knowledge", ())]
            requests.append(request)
        return row | {"kind": "round", "number": position.state.rounds + 1, "requests": requests}
    if isinstance(e, Draw):
        return row | {"kind": "draw", "name": e.name, "law": law(e.law)}
    if isinstance(e, Show):
        return row | {"kind": "show", "audience": list(e.audience), "name": e.name,
                      "value": data(e.value)}
    if isinstance(e, Transfer):
        return row | {"kind": "pay"} | _transfer(e)
    if isinstance(e, Settlement):
        return row | {"kind": "settle", "transfers": [_transfer(t) for t in e.transfers]}
    if isinstance(e, Reward):
        return row | {"kind": "reward", "player": e.player, "stream": e.stream,
                      "amount": data(e.amount)}
    if isinstance(e, Tick):
        return row | {"kind": "tick", "periods": data(e.periods), "table": list(e.table)}
    if isinstance(e, Report):
        return row | {"kind": "report", "name": e.name, "value": data(e.value), "table": list(e.table)}
    raise TypeError(f"unexpected LAS event type {type(e).__name__}")


def balances(items):
    return [{"asset": asset, "owner": p, "amount": data(n)} for (asset, p), n in sorted(items)]


def objective(rule):
    if isinstance(rule, values.Average):
        return {"kind": "lower_average", "stream": rule.stream}
    return {"kind": "sum", "stream": rule.stream, "discount": data(rule.discount)}


def sample(game, profile=equally_likely, *, rng=None, steps=None):
    """One play or prefix. Policies are called just once per decision."""
    events = []

    def record(position, reply, laws):
        item = event(position)
        if item["kind"] == "draw":
            item["value"] = data(reply)
        elif item["kind"] == "round":
            for r, answer, policy in zip(item["requests"], reply, laws, strict=True):
                r.update(answer=data(answer), policy=law(policy))
        events.append(item)

    end = runtime.run(game, profile, rng=rng, steps=steps, record=record)
    return _summary(game, end) | {"events": events}


def _summary(game, end):
    finished = isinstance(end, runtime.Result)
    state = end.outcome if finished else end.state
    result = {"finished": finished, "rounds": state.rounds,
              "balances": balances(dict(state.balances).items()),
              "views": {p: data(h) for p, h in dict(state.views).items()}}
    if not finished:
        result["next"] = event(end)
        if (progress := end.progress) is not None:
            scores = None if progress.values is None else {
                p: data(x) for p, x in zip(game.players, progress.values, strict=True)}
            result["progress"] = {"objective": objective(game.objective),
                                  "periods": data(progress.periods), "values": scores}
    elif end.utilities is None:
        result["result"] = data(end.outcome.result)
    else:
        result["utilities"] = {p: data(x) for p, x in zip(game.players, end.utilities, strict=True)}
    return result


def _agree(actual, expected, at):
    # JSON distinguishes true from 1, even though Python dictionary equality does not.
    require(json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True),
            f"{at} disagrees with the rules")


def replay(game, run, profile=None, *, through=None):
    """Replay a legal trace, or stop after a prefix to try different replies.

    By default verify the moves, private views and chance laws. Supply a
    profile to check the policy annotations and support of the chosen actions.
    """
    require(isinstance(run, dict) and isinstance(run.get("events"), list), "expected a play record")
    events = run["events"]
    n = len(events) if through is None else through
    require(type(n) is int and 0 <= n <= len(events), "invalid replay prefix length")
    position = runtime.begin(game)
    for i in range(n):
        at = f"event {i + 1}"
        require(isinstance(position, runtime.Referee), f"{at} after completion")
        expected = event(position)
        try:
            row = events[i]
            if expected["kind"] == "draw":
                value = read(row["value"])
                expected["value"] = data(value)
                position = position.advance(value)
            elif expected["kind"] == "round":
                answers = {}
                for choice, d, actual in zip(position.decisions, expected["requests"],
                                             row["requests"], strict=True):
                    answer = read(actual["answer"])
                    answers[choice.player] = answer
                    policy = actual["policy"]
                    if profile is not None:
                        pairs = choice.distribution(profile)
                        support = (pairs.values if isinstance(pairs, spaces.IndexedLaw)
                                   else tuple(x for x, _ in pairs))
                        require(values.accepts(support, answer), "answer outside strategy support")
                        policy = law(pairs)
                    d.update(answer=data(answer), policy=policy)
                position = position.advance(answers)
            else:
                position = position.advance()
            _agree(row, expected, at)
        except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
            raise InvalidGame(f"replay failed at {at}: {exc}") from exc
    if through is None:
        _agree({k: v for k, v in run.items() if k != "events"}, _summary(game, position),
               "recorded result")
    return position
