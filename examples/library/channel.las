# Each sender can try once in two slots. A lone transmission succeeds 3/4 of the time.
@game(A, B, C)
def channel():
    people = (A, B, C)
    senders = range(len(people))
    ready = [True for i in senders]
    scores = [0 for i in senders]
    for slot in range(2):
        moves = collect([request(people[i], "send", (False, True) if ready[i] else (False,))
                         for i in senders])
        active = [i for i in senders if moves[i]]
        for i in active:
            ready = updated(ready, i, False)
            scores = updated(scores, i, scores[i] - 1)
        delivered = None
        if len(active) == 1:
            success = draw("signal", (False, True), weights=(1, 3))
            if success:
                i = active[0]
                scores = updated(scores, i, scores[i] + 3)
                delivered = people[i]
        show(people, "slot", (moves, delivered))
    return payoff(A=scores[0], B=scores[1], C=scores[2])


@strategy
def patient(player, prompt, menu, view):
    if len(menu) == 1:
        return False
    if len(view) == 0:
        return mix(menu, (2, 1))
    return True
