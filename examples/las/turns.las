# Each offer is public. The first player to take one ends the procedure.
def first_take(offers, audience, fallback):
    for player, prize in offers:
        show(audience, "offer", (player, prize))
        action = choose(player, "move", ("Take", "Pass"))
        show(audience, "move", (player, action))
        if action == "Take":
            return prize
    return fallback
