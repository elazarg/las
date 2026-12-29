# LAS · Earlier language experiments

[Current language](README.md) · [Language guide](docs/las.md)

## Who decides when?

Ada wants to sell a book. Bo wants to sell a lamp. Each [offer](examples/las/swaps.las)
asks the seller for a price, then asks the buyer whether to accept if the item
is for sale. The [caller](examples/las/barter.las) can ask both sellers first,
then both buyers, without opening up the procedures.

~~~python
book, lamp = lockstep(offer(Ada, Bo, "Book"),
                      offer(Bo, Ada, "Lamp"))
~~~

Each side can finish early. On the paths where both make offers, the
`rounds` command shows the two decisions in each round.

~~~text
Ada.price + Bo.price → Bo.buy + Ada.buy
~~~

The caller can also [write an explicit schedule](docs/las.md#multi-round-calls).
This matters for commitments. Letting both players commit together and
then reveal in order gives the second player information they would lack
if they also revealed together.

### One-round procedures

In the [reserve sale](examples/las/reserve_sale.las), two bidders seal their
bids while the seller decides whether to set a reserve. The caller can
synchronize these procedures without unpacking the bids.

~~~python
bids, price = simultaneous(sealed_bids(A, B, Seller),
                           reserve(Seller, (A, B)))
if price == None:
    cancel(bids)
    return payoff(A=0, B=0, Seller=0)
opened = open_in(bids, (A, B))
~~~

Each call contributes one decision round, possibly involving several
players. Everyone answers before either call processes its replies.
[Trial 10](trials/10/README.md) compares this form with explicit rounds.
The current `las.cli` command reads all three scheduling forms.

Whole games can share players too. In [fair.las](examples/las/fair.las),
the two bidders also trade with one another.

~~~python
from auction import auction
from market import market

fair = together(sale=auction, trade=market(Seller="A", Buyer="B"))
~~~

## Other experiments

### Who wants to join?

In the [recruitment experiment](trials/08/README.md), two residents can
volunteer for one job. Both benefit when someone does it. The
[recruitment library](examples/las/recruit.las) asks them simultaneously,
in order, or by inviting one at random. Only the selected resident posts
collateral and receives the [work request](examples/las/maintenance.las).
Run `python3 -m trials.08.check` to compare incentives before and after
appointment.

The [participation interface](trials/09/README.md) lets you value a role
before choosing the pool of candidates. This command asks whether applying
for the auction's A seat is worthwhile if each other candidate applies
independently with probability 1/2. The pool size includes you.

~~~sh
python3 -m las.recruitment examples/las/auction.las --role A --pool 2 3 4 --rate 1/2 --cost 3/8
~~~

When the game already includes invitations, inspect each candidate's
choices conditional on their own observations. See the [guide](docs/las.md#participation).

~~~sh
python3 -m las.participation examples/las/maintenance.las --game informed6 --rates 0 1/2 1
~~~

The rest of this page documents the experiments behind the language.

## Nine procedural game languages

The nine procedural variants use ordinary assignments, branching, loops, and return values. Eight run as Python generator procedures. The statements variant parses a separate source file through its own restricted interpreter. A common referee and explorer let us compare the source designs on identical games.

~~~sh
python3 -m las check
python3 -m las show statements auction
python3 -m las play local market --player Buyer --seed 1
python3 -m research.procedural_checks
python3 -m las resources inspection
python3 -m research.resource_checks
python3 -m trials.01.check
~~~

`check` compares all complete legal histories, chance weights, observations, transfers, rewards, and terminal utilities. `show` reports exact expected utility for uniform policies. `play` shows the chosen role's local observations and requests. Python 3.10 or later is sufficient. There are no third-party dependencies.

## Writing a library

Run `python3 -m examples.ballot_games` for a small example. A [ballot library](examples/ballots.py) exports a generator procedure. Its [two callers](examples/ballot_games.py) use one vote to settle a deal or choose who decides a meeting site. An ordinary Python import brings the procedure into scope.

~~~python
def unanimous(voters, proposal, *, audience):
    requests = tuple(Request(v, proposal, YES_NO) for v in voters)
    votes = yield Round(requests)
    passed = all(votes)
    yield Show(audience, "unanimous", passed)
    return passed
~~~

`yield` asks the referee to perform one effect. `yield from unanimous(...)` runs the whole procedure in the caller's game, forwarding its effects and returning a Boolean. `Show` controls who receives the announced result. Each voter also remembers their own answer. The caller can branch on the result without receiving a list of votes.

| Expression in a Python procedure | Meaning |
|---|---|
| `x = yield uniform_draw("card", values)` | Sample from a finite collection at the referee. |
| `x, = yield one(player, "bid", bids)` | Ask for one choice. A round always replies with a tuple. |
| `a, b = yield Round((request_a, request_b))` | Collect simultaneous answers from the same pre-round state. |
| `yield Show(players, "price", price)` | Deliver an observation to those players. |
| `yield Transfer("Coin", buyer, seller, price)` | Move a funded asset. Group transfers in a `Settlement` to apply them together. |
| `yield Reward(player, "score", points)` | Record a reward for analysis. Use `Show` separately for a visible score. |

Use pure Python functions for computations. Put randomness and player decisions in the yielded effects so the explorer can replay the procedure. At the outer boundary, `Game(players, funds, build(body)(), utility)` supplies the environment and preferences. [The pot library](las/protocols.py) supplies this wrapper for games whose utility is the net change to each stake.

The [standalone syntax](examples/procedures/benchmarks.game) has built-in effects such as `pick`, `collect`, `tell` and `pay`. Its interpreter exposes procedures to Python but does not yet support imports or calls between user-defined procedures in a `.game` file.

## Comparing the variants

| Procedure | Authoring decision | Interaction it tests |
|---|---|---|
| [Explicit](examples/procedural.py) | Write choices and observations as separate commands. | A joint bid returns both values to the referee. Settlement and the later publication can see both. The bidders see their own actions. |
| [Public by default](examples/procedures/public.py) | `table.ask` publishes the answer. A call can specify a narrower audience or suppress publication. | A publicly completed move can inform the next player's strategy. Suppress publication explicitly for an auction that announces winner and price. |
| [Sealed values](examples/procedures/sealed.py) | `seal` gives the referee a package that can be opened or passed to an explicit resolver. | Opening an answer tuple and disclosing a result derived from it have separate forms. A winner and price can be computed from sealed bids. |
| [Player-local menus](examples/procedures/local.py) | Define a request against an endpoint's observation history. | Quota reconstructs the legal limit from published claims. If a Python callback captures a hidden limit and changes the menu, the finite audit rejects it. |
| [Scoped audiences](examples/procedures/scoped.py) | `with audience.to(...)` narrows recipients lexically. | Dealing private values uses nested observation scopes. Leaving a scope restores the table audience, so later public results reach all participants. |
| [Atomic settlement](examples/procedures/settlement.py) | Build a payment plan with typed asset operations and apply the plan together. | A coin payment and a unique item transfer can form one operation. The plan needs adequate funds for both. A failure leaves the operation without a committed prefix. |
| [Isolated subgames](examples/procedures/forked.py) | Fork ordinary procedures with disjoint participants and account scopes, then join their return values. | The auction deals through two separate procedures before its joint bid. The tournament forks two complete matches. An overlap in players or spending authority is rejected. |
| [Restricted statements](examples/procedures/benchmarks.game) | Write a standalone procedure with a fixed vocabulary for effects and pure expressions. | The interpreter can check that a condition only reads values already bound through statements. A request in a Boolean guard is rejected. [Grammar implementation](las/statements.py) |
| [Resource contracts](examples/procedures/resources.py) | Infer funding, rounds and decisions. Group balance changes and possible facts by return value. | A winner spends the remaining balance in a second purchase. Hiding the auction price makes the new menu disclose private information. [Checker](las/resources.py) |

Each procedure implements the market, auction, Odds–Evens, and quota. Each also runs the common parallel-match benchmark. The isolated-subgame variant writes the fork explicitly in its own procedure.

In the publication check, A chooses a fair bit. A later B who sees it can copy it and win with probability **1**. Giving both players a sealed round keeps B's success at **½**. Menu projection, nested audiences, and asset checks have separate regressions. [Procedural checks](research/procedural_checks.py)

The Python variants use runtime domain validation and exhaustive checking on finite examples. Their visibility and resource wrappers assume trusted referee code. The standalone form has an inspectable grammar and explicit effect positions. Runtime checks handle types that depend on the path through the procedure. Static verification of general game programs and generated protocol-specific clients remain later work.

## Which parts of a game can stand on their own?

The [second frozen trial](trials/02/README.md) asks whether a routing game and a lottery can share a procedure for simultaneous commitments and ordered openings. Both can switch opening order, replace payouts or run inside a new observer game without changing the [library](las/protocols.py). A new withdrawal rule found a limit. The caller needs to distinguish declining to commit from refusing to open. Run `python3 -m trials.02.check` and `python3 -m trials.02.withdrawal` to reproduce the comparison and counterexample.

The [third frozen trial](trials/03/README.md) tests the [revised commitment library](las/commitments.py). A caller can distinguish declining from withholding, or insert a public decision between commitments and openings. One of two new games passed. The other required a guard on opening. A [replay experiment](trials/03/replay.py) shows why a mutable pending handle should stay inside a single procedure built with `build`. Compose its parts with `yield from` before building the outer program.

The [fourth trial](trials/04/README.md) fixes that replay problem with [immutable handles](las/handles.py). For new procedures, use `from las.staged import commit`, open with `yield from pending.open_in(order)` or cancel with `yield from pending.cancel()`, and wrap the complete game in `managed(game)`. Direct and separately built procedures agreed on all 115 original and 259 supervised payment-channel histories. The second selected game failed its own funding rule. Run `python3 -m trials.04.check` for the frozen comparison.

The [fifth trial](trials/05/README.md) uses the same ownership mechanism for [transferable decisions](las/rights.py). An agent can accept an offer for a buyer, or a player can transfer the right to inspect a card. [Both examples](examples/decision_rights.py) spell out which consequences follow the new holder. In a fresh ultimatum game, briefing a delegate with one bit preserves the best achievable payoff under one payout rule and fails under another. Run `python3 -m trials.05.check` and `python3 -m trials.05.adviser`.

## Can the same player play two games at once?

In [trial 06](trials/06/README.md), a data owner also votes in an election. The player can use the query to decide whether to open their vote, and use their vote to decide how to answer the query. Against opponents playing independently at each table, the two separately computed best replies still achieve the full joint optimum.

~~~python
from importlib import import_module
from las.factored import analyze, combine

games = import_module("trials.06.clients")
query = analyze(games.privacy_noise())
vote = analyze(games.random_leader())
both = combine(query=query, vote=vote,
               seats={"vote": {"V1": "Owner", "V2": "Querier"}})
print(both.replies["Owner"].gain)  # 440/27 under uniform play
~~~

The [two games](trials/06/clients.py) require no changes. [Together](las/together.py) synchronizes their rounds and gives shared players the combined history and menu. [The analysis library](las/factored.py) checks local timing and reuses the separate solutions. It assumes independent draws, separate ledgers and additive payoffs. Run `python3 -m trials.06.check` for the frozen comparison and `python3 -m trials.06.reuse` for the follow-up library experiment.

## What can a caller rely on?

The [resource experiment](docs/resource-contracts.md) adds three playable games. Try `python3 -m las play resources inspection --player B --seed 1` or `python3 -m las show resources offer`. Compare `python3 -m las resources auction` with `python3 -m las resources upgrade` to see how a continuation changes the funding requirement.

The [first frozen trial](trials/01/README.md) tested the library on three previously unused Vegas games. Two matched the reference trees. One exceeded the finite domain and lacked the funds for its written payout. A [follow-up experiment](docs/resource-contracts.md#what-the-trial-missed) found that checking knowledge only on return misses strategically important changes in timing.

## Earlier comparison of different programming forms

The earlier comparison is still runnable with `python3 -m las check --group forms`. Use `--group all` to exercise all 16 prototypes.

## What you write in each language

| Form | Main constructs | What its examples show |
|---|---|---|
| [Procedural](examples/procedural.py) | Sequence, loop and conditional with explicit draws, rounds and sends | The quota is a local variable. A `for` loop requests one move, subtracts it and publishes it. The generator implementation can replay from the start for each different answer. |
| [Effect expressions](examples/expressions.py) | Expressions that produce an effectful result. `let` gives the result to a continuation and `then` sequences effects. | An auction factors into two applications of `deal`, a joint bid expression and a settlement continuation. The continuation nesting is visible in the code. |
| [State machines](examples/machines.py) | Named states with a payload, one effect per transition, and an explicit successor | A quota turn cycles through request, publish and score. A market purchase traverses settlement states while a pass goes directly to a terminal. Each suspended phase has a name. |
| [Guarded rules](examples/guarded.py) | Rules enabled by predicates on a set of current facts. An action records facts that enable the next rule. | The market's delivery rule requires the payment fact. The pass and successful purchase satisfy different ways of enabling the finish rule. The checker rejects competing enabled rules. |
| [Choreography](examples/choreography.py) | Endpoints submit to the referee, gathered answers record who holds them, and a sender delivers a value to a named recipient. | The buyer explicitly receives the seller's quote. A location check catches direct access by a party missing from a value's readers. The common transcript check also covers hidden control flow affecting requests. |
| [Dataflow](examples/dataflow.py) | Named tasks and dependencies. A task can draw, request a whole joint action, release an observation, settle or compute a pure result. | Settlement order is visible as graph dependencies. Ready tasks break ties by source order, while a joint request must be written as one task. The loop in the quota source builds a small graph. |
| [Components](examples/components.py) | Components transform an input into an outcome. Sequencing passes that outcome to the next component. An isolated product supplies separate role and account scopes. | The auction composes a deal component twice with bidding, pricing, and settlement. The tournament combines two instances of the same component and gets both answers. |
| [Owned terms](examples/owned_terms.py) | Textual owned binders, uniform and weighted nature binders, simultaneous groups, and facts delivered to roles | The auction has two uniform draws, a pair of simultaneous player binders, and a final public sale fact. The quota iterates a roster and derives each domain from its remaining quota. [Parser and interpreter](las/owned.py) |

The same sealed-bid boundary appears in the procedural program as a single effect:

~~~python
a, b = yield Round((Request(A, "bid", BID), Request(B, "bid", BID)))
~~~

In the textual language, the binder group gives names to the answers:

~~~lisp
(independent (a A bid 0 1 2) (b B bid 0 1 2))
~~~

Neither bidder receives the rival's answer during the round. The auction later delivers a `sold` event containing just the winner and price. The procedural author writes the announcement with a `Show` effect. The textual author writes it as a `fact` with the three recipients. The checker derives what each bidder receives from those operations.

## Games used in the comparison

| Game | Rule that puts pressure on the design | Complete histories |
|---|---|---:|
| Odds–Evens | Both players choose a bit from the same pre-round history. Points accrue after the pair is published. | 4 |
| Private-quality market | Nature informs the seller. The seller can claim either quality. The buyer sees the claim, and a purchase moves both cash and the item. A lying cost lives in utility. | 8 |
| Second-price auction | Each bidder sees a separate private value. Both submit one sealed bid. A funded balance pays the second price. The referee publishes the sale. | 36 |
| Quota | A, B, and A act in order. Each can claim up to the remaining amount. A prior claim shrinks a later menu. | 4 |
| Parallel matches | Two disjoint Odds–Evens tables play to completion. The referee gets both results, and each player sees the events of their own table. | 16 |

Each of the first four games is written separately in each of the nine procedural variants and in each earlier form. The fifth applies the shared isolated product to each form's Odds–Evens program. The components form also spells out that composition in its own API and checks it against the shared version. Domain constants and terminal utility functions are shared so their spelling does not skew the comparison.

## Guarantees and boundaries

- Each request has a nonempty runtime-typed menu. A simultaneous round requests one answer value per player. Several fields can be represented as one tuple-valued action from a finite domain. The interpreter freezes menus and supplies a policy with one role's history.
- Before an interactive run, finite exploration checks that the same authorized local history leads to the same next request signature, named disclosure, or completion. An explicit disclosure may depend on referee secrets. The audit checks all reachable legal modeled paths, including paths a candidate equilibrium would avoid.
- Only a checked transfer changes balances. A unique item can be represented as one unit of its own asset kind. Closed games conserve each kind and prohibit negative prefix balances. An isolated parallel branch can address only its own participants and accounts.
- A utility function evaluates the terminal analyst's record. One can change the market's lying cost without changing a player's available actions. A reward is an analyst record unless the source also delivers an observation.
- These are reference prototypes with executable finite checks. The Python forms require pure host callbacks whose continuations can be replayed. Runtime domain checks and exhaustive reachability supply the current type and progress guarantees. A static type checker, a proof of projection, generated endpoint-specific SDKs, physical timing and strategic refusal are open implementation questions. The clock-free interpreter serializes isolated matches as a schedule that delivers no cross-table observations.

The [design survey](docs/game-programs.md) covers the precedents and the [type-system study](docs/typing-game-programs.md) explains why the checks distinguish menus, observations, resources, and utilities.
