# Both players move one square or stay. Crossing paths is safe.
param side = 8
param turns = 12
param visible = True


def moves(position):
    x, y = position
    nearby = (position, (x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
    return [cell for cell in nearby if 0 <= cell[0] < side and 0 <= cell[1] < side]


def distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def finish(Tracker, Runner, winner):
    show((Tracker, Runner), "winner", winner)
    if winner == Tracker:
        return payoff(Tracker=1, Runner=-1)
    return payoff(Tracker=-1, Runner=1)


game chase(Tracker, Runner):
    assert side >= 2 and turns >= 1
    tracker = (0, 0)
    square = draw("square", integers(1, side * side - 1))
    runner = (square % side, square // side)
    show(Runner, "start", runner)
    show(Runner, "track", tracker)
    show(Tracker, "distance", distance(tracker, runner))

    for turn in range(turns):
        simultaneous:
            tracker = choose(Tracker, "track", moves(tracker), knows=tracker)
            runner = choose(Runner, "flee", moves(runner), knows=runner)

        if visible:
            show(Runner, "track", tracker)
        else:
            show(Runner, "caught", tracker == runner)
        show(Tracker, "distance", distance(tracker, runner))
        if tracker == runner:
            return finish(Tracker, Runner, Tracker)
    return finish(Tracker, Runner, Runner)


strategy dodge(player, prompt, menu, view):
    if player == "Tracker":
        return mix(menu)
    tracker = last(view, "track")
    best = menu[0]
    for cell in menu:
        if distance(cell, tracker) > distance(best, tracker):
            best = cell
    return best
