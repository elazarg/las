from signals import predict

def stage(left, right, state):
    a, b = simultaneous(predict(left, state), predict(right, state))
    x, u = a
    y, v = b
    if x == y:
        successor = not state
    else:
        successor = draw("transition", (False, True))
    show((left, right), "record", (state, x, y, successor))
    return successor, u, v


# The public starting state is fixed by the caller.
def play_steps(left, right, initial, steps):
    state = initial
    total_left = 0
    total_right = 0
    for step in steps:
        state, x, y = stage(left, right, state)
        total_left = total_left + x
        total_right = total_right + y
    return total_left, total_right


@game(Left, Right)
def stochastic():
    a, b = play_steps(Left, Right, False, (1, 2, 3))
    return payoff(Left=a, Right=b)
