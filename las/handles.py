"""Interpret single-use referee resources before the ordinary game kernel.

Store and Take are internal effects. The remaining program has exactly the
original game effects. Apply managed once, after composing the whole game.
"""

from dataclasses import dataclass, replace

from las.kernel import Done, Game, InvalidGame, Parallel


@dataclass(frozen=True, eq=False, slots=True)
class Handle:
    """Opaque identity, fresh per allocation. Aliases refer to the same entry."""


@dataclass(frozen=True)
class Store:
    value: object


@dataclass(frozen=True)
class Take:
    handle: Handle


def _interpret(node, live):
    # Each continuation closes over a snapshot. Never mutate that snapshot:
    # a sibling history can resume it with a different choice.
    while not isinstance(node, Done):
        effect = node.effect
        if isinstance(effect, Store):
            key = Handle()
            live = {**live, key: effect.value}
            node = node.resume(key)
        elif isinstance(effect, Take):
            if effect.handle not in live:
                raise InvalidGame("unknown or already consumed handle in this scope")
            live = live.copy()
            value = live.pop(effect.handle)
            node = node.resume(value)
        else:
            if isinstance(effect, Parallel):
                # Each isolated table must close its own resources before joining.
                effect = Parallel(tuple(replace(b, program=_interpret(b.program, {}))
                                        for b in effect.branches))
            return replace(node, effect=effect, resume=lambda reply: _interpret(node.resume(reply), live))
    if live:
        raise InvalidGame(f"unresolved handles at return: {len(live)}")
    return node


def managed(game: Game) -> Game:
    """Give each path its own live resources. Check closure at the outer return."""
    return replace(game, program=_interpret(game.program, {}))
