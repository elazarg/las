from signals import bit

def pair(left, right):
    return simultaneous(bit(left), bit(right))


# The source has no utility. Supply a neutral observer for the standalone runner.
@game(Left, Right)
def two_bits():
    bits = pair(Left, Right)
    return payoff(Left=0, Right=0)


@game(Left, Right)
def agreement():
    a, b = pair(Left, Right)
    return payoff(Left=1 if a == b else 0, Right=1 if a != b else 0)
