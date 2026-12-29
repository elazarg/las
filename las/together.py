"""Play finite games in synchronized rounds, with shared players and separate ledgers."""

from collections import defaultdict
from dataclasses import replace
from fractions import Fraction
from itertools import product
from math import prod

from las.kernel import (Domain, Done, Draw, Game, InvalidGame, Parallel, Request, Reward,
                        Round, Settlement, Show, Step, Transfer, _choices, _initial,
                        _outcome, equally_likely)


def local_view(name, view):
    """Project a player's combined observations to the original table vocabulary."""
    events = []
    for kind, _, payload in view:
        entries = (payload,) if kind == "show" else payload
        events.extend((kind, label, value) for table, label, value in entries if table == name)
    return tuple(events)


def _advance(game, cursor, reply):
    """Take the selected transition using the table's own state and semantics."""
    node, state = cursor
    choices = _choices(game, node, state, lambda *_: None,
                       lambda _: ((reply, 1),), lambda _: ((reply, 1),))
    (successor, updated, _), = choices
    return successor, updated


def _prefix(name, value):
    return f"{name}:{value}"


def _external(name, players, effect):
    def transfer(t):
        return replace(t, source=_prefix(name, t.source), target=_prefix(name, t.target))

    if isinstance(effect, Draw):
        return replace(effect, name=_prefix(name, effect.name))
    if isinstance(effect, Transfer):
        return transfer(effect)
    if isinstance(effect, Settlement):
        return Settlement(tuple(map(transfer, effect.transfers)))
    if isinstance(effect, Reward):
        return replace(effect, player=players[effect.player], stream=_prefix(name, effect.stream))
    if isinstance(effect, Show):
        return Show(tuple(players[p] for p in effect.audience), _prefix(name, effect.name),
                    (name, effect.name, effect.value))
    raise InvalidGame(f"unsupported table effect {effect!r}")


class Together:
    """The nth local rounds share one decision point. Tables may end early.

    seats maps table names to local-role -> common-player assignments.
    Within one table two roles may not be merged. The player's policy gets
    the whole combined view. Local games still see only their own events.
    """

    def __init__(self, *, seats=None, **tables):
        seats = seats or {}
        if not tables or seats.keys() - tables.keys():
            raise InvalidGame("declare tables and assign seats only at those tables")
        self.tables = tables
        self.players = {}
        self.roles = {}
        funds = {}
        for name, game in tables.items():
            if not name or ":" in name:
                raise InvalidGame("table names must be nonempty and exclude ':'")
            mapping = {p: p for p in game.players} | seats.get(name, {})
            if mapping.keys() != set(game.players) or len(set(mapping.values())) != len(mapping):
                raise InvalidGame("assign existing roles to distinct players within each table")
            self.players[name] = mapping
            self.roles[name] = {p: r for r, p in mapping.items()}
            for (asset, owner), amount in game.funds.items():
                funds[asset, _prefix(name, owner)] = amount
        roster = tuple(sorted({p for mapping in self.players.values() for p in mapping.values()}))

        def utility(outcome):
            total = defaultdict(int)
            for name, record in outcome.result:
                game = self.tables[name]
                for role, u in zip(game.players, game.utility(record), strict=True):
                    total[self.players[name][role]] += u
            return tuple(total[p] for p in roster)

        start = {name: (g.program, _initial(g)) for name, g in tables.items()}
        self.game = Game(roster, funds, self._advance_tables(start, ()), utility)

    def _advance_tables(self, cursors, messages):
        # Internal order follows the caller. Hold disclosures until every
        # component is waiting or done. Only presentation uses table-name order.
        for name, (node, _) in cursors.items():
            if isinstance(node, Done) or isinstance(node.effect, Round):
                continue
            game = self.tables[name]

            def resume(reply, messages=messages):
                changed = _advance(game, cursors[name], reply)
                return self._advance_tables(cursors | {name: changed}, messages)

            if isinstance(node.effect, Parallel):
                return resume(None)
            external = _external(name, self.players[name], node.effect)
            if isinstance(external, Show):
                return resume(None, messages=messages + ((name, external),))
            return Step(external, resume)

        waiting = defaultdict(list)
        for name in sorted(cursors):
            node, state = cursors[name]
            if isinstance(node, Done):
                continue
            for r in node.effect.requests:
                domain = r.domain(state.views[r.player]) if callable(r.domain) else r.domain
                if not isinstance(domain, Domain):
                    raise InvalidGame("a request must supply a Domain")
                waiting[self.players[name][r.player]].append((name, r.name, domain))

        if waiting:
            owners = sorted(waiting)
            requests = []
            for owner in owners:
                fields = [tuple((name, label, v) for v in d.values)
                          for name, label, d in waiting[owner]]
                requests.append(Request(owner, "choose", Domain(tuple, tuple(product(*fields)))))

            def respond(answers):
                by_table = defaultdict(dict)
                for player, fields in zip(owners, answers, strict=True):
                    for name, _, value in fields:
                        by_table[name][self.roles[name][player]] = value
                next_cursors = cursors.copy()
                for name, moves in by_table.items():
                    node, _ = cursors[name]
                    reply = tuple(moves[r.player] for r in node.effect.requests)
                    next_cursors[name] = _advance(self.tables[name], cursors[name], reply)
                return self._advance_tables(next_cursors, ())

            program = Step(Round(tuple(requests)), respond)
        else:
            program = Done(tuple((name, _outcome(self.tables[name], *cursors[name])[0])
                                 for name in sorted(cursors)))
        for _, message in reversed(sorted(messages, key=lambda item: item[0])):
            program = Step(message, lambda _, rest=program: rest)
        return program

    def independent(self, **profiles):
        """Lift table-local strategies to independent fields of a joint answer."""
        if profiles.keys() - self.tables.keys():
            raise InvalidGame("strategy supplied for an unknown table")

        def strategy(player, prompt, menu, view):
            laws = []
            for i, (name, label, _) in enumerate(menu[0]):
                values = tuple(dict.fromkeys(action[i][2] for action in menu))
                role = self.roles[name][player]
                policy = profiles.get(name, equally_likely)
                law = policy(role, label, values, local_view(name, view))
                if (any(not any(type(a) is type(v) and a == v for v in values)
                        or type(w) not in (int, Fraction) or w < 0 for a, w in law.items())
                        or sum(law.values()) != 1):
                    raise InvalidGame("invalid local strategy")
                laws.append(law)
            return {a: prod(law.get(v, 0) for law, (_, _, v) in zip(laws, a, strict=True))
                    for a in menu}

        return strategy
