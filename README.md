# LAS · A language for games

Write the rules from the referee's point of view. Say who chooses, what
chance decides, who learns each fact and how play is scored. You can play
a role, simulate a match or hand a position to an analyzer. No solver
needs to finish before a game can start.

[Language guide](docs/las.md) · [Games](examples/games) ·
[Library](examples/library) · [Design](docs/design.md) · [Experiments](EXPERIMENTS.md)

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
Only the standard library is needed.

~~~sh
python3 -m las.cli play examples/games/odds.las --player Odd --game posted --seed 7
python3 -m las.cli analyze examples/games/odds.las
python3 -m las.cli analyze examples/games/odds.las --game posted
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
python3 -m las.cli describe examples/games/auction.las --json
python3 -m las.cli simulate examples/games/auction.las --strategy truthful --seed 7 --trace
python3 -m las.cli simulate examples/games/rally.las --seed 2 --runs 3 --steps 6
~~~

- `describe` lists roles, funding and rule sites without starting play.
- `play` and `simulate` follow one history at a time. `--trace` is a private
  referee log. A stopped simulation counts as unfinished and gets no score.
- `check` asks for an exhaustive audit. `play --checked` requests it before
  play. `law` and `analyze` ask exact questions. Hitting a search budget
  returns **inconclusive**, exit code 3. A rule violation returns code 2.

See the [referee API](docs/las.md#python-interface) for branching, resuming
and writing a custom tool.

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
python3 -m las.cli evaluate examples/games/divide.las --strategy bargain --deviation Proposer=halve
python3 -m las.cli evaluate examples/games/odds.las --game posted --deviation Odd=react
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

[More on legal moves and strategies](docs/las.md#describe-the-legal-moves) ·
[Worked arguments](docs/arguments.md)

## When is it worth telling the truth?

A seller sees the quality of a book. The buyer sees the seller's claim.
The seller may lie. This is an entire game, including a proposed strategy.
Save it as `book.las`.

~~~text
grades = ("Low", "High")

game book(Seller, Buyer):
    fund("Coin", Buyer=1)
    fund("Book", Seller=1)
    quality = draw("quality", grades, to=Seller)
    claim = choose(Seller, "claim", grades, to=Buyer)
    order = choose(Buyer, "order", ("Pass", "Buy"),
                   knows=claim, possible=(quality, grades))
    price = 0
    if order == "Buy":
        price = 1
        pay("Coin", Buyer, Seller, price)
        pay("Book", Seller, Buyer, 1)
    penalty = 1 if quality != claim else 0
    return payoff(Seller=price - penalty, Buyer=price if quality == "High" else -price)

strategy trust(player, prompt, menu, view):
    if prompt == "claim":
        return last(view, "quality")
    return "Buy" if last(view, "claim") == "High" else "Pass"
~~~

The buyer must know the claim when ordering. Both qualities must still
be possible under the rules. LAS checks these two promises across every
legal play, including lies. Neither check sends the buyer a message.

Try the [included version](examples/library/market.las), which lets you
change the lying cost without editing the rules.

~~~sh
python3 -m las.cli play examples/library/market.las --player Buyer --strategy trust --seed 7
python3 -m las.cli analyze examples/library/market.las --strategy trust
python3 -m las.cli law examples/library/market.las --strategy trust --player Buyer
python3 -m las.cli analyze examples/library/market.las --strategy trust --game cheap_talk
~~~

With a lying cost of one, both players earn **½** in expectation and
neither can improve alone. At zero cost, the seller can gain **½** by
always claiming high quality. The legal moves and observations stayed the same.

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
python3 -m las.cli check examples/library/auction.las --game upgrade
python3 -m las.cli resources examples/library/auction.las --game upgrade
python3 -m las.cli analyze examples/library/auction.las --strategy truthful --at bid
python3 -m las.cli analyze examples/library/auction.las --game upgrade --strategy truthful --at bid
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
python3 -m las.cli relink examples/las/open_bids.las examples/las/orders.las examples/library/orders_split.las
python3 -m las.cli relink examples/las/open_bids.las examples/las/orders.las examples/library/orders_swapped.las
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
python3 -m las.cli views examples/library/three_cards.las --player First
python3 -m las.cli analyze examples/library/three_cards.las --strategy bluff
python3 -m las.cli check examples/library/board.las --outcomes
python3 -m las.cli play examples/library/board.las --player X --seed 7
python3 -m las.cli rounds examples/library/pledges.las
python3 -m las.cli efg examples/library/channel.las > channel.efg
~~~

## Scope and verification

LAS uses a trusted referee, fixed roles, exact arithmetic and perfect
recall. Move spaces can be open. Built-in chance laws have finite support. Players observe their own answers and explicit
disclosures. Physical timing and network behavior are outside the model.
A completed audit covers every legal path. It can reuse positions in fully
public games such as tic-tac-toe. Large private games can be expensive. The exhaustive
analyzer needs finite listings. Uniform play needs a finite menu with
a uniform sampler. Supply a strategy for an open move space. Finding an equilibrium from scratch is a separate problem.

~~~sh
python3 -m unittest discover
python3 -m trials.12.compatibility
python3 -m trials.12.trees
python3 -m trials.12.signals
python3 -m trials.13.replay
~~~

[Trial 13](trials/13/README.md) checks single histories against the exact
audit. [Trial 12](trials/12/README.md) covers the earlier finite examples. Optional [Lean proofs](research/contracts) cover the arithmetic
of funding and the strategy argument for finite tables. The parser,
interpreter and translation to those tables are tested Python code.
