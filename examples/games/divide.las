# The share offered to Responder can be any rational between zero and one.
game divide(Proposer, Responder):
    share = choose(Proposer, "offer", rationals(0, 1), to=Responder)
    accept = choose(Responder, "accept", (True, False), knows=share)
    if accept:
        return payoff(Proposer=1 - share, Responder=share)
    return payoff(Proposer=0, Responder=0)


strategy bargain(player, prompt, menu, view):
    if player == "Proposer":
        return mix((1 / 3, 1 / 2))
    return last(view, "offer") >= 1 / 2


strategy halve(player, prompt, menu, view):
    return 1 / 2
