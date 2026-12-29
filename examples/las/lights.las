from ballots import sealed
from stakes import deposit, award

def share(a, b):
    if a == None:
        return 100 if b == None else 50
    if b == None:
        return 150
    left = (a in (1, 3)) != (b in (1, 3))
    right = (a in (2, 3)) != (b in (2, 3))
    return 120 if left == right else 80


@game(P1, P2)
@fund("wei", P1=100, P2=100, Pot=0)
def lights():
    players = (P1, P2)
    deposit(players, 100)
    buttons = upto(3)
    moves = sealed((request(P1, "move", buttons), request(P2, "move", buttons)), players)
    amount = share(moves[P1], moves[P2])
    award(P1, amount)
    award(P2, 200 - amount)
    return net("wei")
