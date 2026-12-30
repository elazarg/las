# LAS · A language for games

Write the rules from the referee's point of view. Say who chooses, what
chance decides, who learns each fact and how play is scored. You can play
a role, simulate a match or hand a position to an analyzer. No solver
needs to finish before a game can start.

[Start here](docs/las.md) · [Try a rule change](trials/14) ·
[Five arguments](docs/arguments.md) · [LaTeX figures](research/paper) ·
[Games](examples/games) · [Library](examples/library) ·
[Design](docs/design.md) · [Experiments](EXPERIMENTS.md)

## What did Odd learn?

In [Odds and Evens](examples/games/odds.las) a match pays Even 126 and
Odd 74. A mismatch reverses the awards. Here are two ways to collect the bits.

~~~text
bits = (0, 1)

def awards(e, o):
    return payoff(Even=126, Odd=74) if e == o else payoff(Even=74, Odd=126)

game odds(Even, Odd):
    simultaneous:
        e = choose(Even, "bit", bits)
        o = choose(Odd, "bit", bits)
    return awards(e, o)

game posted(Even, Odd):
    e = choose(Even, "bit", bits, to=Odd)
    o = choose(Odd, "bit", bits, knows=e)
    return awards(e, o)
~~~

The first block collects both decisions before releasing either answer.
In the second game `to=Odd` delivers the bit. The annotation `knows=e`
asks the checker to verify what Odd knows. It sends no information.

From the repo root, run these commands with Python 3.10 or newer.
Only the standard library is needed. On systems without an executable
script launcher, use `python3 -m las.cli` in place of `./bin/las`.

~~~sh
./bin/las play examples/games/odds.las --player Odd --game posted --seed 7
./bin/las analyze examples/games/odds.las
./bin/las analyze examples/games/odds.las --game posted
~~~

| Rules | Average payoffs under uniform play | Odd's best reply against uniform Even | Gain |
|---|---:|---:|---:|
| Simultaneous | 100, 100 | 100 | 0 |
| Posted | 100, 100 | 126 | 26 |

For **every** pair of independent bit biases the same four pairs have
the same probabilities and payoffs in both games if Odd ignores the post.
Only in the second can Odd switch to the rule “choose the opposite bit.”
Try `--game posted --strategy react`. The [control example](examples/games/control.las)
isolates a different change. Replace a fair draw by a decision and a
player gains control even if the proposed policy still flips a fair coin.

## What if the game is too large to solve?

The [auction](examples/games/auction.las) has a trillion and one possible
values per bidder and as many possible bids. The [rally](examples/games/rally.las)
ends when a player leads by two. There is no fixed last round.

~~~sh
./bin/las describe examples/games/auction.las --json
./bin/las simulate examples/games/auction.las --strategy truthful --seed 7 --trace
./bin/las analyze examples/games/auction.las --param cap=2 --strategy truthful
./bin/las simulate examples/games/rally.las --seed 2 --runs 3 --steps 6
~~~

The third command changes the one declared parameter `cap`. The same
rules now describe an auction with three possible values and bids per
player. The checker covers all 81 histories and finds truthful play is a
Nash equilibrium **for this instance**. The default cap remains a trillion.

- `describe` lists roles, funding and rule sites without starting play.
- `play` and `simulate` follow one history at a time. `--trace` is a private
  referee log. A stopped simulation counts as unfinished and gets no score.
- `check` asks for an exhaustive audit. `play --checked` requests it before
  play. `law` and `analyze` ask exact questions. Hitting a search budget
  returns **inconclusive**, exit code 3. A rule violation returns code 2.

Use `simulate --json` to save a private play with its moves, signals,
probabilities, payments and scores. [Branch from a saved play](docs/records.md#return-to-a-decision),
[measure auction efficiency without revealing values](docs/records.md#measure-something-privately)
or use the [referee API](docs/las.md#python-interface).

[Play Chase](docs/chase.md) for a larger example. Two players move on
a grid and receive different information after each turn. Give Runner
sight of Tracker or report only whether Tracker caught them. On a 2×2
board with two turns, both variants have 195 legal histories and the
same capture odds under uniform play. The best payoff Runner can get
against uniform Tracker changes from 1 to 5/9 when sight is removed.

## Who plays the next card?

In [duplicate bridge](docs/bridge.md), four passes can finish a board.
Otherwise the auction determines who will play two hands. A defender
leads, dummy becomes visible, and the winner of each trick leads the
next. The [card rules](examples/bridge/cards.las) distinguish whose
hand supplies the card from who makes the decision.

~~~las
seat = (leader + offset) % 4
hand = hands[seat]
controller = declarer if seat == dummy else seat
~~~

Try [one table](examples/bridge/bridge.las) as North. Enter `1NT` to
declare and play both North and South. In the [team game](examples/bridge/teams.las)
two rooms play the same deal. Either room can finish first.

~~~sh
./bin/las play examples/bridge/bridge.las --player North --strategy practice --seed 7
./bin/las simulate examples/bridge/teams.las --param boards=3 --strategy practice --seed 7 --report swing
~~~

How much is one early look at dummy worth? In a [constructed opening
problem](docs/bridge.md#what-is-an-early-look-worth), East's best expected
take rises from **6½ tricks to 13**. The argument uses the same card rules
and two specific deals. It covers every continuation of those deals.

## What if there is no last turn?

In [Orchard](examples/games/orchard.las) two neighbours choose each year
whether to pick. If both wait, next year's harvest is larger. The game
keeps going. Give one set of rules two objectives.

~~~las
orchard = value(seasons, scores("fruit", discount=patience))
yield_per_year = value(seasons, average("fruit"))
~~~

~~~sh
./bin/las simulate examples/games/orchard.las --game yield_per_year --strategy wait_for_six --steps 20
./bin/las simulate examples/games/orchard.las --game yield_per_year --strategy wait_for_six --policy North=every_year --steps 20
~~~

After four years of waiting for ripe fruit, each has averaged **1½**
per year. If North picks every year against the same South policy,
North averages **2** and South gets **0**. The sample is unfinished.
[The argument for all years](docs/orchard.md) uses a two-state model
and a short inductive bound on every possible North response.

## How much can we establish without solving a game?

In [Divide](examples/games/divide.las) a proposer can offer **any
rational share** of a pie. There is no smallest positive offer.

~~~text
game divide(Proposer, Responder):
    share = choose(Proposer, "offer", rationals(0, 1), to=Responder)
    accept = choose(Responder, "accept", (True, False), knows=share)
    if accept:
        return payoff(Proposer=1 - share, Responder=share)
    return payoff(Proposer=0, Responder=0)
~~~

The proposed strategy offers one third or one half with equal probability.
The responder accepts at least half. Change only the proposer to always
offer half.

~~~sh
./bin/las evaluate examples/games/divide.las --strategy bargain --deviation Proposer=halve
./bin/las evaluate examples/games/odds.las --game posted --deviation Odd=react
~~~

The first command shows an exact gain of **¼**. Three plays suffice, two
under the original profile and one after the change. A single profitable
deviation refutes equilibrium if the supplied policies are legal throughout.
A failed attempt to improve gives no general guarantee. Use `analyze`
to optimize over every alternative on a tractable finite game.

The [districts example](examples/games/districts.las) lets a designer
specify a rule for accepting a move. Each player allocates a budget
among three districts. A strategy can propose a plan, a referee can
check it and another analyzer can use the rule.

~~~text
def spends_exactly(plan, amount):
    return sum(plan) == amount

plans = where(vector(3, upto(100)), spends_exactly, 100)
~~~

[More on legal moves and strategies](docs/las.md#describe-the-legal-moves)

## What can a caller rely on?

Ordinary procedures can ask for decisions and return values. A caller can
also ask two procedures to take their next decisions together.

~~~text
simultaneous:
    left = bid(A, x, y)
    right = bid(B, y, x)
~~~

A [sale library](examples/library/sale.las) delivers private values,
collects simultaneous bids, transfers the lot and announces the price.
[Two clients](examples/library/auction.las) use it. One finishes at the sale.
The other offers the winner an upgrade priced up to their remaining balance.

~~~sh
./bin/las check examples/library/auction.las --game upgrade
./bin/las resources examples/library/auction.las --game upgrade
./bin/las analyze examples/library/auction.las --strategy truthful --at bid
./bin/las analyze examples/library/auction.las --game upgrade --strategy truthful --at bid
~~~

Truthful bidding is an equilibrium in the basic sale. In the second client,
B can gain **¼** by bidding two even with a value of one. A wins ties, so B
used to lose whenever both valued the lot at one. Winning that sale now
allows B to buy a two-point upgrade for one coin. The upgrade also raises
B's minimum funding from one coin to two. Both effects come from the caller.

### Can I replace a library?

In a [first-price sale](examples/las/open_bids.las), try a different way of
drawing private values. Then try [sending each valuation to the rival](examples/library/orders_swapped.las).
The last command is meant to fail.

~~~sh
./bin/las relink examples/las/open_bids.las examples/las/orders.las examples/library/orders_split.las
./bin/las relink examples/las/open_bids.las examples/las/orders.las examples/library/orders_swapped.las
~~~

The first replacement has 256 private histories to the original's 64.
It passes. The second has the same 64 histories of draws and bids and the
same menus at the same local views. It fails. Seeing one's own value
lets A earn **5/8** against uniform bidding. Seeing the rival's value
allows only **1/2**.

`relink` checks the selected client for every behavioral strategy on its
player interfaces. A failure reports a changed request or a joint result
whose probability changed. The [comparison rule](docs/design.md#what-replacement-preserves)
explains exactly what counts, including terminal observations.

## Other games to try

| Question | Source |
|---|---|
| Does moving first confer an advantage if the answer stays private? | [Joint, hidden and posted bits](examples/games/odds.las) |
| How much is seeing the pursuer worth? | [Chase on a grid](examples/games/chase.las) · [Work it out](docs/chase.md) |
| How does group size affect the incentive to contribute? | [A public good](examples/games/commons.las) · [Variable rosters](docs/las.md#vary-the-number-of-players) |
| Can an incredible threat be part of a Nash equilibrium? | [Entry and an unreached decision](examples/games/entry.las) |
| How much does waiting cost? | [The same jobs under two discount rates](examples/games/work.las) |
| When does telling the truth pay? | [A private quality, a public claim and a lying cost](examples/library/market.las) |
| Can the same pair of choices describe coordination and opposition? | [A game form and two scoring rules](examples/library/two_bits.las) |
| How much is switching worth after the host opens door two? | [A strategic host and an automatic host](examples/library/doors.las) |
| What if one player controls two answers? | [One coordinated choice](examples/library/pairs.las) |
| Is a bluff profitable? | [Three private card ranks and a mixed strategy](examples/library/three_cards.las) |
| Can three senders share a noisy channel? | [Weighted chance and a changing roster of requests](examples/library/channel.las) |
| How do I require a pledge before either release? | [A schedule that checks prompt names](examples/library/pledges.las) |
| Who owns the obligation to open a sealed bid? | [A reserve sale with cancellation](examples/las/reserve_sale.las) |
| How can an auction and a market share players? | [Two games with separate accounts](examples/las/fair.las) |
| Does the board game stop at the first win? | [All nine squares, including early exits](examples/library/board.las) |

~~~sh
./bin/las views examples/library/three_cards.las --player First
./bin/las analyze examples/library/three_cards.las --strategy bluff
./bin/las check examples/library/board.las --outcomes
./bin/las play examples/library/board.las --player X --seed 7
./bin/las rounds examples/library/pledges.las
./bin/las efg examples/library/channel.las > channel.efg
~~~

## Scope and verification

LAS uses a trusted referee, a fixed roster per instance, exact arithmetic and perfect
recall. Players observe their own answers and explicit disclosures.
Physical timing and network behavior are outside the model. Use `tick`
to model passing game time.

Move spaces can be open. Built-in chance laws have finite support. Supply
a strategy where uniform play is unavailable. A completed audit covers
every legal path. It can reuse positions in fully public games such as
tic-tac-toe. The exhaustive analyzer needs finite listings. It checks a
proposed profile and finds unilateral best replies. Finding an equilibrium
from scratch is a separate problem.

~~~sh
python3 -m unittest discover
python3 -m trials.12.compatibility
python3 -m trials.12.trees
python3 -m trials.12.signals
python3 -m trials.13.replay
python3 -m trials.13.chase
python3 -m trials.14.check
python3 -m trials.15.check
~~~

[Trial 13](trials/13/README.md) checks single histories against the exact
audit. [Trial 12](trials/12/README.md) covers the earlier finite examples.
Optional [Lean proofs](research/contracts) cover the arithmetic of
funding, the strategy argument for finite tables and the
[deviation criterion](research/contracts/README.md#which-deviations-survive-a-translation)
illustrated by Odds and Evens. Further proofs cover the
[orchard best reply](research/contracts/Orchard.lean) at every finite
horizon and the [opening lead](research/contracts/Bridge.lean) in bridge.
[Trial 15](trials/15) also compares full boards to OpenSpiel. The parser,
interpreter and translation to those tables are tested Python code.
