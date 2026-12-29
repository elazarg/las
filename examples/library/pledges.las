# The caller owns the timing. Both pledges precede either release.
def promise(player, audience):
    color = choose(player, "pledge", ("Red", "Blue"))
    release = choose(player, "release", (False, True))
    show(audience, "color", color if release else None)
    return color, release


@game(A, B)
def pledges():
    x, y = schedule(((left.pledge, right.pledge), left.release, right.release),
                    left=promise(A, (A, B)), right=promise(B, (A, B)))
    return payoff(A=1 if x == y else 0, B=1 if x[1] == y[1] else 0)
