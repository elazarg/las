# Control versions use an explicit round and no imported branches.
@game(First, Second)
def mail():
    world = draw("delivery", ("Neither", "First", "Both"))
    show(First, "mail", "Quiet" if world == "Neither" else "Message")
    show(Second, "mail", "Message" if world == "Both" else "Quiet")
    x, y = collect(request(First, "act", ("Stay", "Go")),
                   request(Second, "act", ("Stay", "Go")))
    if world != "Neither" and x == "Go" and y == "Go":
        return payoff(First=1, Second=1)
    return payoff(First=-2 if x == "Go" else 0, Second=-2 if y == "Go" else 0)


def pair(a, b):
    return collect(request(a, "bit", (False, True)), request(b, "bit", (False, True)))


@game(Left, Right)
def two_bits():
    x, y = pair(Left, Right)
    return payoff(Left=0, Right=0)


@game(Left, Right)
def agreement():
    x, y = pair(Left, Right)
    return payoff(Left=1 if x == y else 0, Right=1 if x != y else 0)


def play_steps(a, b, initial, steps):
    current = initial
    u = 0
    v = 0
    for i in steps:
        x, y = pair(a, b)
        if x == current:
            u = u + 1
        if y == current:
            v = v + 1
        previous = current
        if x != y:
            current = draw("transition", (False, True))
        else:
            current = not previous
        show((a, b), "record", (previous, x, y, current))
    return u, v


@game(Left, Right)
def stochastic():
    a, b = play_steps(Left, Right, False, (1, 2, 3))
    return payoff(Left=a, Right=b)
