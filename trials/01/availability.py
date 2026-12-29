from las.kernel import Request, Round, Show, one
from .pot import funded, menu


players = ("Producer", "Validator", "Users")


def opening(commitment):
    if commitment == "Quit":
        return menu("Quit")
    return menu(commitment.removeprefix("Hidden(").removesuffix(")"), "Quit")


def rules():
    choices = menu("Hidden(true)", "Hidden(false)", "Quit")
    a, b = yield Round((Request("Producer", "commit", choices),
                        Request("Validator", "commit", choices)))
    yield Show(players, "committed", (a != "Quit", b != "Quit"))
    published, = yield one("Producer", "publication", opening(a))
    yield Show(players, "publication", published)
    attested, = yield one("Validator", "attestation", opening(b))
    yield Show(players, "attestation", attested)
    if published == "Quit":
        payouts = (50, 50, 200) if attested == "Quit" else (50, 125, 125)
    elif attested == "Quit":
        payouts = (125, 50, 125)
    elif published == "true":
        payouts = (130, 120, 50) if attested == "true" else (100, 90, 110)
    else:
        payouts = (110, 50, 140) if attested == "true" else (70, 110, 120)
    return (published, attested), payouts


game = funded(players, 100, rules)
