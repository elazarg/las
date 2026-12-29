# The guest has picked door zero. The host must open a different door with no car.
def goats(car):
    return [door for door in (1, 2) if door != car]


def finish(guest, car, opened):
    other = 3 - opened
    move = choose(guest, "decision", ("Stay", "Switch"),
                  knows=opened, possible=(car, (0, other)))
    chosen = 0 if move == "Stay" else other
    won = 1 if car == chosen else 0
    return payoff(Guest=won, Host=1 - won)


@game(Guest, Host)
def doors():
    car = draw("car", range(3), to=Host)
    opened = choose(Host, "open", goats(car), knows=car, to=Guest)
    return finish(Guest, car, opened)


@game(Guest, Host)
def automatic():
    car = draw("car", range(3), to=Host)
    opened = draw("open", goats(car), to=Guest)
    return finish(Guest, car, opened)


@strategy
def switch(player, prompt, menu, view):
    return mix(menu) if player == "Host" else "Switch"


@strategy
def first_door(player, prompt, menu, view):
    return menu[0] if player == "Host" else "Switch"


@strategy
def last_door(player, prompt, menu, view):
    return menu[len(menu) - 1] if player == "Host" else "Switch"
