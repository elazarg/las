# Win by two points. A tied score can keep the match going indefinitely.
sides = ("Left", "Right")


game rally(Server, Receiver):
    lead = 0
    while -2 < lead < 2:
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
