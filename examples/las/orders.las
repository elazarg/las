def order(bidder, observer, label):
    value = draw(label, (1, 3))
    show(bidder, "value", value)
    amount = choose(bidder, "bid", upto(3))
    show(observer, "bid", (bidder, amount))
    return value, amount


def match(first, second):
    left, right = simultaneous(order(first, second, "valueA"),
                               order(second, first, "valueB"))
    return left, right
