from choices import optional

# The original promised withdrawals are treated as utility scores only.
@game(Seller, Buyer)
def hidden_reserve():
    people = (Seller, Buyer)
    prices = (3, 4, 5, 6, 7)
    pending = commit((request(Seller, "r", prices),), people)
    bid = optional(Buyer, "b", upto(10))
    show(Seller, "bid", bid)
    menu = () if Seller in declined(pending) else (True, False)
    accepted = optional(Seller, "accept", menu)
    if accepted == None:
        opened = open_in(pending, (Seller,), (Seller,))
    else:
        opened = open_in(pending, (Seller,))
    reserve = opened[Seller]
    if reserve == None:
        return payoff(Seller=-100, Buyer=100)
    if bid == None:
        return payoff(Seller=100, Buyer=-100)
    if accepted and bid >= reserve:
        return payoff(Seller=(bid - reserve) * 10, Buyer=(10 - bid) * 10)
    return payoff(Seller=0, Buyer=0)
