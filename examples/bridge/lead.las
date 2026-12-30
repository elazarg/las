# Opening lead at no trump. North declares, East leads, South is dummy.
from cards import seats, low, high, suit, play_cards

param tricks = 2


def layout(n):
    assert 2 <= n <= 13
    a = n // 2
    b = n - a
    north = low("H", a) + low("S", b)
    east = low("C", a) + low("D", b)
    clubs = high("C", b) + high("S", a)
    diamonds = high("D", a) + high("H", b)
    return (north, east, clubs, diamonds)


def exercise_lead(early):
    north, east, clubs, diamonds = layout(tricks)
    south = draw("split", (clubs, diamonds))
    west = diamonds if south == clubs else clubs
    hands = (north, east, south, west)
    for seat in range(4):
        show(seats[seat], "hand", hands[seat])
    if early:
        show("East", "peek", south)

    won = play_cards(seats, hands, 0, "NT")
    show(seats, "East-West tricks", tricks - won)
    return payoff(North=won, East=tricks - won, South=won, West=tricks - won)


game lead(*seats):
    return exercise_lead(False)


game exposed(*seats):
    return exercise_lead(True)


strategy first(player, prompt, menu, view):
    return menu[0]


strategy avoid_dummy(player, prompt, menu, view):
    if prompt == "opening lead":
        for kind, label, hand in view:
            if label == "peek":
                held = [suit(card) for card in hand]
                for card in menu:
                    if suit(card) not in held:
                        return card
    return menu[0]
