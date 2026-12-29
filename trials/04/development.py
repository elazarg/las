"""Ownership and composition checks, written before selecting trial 04 clients."""

from collections import Counter
from dataclasses import replace
from importlib import import_module
from random import Random

from las.handles import Store, Take, managed
from las.kernel import (Branch, Domain, Game, InvalidGame, Parallel, Request, bind,
                        explore, law, one, play, uniform_draw)
from las.procedural import build
from las.protocols import pot_game
from las.staged import commit, commit_and_open


BOOL = Domain(bool, (True, False))
VOTE = Request("A", "vote", BOOL)


def game(program):
    return managed(Game(("A",), {}, program, lambda o: (0,)))


def first():
    return (yield from commit(VOTE, audience=("A",)))


def second(pending):
    return (yield from pending.open_in(("A",)))


def combined():
    return (yield from second((yield from first())))


def rejection(body, reason, *args):
    try:
        explore(game(build(body)(*args)))
    except InvalidGame as error:
        assert reason in str(error), error
    else:
        raise AssertionError(f"missing rejection: {reason}")


def replay():
    direct = game(build(combined)())
    split = game(bind(build(first)(), build(second)))
    expected = Counter(explore(direct))
    assert len(expected) == 5
    assert Counter(explore(split)) == expected == Counter(explore(split))
    assert law(split) == law(direct)
    for i in (0, -1):
        def choose(player, prompt, menu, view):
            return menu[i]
        actual = play(split, choose, Random(42))
        assert actual == play(direct, choose, Random(42)) and actual in law(split)

    def fork(pending):
        proceed, = yield one("A", "proceed", BOOL)
        if proceed:
            return (yield from second(pending))
        yield from pending.cancel()
        return None

    branches = explore(game(bind(build(first)(), build(fork))))
    assert len(branches) == 8 and sum(o.result is None for o, _, _ in branches) == 3


def errors():
    def duplicate(a, b):
        pending = yield from first()
        alias = replace(pending)
        for handle, action in ((pending, a), (alias, b)):
            if action == "open":
                yield from second(handle)
            else:
                yield from handle.cancel()

    for first_use in ("open", "cancel"):
        for second_use in ("open", "cancel"):
            rejection(duplicate, "already consumed", first_use, second_use)
    rejection(first, "unresolved handles")

    def leak_on_one_branch():
        pending = yield from first()
        if (yield uniform_draw("release", (True, False))):
            yield from pending.cancel()

    rejection(leak_on_one_branch, "unresolved handles")

    def secret_guard():
        allowed = yield uniform_draw("permission", (True, False))
        handle = yield from first()
        return (yield from handle.open_in(("A",), allow={"A": allowed}))

    rejection(secret_guard, "different next events")


def scope():
    def read(token):
        return (yield Take(token))

    def steal():
        token = yield Store(9)
        yield Parallel((Branch(("A",), (), build(read)(token)),))
        return (yield Take(token))

    def leak():
        yield Parallel((Branch(("A",), (), build(first)()),))

    def scoped():
        token = yield Store(9)
        result, = yield Parallel((Branch(("A",), (), build(combined)()),))
        return result, (yield Take(token))

    rejection(steal, "unknown or already consumed")
    rejection(leak, "unresolved handles")
    paths = explore(game(build(scoped)()))
    assert len(paths) == 5 and all(o.result[1] == 9 for o, _, _ in paths)


def prior_games():
    clients = import_module("trials.03.clients")
    oracle = import_module("trials.03.oracle")
    here = import_module("trials.03.check").HERE

    def rumor():
        sent = yield from clients.send()
        result = yield from commit_and_open(
            Request("B", "forward", BOOL), Request("C", "forward", BOOL),
            open_in=("B", "C"), audience=clients.RUMOR, allow={"C": sent is not False})
        return clients.Rumor(sent, result)

    source = pot_game(dict.fromkeys(clients.RUMOR, 100), rumor, clients.rumor_award, asset="wei")
    checked = managed(source)
    assert oracle.compare(checked, here / "RumorForwarding.efg", ("A",)) == (65, 61)
    for o, _, _ in explore(checked):
        result = o.result.forwarding
        assert ("C" in result.blocked) == (o.result.sent is False and "C" not in result.declined)
        assert not result.withheld & result.blocked

    dial = pot_game(dict.fromkeys(clients.DIAL, 100), lambda: clients.dial(commit_and_open),
                    clients.dial_award, asset="wei")
    assert oracle.compare(managed(dial), here / "SpinTheDial.efg", clients.DIAL) == (81, 42)


if __name__ == "__main__":
    replay()
    errors()
    scope()
    prior_games()
    print("Replay, cancellation, aliases, unresolved handles, isolation and guarded openings passed.")
