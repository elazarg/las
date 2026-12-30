# Two independent values and two bids, each from a trillion and one amounts.
param cap = 1_000_000_000_000
amounts = upto(cap)


game auction(A, B, Seller):
    fund("Coin", A=cap, B=cap)
    fund("Lot", Seller=1)
    a = draw("value", amounts, to=A)
    b = draw("value", amounts, to=B)
    simultaneous:
        x = choose(A, "bid", amounts, knows=a)
        y = choose(B, "bid", amounts, knows=b)

    winner = A if x >= y else B
    price = min((x, y))
    pay("Coin", winner, Seller, price)
    pay("Lot", Seller, winner, 1)
    show((A, B, Seller), "sold", (winner, price))
    winner_value = a if winner == A else b
    report("loss", max((a, b)) - winner_value)
    return payoff(A=a - price if winner == A else 0,
                  B=b - price if winner == B else 0,
                  Seller=price)


strategy truthful(player, prompt, menu, view):
    return last(view, "value")


strategy bid_zero(player, prompt, menu, view):
    return 0
