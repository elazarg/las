bits = (0, 1)


def awards(e, o):
    return payoff(Even=126, Odd=74) if e == o else payoff(Even=74, Odd=126)


game odds(Even, Odd):
    simultaneous:
        e = choose(Even, "bit", bits)
        o = choose(Odd, "bit", bits)
    return awards(e, o)


game hidden(Even, Odd):
    e = choose(Even, "bit", bits)
    o = choose(Odd, "bit", bits, possible=(e, bits))
    return awards(e, o)


game posted(Even, Odd):
    e = choose(Even, "bit", bits, to=Odd)
    o = choose(Odd, "bit", bits, knows=e)
    return awards(e, o)


strategy react(player, prompt, menu, view):
    if player == "Odd":
        return 1 - last(view, "bit")
    return mix(menu)
