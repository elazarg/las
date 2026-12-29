from ballots import unanimous
from trade import exchange

@game(Seller, Buyer, Broker)
@fund("Coin", Buyer=1)
@fund("Lot", Seller=1)
def offer():
    agreed = unanimous(Seller, Buyer, "use a broker")
    show(Broker, "appointed", agreed)
    right = grant(request(Buyer, "accept", (True, False)))
    if agreed:
        right = delegate(right, Broker)
    accepted = exercise(right)
    if accepted:
        exchange(Seller, Buyer, 1)
    return payoff(Seller=1 if accepted else 0, Buyer=1 if accepted else 0, Broker=0)
