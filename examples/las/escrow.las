from choices import optional
from stakes import deposit, award

def distribute(fund, ship, decision):
    if fund == None:
        return 0, 150, 150
    if ship == None:
        return 150, 0, 150
    if decision == None:
        return 150, 150, 0
    if not fund:
        return 100, 100, 100
    if ship:
        return (95, 200, 5) if decision == 1 else (200, 85, 15)
    return (85, 200, 15) if decision == 1 else (195, 100, 5)


@game(Buyer, Seller, Escrow)
@fund("wei", Buyer=100, Seller=100, Escrow=100, Pot=0)
def escrow():
    deposit((Buyer, Seller, Escrow), 100)
    fund = optional(Buyer, "fund", (True, False))
    show((Seller, Escrow), "fund", fund)
    ship = optional(Seller, "ship", (True, False))
    show(Escrow, "ship", ship)
    decision = optional(Escrow, "release", (0, 1))
    buyer, seller, agent = distribute(fund, ship, decision)
    award(Buyer, buyer)
    award(Seller, seller)
    award(Escrow, agent)
    return net("wei")
