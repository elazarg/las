# A three-rank game. Each player antes one chip and may risk one more.
ranks = (1, 2, 3)


def others(rank):
    return [r for r in ranks if r != rank]


def wager(p, other, hand, rival):
    return choose(p, "wager", ("Check", "Bet"), to=other,
                  knows=hand, possible=(rival, others(hand)))


def respond(p, other, hand, rival):
    return choose(p, "respond", ("Fold", "Call"), to=other,
                  knows=hand, possible=(rival, others(hand)))


def showdown(a, b, x, y, pot):
    show((a, b), "cards", (x, y))
    pay("Chip", "Pot", a if x > y else b, pot)
    return net("Chip")


@game(First, Second)
@fund("Chip", First=2, Second=2, Pot=0)
def three_cards():
    for p in (First, Second):
        pay("Chip", p, "Pot", 1)
    x = draw("card", ranks, to=First)
    y = draw("card", others(x), to=Second)
    for p, other, own, rival in ((First, Second, x, y), (Second, First, y, x)):
        move = wager(p, other, own, rival)
        if move == "Bet":
            pay("Chip", p, "Pot", 1)
            reply = respond(other, p, rival, own)
            if reply == "Fold":
                pay("Chip", "Pot", p, 3)
                return net("Chip")
            pay("Chip", other, "Pot", 1)
            return showdown(First, Second, x, y, 4)
    return showdown(First, Second, x, y, 2)


@strategy
def bluff(player, prompt, menu, view):
    rank = last(view, "card")
    if prompt == "wager":
        if rank == 1:
            return mix(menu, (2, 1))
        return "Bet" if rank == 3 else "Check"
    if rank == 2:
        return mix(menu, (1, 2) if player == "First" else (2, 1))
    return "Call" if rank == 3 else "Fold"
