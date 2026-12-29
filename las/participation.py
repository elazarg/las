"""Export a finite LAS game once. Price choices at a player's own information sets."""

import argparse
from dataclasses import dataclass
from fractions import Fraction as F
from math import prod

from las.best_response import Response
from las.kernel import InvalidGame, Value, View, equally_likely, explore


@dataclass(frozen=True)
class Offer:
    player: str
    prompt: str
    view: View
    probability: F
    values: dict[Value, F] | None

    def advantage(self, accept, decline):
        """Conditional utility difference, with optimal play after either choice."""
        if self.values is None:
            raise InvalidGame("unreached invitation has no conditional value")
        return self.values[accept] - self.values[decline]


@dataclass(frozen=True)
class Report:
    offers: tuple[Offer, ...]
    replies: dict[str, Response]


@dataclass(frozen=True)
class _Decision:
    player: str
    prompt: str
    view: View
    menu: tuple
    parent: int
    children: tuple[int, ...]


@dataclass(frozen=True)
class _Cell:
    sequences: tuple[int, ...]
    mass: F
    payoff: tuple[F, ...]  # chance-weighted totals


@dataclass(frozen=True)
class Interface:
    """Sequence-form payoffs and observations. No game, continuations or referee state."""

    players: tuple[str, ...]
    decisions: tuple[_Decision, ...]
    cells: tuple[_Cell, ...]
    histories: int

    def against(self, profile=equally_likely, *, at="apply"):
        """Evaluate a complete profile. Report each candidate's unilateral alternatives.

        The profile specifies all decisions, including those off its own path.
        It can be varied between calls without running the source game again.
        """
        if at is not None and not any(d.prompt == at for d in self.decisions):
            raise InvalidGame(f"no decision named {at!r}")
        # Sequence zero is the empty sequence. Each other ID identifies a
        # specific player's last view and action, including all earlier moves.
        weights = [F(1)]
        for d in self.decisions:
            law = profile(d.player, d.prompt, d.menu, d.view)
            if (any(not any(type(x) is type(a) and x == a for a in d.menu)
                    or type(w) not in (int, F) or w < 0 for x, w in law.items())
                    or sum(law.values()) != 1):
                raise InvalidGame(f"invalid strategy for {d.player} at {d.prompt}")
            weights.extend(weights[d.parent] * law.get(a, 0) for a in d.menu)

        offers, replies = [], {}
        for i, player in enumerate(self.players):
            # Exclude the candidate's own strategy. Retain chance and all other
            # players' probabilities, even if the candidate usually declines.
            mass = [F()] * len(weights)
            score = [F()] * len(weights)
            baseline = F()
            for cell in self.cells:
                seq = cell.sequences[i]
                others = prod(weights[s] for j, s in enumerate(cell.sequences) if j != i)
                mass[seq] += others * cell.mass
                score[seq] += others * cell.payoff[i]
                baseline += others * cell.payoff[i] * weights[seq]

            choices = {}
            for d in reversed(self.decisions):
                if d.player != player:
                    continue
                # Successor views have already contributed their optimal values.
                # Each alternative must account for exactly the same incoming mass.
                incoming = mass[d.children[0]]
                if any(mass[c] != incoming for c in d.children):
                    raise InvalidGame("inconsistent reach across legal alternatives")
                reach = incoming * weights[d.parent]
                if d.prompt == at:
                    values = None if not reach else {
                        a: score[c] / incoming for a, c in zip(d.menu, d.children, strict=True)}
                    offers.append(Offer(player, d.prompt, d.view, reach, values))
                if incoming:
                    best = max(range(len(d.menu)), key=lambda k: score[d.children[k]])
                    choices[d.view] = d.menu[best]
                    score[d.parent] += score[d.children[best]]
                    mass[d.parent] += incoming
            if mass[0] != 1:
                raise InvalidGame("missing probability at root")
            replies[player] = Response(player, baseline, score[0], choices)
        return Report(tuple(offers), replies)


def export(game):
    """Audit legal histories once and aggregate by joint sequences of decisions."""
    menus = {}

    def record(p, label, menu, view):
        menus[p, view] = label, menu
        return equally_likely(p, label, menu, view)

    paths = explore(game, record)
    ids, decisions = {}, []

    def last(player, view):
        for k in range(len(view) - 1, -1, -1):
            kind, _, action = view[k]
            if kind == "answer":
                return ids[player, view[:k], action]
        return 0

    # A player's previous decision is recoverable from the current view.
    for (p, view), (label, menu) in sorted(menus.items(), key=lambda item: len(item[0][1])):
        children = tuple(range(len(ids) + 1, len(ids) + 1 + len(menu)))
        decisions.append(_Decision(p, label, view, menu, last(p, view), children))
        for a, c in zip(menu, children, strict=True):
            ids[p, view, a] = c

    # Remove the uniform probe probabilities, keeping only chance factors.
    inverse = [1]
    for d in decisions:
        inverse.extend([inverse[d.parent] * len(d.menu)] * len(d.menu))
    totals = {}
    for outcome, utilities, weight in paths:
        views = dict(outcome.views)
        seq = tuple(last(p, views[p]) for p in game.players)
        chance = weight * prod(inverse[s] for s in seq)
        row = totals.setdefault(seq, [F()] * (len(game.players) + 1))
        row[0] += chance
        for i, u in enumerate(utilities, 1):
            row[i] += chance * u
    cells = tuple(_Cell(seq, row[0], tuple(row[1:])) for seq, row in totals.items())
    return Interface(game.players, tuple(decisions), cells, len(paths))


def first_with_probability(at, rate):
    """Vary the probability of the first of two actions, playing uniformly elsewhere."""
    if type(rate) not in (int, F) or not 0 <= rate <= 1:
        raise InvalidGame("expected a probability in [0, 1]")

    def policy(p, label, menu, view):
        if label != at:
            return equally_likely(p, label, menu, view)
        if len(menu) != 2:
            raise InvalidGame("a rate requires exactly two alternatives")
        return {menu[0]: rate, menu[1]: 1 - rate}

    return policy


def main():
    from las.source import entry

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    parser.add_argument("--game")
    parser.add_argument("--at", default="apply", help="invitation prompt")
    parser.add_argument("--rates", nargs="+", help="probabilities for the first of two actions")
    args = parser.parse_args()
    try:
        interface = export(entry(args.file, args.game).game)
        print(f"{interface.histories} histories. Opponents play uniformly outside {args.at!r}.")
        for rate in args.rates or [None]:
            if rate is None:
                profile = equally_likely
                print("Uniform invitation choices")
            else:
                profile = first_with_probability(args.at, F(rate))
                print(f"Probability of first invitation choice = {rate}")
            for offer in interface.against(profile, at=args.at).offers:
                info = ", ".join(f"{name}={value!r}" for _, name, value in offer.view)
                print(f"  {offer.player} [{info}]  reach {offer.probability}")
                if offer.values is None:
                    print("    unreached")
                else:
                    print("    " + "  ".join(f"{a!r} {v}" for a, v in offer.values.items()))
    except (ValueError, ZeroDivisionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
