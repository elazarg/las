from orders import match, order
from trade import exchange

def settle(a, b, seller, left, right):
    va, x = left
    vb, y = right
    if x >= y:
        exchange(seller, a, x)
        return va - x, 0, x
    exchange(seller, b, y)
    return 0, vb - y, y


@game(A, B, Seller)
@fund("Coin", A=3, B=3)
@fund("Lot", Seller=1)
def open_bids():
    left, right = match(A, B)
    a, b, price = settle(A, B, Seller, left, right)
    return payoff(A=a, B=b, Seller=price)


@game(A, B, Seller)
@fund("Coin", A=3, B=3)
@fund("Lot", Seller=1)
def sequential():
    left = order(A, B, "valueA")
    right = order(B, A, "valueB")
    a, b, price = settle(A, B, Seller, left, right)
    return payoff(A=a, B=b, Seller=price)
