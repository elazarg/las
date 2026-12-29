from las.resources import at_most, review


def check(game):
    return review(game, limits={"rounds": at_most(2)}, classify=lambda r: r[0],
                  facts={"bribe": lambda o: o.result[0]}, knows={"bribe": game.players})
