from bidding import sealed_bids, reserve, highest
from trade import exchange

@game(A, B, Seller)
@fund("Coin", A=2, B=2)
@fund("Lot", Seller=1)
def reserve_sale():
    bids, price = simultaneous(sealed_bids(A, B, Seller),
                               reserve(Seller, (A, B)))
    if price == None:
        cancel(bids)
        return payoff(A=0, B=0, Seller=0)

    opened = open_in(bids, (A, B))
    winner, payment = highest(A, B, opened, price)
    if winner != None:
        exchange(Seller, winner, payment)
    return payoff(A=3 - payment if winner == A else 0,
                  B=3 - payment if winner == B else 0,
                  Seller=payment)
