from sale import auction as sell


def utility(a, result, extra):
    total = result.price + extra
    bonus = 2 if extra > 0 else 0
    return payoff(A=result.first + bonus - total if result.winner == a else 0,
                  B=0 if result.winner == a else result.second + bonus - total,
                  Seller=total)


@game(A, B, Seller)
@fund("Coin", A=2, B=2)
@fund("Lot", Seller=1)
def auction():
    result = sell(A, B, Seller)
    return utility(A, result, 0)


@game(A, B, Seller)
@fund("Coin", A=2, B=2)
@fund("Lot", Seller=1)
def upgrade():
    result = sell(A, B, Seller)
    remaining = 2 - result.price
    extra = choose(result.winner, "upgrade", upto(remaining), knows=remaining)
    pay("Coin", result.winner, Seller, extra)
    return utility(A, result, extra)


@strategy
def truthful(player, prompt, menu, view):
    if prompt == "bid":
        return last(view, "value")
    return 1 if 1 in menu else 0
