# Ana submits two bits together. She wins if both differ from Bob's guess.
bits = (0, 1)
pairs_menu = [(n // 2, n % 2) for n in range(4)]


@game(Ana, Bob)
def pairs():
    pair, guess = collect(request(Ana, "pair", pairs_menu), request(Bob, "guess", bits))
    won = 1 if guess not in pair else 0
    return payoff(Ana=won, Bob=1 - won)


@strategy
def paired(player, prompt, menu, view):
    if player == "Ana":
        return mix([(x, x) for x in bits])
    return mix(menu)
