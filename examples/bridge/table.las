from cards import play_cards, rank, suit, suits
from auction import auction
from scoring import score


def vulnerability(number):
    i = (number - 1) % 16
    return ("Neither", "NS", "EW", "Both")[(i + i // 4) % 4]


def play_board(players, number, hands):
    dealer = (number - 1) % 4
    vul = vulnerability(number)
    show(players, "board", record(number=number, dealer=players[dealer], vulnerable=vul))
    for seat in range(4):
        show(players[seat], "hand", hands[seat])

    final = auction(players, dealer)
    if final == None:
        show(players, "passed out", True)
        show(players, "NS score", 0)
        return 0

    declarer = final.declarer
    dummy = (declarer + 2) % 4
    show(players, "contract", record(bid=final.bid, factor=final.factor,
                                     declarer=players[declarer], dummy=players[dummy]))
    tricks = play_cards(players, hands, declarer, final.trump)
    show(players, "declarer tricks", tricks)
    side = ("NS", "EW")[declarer % 2]
    points = score(final.level, final.trump, final.factor, vul in (side, "Both"), tricks)
    ns = points if side == "NS" else -points
    show(players, "NS score", ns)
    return ns


# A practice partner. Open with 12+ high card points, pass over any bid.
strategy practice(player, prompt, menu, view):
    if prompt != "call":
        return mix(menu)
    if "1C" not in menu:
        return "Pass"

    hand = last(view, "hand")
    points = sum([max((0, rank(c) - 10)) for c in hand])
    if points < 12:
        return "Pass"
    lengths = [len([c for c in hand if suit(c) == s]) for s in suits]
    if 15 <= points <= 17 and min(lengths) >= 2 and max(lengths) <= 5:
        return "1NT"
    return "1" + suits[index_of(lengths, max(lengths))]
