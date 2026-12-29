from swaps import offer

# Both owners value their own item at 1 and the other's at 3.
def surplus(sold, bought):
    proceeds = sold - 1 if sold > 0 else 0
    savings = 3 - bought if bought > 0 else 0
    return proceeds + savings


@game(Ada, Bo)
@fund("Coin", Ada=2, Bo=2)
@fund("Book", Ada=1)
@fund("Lamp", Bo=1)
def barter():
    book, lamp = lockstep(offer(Ada, Bo, "Book"),
                          offer(Bo, Ada, "Lamp"))
    a = surplus(book, lamp)
    b = surplus(lamp, book)
    return payoff(Ada=a, Bo=b)


@game(Ada, Bo)
@fund("Coin", Ada=2, Bo=2)
@fund("Book", Ada=1)
@fund("Lamp", Bo=1)
def in_order():
    book = offer(Ada, Bo, "Book")
    lamp = offer(Bo, Ada, "Lamp")
    a = surplus(book, lamp)
    b = surplus(lamp, book)
    return payoff(Ada=a, Bo=b)
