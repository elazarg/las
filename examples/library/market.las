# A claim is a decision. Only the seller knows the quality.
grades = ("Low", "High")


def sale(seller, buyer, lying_cost):
    quality = draw("quality", grades, to=seller)
    claim = choose(seller, "claim", grades, knows=quality, to=buyer)
    order = choose(buyer, "order", ("Pass", "Buy"),
                   knows=claim, possible=(quality, grades))
    price = 0
    if order == "Buy":
        price = 1
        pay("Coin", buyer, seller, price)
        pay("Book", seller, buyer, 1)
    penalty = lying_cost if quality != claim else 0
    return payoff(Seller=price - penalty, Buyer=price if quality == "High" else -price)


@game(Seller, Buyer)
@fund("Coin", Buyer=1)
@fund("Book", Seller=1)
def market():
    return sale(Seller, Buyer, 1)


@game(Seller, Buyer)
@fund("Coin", Buyer=1)
@fund("Book", Seller=1)
def cheap_talk():
    return sale(Seller, Buyer, 0)


@strategy
def trust(player, prompt, menu, view):
    if prompt == "claim":
        return last(view, "quality")
    return "Buy" if last(view, "claim") == "High" else "Pass"
