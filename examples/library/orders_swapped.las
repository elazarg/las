# Deliberately wrong. The rival receives the valuation.
def order(bidder, observer, label):
    value = draw(label, (1, 3))
    show(observer, "value", value)
    amount = choose(bidder, "bid", upto(3))
    show(observer, "bid", (bidder, amount))
    return value, amount


def match(first, second):
    return simultaneous(order(first, second, "valueA"), order(second, first, "valueB"))
