# A funded second-price auction. The first bidder wins ties.
values = (1, 2)


def bid(player, own, other):
    return choose(player, "bid", upto(2), knows=own, possible=(other, values))


def auction(a, b, seller):
    x = draw("value", values, to=a)
    y = draw("value", values, to=b)
    left, right = simultaneous(bid(a, x, y), bid(b, y, x))
    winner = a if left >= right else b
    price = min((left, right))
    pay("Coin", winner, seller, price)
    pay("Lot", seller, winner, 1)
    show((a, b, seller), "sold", (winner, price))
    return record(winner=winner, price=price, first=x, second=y)
