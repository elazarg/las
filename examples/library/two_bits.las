# One interaction, two different preferences. No observer sees the returned pair.
@form(Left, Right)
def two_bits():
    bits = (False, True)
    return simultaneous(choose(Left, "bit", bits), choose(Right, "bit", bits))


def same_goal(pair):
    a, b = pair
    point = 1 if a == b else 0
    return payoff(Left=point, Right=point)


def opposite_goals(pair):
    a, b = pair
    point = 1 if a == b else -1
    return payoff(Left=point, Right=-point)


coordination = value(two_bits, same_goal)
pennies = value(two_bits, opposite_goals)


@strategy
def heads(player, prompt, menu, view):
    return True
