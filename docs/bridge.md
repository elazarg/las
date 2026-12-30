# Who plays the next card?

A bridge player bids with one private hand. After the auction, one player
may have to make decisions for two hands. Their partner can win a trick
and lead the next one without making another decision.

[Play one table](../examples/bridge/bridge.las) ·
[Run two rooms](../examples/bridge/teams.las) ·
[Try the opening lead](../examples/bridge/lead.las) ·
[Checks and sources](../trials/15)

## Play North

Run this from the repository root with Python 3.10 or newer.

~~~sh
./bin/las play examples/bridge/bridge.las --player North --strategy practice --seed 7
~~~

1. North deals. Enter `1NT` to promise seven tricks at no trump. The
   practice players pass over a bid. North declares and South is dummy.
2. East leads. Only now do you learn South's hand. At `play dummy` select
   a card from South. At `play` select a card from North. Use a number
   or the exact card name. `TC` means the ten of clubs.
3. Try the first legal card each time. On this seed North–South takes
   seven tricks for **+90**. Change a choice and watch who leads next.

`practice` opens on 12 or more high-card points, uses a simple hand-shape
test for one no trump and otherwise bids a longest suit. It passes after
any bid and plays uniformly among legal cards. This gives a reproducible
opponent for a walkthrough. The game accepts all legal calls.

For a referee's view, run the following commands. The trace contains all
four hands. The first two calls on this deal are passes. South bids `1C`,
North becomes dummy and the declarer makes seven tricks for **+70**.

~~~sh
./bin/las simulate examples/bridge/bridge.las --strategy practice --seed 7 --trace
./bin/las describe examples/bridge/bridge.las --param board=12
~~~

## What the referee has to remember

- **Deal.** [Four draws](../examples/bridge/cards.las) partition 52 cards.
  Each `subsets(13, remaining)` gives every hand one ticket and puts its
  cards in deck order. There are 635,013,559,600 choices for North, then
  fewer for each remaining seat. The last hand is forced. The product
  of the four support sizes is 52! / (13!)⁴. Every deal is equally likely.
- **Auction.** [The bidding loop](../examples/bridge/auction.las) records
  bids, the current multiplier and consecutive passes. A new bid outranks
  the last and cancels any double or redouble. Opponents can double, and
  the bidding side can redouble. Four opening passes score zero. After
  any bid, three consecutive passes end the auction.
- **Contract.** The final bid sets the target and trump suit, if any.
  The first player of the winning partnership to have bid that
  denomination declares. If North bids `1H` and South later wins with
  `2H`, North plays both hands. East, on North's left, leads.
- **Play.** The [trick loop](../examples/bridge/cards.las) moves clockwise
  from the leader. A player must follow suit if able. The highest trump
  wins, or the highest card of the led suit if nobody played a trump.
  After each trick, its winner becomes the leader.
- **Score.** [The table](../examples/bridge/table.las) derives dealer and
  vulnerability from the board number. [The score](../examples/bridge/scoring.las)
  accounts for overtricks, undertricks, doubles, redoubles and bonuses.
  The single-table game gives both North–South players the signed raw
  score and their opponents its negative.

From the viewpoint of the [card rules](../examples/bridge/cards.las),
the distinction between a seat and a decision maker takes one line.

~~~las
controller = declarer if seat == dummy else seat
~~~

The menu comes from `hands[seat]`, and `choose` goes to `players[controller]`.
The card is removed from the seat's hand. The public record names that
seat. The claim `knows=hand` asks an auditor to verify knowledge. Only
`show` actually exposes dummy, after the opening card has been played.

## Two rooms, one deal

[Teams](../examples/bridge/teams.las) calls the same board procedure twice.

~~~las
hands = deal()
lockstep:
    here = play_board(open_room, number, hands)
    there = play_board(closed_room, number, hands)
swing = imps(here - there)
~~~

The deal is immutable. Each call changes its own copy of the hands and
delivers messages only within its room. The next decisions of unfinished
rooms happen together. If one room passes out, the other can play all 52
cards alone. The comparison is disclosed only at the end of the match.

Red sits North–South in the open room and East–West in the closed room.
Subtract the two North–South scores, convert that difference into
international matchpoints (IMPs) **on each board**, then add the IMPs.

~~~sh
./bin/las simulate examples/bridge/teams.las --param boards=3 --strategy practice --seed 7 --report swing
~~~

| Board | Open N/S | Closed N/S | Difference for Red | Red IMPs |
|---|---:|---:|---:|---:|
| 1 | 90 | 110 | −20 | −1 |
| 2 | −80 | −80 | 0 | 0 |
| 3 | 150 | −100 | 250 | +6 |

Red finishes at **+5 IMPs**. For a seat at the second table, run `play`
on the same file with `--player BlueN`.

## What is an early look worth?

The [opening problem](../examples/bridge/lead.las) fixes North as declarer
at no trump. Each side earns one per trick. There are two equally likely
deals. South and West get one row each from the bottom two rows below.

| Seat or hand | Two tricks | Thirteen tricks |
|---|---|---|
| North | ♥2 ♠2 | ♥2–7 ♠2–8 |
| East | ♣2 ♦2 | ♣2–7 ♦2–8 |
| High clubs | ♣A ♠A | ♣8–A ♠9–A |
| High diamonds | ♦A ♥A | ♦9–A ♥8–A |

East can lead a club or a diamond. The hand with the high cards of that
suit must follow and wins. Every card left in that hand outranks every
other player's card of its suit. The winner leads again, so the same hand
wins all the tricks however the rest are played.

The ordinary game reveals dummy after the first card. The variant adds
one message before the lead, `show("East", "peek", south)`. Both games
then call the same `play_cards` as the full board.

~~~sh
./bin/las analyze examples/bridge/lead.las --at "opening lead"
./bin/las analyze examples/bridge/lead.las --game exposed --at "opening lead"
~~~

Each audit finds **16 histories**. Without a peek East has one opening
view. Both leads are worth one trick. With a peek East has two opening
views and can always lead the suit dummy lacks.

Scale up to all 52 cards. Compare playing the first legal card with
changing only East's lead when the extra message is available.

~~~sh
./bin/las evaluate examples/bridge/lead.las --param tricks=13 --strategy first --deviation East=avoid_dummy
./bin/las evaluate examples/bridge/lead.las --param tricks=13 --game exposed --strategy first --deviation East=avoid_dummy
~~~

| When East sees dummy | Always first | Avoid dummy when visible | Gain |
|---|---:|---:|---:|
| After the lead | 6½ | 6½ | 0 |
| Before the lead | 6½ | 13 | 6½ |

`evaluate` visits two histories per policy. The conclusion about **all**
policies follows from the trick argument. Suppose East leads a club with
probability `p` when West holds the high clubs and `q` when West holds
the high diamonds. With `n` tricks the expected return is
`n × (p + 1 − q) / 2`. Without the peek the same view forces `p = q`.
With the peek East can choose `p = 1` and `q = 0` and reach the upper
bound of `n`. This value is specific to the two layouts.

The [Lean argument](../research/contracts/Bridge.lean) formalizes the
induction on tricks and the expected-value bound. [Trial 15](../trials/15)
checks the layouts, observations and sample plays, and explains what
the full-board comparison with OpenSpiel covers.

## Scope

These are legal plays under the [World Bridge Federation laws](https://www.worldbridge.org/regulations/2017-laws-of-duplicate-bridge/).
The model assumes correct dealing and play in turn. It omits claims,
concessions, alerts, explanations of bidding agreements, irregularities
and director rulings. Partnerships share payoffs. Players act on their own
views. The team game uses a fixed seating and compares scores after a
set of boards. Tournament organization is outside this example.
