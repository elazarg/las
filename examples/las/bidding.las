from choices import optional

def sealed_bids(a, b, seller):
    amounts = (1, 2)
    bids = (request(a, "bid", amounts), request(b, "bid", amounts))
    return commit(bids, (a, b, seller))


def reserve(seller, bidders):
    price = optional(seller, "reserve", (1, 2))
    show(bidders, "reserve", price)
    return price


def highest(a, b, opened, minimum):
    left = 0 if opened[a] == None else opened[a]
    right = 0 if opened[b] == None else opened[b]
    if left >= minimum and left >= right:
        return a, left
    if right >= minimum:
        return b, right
    return None, 0
