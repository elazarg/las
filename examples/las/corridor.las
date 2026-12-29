from choices import optional

# The reference retains explicit forced refusals after a participant drops out.
def response(player, audience, name, menu, active):
    if active:
        pending = commit((request(player, name, menu),), audience)
        answers = open_in(pending, (player,))
        return answers[player]
    optional(player, "commit t", ())
    show(audience, "committed", ((player, False),))
    optional(player, "open t", ())
    show(audience, "t", (player, None))
    return None


def robot(player, audience):
    polite = response(player, audience, "courteous", (True, False), True)
    time = response(player, audience, "t", (0, 1, 2), polite != None)
    return polite, time


def points(t, delay):
    if delay and t == 2:
        return 0
    return (9 - t if delay else 10 - t) * 10


def score(a, b):
    polite, x = a
    other, y = b
    if polite == None or other == None:
        return -100 if polite == None else 100
    if x == None or y == None:
        return -100 if x == None else 100
    if x == y and not polite and not other:
        return -50
    return points(x, x == y and polite)


# Scores are utility only. The original payout rule cannot fund these awards.
@game(R1, R2)
def corridor():
    players = (R1, R2)
    a, b = schedule(((left, right), left, right,
                     (left, right), left, right),
                    left=robot(R1, players),
                    right=robot(R2, players))
    first = score(a, b)
    second = score(b, a)
    return payoff(R1=first, R2=second)


@game(R1, R2)
def simultaneous_opening():
    players = (R1, R2)
    a, b = lockstep(robot(R1, players), robot(R2, players))
    first = score(a, b)
    second = score(b, a)
    return payoff(R1=first, R2=second)
