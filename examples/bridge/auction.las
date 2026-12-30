from cards import suits

strains = suits + ("NT",)
levels = ("1", "2", "3", "4", "5", "6", "7")
bids = [level + strain for level in levels for strain in strains]


def denomination(bid):
    return strains[index_of(bids, bid) % len(strains)]


def legal_calls(seat, history, factor):
    if len(history) == 0:
        return ("Pass",) + bids

    bidder, high = history[len(history) - 1]
    start = index_of(bids, high) + 1
    higher = [bids[i] for i in integers(start, len(bids) - 1)]
    same_side = seat % 2 == bidder % 2
    if factor == 1 and not same_side:
        return ("Pass", "Double") + higher
    if factor == 2 and same_side:
        return ("Pass", "Redouble") + higher
    return ("Pass",) + higher


def contract(history, factor):
    if len(history) == 0:
        return None

    bidder, high = history[len(history) - 1]
    strain = denomination(high)
    # The partnership's first bid in this strain fixes the declarer.
    for seat, bid in history:
        if seat % 2 == bidder % 2 and denomination(bid) == strain:
            return record(bid=high, declarer=seat, trump=strain,
                          level=1 + index_of(levels, high[0]), factor=factor)


def auction(players, dealer):
    seat = dealer
    history = ()
    passes = 0
    factor = 1
    while passes < (4 if len(history) == 0 else 3):
        call = choose(players[seat], "call", legal_calls(seat, history, factor))
        show(players, "called", (players[seat], call))
        if call == "Pass":
            passes = passes + 1
        else:
            passes = 0
            if call == "Double" or call == "Redouble":
                factor = factor * 2
            else:
                history = history + ((seat, call),)
                factor = 1
        seat = (seat + 1) % 4
    return contract(history, factor)
