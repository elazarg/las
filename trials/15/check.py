"""Independent checks for the opening-lead family, including the 52-card instance."""

from fractions import Fraction
from functools import cache
from pathlib import Path

from las import api, audit, evaluation, runtime
from las.values import last

HERE = Path(__file__).resolve().parents[2] / "examples/bridge"


def discard(n, matching, follow):
    """Possible new counts of the matching suit, with card multiplicity."""
    if matching:
        yield matching - 1, matching
    if matching < n and not (follow and matching):
        yield matching, n - matching


@cache
def paths(n, high, east, north, opening):
    """Count continuations using four counts, with ranks still distinct.

    The winning hand holds 'high' cards of East's suit, the rest of North's.
    The other high hand has neither suit, hence n replies on every trick.
    The opening trick has to be in East's suit. On later tricks the winner
    leads either suit still held.
    """
    if not n:
        return 1
    total = 0
    for primary, ways in ((True, high), (False, n - high)):
        if not ways or (opening and not primary):
            continue
        for e, ke in discard(n, east, primary):
            for h, kh in discard(n, north, not primary):
                total += ways * ke * kh * n * paths(n - 1, high - primary, e, h, False)
    return total


def count(hands):
    def number(hand, suit):
        return sum(c[1] == suit for c in hand)

    north, east, clubs, diamonds = hands
    n = len(east)
    total = 0
    for high, primary, secondary in ((clubs, "C", "S"), (diamonds, "D", "H")):
        total += paths(n, number(high, primary), number(east, primary),
                       number(north, secondary), True)
    return 2 * total  # two equally likely allocations of the high hands


def dominance(cards, hands, n):
    """Check the premises of the induction, using the actual LAS card predicates."""
    north, east, clubs, diamonds = hands
    assert all(len(h) == n for h in hands)
    assert len(set().union(*hands)) == 4 * n
    if n == 13:
        assert set().union(*hands) == set(cards["deck"])
    # Reconstruct the predicates in research/contracts/Bridge.lean.
    a, b = n // 2, n - n // 2
    ranks = "23456789TJQKA"

    def suit(s, subset):
        return tuple(r + s for r in subset)

    assert north == suit("H", ranks[:a]) + suit("S", ranks[:b])
    assert east == suit("C", ranks[:a]) + suit("D", ranks[:b])
    assert clubs == suit("C", ranks[-b:]) + suit("S", ranks[-a:])
    assert diamonds == suit("D", ranks[-a:]) + suit("H", ranks[-b:])
    for hand, suits in zip(hands, ("HS", "CD", "CS", "DH"), strict=True):
        assert {c[1] for c in hand} == set(suits)
        for s in "CDHS":
            following = tuple(c for c in hand if c[1] == s)
            assert cards["legal_cards"].value(hand, s) == (following or hand)
    # Either high hand beats every competing card in either of its own suits.
    # Deleting cards preserves these pairwise comparisons.
    beats = cards["beats"].value
    for high in (clubs, diamonds):
        for card in high:
            for other in set().union(*hands).difference(high):
                assert not beats(other, card, "NT")
                if other[1] == card[1]:
                    assert beats(card, other, "NT")


def move(pos, action=None):
    if action is not None:
        turn, = pos.decisions
        pos = pos.advance({turn.player: action})
    while isinstance(pos, runtime.Referee) and not pos.decisions:
        pos = pos.advance()
    return pos


def signals(game, hands, exposed):
    """The leader's sole private observation is its hand, plus any early peek."""
    _, east, clubs, diamonds = hands
    start = runtime.begin(game)
    assert dict(start.event.law) == {clubs: Fraction(1, 2), diamonds: Fraction(1, 2)}
    for south in (clubs, diamonds):
        lead, = move(start.advance(south)).decisions
        assert (lead.player, lead.prompt, lead.menu) == ("East", "opening lead", east)
        view = (("show", "hand", east),)
        if exposed:
            view += (("show", "peek", south),)
        assert lead.view == view


def embed(hands):
    """Replay both layouts and all 13 leads in the ordinary full game."""
    north, east, clubs, diamonds = hands
    game = api.entry(HERE / "bridge.las").game
    openings = []
    for south, west in ((clubs, diamonds), (diamonds, clubs)):
        pos = runtime.begin(game)
        for hand in (north, east, south, west):
            pos = pos.advance(hand)
        pos = move(pos)
        for call in ("1NT", "Pass", "Pass", "Pass"):
            pos = move(pos, call)
        lead, = pos.decisions
        assert (lead.player, lead.prompt, lead.menu) == ("East", "opening lead", east)
        openings.append(lead)
        for card in lead.menu:
            end = move(pos, card)
            while isinstance(end, runtime.Referee):
                end = move(end, end.decisions[0].menu[0])
            declarer_wins = card[1] == south[0][1]
            view = dict(end.outcome.views)["East"]
            assert last(view, "declarer tricks") == (13 if declarer_wins else 0)
            assert end.utilities[0] == (270 if declarer_wins else -350)
    assert openings[0] == openings[1]


def main():
    cards = api.load(HERE / "cards.las")
    for n in range(2, 14):
        m = api.load(HERE / "lead.las", parameters={"tricks": n})
        hands = m["layout"].value(n)
        dominance(cards, hands, n)
        histories = count(hands)
        for name in ("lead", "exposed"):
            game = m[name].game
            signals(game, hands, name == "exposed")
            trial = evaluation.deviate(game, m["first"], "East", m["avoid_dummy"])
            assert trial.baseline.histories == trial.changed.histories == 2
            best = n if name == "exposed" else Fraction(n, 2)
            assert trial.baseline.expected[1] == Fraction(n, 2)
            assert trial.changed.expected[1] == best
            if n <= 3:
                assert audit.check(game, timing=True).histories == histories
                assert audit.analyze(game).replies["East"].value == best
        print(f"{n:2} tricks   {histories:,} histories   East {Fraction(n, 2)} or {n}")
    embed(hands)
    print("Both full deals and every East lead replayed after a 1NT auction.")


if __name__ == "__main__":
    main()
