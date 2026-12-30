"""Synchronize independent referees without enumerating a player's joint move."""

from collections import defaultdict
from dataclasses import replace
from itertools import product
from math import prod

from . import spaces
from .effects import Report, Tick
from .factored import Analysis, Optimum
from .kernel import Domain, Done, Draw, Parallel, Request, Round, Show, Step, equally_likely
from .together import Together, _external, local_view


def _fields(menu):
    if isinstance(menu, spaces.Joint):
        return menu.fields
    return tuple((table, label, tuple(dict.fromkeys(a[i][2] for a in menu)))
                 for i, (table, label, _) in enumerate(menu[0]))


class Tables(Together):
    """Reuse the seat, asset and additive payoff rules of the finite experiment."""

    def _advance_tables(self, cursors, messages):
        from .runtime import begin
        return self._sync({k: begin(self.tables[k]) for k in cursors}, messages)

    def _sync(self, positions, messages):
        from .runtime import Referee

        # Advance each local game to its next request. As in Together, present
        # all messages together in table order before asking for joint moves.
        waiting = defaultdict(list)
        for table, pos in positions.items():
            while isinstance(pos, Referee) and not isinstance(pos.event, Round):
                if not isinstance(pos.event, Parallel):
                    external = (replace(pos.event, table=(table,) + pos.event.table)
                                if isinstance(pos.event, (Report, Tick))
                                else _external(table, self.players[table], pos.event))
                    if not isinstance(external, Show):
                        def resume(reply):
                            child = pos.advance(reply) if isinstance(external, Draw) else pos.advance()
                            return self._sync(positions | {table: child}, messages)
                        return Step(external, resume)
                    messages += ((table, external),)
                pos = pos.advance()
                positions = positions | {table: pos}
        for table in sorted(positions):
            pos = positions[table]
            if isinstance(pos, Referee):
                for d in pos.decisions:
                    owner = self.players[table][d.player]
                    waiting[owner].append((table, d.prompt, d.menu))

        if waiting:
            requests = []
            for owner, fields in sorted(waiting.items()):
                menu = spaces.small(spaces.Joint(tuple(fields)))
                kind = spaces.DescribedDomain if spaces.compact(menu) else Domain
                requests.append(Request(owner, "choose", kind(tuple, menu)))

            def respond(answers):
                by_table = defaultdict(dict)
                for request, fields in zip(requests, answers, strict=True):
                    for table, _, value in fields:
                        role = self.roles[table][request.player]
                        by_table[table][role] = value
                updates = {k: positions[k].advance(moves) for k, moves in by_table.items()}
                return self._sync(positions | updates, ())

            program = Step(Round(tuple(requests)), respond)
        else:
            program = Done(tuple((k, positions[k].outcome) for k in sorted(positions)))
        for _, message in reversed(sorted(messages, key=lambda pair: pair[0])):
            program = Step(message, lambda _, rest=program: rest)
        return program

    def _reply(self, actor, local):
        def policy(player, prompt, menu, view):
            if player != actor:
                if spaces.compact(menu):
                    return spaces.IndexedPolicy(spaces.IndexedLaw(menu))
                return equally_likely(player, prompt, menu, view)
            laws = []
            for table, label, values in _fields(menu):
                role = self.roles[table][actor]
                weights = local[table].policy(role, label, values, local_view(table, view))
                laws.append([((table, label, a), w) for a, w in weights.items() if w])
            return {tuple(a for a, _ in branch): prod(w for _, w in branch)
                    for branch in product(*laws)}
        return policy

    def combine(self, game, parts):
        """Independent uniform play and an attaining deviation for each seat."""
        replies = {}
        for player in game.players:
            local = {table: parts[table].replies[roles[player]]
                     for table, roles in self.roles.items() if player in roles}
            replies[player] = Optimum(sum(o.baseline for o in local.values()),
                                      sum(o.value for o in local.values()),
                                      self._reply(player, local))
        return Analysis(game, equally_likely, replies, prod(t.histories for t in parts.values()))
