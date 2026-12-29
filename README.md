# LAS · A language for finite games

Write the rules once. Play a role, check every legal history, or find out
what a player could gain by changing their strategy. LAS runs locally with
Python 3.10 or newer and the standard library.

[Language guide](docs/las.md) · [Worked examples](examples/library) ·
[Design and evidence](docs/design.md) · [Earlier experiments](EXPERIMENTS.md)

## When is it worth telling the truth?

A seller sees the quality of a book. The buyer sees the seller's claim.
The seller may lie. This is an entire game, including a proposed strategy.
Save it as `book.las`.

~~~python
grades = ("Low", "High")

@game(Seller, Buyer)
@fund("Coin", Buyer=1)
@fund("Book", Seller=1)
def book():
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

@strategy
def trust(player, prompt, menu, view):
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

~~~python
left, right = simultaneous(bid(A, x, y), bid(B, y, x))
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

LAS uses a trusted referee, finite choices, exact rational probabilities
and perfect recall. Players observe their own answers and explicit
disclosures. Physical timing and network behavior are outside the model.
The checker covers every legal path. It can reuse positions in fully
public games such as tic-tac-toe. Large private games can be expensive. The
analyzer checks a supplied strategy profile or uniform play and computes
best replies. Finding an equilibrium from scratch is a separate problem.

~~~sh
python3 -m unittest discover
python3 -m trials.12.compatibility
python3 -m trials.12.trees
python3 -m trials.12.signals
~~~

[Trial 12](trials/12/README.md) records the tests, limits and replay
commands. Optional [Lean proofs](research/contracts) cover the arithmetic
of funding and the strategy argument for finite tables. The parser,
interpreter and translation to those tables are tested Python code.
