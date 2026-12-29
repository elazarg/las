from ballots import sealed
from stakes import deposit, award

@game(V1, V2, V3)
@fund("wei", V1=100, V2=100, V3=100, Pot=0)
def election():
    voters = (V1, V2, V3)
    deposit(voters, 100)
    bits = (True, False)
    votes = sealed((request(V1, "b", bits), request(V2, "b", bits),
                    request(V3, "b", bits)), voters)
    a, b, c = votes[V1], votes[V2], votes[V3]
    if None in (a, b, c):
        award(V1, 50)
        award(V2, 50)
        award(V3, 200)
    else:
        odd = (a != b) != c
        award(V2 if odd else V1, 150)
        award(V3, 150)
    return net("wei")
