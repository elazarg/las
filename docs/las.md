# LAS · A language for games

Run the following commands from the repository root with Python 3.10 or newer.
The executable `./bin/las` is a short spelling of `python3 -m las.cli`.
The interpreter uses only the standard library. A game and all its libraries
can be written in `.las` files. The parser uses Python's indentation and
expression syntax. LAS resolves its own names and interprets a restricted
set of statements without executing the file as Python.

~~~sh
python3 -m las.cli play examples/las/take.las --player Alice --seed 1
python3 -m las.cli check examples/las/markdown_sale.las
python3 -m las.cli analyze examples/las/fair.las
~~~

`play` gives you your chosen role's observations and menus. By default,
other players choose uniformly. Only explicit announcements and your own answers are
delivered to you. A terminal payoff is available to the analyst. Publish it
with `show` if a player should learn it.

For a menu of names, enter the listed number or type the exact name,
such as `1NT` or `QH` in [bridge](bridge.md). An in-range number
selects by position. On long menus, `n` and `p` turn pages when possible.

`check` explores every legal path, including refusals, to check information,
funding and terminal utilities. It reports how many distinguishable situations
each player can face when making a decision. `rounds` groups histories by
the players and prompts in each decision round. Its counts are for the
analyst and have no probability weighting. `analyze` gives each player's
expected utility, optimum against the supplied opponents and possible
gain from deviating alone. Each command takes an optional
`--game name`. The default is the filename without its extension.

## One play or the whole game

Use `describe` for a static inventory of a game or form, including its
roles, accounts, procedures and rule sites. Add `--json` for tools. The
inventory follows calls to imported procedures. A site can be conditional
or unreachable. Loading a module evaluates its constants, without invoking
the entry procedure.

Use `simulate` to sample one history or several independent plays.
`--trace` is for the referee. It includes private draws and answers and
prints a joint round on one line. `--steps` stops each play after a number
of referee events. A cutoff has no utility. Only finished plays enter the
reported counts. Use a seed to replay a sample with the same interpreter.
Use `--json` to [record and replay private histories](records.md), including
the actual player distributions at every decision.

~~~sh
python3 -m las.cli describe examples/games/auction.las
python3 -m las.cli simulate examples/games/auction.las --trace --strategy truthful --seed 7
python3 -m las.cli simulate examples/games/rally.las --trace --steps 6 --runs 3 --seed 2
~~~

The [auction](../examples/games/auction.las) uses the same `cap` in the
bidding rules and the opening balances. A uniform draw from `upto(cap)`
uses an integer ticket. A bidder can enter a large bid directly. Neither
operation needs to build a list of bids. The [rally](../examples/games/rally.las)
uses `while -margin < lead < margin:` to let the rules determine when play ends.
Each rally has three events, a simultaneous decision, a point reward
and a public score update.

`play` and `simulate` validate the actual answers, obligations, payments,
assertions and terminal result along the path they take. A different
answer may lead to a failure. Knowledge and the consistency of prompts
across indistinguishable histories require a separate audit. Use
`play --checked` for that audit, including all opponent decisions, before
the first turn. Otherwise a faulty game may leak information through the
request it presents.

## Change an instance

A `param` declaration gives a setting a default. Changing it rebuilds
the whole game, including derived menus, budgets and strategies. The
[large auction](../examples/games/auction.las) starts with

~~~text
param cap = 1_000_000_000_000
amounts = upto(cap)
~~~

~~~sh
./bin/las describe examples/games/auction.las --param cap=2
./bin/las analyze examples/games/auction.las --param cap=2 --strategy truthful
./bin/las analyze examples/games/rally.las --param margin=1
./bin/las analyze examples/games/work.las --game impatient --param patience=3/4 --at job
~~~

At `cap=2`, the sale has 81 histories. Truthful bidding earns the two
bidders 4/9 each and the seller 5/9. The computed unilateral gains are
zero. This answers the question at that cap. The large instance still
has its own analysis obligations. With `margin=1` the rally lasts one
round, so all four possible pairs of moves can be checked.

Repeat `--param name=value` for multiple parameters. Use `module.name`
for a parameter declared in an imported file. Supply an integer, ratio,
`True`, `False` or a double-quoted string of the declared kind. For
example, the shell spelling `--param 'item="Book"'` passes the quotes
through to LAS. A default of `1 / 2` admits integer as well as fractional
values. A default of `2` requires an integer. Ordinary constants cannot
be overridden. `compare` takes `--other-param` for its second file.
`relink` uses the same parameters in both builds.
[Chase](chase.md) uses two integers for the board and time limit and a
Boolean to change one player's information.

~~~python
from las.api import load
from las.audit import analyze

m = load("examples/games/auction.las", parameters={"cap": 2})
report = analyze(m["auction"].game, m["truthful"])
assert report.histories == 81 and report.replies["B"].gain == 0
~~~

## Vary the number of players

A [public good](../examples/games/commons.las) asks each member of a
group to contribute one unit or keep it. Double the total and divide the
proceeds equally, including among those who kept their unit.

~~~text
param size = 4
param multiplier = 2
members = roles("P", size)

game commons(*members):
    gifts = collect([request(p, "give", (0, 1)) for p in members])
    show(members, "total", sum(gifts))
    share = multiplier * sum(gifts) / size
    return payoff(members, [share - gift for gift in gifts])
~~~

`roles("P", 4)` gives `("P1", "P2", "P3", "P4")`. A hand-written
tuple works too. The star adds the names in that tuple to the game's
roster at load time. It creates no new variables. Inside the game,
`members[0]` still means `"P1"`. The roster is fixed for that instance.
To vary who acts during play, put requests only for the active roles
in `collect`.

`collect` asks everyone in a single round and returns the answers
in request order. Here each player learns their own contribution and
the total. The order of the requests reveals no other contribution.

~~~sh
./bin/las analyze examples/games/commons.las --strategy contribute
./bin/las evaluate examples/games/commons.las --param size=30 --strategy contribute --deviation P1=keep
~~~

When everyone contributes, each gets 1. Keeping a unit saves 1 and
lowers one's own share by `2 / size`. At size 4 the best gain is 1/2.
At size 30 the second command visits two histories out of 2³⁰ and
finds a gain of 14/15 for the specified change.

A game or form can name individual roles before one final roster, as in
`game sale(Seller, *bidders):`. Use `fund("Coin", bidders, 10, Seller=0)`
to fund every bidder with ten coins and the seller with zero. In both
`fund` and `payoff` a single amount applies to everyone in the tuple.
A sequence of amounts must match the tuple in length and order. Add
named entries for the other roles. Duplicates are errors. The full player
list, starting with the individually named roles, is available from
`describe` or `table.game.players`.

## What does the player know?

Here are two different rules for [Odds and Evens](../examples/games/odds.las).
They share a scoring function. The winner gets 126 and the loser gets 74.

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

The indented block asks for both bits before either answer is available.
The second program lets Odd read the first bit. Both give each player
100 on average under uniform play. Odd can earn 126 in the second game
by choosing the opposite bit.

~~~sh
python3 -m las.cli analyze examples/games/odds.las
python3 -m las.cli analyze examples/games/odds.las --game posted
~~~

A move has one owner. Everyone can see the menu for their own move. That
menu and the arrival of the prompt must already be determined by the
owner's previous answers and the messages addressed to them. A private
draw stays at the referee unless you specify an audience. For example,
the [market](../examples/library/market.las) uses

~~~python
quality = draw("quality", grades, to=seller)
claim = choose(seller, "claim", grades, knows=quality, to=buyer)
order = choose(buyer, "order", ("Pass", "Buy"),
               knows=claim, possible=(quality, grades))
~~~

- `to=buyer` delivers the claim after the decision. It expands to a
  `show` under the same label. Supplying a tuple sends to several people.
- `knows=claim` requires a unique value of the given expression in the
  buyer's view when the order is requested.
- `possible=(quality, grades)` requires **exactly** those possible grades
  in each such view. A second message revealing quality breaks the rule.
  A distribution putting probability 999/1000 on one grade may still pass.

These are checks over all legal plays. The buyer may reason differently
when assuming a truthful seller. The assertions do not deliver information
or filter out plays. To test a pair of facts jointly, use a tuple as the
fact and a sequence of tuples as its possibilities. Decisions at different
source locations with the same player view are checked together. Keep
claims consistent across those locations. A claim on a decision that can
never occur is vacuous. Use `views` and `rounds` to check coverage.

~~~sh
python3 -m las.cli views examples/library/market.las --player Buyer
python3 -m las.cli rounds examples/library/three_cards.las
~~~

## Write a library

Save this as [turns.las](../examples/las/turns.las).

~~~python
def first_take(offers, audience, fallback):
    for player, prize in offers:
        show(audience, "offer", (player, prize))
        action = choose(player, "move", ("Take", "Pass"))
        show(audience, "move", (player, action))
        if action == "Take":
            return prize
    return fallback
~~~

Every offer and answer is public to the given audience. Only the named
player chooses. A return ends this procedure and hands a value back to its
caller. The library needs no knowledge of how to pay out a prize.

Here is a complete caller, [take.las](../examples/las/take.las). It imports
a second [library](../examples/las/stakes.las) to collect and distribute stakes.

~~~python
from turns import first_take
from stakes import deposit, award

@game(Alice, Bob)
@fund("wei", Alice=100, Bob=100, Pot=0)
def take():
    players = (Alice, Bob)
    deposit(players, 100)
    offers = ((Alice, (110, 90)), (Bob, (80, 120)),
              (Alice, (130, 70)), (Bob, (60, 140)))
    a, b = first_take(offers, players, (100, 100))
    award(Alice, a)
    award(Bob, b)
    return net("wei")
~~~

The same procedure runs [a sale](../examples/las/markdown_sale.las).
The prize is now a buyer and a price. An unclaimed lot stays with the seller.

~~~python
offers = ((A, (A, 3)), (B, (B, 2)), (A, (A, 1)))
buyer, price = first_take(offers, (A, B, Seller), (None, 0))
if buyer != None:
    exchange(Seller, buyer, price)
~~~

The [exchange procedure](../examples/las/trade.las) is also used in the
[auction](../examples/las/auction.las), [market](../examples/las/market.las)
and [brokered offer](../examples/las/offer.las). It transfers two different
assets. Each transfer must be funded when it happens.

## Simultaneous procedure calls

Use `simultaneous` when each player needs to do something at the same time
and the procedures already contain their own decisions. Consider this
[order procedure](../examples/las/orders.las).

~~~python
def order(bidder, observer, label):
    value = draw(label, (1, 3))
    show(bidder, "value", value)
    amount = choose(bidder, "bid", upto(3))
    show(observer, "bid", (bidder, amount))
    return value, amount
~~~

Calling it twice in sequence lets the second bidder see the first bid.
Grouping the same calls prevents that.

~~~python
left, right = simultaneous(order(A, B, "valueA"),
                           order(B, A, "valueB"))
~~~

1. Run the first procedure until it asks for a decision. Pause it there.
   Do the same for the second. Both players now know their own values.
2. Ask for all answers in one round. No branch processes a reply yet.
3. Resume the procedures in source order. Each publishes its own bid
   and returns a pair. The caller gets both results in the order written.

Each branch must ask for exactly one round on every legal path. It can ask
several people at once, and groups can nest. Each player may be asked only
once across the entire group. Preparations and follow-up effects run in
source order. Anything explicitly shown during preparation is visible before
the joint decision. The operator supplies no independent accounts or rollback.

For plain requests, `collect` remains simpler. When a procedure owns a
commitment, its return value can carry an obligation past the group.
In [reserve_sale.las](../examples/las/reserve_sale.las) the caller receives
sealed bids and a reserve price. The caller then cancels the bids if the
seller declines or opens them in a specified order. Both forgetting the
bids and using them twice are rejected.

~~~sh
python3 -m las.cli analyze examples/las/open_bids.las
python3 -m las.cli analyze examples/las/open_bids.las --game sequential
python3 -m las.cli play examples/las/reserve_sale.las --player Seller --seed 1
~~~

## Multi-round calls

Use `lockstep` when the next decisions of all unfinished procedures should
happen together. In [barter.las](../examples/las/barter.las), one procedure
offers a book and another offers a lamp. Each [offer](../examples/las/swaps.las)
asks for a price. A price of zero ends that call immediately. Otherwise,
the buyer sees the price and chooses whether to buy.

~~~python
book, lamp = lockstep(offer(Ada, Bo, "Book"),
                      offer(Bo, Ada, "Lamp"))
~~~

Compare the possible schedules when the same two procedures run in sequence.

~~~sh
python3 -m las.cli rounds examples/las/barter.las
python3 -m las.cli rounds examples/las/barter.las --game in_order
~~~

In the first version the sellers decide together. When only the book
is offered, only Bo is asked in round two. No dummy reply is needed from
Ada. When both items are offered, Ada and Bo each act in both rounds,
in opposite roles. A single player still cannot receive two requests in
one round. The results are returned in call order, even when the calls
finish in a different order.

In [team bridge](bridge.md#two-rooms-one-deal), each room runs the
same procedure with a different roster and the same immutable hands.
The auction in one room can end the board before a single card is
played. The other room continues taking decisions until it too returns.
The caller receives both scores and computes the difference.

Use `schedule` for a fixed sequence of joint and solo decisions. In
[corridor.las](../examples/las/corridor.las), the same two robots make
two sealed declarations. For each declaration they commit together, then
the left robot opens first, then the right robot opens.

~~~python
a, b = schedule(((left, right), left, right,
                 (left, right), left, right),
                left=robot(R1, players),
                right=robot(R2, players))
~~~

The first argument is a literal tuple. Each entry names one branch or a
group whose next requests form one round. Names such as `left` refer to the
keyword arguments of this call. They are local schedule labels, independent
of player names. Return order follows the keywords. Every branch must have
exactly the specified number of rounds on every path. For variable lengths
use `lockstep` or an explicit conditional in the caller.

You can require the names of the next prompts as well. This catches a
library edit that exchanges two decisions while keeping their count.
In the [pledges example](../examples/library/pledges.las) both calls must
ask for a pledge before either asks to release it.

~~~python
x, y = schedule(((left.pledge, right.pledge), left.release, right.release),
                left=promise(A, (A, B)), right=promise(B, (A, B)))
~~~

Use `left["open bid"]` for a name with spaces, or `left["bid", "bid"]`
for a single joint request with two prompts in that order. These names
check the actual requests without exposing the plan to any player.

All branches run their preparations in declaration order before the first
round. After a round, its branches immediately process replies in the
order listed in that round, up to return or their next request. A request
can remain pending while another branch moves. The player answering it
sees any disclosures delivered before their actual turn. Delaying a decision
does not delay its preparation. Calls share the enclosing funds and player
histories. A schedule orders decisions, and confers no extra spending rights.

~~~sh
python3 -m las.cli check examples/las/corridor.las
python3 -m las.cli check examples/las/corridor.las --game simultaneous_opening
~~~

The corridor is a utility-only experiment. Its original withdrawals exceed
the available pot on some paths. See [trial 11](../trials/11/README.md).
The earlier frozen front ends remain available for reproducing previous
trials. Use `las.cli` for current sources and `las.api.entry(path).game`
for Python analysis. The standalone participation commands below use the
older grammar.

## Compose whole games

[Fair](../examples/las/fair.las) makes the auction's bidders the seller and
buyer in a second game.

~~~python
from auction import auction
from market import market

fair = together(sale=auction, trade=market(Seller="A", Buyer="B"))
~~~

The nth rounds run together. Equal role names share a player. Rename any
collisions you intend to keep separate. Each player can condition their
answers on their entire combined history. A role acting simultaneously at
two tables gets a menu of pairs. A table's own menus depend only on its own
history. Each keeps its own accounts. A player's utilities add.

`check` enumerates the combined program. Use `check --timing` on a component
to require that each player's previous view already determines the round
of their next request or disclosure. A standalone player has no clock.
Inside `together` a second table could provide one. A whole-product audit
and the factored analysis check this condition on every component.
Ordinary play synchronizes the tables without first proving it.

With uniform play and no `--at` query, `analyze` solves the components
and combines the results using the [trial 06 argument](../trials/06/README.md).
That calculation assumes independent chance and opponent policies, separate
ledgers, timing determined by local views and additive utility. The deviator
can coordinate their own actions. The result for Fair under uniform play is

| Player | Baseline | Best | Gain |
|---|---:|---:|---:|
| A | 5/9 | 7/6 | 11/18 |
| B | 7/18 | 2/3 | 5/18 |
| Seller | 5/9 | 5/9 | 0 |

Use a procedure call when one game needs the result of another interaction.
Use `together` when complete games run side by side. A shared spending limit
or a cross-game bonus must be modeled inside a single game.

## Separate the rules from the scores

When the interaction itself is what you want to reuse, a `form`
returns ordinary data to the referee. It supports `check`, `law`, `views`,
`rounds`, `play`, `resources`, `compare` and `relink`. You can add a
valuation later. In [two_bits.las](../examples/library/two_bits.las)
the same two choices can serve two different games.

~~~python
@form(Left, Right)
def two_bits():
    bits = (False, True)
    return simultaneous(choose(Left, "bit", bits), choose(Right, "bit", bits))

def opposite_goals(pair):
    a, b = pair
    point = 1 if a == b else -1
    return payoff(Left=point, Right=-point)

pennies = value(two_bits, opposite_goals)
~~~

A valuation can be a pure function of one result returning `payoff`,
`scores`, `average` or `net`. It can also be a [stream objective](#games-that-continue-forever)
that is available even if the form never returns.
No player learns the return value unless the interaction discloses it.
`check --outcomes` is for the analyst. It counts legal histories by return
value for a form and by utility vector for a scored game. Counts give
neither probabilities nor preferences. To ask for more decisions after the
result, call an ordinary procedure in a new game, as in the [upgrade
sale](../examples/library/auction.las).

## When does a reward count?

The [jobs form](../examples/games/work.las) offers quick or slow work.
Both cost one unit of effort now. Quick work pays four after one period.
Slow work pays seven after two. Here are two valuations of the same form.

~~~text
def total(job):
    return scores("earnings")

def discounted(job):
    return scores("earnings", discount=patience)

work = value(jobs, total)
impatient = value(jobs, discounted)
~~~

~~~sh
./bin/las analyze examples/games/work.las --at job
./bin/las analyze examples/games/work.las --game impatient --at job
~~~

With the default `param patience = 1 / 2`, the first valuation prefers slow
work, worth 6 versus 3. The second
prefers quick work, worth 1 versus 3/4. A reward at elapsed time `t`
contributes its amount times `discount` to the power `t`. The factor
lies between zero and one inclusive. A reward at time zero always has
weight one.

Only `tick()` or `tick(n)` advances game time by one or `n` periods.
A helper call, a draw and a decision take no implicit time. Procedures
share their caller's clock. Whole games under `together` retain independent
clocks. Neither a tick nor a reward informs any player. Use `show` if a
player observes a deadline or score. The analyst can call
`las.runtime.elapsed(state)`, or supply a tuple of table names as the
second argument, to read declared time in a position or outcome.

## Games that continue forever

A form may have no final decision. State its objective at the point of
composition, where an analyst can read it before starting the game.

~~~text
orchard = value(seasons, scores("fruit", discount=patience))
yield_per_year = value(seasons, average("fruit"))
~~~

The [orchard example](orchard.md) uses the same form for both objectives.
The form can still be played on its own. In `describe --json` the
`objective` field gives the stream and aggregation rule.

* `scores("fruit", discount=d)` sums rewards from that stream with
  weights `dᵗ`. Here `t` counts elapsed periods at the reward. A prefix
  has a subtotal including credits in the current period. An infinite
  play has a real value when this series converges. For example, a
  uniform bound on the absolute rewards per period and `0 ≤ d < 1`
  suffice if time advances indefinitely. Omitting `discount` sets it
  to one.
* `average("fruit")` divides rewards in completed periods by the
  number of such periods, counting periods with zero harvest too.
  `tick(3)` closes the current period and two further empty ones.
  On an infinite play use the lower limit (liminf) of the averages
  over the first `n` periods as `n` tends to infinity. This agrees
  with the ordinary limit whenever the latter exists. A real value
  requires unbounded time and a finite lower limit. On a finite
  return close at least one period and every reward in the selected
  stream with `tick`.

Use `position.progress` on a referee for a game with a declared stream
objective. It gives `periods` and `values` in player order. Before the
first period closes, an average has `values=None`. Other entries have
`progress=None`, including a product whose tables have separate clocks.
The [private play record](records.md#record-a-play) distinguishes progress
from a terminal result.

~~~python
from las.api import load, profile
from las.runtime import run

m = load("examples/games/orchard.las")
game = m["yield_per_year"].game
players = profile(game, {"North": m["every_year"]}, default=m["wait_for_six"])
pos = run(game, players, steps=20)
assert pos.progress.periods == 4 and pos.progress.values == (2, 0)
~~~

A bounded simulation can demonstrate a prefix. Deducing convergence,
a limit or a best reply requires a separate argument. The interpreter
does not decide whether every infinite play admits the specified value.
A terminal `return scores(...)` or `return average(...)` inside a game
applies only when that return is reached.

## Describe the legal moves

A referee needs to test a proposed answer. Sampling an answer or
enumerating every legal answer requires additional information.

| Description | Accepted answer | Uniform policy and exhaustive search |
|---|---|---|
| `("Hold", "Sell")` | One of the listed alternatives | Both |
| `integers(-5, 5)` | An integer in the closed interval | Both |
| `vector(3, (0, 1))` | A tuple of three bits chosen as one action | Both |
| `subsets(2, ("a", "b", "c"))` | Two distinct entries in source order | Both |
| `integers()`, `integers(0)` | Any integer, or any nonnegative integer | Supply a policy |
| `rationals(0, 1)` | An exact fraction of any denominator, endpoints included | Supply a policy |
| `rationals()`, `rationals(lo)` | Any exact number, optionally bounded below | Supply a policy |
| `strings()` | A string, including the empty string | Supply a policy |
| `where(moves, rule, arg)` | A move for which `rule(move, arg)` returns `True` | Supply a policy |

Vectors, optional submissions and shared tables can also contain open
move spaces. The referee validates the complete answer before applying
it. The textual endpoint accepts fractions such as `2/7`. A LAS expression
uses `2 / 7`. A Python client uses `Fraction(2, 7)`. Floats and Booleans
are outside this domain.

`subsets(k, xs)` describes the ways to select `k` entries of an ordinary
data sequence. Use distinct entries of a common menu type and
`0 <= k <= len(xs)`. The only zero-card hand is `()`. A two-card choice
from `("Q", "K", "A")` lists `("Q", "K")`, `("Q", "A")` and `("K", "A")`,
in that order. The referee rejects a reversed pair. The terminal lets you
pick one item at a time and puts them in order before submission.

The [bridge deal](../examples/bridge/cards.las) draws
`subsets(13, remaining)`. A single draw selects a whole hand uniformly.
Its size, membership checks, indexing and sampling use the source data
and binomial coefficients. The referee never needs to list all hands to
select one. Explicitly looping through the description still visits each
alternative.

In [Districts](../examples/games/districts.las) a choice has three fields
and must spend exactly the budget. The rule receives only the candidate
and the listed parameters. They are part of the move description seen by
the player. Keep private state out of those arguments. A rule is a named
pure procedure. Give a terminating Boolean answer on every move in the
base space. The author is responsible for making at least one move legal.

~~~text
def spends_exactly(plan, amount):
    return sum(plan) == amount

plans = where(vector(3, upto(100)), spends_exactly, 100)
~~~

The operator `where` supplies a validator. LAS does not infer a listing
or a probability law from an arbitrary predicate. For a small instance,
a comprehension such as `[p for p in vector(3, upto(4)) if spends_exactly(p, 4)]`
provides an explicit listing. Every move of the vector is one player's
coordinated choice. A `simultaneous:` block combines choices of different
players.

~~~sh
python3 -m las.cli play examples/games/divide.las --player Proposer --strategy bargain
python3 -m las.cli simulate examples/games/districts.las --strategy concentrate --seed 7 --trace
~~~

Uniform randomization over all rationals in an interval is undefined.
If a strategy is needed and none is supplied, the CLI exits with code 4.
The Python exception is `las.spaces.NoSampler`. A strategy can test
`answer in menu`, return a legal move directly or mix over a specified
finite set. The referee checks its proposed support. A `draw` must have a
probability law. For example, `draw("share", (1 / 3, 1 / 2))` is legal.

## Try a strategy

A `strategy` supplies a behavioral profile. It receives the player, the
prompt, the ordered menu and the player's local history. Use a condition
on the player to vary behavior by role. Return one action or a mixture.
For instance, the [three-card game](../examples/library/three_cards.las)
sometimes bets the lowest card.

~~~python
@strategy
def bluff(player, prompt, menu, view):
    rank = last(view, "card")
    if prompt == "wager":
        if rank == 1:
            return mix(menu, (2, 1))
        return "Bet" if rank == 3 else "Check"
    if rank == 2:
        return mix(menu, (1, 2) if player == "First" else (2, 1))
    return "Call" if rank == 3 else "Fold"
~~~

`view` is a sequence of triples `(kind, label, value)`. The kind is
`"show"` for an explicit delivery or `"answer"` for one's own action.
`last(view, label)` gets the latest value of either kind with that label
and fails if there is none. To distinguish the two, use a comprehension
such as `[x for k, tag, x in view if k == "show" and tag == "card"]`.

`mix(menu)` is uniform. `mix(menu, (2, 1))` gives the two actions
probabilities 2/3 and 1/3. For a smaller support, supply just the chosen
actions. Each mixture uses a fresh private sample. The same exact
positive relative weights work with `draw`, for instance
`draw("signal", (False, True), weights=(1, 3))`.

~~~sh
python3 -m las.cli analyze examples/library/three_cards.las --strategy bluff --at respond
python3 -m las.cli law examples/library/three_cards.las --strategy bluff
python3 -m las.cli law examples/library/market.las --strategy trust --player Buyer
python3 -m las.cli play examples/library/three_cards.las --player Second --strategy bluff --seed 7
python3 -m las.cli efg examples/library/three_cards.las > three_cards.efg
~~~

`--strategy name` selects the default policy. Without it the default is
uniform play where available. Add `--policy Role=name` once per override
on `simulate`, `play`, `evaluate`, `analyze` or `law`. In interactive
play the human supplies their own decisions. The Python equivalent is
`api.profile(game, {"Odd": m["react"]})`. Each policy still receives
only that player's prompt, menu and view, together with their role.

`evaluate` follows only the positive-probability branches of chance and
the supplied policies. It computes exact expectations when this traversal
finishes. Add `--outcomes` for the distribution. Add
`--deviation Role=strategy` to replace one player's entire policy,
including decisions reached only after that change. Other players use
the same rules at the same local views. They may act differently when
they receive new information.

~~~sh
python3 -m las.cli evaluate examples/games/divide.las --strategy bargain --deviation Proposer=halve --outcomes
python3 -m las.cli evaluate examples/games/rally.las --strategy straight
python3 -m las.cli evaluate examples/games/odds.las --game posted --deviation Odd=react
~~~

A result applies to the policies tried. It does not validate behavior at
unreached decisions or establish the knowledge claims, prompt consistency
or optimality over the whole game. See the [worked arguments](arguments.md).

`analyze` checks the proposed action distribution at **every** decision,
including off-path ones. `baseline` is each player's expected payoff.
`best` allows that player to change their whole policy, holding all other
players fixed. `gain` is the difference. Zero gain for everyone certifies
a Nash equilibrium of that finite game. It gives no requirement about
rational play at unreached views. `--at` reports the probability of
reaching each matching view and the conditional value of each move with
optimal play afterward. Values use the profile's probabilities of earlier
events. At zero reach the conditional value is undefined.

`law` gives exact probabilities of the payoff vector or the referee's
return value for an unvalued form. With `--player` it groups by final local
history instead. Every decision is still checked. A result with zero
probability under the profile does not appear. In Python, build
`las.contracts.contract(game)` once and call `.distribution(profile)` on
it to try different profiles without running the source again.

`play` supplies the strategy only for opponents. You still decide for your
chosen role. With no `--strategy` both commands use uniform play. The
[EFG export](design.md#extensive-form-output) is a full analyst's game
tree with exact chance probabilities, information sets and payoffs. It
contains private data. Never give it to a player as a live transcript.

## Check a replacement

`compare` checks two entries. Choose names with `--game` and
`--other-game`. `relink` takes the client and two library paths, redirects
all imports of the first library to the second, and repeats the check on
the client's original game. The command changes no files.

~~~sh
python3 -m las.cli compare examples/las/auction.las examples/library/auction.las
python3 -m las.cli relink examples/las/open_bids.las examples/las/orders.las examples/library/orders_split.las
~~~

The comparison checks opening funds, role order, menus by pre-decision
view and the joint law of the terminal transcripts, decision rounds,
final balances and scores. For a form it keeps the returned data and
prefix funding requirements in place of the scores. Different private
draws can lead to the same observable result. All behavioral strategies
on the common interface have the same law of those results on success.
This covers the selected client only. Run separate checks for other uses.
See the [argument, witnesses and limits](design.md#what-replacement-preserves).

## Participation

There are two ways to ask whether joining pays. Both use the existing
`.las` syntax. These are analysis commands and Python library functions.

**Offer a role in an existing game.** The first command evaluates the role
once. It varies the size of a fair applicant lottery, including you. Each
other candidate applies independently with probability 1/2. The cost of
applying is 3/8 even if you lose. Passing or losing preserves the outside
option, zero by default. Against uniform auction opponents, playing A
optimally is worth 2/3. In the three-person pool applying gains 1/72.

~~~sh
python3 -m las.recruitment examples/las/auction.las --role A --pool 2 3 4 --rate 1/2 --cost 3/8
~~~

Supply `--outside` to change the outside option. If the number of competing
applications has a known distribution, you can use it directly.

~~~python
from fractions import Fraction as F
from las.api import entry
from las.audit import export
from las.recruitment import seats, win_chance

auction = export(entry("examples/las/auction.las").game)
seat = seats(auction)["A"]
chance = win_chance({0: F(1, 4), 1: F(1, 2), 2: F(1, 4)})
assert seat.advantage(chance=chance, cost=F(3, 8), outside=0) == F(1, 72)
~~~

This calculation assumes that the role starts fresh after selection,
the winner inherits the role's resources and preferences, and the other
players keep their original policies. See [trial 09](../trials/09/README.md)
for an executable lottery and the assumptions behind this calculation.

**Inspect an invitation already in a game.** Use this for richer interactions
such as a resident benefiting when a neighbor volunteers. Each line of the
report uses only what that candidate knows when deciding. The values are
total conditional utilities with the candidate playing optimally after
each alternative. `reach` is the chance of seeing the invitation under
the supplied profile. Unreached invitations have no estimate.

~~~sh
python3 -m las.participation examples/las/maintenance.las --game informed6 --rates 0 1/2 1
python3 -m las.participation examples/las/maintenance.las --game queue6 --at move --rates 1
~~~

`--at` selects a prompt, defaulting to `apply`. The rates specify the
probability of the first of two answers at that prompt. Every other
choice in the baseline is uniform. These commands explore scenarios.
They do not estimate real participation rates or solve for an equilibrium.
Use a custom profile to model how the other candidates react to private
information or how they behave after selection.

~~~python
from las.api import entry
from las.audit import export

job = export(entry("examples/las/maintenance.las", "informed6").game)

def profile(player, prompt, menu, view):
    if prompt == "apply":
        cost = next(v for kind, label, v in view if label == "cost")
        return {"Apply" if cost == 0 else "Pass": 1}
    return {"Complete": 1}

report = job.against(profile, at="apply")
for offer in report.offers:
    print(offer.player, offer.view, offer.advantage("Apply", "Pass"))
~~~

At cost 0 the difference is +3. At cost 11 it is −21/4. Calling
`job.against` again with another profile reuses the export. A profile must
assign legal probabilities at every decision, even if its own earlier
choices would prevent reaching it. `report.replies["Ada"].against(profile)`
is a playable profile with Ada's full unilateral best reply.

## Language reference

Declare an entry with `game name(A, B):` or `form name(A, B):`. Inside
the entry, place any `fund("Coin", A=1, B=0)` declarations first.
Write `strategy name(player, prompt, menu, view):` for a profile.
A `simultaneous:` or `lockstep:` block binds one distinct name per
line to an effectful call. Every call reads the environment as it was
before the block. The result names are available after the block.
The decorator and expression forms used in the earlier examples
compile to the same instructions.

A file contains sibling imports, parameters, constants, procedures, games, forms,
strategies and named compositions. Definitions are available in source order. Imports use
`from module import name` with optional aliases and resolve only sibling
`.las` files. Cycles are rejected. Procedures take positional parameters
and can return a value, or fall through with `None`. Each individually named
role is bound to its string in the body. A last `*name` can expand a
[roster](#vary-the-number-of-players) from a tuple of names. Each `fund`
declares opening balances for one asset, including named escrow accounts.
Amounts can use pure expressions over previously defined constants. Use `return payoff(A=..., B=...)` to name every player's utility
or `return net("asset")` for balance changes. Net utility requires non-player
accounts in that asset to return to their opening balances.
Use `return scores("points")` to add up each player's `reward` events
on the named stream. `return average("points")` uses the completed
periods. An uncredited player gets zero. A game may record
rewards and use a different terminal payoff rule, as the rally does.

Statements include assignment, tuple unpacking, procedure calls, `if`,
`else`, `for`, `while`, `return` and `assert`. An assertion must hold on
every path through it. An optional literal message follows a comma.
A procedure is pure if it performs no effects and calls only pure
procedures. Pure calls can appear inside expressions. Give each effectful
call its own statement, assignment or return, except in a scheduled group.
There is no recursion, mutation of collections or host-language escape.

A name introduced in a branch becomes available afterward if every branch
that continues defines it. Initialize loop accumulators before the loop. Values include
integers, rational numbers, strings, Booleans, `None`, tuples and records.
Use `+ - * /` for arithmetic and `// %` for integers. Use an exact ratio
such as `3 / 5` for a noninteger. Exact integral ratios equal integers,
so `1 / 2 + 1 / 2 == 1`. Conditions and `and`, `or` and `not`
require Booleans. False, zero and a refusal are distinct. Comparisons
support equality, numeric ordering, membership and chains such as
`0 <= price <= cap`. Use conditional
expressions such as `"Yes" if ready else "No"`.

- `range(n)` produces 0 through n−1. `upto(n)` includes n. Both require
  a nonnegative integer. `integers(lo, hi)` includes both bounds and allows
  negative values. Large intervals use direct indexing and exact integer
  sizes. A comprehension over one still has to construct its result.
  `updated` preserves compact intervals with a few edits. A draw can
  use `weights=integers(1, n)` for increasing relative weights without
  building a table of probabilities.
- A comprehension such as `[i for i in range(9) if board[i] == None]`
  produces an immutable tuple. Generators run from left to right like
  nested loops. Each later source or filter can read earlier bindings.
  `[r + s for s in suits for r in ranks]` groups cards by suit.
  `updated(board, i, mark)` returns a copy with one entry replaced.
  Indexing is zero-based and rejects negative indices.
- `+` also joins two strings or two data sequences. Append one element
  with `history + ((seat, bid),)`. Aligned intervals and short additions
  to a large interval stay compact. Other joins can materialize both inputs.
  `index_of(xs, x)` returns the first matching index in a data sequence
  using LAS equality. An absent item is an error. Strings support `len`
  and indexing by Unicode code point, so `"QS"[1] == "S"`.
- `len`, `sum`, `min`, `max`, `all` and `any` each take one sequence.
  `min` and `max` require at least one number. `abs(x)` takes the absolute
  value of an exact number.
- `record(winner=p, price=x)` packages ordinary data in named fields.
  Read a field with `result.winner`. Top-level constants can use pure
  expressions. A record cannot contain a decision right.

| Operation | What it means |
|---|---|
| `choose(p, label, values)` | Request one private choice from a nonempty menu of distinct alternatives of one type. |
| `collect(request(...), request(...))` | Simultaneous choices in request order. Pass individual requests or one tuple of them. Each request takes an owner, label, menu and optional `knows` or `possible` claim. Use one per player in a round. |
| `draw(label, values)` | Uniform private chance by default. Optional `weights=` and `to=` specify the law and disclosure. |
| `show(p, label, value)` | Send data to one player or a tuple of recipients. The recipient list controls disclosure. |
| `pay(asset, source, target, amount)` | Move a nonnegative integer amount. Payment alone sends no observation. |
| `tick(n)` | Advance game time by a positive integer number of periods. The default is one. |
| `report(label, value)` | Save [a private measurement](records.md#measure-something-privately) in the referee trace. No player receives it. |
| `reward(p, stream, amount)` | Record a signed exact amount for the analyst. It sends no observation and moves no funds. |
| `options(values)`, `answer(reply)` | Add a refusal to a menu and decode it to `None`. [Optional choice](../examples/las/choices.las) packages both. |
| `commit(requests, audience)` | Collect simultaneous sealed submissions or refusals. Announce participation and return a pending handle. |
| `open_in(pending, order)` | Consume the handle, reveal in order and return a result indexed by player. An optional third argument lists roles forced to skip opening. `declined(result)` and `withheld(result)` distinguish refusal stages. |
| `cancel(pending)` | Consume a pending handle without opening it. |
| `grant(request(...))`, `delegate(right, p)`, `exercise(right)` | Issue, transfer and use a decision right. Delegation returns a new right, invalidates old aliases and sends no briefing. |

The [election](../examples/las/election.las) uses a [sealed ballot](../examples/las/ballots.las).
The [brokered offer](../examples/las/offer.las) keeps the buyer responsible
for paying even if a broker takes the decision. The [commons](../examples/las/commons.las)
updates legal menus after public withdrawals. The [committee](../examples/las/committee.las)
is deliberately invalid and demonstrates a funding failure.

## Ownership and funding

The compiler tracks pending commitments and decision rights through
assignments, calls, returns, tuple unpacking, both arms of a branch and
loop back edges. Assigning a handle moves it. Use the new name once.
`declined(pending)` reads the registration result while leaving the
obligation live. Continuing branches must agree on which names still
own handles. Procedures may return handles to callers. A game or form must
close them all. The run-time interpreter independently enforces single use
on each history. A failed registration or a forced opening still follows
the protocol written in the game.

`resources` shows, for each account, the largest prefix deficit over the
actual transfer sequences and the set of possible net changes. The numbers
describe the current menus and paths. A coin that comes back still had to
be funded when it left. Each transfer requires a declared asset and both
account names to occur in the funding declarations. An omitted balance
for a known account starts at zero.

~~~sh
python3 -m las.cli resources examples/library/auction.las
python3 -m las.cli resources examples/library/auction.las --game upgrade
~~~

## Python interface

~~~python
from las.api import load
from las.audit import check, export
from las.play import start, Turn

module = load("examples/library/market.las")
game = module["market"].game
assert check(game).histories == 8
scores = export(game).against(module["trust"], at="order")
assert scores.replies["Seller"].gain == 0
turn = start(game, "Buyer", opponents=module["trust"], seed=7)
assert isinstance(turn, Turn)
end = turn.submit("Pass")
assert end.view[-1] == ("answer", "order", "Pass")
~~~

`start` returns either a `Turn` or a `Finished` with the final local view.
A legal answer consumes the turn. An illegal answer leaves it available.
Pass `verify=True` to audit all histories before playing.
The interface assumes trusted code in one process. It provides no network
transport or sandbox against introspection. The CLI uses this same API.

Use `las.api.entry(path, name=None)` to select by game name or filename.
`table.analyze().replies[player].policy` supplies a playable best reply.
`las.audit.check` is the current audit for LAS source. The earlier
`las.kernel.explore` is useful for experiments with bare game effects
and does not check the new decision claims.

For a trusted referee or an external analyzer, `begin` returns a decision,
chance or forced event, or a finished `Result`. An unvalued form has
`utilities=None`. Call `advance` on the same position with different
legal answers to study alternatives. Supply an entire joint answer map,
one chance value, or no argument for a forced event.

~~~python
from random import Random
from las.api import entry
from las.description import describe
from las.runtime import Referee, begin, run

table = entry("examples/games/odds.las")
assert describe(table)["players"] == ("Even", "Odd")
root = begin(table.game)
assert all(d.view == () for d in root.decisions)
assert root.advance({"Even": 1, "Odd": 1}).utilities == (126, 74)
assert root.advance({"Even": 1, "Odd": 0}).utilities == (74, 126)

rng = Random(2)
prefix = run(entry("examples/games/rally.las").game, rng=rng, steps=3)
assert isinstance(prefix, Referee) and prefix.state.rounds == 1
next_position = prefix.sample(rng)
~~~

Each element of `position.decisions` exposes `player`, `prompt`, `menu`
and `view`. Use `decision.accepts(x)` to check a candidate, `decision.size`
to ask for a known finite cardinality (otherwise `None`), and
`decision.distribution(profile)` for exact action weights at this view.
`decision.sample(rng, profile)` takes one draw. A policy need only supply
the decisions it actually faces during play.

~~~python
from fractions import Fraction
from las.api import load
from las.evaluation import deviate
from las.runtime import begin

m = load("examples/games/divide.las")
game = m["divide"].game
offer, = begin(game).decisions
assert offer.size is None and offer.accepts(Fraction(7, 19))
change = deviate(game, m["bargain"], "Proposer", m["halve"])
assert change.gain == Fraction(1, 4)
~~~

`run(game, profile, rng=rng, steps=n, observe=callback)` samples up to `n`
events. With no step bound it runs until return. A trusted callback sees
`(before, after)` at each transition. Positions hold the private state,
including all players' views, with the history so far. Treat them as
read-only. Give a player only their `Turn`. For very large finite menus
use `las.spaces.size(menu)` in Python, since `len` has a machine-size limit.

## When play is fully public

In [tic-tac-toe](../examples/library/board.las), squares 0–2 are the top
row, 3–5 the middle row and 6–8 the bottom row. The menu numbers in
`play` select among the remaining squares. Enter the number on the left
of a square to place your mark there.

~~~sh
python3 -m las.cli play examples/library/board.las --player X --seed 7
python3 -m las.cli check examples/library/board.las --outcomes
python3 -m las.cli law examples/library/board.las
python3 -m las.cli analyze examples/library/board.las
~~~

X wins 131,184 of the 255,168 complete move histories. With uniform
play X wins with probability 737/1260. Early wins end the game, so
terminal histories can have different probabilities.

Several move orders can lead to the same board. LAS can check the
remaining game once there and count it once per incoming history. With
uniform opponents it can also reuse the best move. A supplied strategy
could respond to the particular order of earlier moves, so that analysis
still keeps the histories distinct. See [how the optimization
works](design.md#reusing-a-public-position).

## Current limits

Parsing checks syntax, names, call shapes and effect positions. Ownership
is checked from game and strategy entries. Value types, projection, funding,
knowledge claims and payoffs are checked on the reachable histories of
an instance when the exhaustive check succeeds. An open move space with
no listing gives an inconclusive result. A player's previous view must determine the next
request and menu, disclosure label or completion. Explicit disclosures
may still leak secrets that were meant to be hidden.

An exact search defaults to 256 referee events per path, 1,000,000
histories per search and 1,000,000 loop iterations per uninterrupted
function call or comprehension. Change these using `--max-steps`,
`--max-histories` and `--max-iterations`. A joint round counts as one event.
Each draw, delivery, transfer, tick, report and reward also counts once. A factored
analysis budgets each table separately. A product can represent more
histories than its individual searches inspect.

A stopped analysis raises `las.limits.Inconclusive` and the CLI exits
with status 3. Rule violations raise `las.kernel.InvalidGame` and exit
with status 2. In Python wrap loading and the analysis in
`with las.limits.search(steps=500, histories=10000):` to change budgets.
Ignore partial observations from a failed or interrupted traversal.

Search limits have no effect on ordinary play. A program can play forever
or spend unbounded time computing before its next effect. `--steps` counts
events, so it cannot interrupt the latter. Trust the source for computational
cost. The interpreter keeps histories in memory and copies the updated
transcript on each step. A play of length `n` can take quadratic time
even if each rule does a constant amount of work. It assumes a trusted local
referee, fixed roles and perfect recall. Model elapsed time, communication
outside the game and strategic nonresponse explicitly. No finite audit
establishes a result for all game sizes.
