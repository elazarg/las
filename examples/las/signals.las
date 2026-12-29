# Only the recipient sees the mailbox. The caller supplies the correlated signal.
def respond(player, signal):
    show(player, "mail", signal)
    return choose(player, "act", ("Stay", "Go"))


def bit(player):
    return choose(player, "bit", (False, True))


# Return the move for the transition rule and the points for this player.
def predict(player, state):
    action = bit(player)
    return action, (1 if action == state else 0)
