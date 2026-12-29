from trade import private_value, second_price, exchange

@game(A, B, Seller)
@fund("Coin", A=2, B=2)
@fund("Lot", Seller=1)
def auction():
    va = private_value(A, "valueA")
    vb = private_value(B, "valueB")
    winner, price = second_price(A, B, upto(2))
    exchange(Seller, winner, price)
    show((A, B, Seller), "sold", (winner, price))
    return payoff(A=va - price if winner == A else 0,
                  B=vb - price if winner == B else 0,
                  Seller=price)
