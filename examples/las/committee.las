# Deliberately retain the original funding error for the negative test.
from choices import optional
from ballots import sealed
from stakes import deposit, award

def payouts(proposal, first, second):
    if proposal == None:
        return 0, 150, 150
    if first == None and second == None:
        return 100, 100, 100
    if first == None:
        return 125, 50, 125
    if second == None:
        return 125, 125, 50
    if proposal and (first or second):
        return 130, (120 if first else 100), 50
    return 100, 100, 100


@game(Chair, M1, M2)
@fund("wei", Chair=100, M1=100, M2=100, Pot=0)
def committee():
    deposit((Chair, M1, M2), 100)
    bits = (True, False)
    proposal = optional(Chair, "proposal", bits)
    show((M1, M2), "proposal", proposal)
    votes = sealed((request(M1, "vote", bits), request(M2, "vote", bits)), (M1, M2))
    chair, first, second = payouts(proposal, votes[M1], votes[M2])
    award(Chair, chair)
    award(M1, first)
    award(M2, second)
    return net("wei")
