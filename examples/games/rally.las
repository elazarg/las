# Win by two points. A tied score can keep the match going indefinitely.
sides = ("Left", "Right")
param margin = 2


game rally(Server, Receiver):
    assert margin > 0, "a winning margin must be positive"
    lead = 0
    while -margin < lead < margin:
        simultaneous:
            serve = choose(Server, "serve", sides)
            cover = choose(Receiver, "cover", sides)

        point = Receiver if serve == cover else Server
        lead = lead + (1 if point == Server else -1)
        reward(point, "points", 1)
        show((Server, Receiver), "rally", (serve, cover, lead))

    return payoff(Server=lead, Receiver=-lead)


strategy straight(player, prompt, menu, view):
    return "Left"
