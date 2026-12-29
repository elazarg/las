# A private draw, a pricing rule, and an exchange can be reused independently.
def private_value(player, label):
    value = draw(label, (1, 2))
    show(player, "value", value)
    return value


def second_price(first, second, bids):
    a, b = collect(request(first, "bid", bids), request(second, "bid", bids))
    if a >= b:
        return first, b
    return second, a


def exchange(seller, buyer, price):
    pay("Coin", buyer, seller, price)
    pay("Lot", seller, buyer, 1)
