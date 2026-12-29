from trade import exchange

@game(Seller, Buyer)
@fund("Coin", Buyer=1)
@fund("Lot", Seller=1)
def market():
    grades = ("Low", "High")
    quality = draw("quality", grades)
    show(Seller, "quality", quality)
    claim = choose(Seller, "claim", grades)
    show(Buyer, "claim", claim)
    answer = choose(Buyer, "buy", ("Pass", "Buy"))
    price = 0
    if answer == "Buy":
        price = 1
        exchange(Seller, Buyer, price)
    penalty = 1 if quality != claim else 0
    return payoff(Seller=price - penalty,
                  Buyer=price if quality == "High" else -price)
