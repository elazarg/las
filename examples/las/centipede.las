from choices import optional
from stakes import deposit, award

# The exported game keeps a decision for each stage after an earlier refusal.
def turn(player, other, label, eligible):
    move = optional(player, label, (True, False) if eligible else ())
    show(other, label, move)
    return move


def share(a, b, c, d):
    if a == None:
        return 0
    if b == None:
        return 200
    if c == None:
        return 0
    if d == None:
        return 200
    if not a:
        return 110
    if not b:
        return 80
    if not c:
        return 130
    return 100 if d else 60


@game(Alice, Bob)
@fund("wei", Alice=100, Bob=100, Pot=0)
def centipede():
    deposit((Alice, Bob), 100)
    a = turn(Alice, Bob, "m1", True)
    b = turn(Bob, Alice, "m2", a != False)
    c = turn(Alice, Bob, "m3", a != None and (b == None or (a and b)))
    d = turn(Bob, Alice, "m4", b != None and (c == None or (a and b and c)))
    amount = share(a, b, c, d)
    award(Alice, amount)
    award(Bob, 200 - amount)
    return net("wei")
