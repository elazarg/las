# Each contribution costs one. Everyone shares the proceeds equally.
param size = 4
param multiplier = 2
members = roles("P", size)


game commons(*members):
    gifts = collect([request(p, "give", (0, 1)) for p in members])
    show(members, "total", sum(gifts))
    share = multiplier * sum(gifts) / size
    return payoff(members, [share - gift for gift in gifts])


strategy contribute(player, prompt, menu, view):
    return 1


strategy keep(player, prompt, menu, view):
    return 0
