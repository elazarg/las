from choices import optional
from stakes import deposit, award

@game(Owner, Querier)
@fund("wei", Owner=100, Querier=100, Pot=0)
def privacy():
    deposit((Owner, Querier), 100)
    bits = (True, False)
    query = optional(Querier, "query", bits)
    show(Owner, "query", query)
    noise = optional(Owner, "noise", () if query == False else bits)
    if query == None:
        share = 0
    else:
        share = 200 if noise == None else (110 if noise else 150)
    award(Querier, share)
    award(Owner, 200 - share)
    return net("wei")
