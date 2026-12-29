from las.resources import at_most, review


def check(game):
    return review(game, limits={"rounds": at_most(3)}, classify=lambda r: r,
                  facts={"openings": lambda o: o.result}, knows={"openings": game.players})
