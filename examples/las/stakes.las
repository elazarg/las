def deposit(players, amount):
    for p in players:
        pay("wei", p, "Pot", amount)


def award(player, amount):
    pay("wei", "Pot", player, amount)
