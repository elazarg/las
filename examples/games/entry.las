# A threat can deter entry even if carrying it out would be costly.
game entry(Entrant, Incumbent):
    enter = choose(Entrant, "enter", (True, False), to=Incumbent)
    if not enter:
        return payoff(Entrant=0, Incumbent=2)
    fight = choose(Incumbent, "fight", (True, False))
    if fight:
        return payoff(Entrant=-1, Incumbent=-1)
    return payoff(Entrant=1, Incumbent=1)


strategy threat(player, prompt, menu, view):
    return player == "Incumbent"


strategy enter(player, prompt, menu, view):
    return prompt == "enter"
