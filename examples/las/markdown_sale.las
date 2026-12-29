from turns import first_take
from trade import exchange

@game(A, B, Seller)
@fund("Coin", A=3, B=3)
@fund("Lot", Seller=1)
def markdown_sale():
    offers = ((A, (A, 3)), (B, (B, 2)), (A, (A, 1)))
    buyer, price = first_take(offers, (A, B, Seller), (None, 0))
    if buyer != None:
        exchange(Seller, buyer, price)
    return payoff(A=3 - price if buyer == A else 0,
                  B=3 - price if buyer == B else 0, Seller=price)
