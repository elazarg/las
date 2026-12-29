from recruit import lottery, queue, invite_one

# The task takes a person, not a fixed role named Worker.
def maintain(worker, bond, known_cost):
    pay("Coin", worker, "Escrow", bond)
    cost = known_cost
    if cost == None:
        cost = draw("cost", (0, 11))
        show(worker, "cost", cost)
    action = choose(worker, "service", ("Complete", "Abandon"))
    if action == "Abandon":
        pay("Coin", "Escrow", "Sink", bond)
        return -bond, 0
    pay("Coin", "Escrow", worker, bond)
    return 6 - cost, 6


def neighborhood(a, b, rule, bond):
    people = (a, b)
    terms = ("maintenance", bond)
    cost_a = None
    cost_b = None
    if rule == "informed":
        cost_a = draw("cost A", (0, 11))
        cost_b = draw("cost B", (0, 11))
        show(a, "cost", cost_a)
        show(b, "cost", cost_b)
    if rule == "queue":
        worker = queue(people, terms)
    else:
        if rule == "one":
            worker = invite_one(people, terms)
        else:
            worker = lottery(people, terms)
    show(people, "appointed", worker)
    if worker == None:
        return 0, 0
    own, other = maintain(worker, bond, cost_a if worker == a else cost_b)
    if worker == a:
        return own, other
    return other, own


@game(Ada, Bo)
@fund("Coin", Ada=6, Bo=6, Escrow=0, Sink=0)
def lottery1():
    a, b = neighborhood(Ada, Bo, "lottery", 1)
    return payoff(Ada=a, Bo=b)


@game(Ada, Bo)
@fund("Coin", Ada=6, Bo=6, Escrow=0, Sink=0)
def lottery6():
    a, b = neighborhood(Ada, Bo, "lottery", 6)
    return payoff(Ada=a, Bo=b)


@game(Ada, Bo)
@fund("Coin", Ada=6, Bo=6, Escrow=0, Sink=0)
def queue1():
    a, b = neighborhood(Ada, Bo, "queue", 1)
    return payoff(Ada=a, Bo=b)


@game(Ada, Bo)
@fund("Coin", Ada=6, Bo=6, Escrow=0, Sink=0)
def queue6():
    a, b = neighborhood(Ada, Bo, "queue", 6)
    return payoff(Ada=a, Bo=b)


@game(Ada, Bo)
@fund("Coin", Ada=6, Bo=6, Escrow=0, Sink=0)
def one1():
    a, b = neighborhood(Ada, Bo, "one", 1)
    return payoff(Ada=a, Bo=b)


@game(Ada, Bo)
@fund("Coin", Ada=6, Bo=6, Escrow=0, Sink=0)
def one6():
    a, b = neighborhood(Ada, Bo, "one", 6)
    return payoff(Ada=a, Bo=b)


@game(Ada, Bo)
@fund("Coin", Ada=6, Bo=6, Escrow=0, Sink=0)
def informed6():
    a, b = neighborhood(Ada, Bo, "informed", 6)
    return payoff(Ada=a, Bo=b)
