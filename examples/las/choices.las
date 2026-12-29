# A refusal is distinct from zero, False, and any ordinary action.
def optional(player, label, menu):
    reply = choose(player, label, options(menu))
    return answer(reply)
