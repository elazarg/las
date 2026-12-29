bits = (0, 1)


def prize(bit):
    return payoff(Player=1 - bit)


game control(Player):
    bit = draw("bit", bits, to=Player)
    return prize(bit)


game discretion(Player):
    bit = choose(Player, "bit", bits)
    return prize(bit)
