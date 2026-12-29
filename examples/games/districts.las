# Divide a budget among three districts. Each district awards one point.
budget = 100


def spends_exactly(plan, amount):
    return sum(plan) == amount


def points(x, y):
    return 1 if x > y else 0 if x < y else 1 / 2


game districts(Red, Blue):
    plans = where(vector(3, upto(budget)), spends_exactly, budget)
    simultaneous:
        red = choose(Red, "allocate", plans)
        blue = choose(Blue, "allocate", plans)
    show((Red, Blue), "plans", (red, blue))
    score = sum([points(red[i], blue[i]) for i in range(3)])
    return payoff(Red=score, Blue=3 - score)


strategy concentrate(player, prompt, menu, view):
    return mix(((50, 50, 0), (50, 0, 50), (0, 50, 50)))
