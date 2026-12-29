from turns import first_take
from stakes import deposit, award

@game(Alice, Bob)
@fund("wei", Alice=100, Bob=100, Pot=0)
def take():
    players = (Alice, Bob)
    deposit(players, 100)
    offers = ((Alice, (110, 90)), (Bob, (80, 120)),
              (Alice, (130, 70)), (Bob, (60, 140)))
    a, b = first_take(offers, players, (100, 100))
    award(Alice, a)
    award(Bob, b)
    return net("wei")
