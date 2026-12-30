# Seats run clockwise. Partners have the same parity.
seats = ("North", "East", "South", "West")
suits = ("C", "D", "H", "S")
ranks = ("2", "3", "4", "5", "6", "7", "8", "9", "T", "J", "Q", "K", "A")
deck = [rank + suit for suit in suits for rank in ranks]


def low(s, count):
    return [ranks[i] + s for i in range(count)]


def high(s, count):
    return [ranks[i] + s for i in integers(13 - count, 12)]


def deal():
    remaining = deck
    hands = ()
    for seat in range(4):
        hand = draw("hand", subsets(13, remaining))
        hands = hands + (hand,)
        remaining = [card for card in remaining if card not in hand]
    return hands


def suit(card):
    return card[1]


def rank(card):
    return 2 + index_of(ranks, card[0])


def legal_cards(hand, led):
    following = [card for card in hand if suit(card) == led]
    return following if len(following) > 0 else hand


# The current winner is always in the suit led or in trumps.
def beats(card, winner, trump):
    if suit(card) == suit(winner):
        return rank(card) > rank(winner)
    return suit(card) == trump


def play_cards(players, hands, declarer, trump):
    dummy = (declarer + 2) % 4
    leader = (declarer + 1) % 4
    tricks = 0
    for trick in range(len(hands[0])):
        led = None
        best = None
        winner = leader
        for offset in range(4):
            seat = (leader + offset) % 4
            hand = hands[seat]
            controller = declarer if seat == dummy else seat
            opening = trick == 0 and offset == 0
            prompt = "play dummy" if seat == dummy else "play"
            if opening:
                prompt = "opening lead"
            card = choose(players[controller], prompt, legal_cards(hand, led), knows=hand)
            hands = updated(hands, seat, [c for c in hand if c != card])
            show(players, "played", (players[seat], card))

            if offset == 0:
                led = suit(card)
            if opening:
                show(players, "dummy", hands[dummy])
            if best == None or beats(card, best, trump):
                winner, best = (seat, card)

        show(players, "trick", (trick + 1, players[winner]))
        if winner % 2 == declarer % 2:
            tricks = tricks + 1
        leader = winner
    return tricks
