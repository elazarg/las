routes = ("East", "West")


game beacon(Scout, Pilot):
    safe = draw("safe", routes, to=Scout)
    simultaneous:
        flag = choose(Scout, "flag", routes, knows=safe, to=Pilot)
        guess = choose(Pilot, "guess", routes)

    report("accurate", flag == safe)
    sail = choose(Pilot, "sail", routes, knows=flag, possible=(safe, routes))
    forecast = 1 if guess == safe else 0
    arrival = 1 if sail == safe else 0
    return payoff(Scout=arrival, Pilot=forecast + arrival)


strategy guide(player, prompt, menu, view):
    if player == "Scout":
        return last(view, "safe")
    return mix(menu)
