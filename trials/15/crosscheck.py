"""Optional differential test against OpenSpiel's card-by-card bridge referee."""

from collections import Counter
from functools import lru_cache
from itertools import product
from pathlib import Path
from random import Random

import pyspiel

from las import api, runtime
from las.kernel import Draw, Show

SOURCE = Path(__file__).resolve().parents[2] / "examples/bridge/bridge.las"
SEATS = ("North", "East", "South", "West")
RANKS = "23456789TJQKA"
SUITS = "CDHS"
DECK = [r + s for s in SUITS for r in RANKS]
BIDS = [str(i) + s for i in range(1, 8) for s in (*SUITS, "NT")]
CARDS = [r + s for r in RANKS for s in SUITS]
ACTIONS = CARDS + ["Pass", "Double", "Redouble"] + BIDS
NS_VUL = {2, 4, 5, 7, 10, 12, 13, 15}
EW_VUL = {3, 4, 6, 7, 9, 10, 13, 16}


@lru_cache(None)
def games(number):
    dealer = (number - 1) % 4
    vulnerable = (number in NS_VUL, number in EW_VUL)
    other = pyspiel.load_game("bridge", {
        "dealer": dealer,
        "dealer_vul": vulnerable[dealer % 2],
        "non_dealer_vul": vulnerable[1 - dealer % 2],
        "use_double_dummy_result": False,
    })
    return api.entry(SOURCE, parameters={"board": number}).game, other


def compare(number, hands, rng, script=(), expected=None):
    """Feed both games the same deal. Check every request before answering."""
    game, other = games(number)
    state = other.new_initial_state()
    # OpenSpiel deals clockwise from North, rank-major. LAS takes sorted hands.
    for row in zip(*hands, strict=True):
        for card in row:
            state.apply_action(CARDS.index(card))
    dealt = iter(tuple(sorted(hand, key=DECK.index)) for hand in hands)
    position = runtime.begin(game)
    decisions = 0
    while isinstance(position, runtime.Referee):
        if isinstance(position.event, Draw):
            position = position.advance(next(dealt))
        elif position.decisions:
            turn, = position.decisions
            assert not state.is_terminal()
            assert turn.player == SEATS[state.current_player()], (number, decisions, turn.player)
            # A name like 2C can mean either a bid or a card. Use this phase's IDs.
            legal = {ACTIONS[i]: i for i in state.legal_actions()}
            assert set(turn.menu) == legal.keys(), (number, decisions, turn.menu, legal)
            move = script[decisions] if decisions < len(script) else rng.choice(list(legal))
            state.apply_action(legal[move])
            position = position.advance({turn.player: move})
            decisions += 1
        else:
            if isinstance(position.event, Show) and position.event.name == "declarer tricks":
                if expected is not None:
                    assert position.event.value == expected
                    expected = None
            position = position.advance()
    assert state.is_terminal() and decisions >= len(script) and expected is None
    assert position.utilities == tuple(state.returns()), (number, position.utilities, state.returns())
    return decisions


def deal_for(trump, dealer, tricks):
    """Prescribe 0..13 tricks for the dealer's side, with a legal play to match.

    First 12 tricks use four ranks of the same suit each. The winner of
    trick 12 also gets the trump ace (any ace at NT) and leads trick 13.
    Each other hand has one ace of a different suit left.
    """
    wins = ([True] * tricks + [False] * (12 - tricks) if tricks <= 11
            else [False] * (13 - tricks) + [True] * (tricks - 1))
    hands = [[] for _ in SEATS]
    cards = []
    leader = (dealer + 1) % 4
    for i, win in enumerate(wins):
        winner = (dealer + (0 if win else 1)) % 4
        for offset in range(4):
            seat = (leader + offset) % 4
            rank = 4 * (i // 4) + (seat - winner - 1) % 4
            card = RANKS[rank] + SUITS[i % 4]
            hands[seat].append(card)
            cards.append(card)
        leader = winner
    for offset in range(4):
        seat = (leader + offset) % 4
        card = "A" + SUITS[(SUITS.find(trump) + offset) % 4]
        hands[seat].append(card)
        cards.append(card)
    return hands, cards


def main():
    rng = Random(15)
    counts = Counter()
    for i, (bid, extras, vul, tricks) in enumerate(product(
            BIDS, [[], ["Double"], ["Double", "Redouble"]], (False, True), range(14))):
        dealer = i % 4
        boards = EW_VUL if dealer % 2 else NS_VUL
        number = next(n for n in range(1 + dealer, 17, 4) if (n in boards) == vul)
        hands, play = deal_for(bid[1:], dealer, tricks)
        calls = [bid, *extras, "Pass", "Pass", "Pass"]
        counts["prescribed"] += compare(number, hands, rng, calls + play, tricks)
    print("2,940 prescribed boards,", counts["prescribed"], "decisions", flush=True)

    long = ["Pass"] * 3 + [x for bid in BIDS for call in (bid, "Double", "Redouble")
                           for x in (call, "Pass", "Pass")] + ["Pass"]
    for i in range(256):
        shuffled = rng.sample(DECK, len(DECK))
        hands = [shuffled[j::4] for j in range(4)]
        counts["random"] += compare(1 + i % 16, hands, rng)
        if i == 0:
            assert compare(1, hands, rng, ["Pass"] * 4) == 4
            assert compare(1, hands, rng, long) == 319 + 52
    print("256 shuffled boards,", counts["random"], "decisions")
    print("Passed out and maximum auctions, 4 and 371 decisions")
    print("OpenSpiel agrees on every controller, legal menu and final payoff.")


if __name__ == "__main__":
    main()
