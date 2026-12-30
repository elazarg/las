# The trees bear two fruit each year, or six after a year without picking.
param patience = 1 / 3


def harvest(pick, rival, fruit):
    if not pick:
        return 0
    return fruit / 2 if rival else fruit


form seasons(North, South):
    ripe = False
    while True:
        simultaneous:
            n = choose(North, "pick", (False, True), knows=ripe)
            s = choose(South, "pick", (False, True), knows=ripe)

        fruit = 6 if ripe else 2
        reward(North, "fruit", harvest(n, s, fruit))
        reward(South, "fruit", harvest(s, n, fruit))
        ripe = not (n or s)
        show((North, South), "ripe", ripe)
        tick()


orchard = value(seasons, scores("fruit", discount=patience))
yield_per_year = value(seasons, average("fruit"))


strategy every_year(player, prompt, menu, view):
    return True


strategy wait_for_six(player, prompt, menu, view):
    return len(view) > 0 and last(view, "ripe")
