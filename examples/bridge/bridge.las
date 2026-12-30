from cards import seats, deal
from table import play_board, practice

param board = 1


game bridge(*seats):
    assert board >= 1
    hands = deal()
    ns = play_board(seats, board, hands)
    report("score", ns)
    return payoff(North=ns, East=-ns, South=ns, West=-ns)
