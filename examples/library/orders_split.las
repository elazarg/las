# A different private draw implementation with the same law for each value.
def order(bidder, observer, label):
    ticket = draw("ticket", range(4))
    value = 1 if ticket < 2 else 3
    show(bidder, "value", value)
    amount = choose(bidder, "bid", upto(3))
    show(observer, "bid", (bidder, amount))
    return value, amount


def match(first, second):
    # Visit the second bidder first inside the round. Preserve the caller's order.
    b, a = simultaneous(order(second, first, "right"), order(first, second, "left"))
    return a, b
