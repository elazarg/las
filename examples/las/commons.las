@game(A, B)
def commons():
    left = 2
    mine = 0
    for p in (A, B, A):
        taken = choose(p, "take", upto(left))
        left = left - taken
        if p == A:
            mine = mine + taken
        show((A, B), "take", (p, taken))
    return payoff(A=mine, B=2 - left - mine)
