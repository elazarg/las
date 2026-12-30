from cards import deal
from table import play_board, practice
from scoring import imps

param boards = 1

# Compass order at each table. Red sits NS in the open room and EW in the closed room.
open_room = ("RedN", "BlueE", "RedS", "BlueW")
closed_room = ("BlueN", "RedE", "BlueS", "RedW")
players = open_room + closed_room
red = ("RedN", "RedE", "RedS", "RedW")


game teams(*players):
    assert boards >= 1
    total = 0
    results = ()
    for number in integers(1, boards):
        hands = deal()
        lockstep:
            here = play_board(open_room, number, hands)
            there = play_board(closed_room, number, hands)
        swing = imps(here - there)
        total = total + swing
        result = record(board=number, open_ns=here, closed_ns=there, red=swing)
        results = results + (result,)
        report("swing", swing)

    show(players, "comparison", results)
    show(players, "Red IMPs", total)
    return payoff(players, [total if p in red else -total for p in players])
