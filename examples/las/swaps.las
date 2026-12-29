# Seller may retain their item. Only a live offer asks the buyer to respond.
def offer(seller, buyer, item):
    price = choose(seller, "price", (0, 1, 2))
    show(buyer, "offer", (item, price))
    if price == 0:
        return 0

    buy = choose(buyer, "buy", (True, False))
    show(seller, "accepted", (item, buy))
    if buy:
        pay("Coin", buyer, seller, price)
        pay(item, seller, buyer, 1)
        return price
    return 0
