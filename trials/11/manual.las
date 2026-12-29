# Control for the crossing offers. Ask only buyers who have a live offer.
@game(Ada, Bo)
@fund("Coin", Ada=2, Bo=2)
@fund("Book", Ada=1)
@fund("Lamp", Bo=1)
def manual():
    prices = (0, 1, 2)
    x, y = collect(request(Ada, "price", prices), request(Bo, "price", prices))
    show(Bo, "offer", ("Book", x))
    show(Ada, "offer", ("Lamp", y))
    buy_book = False
    buy_lamp = False
    options_buy = (True, False)
    if x > 0 and y > 0:
        buy_book, buy_lamp = collect(request(Bo, "buy", options_buy),
                                     request(Ada, "buy", options_buy))
    else:
        if x > 0:
            buy_book = choose(Bo, "buy", options_buy)
        if y > 0:
            buy_lamp = choose(Ada, "buy", options_buy)
    if x > 0:
        show(Ada, "accepted", ("Book", buy_book))
    if buy_book:
        pay("Coin", Bo, Ada, x)
        pay("Book", Ada, Bo, 1)
    if y > 0:
        show(Bo, "accepted", ("Lamp", buy_lamp))
    if buy_lamp:
        pay("Coin", Ada, Bo, y)
        pay("Lamp", Bo, Ada, 1)
    a = (x - 1 if buy_book else 0) + (3 - y if buy_lamp else 0)
    b = (y - 1 if buy_lamp else 0) + (3 - x if buy_book else 0)
    return payoff(Ada=a, Bo=b)
