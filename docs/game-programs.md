# Game programs as ordinary programs with player input

## Design judgment

Start with a program that a referee could run by hand. It computes normally until it needs a random draw or a decision. At a decision the text tells the reader who chooses, from which values, what they have seen, and when their answer becomes visible. At settlement it tells the reader who owns what. In the same source, an analyst can state what the resulting play is worth to each player. The same program supports play with humans, simulation under specified strategies, and analysis in which players can deviate.

My preferred design is a small typed procedural language with a primitive for a **joint request**. A request to one player is the common special case. Use ordinary functions, records, variants, loops and early returns for the rest. Elaborate the program to a typed machine that can pause at a request. Give the referee the full machine state and give each player an observation history. Those two interfaces are worth distinguishing even in a first release where all completed moves are public.

The follow-up study works through a private-quality market, a player who controls two fields in one round, and a Monty Hall host whose choice can be strategic. It develops candidate typing rules for observations, progress and spending, with finite checks that distinguish plausible designs. [Typing game programs that people can play](typing-game-programs.md)

A practical starting assumption is a trusted referee, fixed roles during a game, finite choices, exact finite chance distributions, and bounded play for exhaustive analysis. Players can take any legal action. A refusal, deadline, or opportunity to revise a submitted action belongs in the game when it is strategic. A mediated game is already an implementable target for a local process or a hosted session. A trustless realization would require a further argument about the opportunities it gives players.

## What to carry forward from the workspace

| Evidence | Consequence for this project |
|---|---|
| The VegasCore abstract distinguishes the player who controls an input, the observations declared by the game, and the utility supplied for analysis. Its Odds–Evens introduction shows how seeing an earlier submission creates a profitable deviation. [Abstract](../../VegasCore/overleaf/sections/abstract.tex) · [Introduction](../../VegasCore/overleaf/sections/intro.tex) | Keep control, observation, and valuation as independent concepts. Let the author write utility at the relevant source location and erase it for execution. |
| The paper explains why its core has a fixed sequence of decision sites. On its ledger the existence and readiness of an event are observable. Kotlin Vegas infers a dependency graph and introduces commitments and ordered openings for concurrent public actions. [Core language](../../VegasCore/overleaf/sections/intended.tex) · [Vegas language reference](../../vegas/docs/LANGUAGE.md) | Recover branches, loops and early exits. Give source order its ordinary sequential meaning and make simultaneous choices explicit. Two assignments can be data-independent even though one player is meant to see the other's decision. |
| The Kotlin private-value first-price auction already separates settlement, initial funding, and the value of owning the item. Its simplified tic-tac-toe file unrolls eight choices with increasingly long guards and finishes with a draw. [Auction](../../vegas/examples/PrivateValueAuction.vg) · [Tic-tac-toe](../../vegas/examples/TicTacToe.vg) | Keep the auction's economic distinctions. Use actual tic-tac-toe, including its early wins and ninth move, to judge whether the procedural surface earns its keep. |
| The sibling Lean library has an execution protocol for legal joint actions and stochastic transitions. Its information model gives each role a menu determined by its information and proves that menu agrees with legality. Its factored-observation stochastic game (FOSG) packages those two structures and maps a horizon to a game form. [Execution](../../GameTheory/GameTheory/Protocol/Execution.lean) · [Information](../../GameTheory/GameTheory/Protocol/Information.lean) · [FOSG](../../GameTheory/GameTheory/Languages/FOSG.lean) | Target these definitions for mathematical meaning. The FOSG module is noncomputable. Implement the finite stepper separately and establish correspondence on the supported fragment. Count semantic rounds explicitly when translating a horizon. |
| Kotlin's game director can inspect moves for multiple roles. The VegasCore semantic client compiler starts with a supplied equilibrium and a certified runtime and realizes an assessment of a bounded response-menu game. [Director](../../vegas/src/main/kotlin/vegas/runtime/GameClient.kt) · [Equilibrium client compiler](../../VegasCore/docs/semantic-client-compiler.md) | A referee/debugger, a legal endpoint for any player strategy, and a bot implementing a particular strategy each need their own interface and correctness claim. |

## The closest precedents

Gala and Pauly's MPL are precedents for an independently designed language. Pauly shows how little syntax simultaneous player input can require. Gala shows how a branching program can distinguish what the referee records from what a player learns. Use their games as comparison cases. Choose the new language's syntax and semantics by how clearly a reader can follow a game, how a client can play it, and which strategic claims the program supports.

| Work | What the language designer can take from it |
|---|---|
| **Pauly, Mechanism Programming Language (MPL)** | The closest match for a first version. MPL adds simultaneous player-indexed assignment to WHILE. Past moves are visible and each current move is hidden from the other movers until the stage completes. Pauly calls this *almost-perfect information*. His alternating-offer loop is a readability benchmark. His Hoare assertions concern the existence of subgame-perfect equilibria. That is a further layer above declaring the players' utility functions. [Paper, §§2–3](https://arxiv.org/pdf/cs/0211002) |
| **Koller and Pfeffer, Gala** | A close precedent for the broader aim. A game is a branching program with explicit player decisions, chance, and information. Gala uses a Prolog-based language and constructs an extensive form for analysis. Its distinction between world state and player information survives a change to imperative syntax. [Representations and solutions for game-theoretic problems](https://ai.stanford.edu/~koller/Papers/Koller%2BPfeffer%3AAIJ97.pdf) |
| **Gen and probabilistic programming** | Gen's generative function interface lets models be run and manipulated by inference code. The analogous boundary here is a run under a supplied strategy profile. Strategic analysis also needs to replace just one player's entire policy and evaluate the resulting law. [Gen](https://dspace.mit.edu/entities/publication/6538d5bf-2254-4c05-aaae-c687926cf2f6) |
| **GDL-II and OpenSpiel** | GDL-II's rules for legal moves, joint actions and role-specific percepts are an alternative surface for recurring, synchronous games. OpenSpiel's executable state API exposes chance, simultaneous nodes, legal actions, information states, rewards and returns. Both suggest a valuable interface under the language. Large games can expose one transition at a time. [GDL-II](https://cdn.aaai.org/ojs/7647/7647-13-11177-1-2-20201228.pdf) · [OpenSpiel API](https://openspiel.readthedocs.io/en/stable/api_reference.html) |
| **Factored-observation stochastic games and multi-agent influence diagrams** | Kovařík et al. give a stepwise semantics with public and private observations and a correspondence with extensive form under stated hypotheses in the converse direction, including perfect recall and timeability. Koller and Milch make chance, the information available to decisions, and utility dependencies explicit in a graph. An influence diagram is attractive for fixed-shape auctions with independent valuations. Enumerating a tree can discard that structure. [FOSGs](https://arxiv.org/abs/1906.11110) · [Multi-agent influence diagrams](https://ijcai.org/proceedings/2001/139) |
| **Open games and PRISM-games** | Open games give sequential and simultaneous composition a strategic interpretation that accounts for what happens downstream. PRISM-games supplies an executable comparison for finite concurrent stochastic games, with explicit reward objectives. A reusable auction procedure may be followed by resale. A player's incentives in that procedure depend on the continuation. A repeated allocation rule may be evaluated by discounted earnings or by a long-run objective. Make that choice explicit. [Compositional game theory](https://arxiv.org/abs/1603.04641) · [PRISM-games models](https://www.prismmodelchecker.org/games/modelling.php) · [Objectives](https://www.prismmodelchecker.org/games/properties/) |
| **Scribble, z-Tree and oTree** | Hu and Yoshida generate endpoint APIs from projected protocol state machines. z-Tree uses stages for multiplayer economic experiments, including simultaneous decisions. oTree's trust-game tutorial shows how amounts, player screens, synchronization and payoff calculation fit together in a running experiment. Taken together these suggest a compiler-generated protocol with handwritten presentation and decisions. [Endpoint API generation](https://mrg.cs.ox.ac.uk/publications/hybrid-session-verification-through-endpoint-api-generation/) · [z-Tree](https://www.christosaioannou.com/fischbacher-ztree.pdf) · [oTree trust game](https://www.otree.org/docs/en/latest/tutorial/part3.html) |
| **Marlowe and Obsidian** | Marlowe gives concrete semantics to deposits, named accounts, payments and refunds. Obsidian uses ownership, linear assets and typestate. They offer distinct solutions for fungible balances and uniquely owned objects. Both apply to a referee running entirely in memory. [Marlowe](https://link.springer.com/chapter/10.1007/978-3-030-54455-3_35) · [Obsidian](https://arxiv.org/abs/1909.03523) |

Tagiew's general game manager is a particularly close precedent for the referee. One logic-based description directs play with human or artificial players, including hidden information, delays and timeouts, and records the interaction. The paper leaves strategic solving as future work. A test for this project is whether exactly the description that runs the human session can also determine what deviations a solver may try. [General Game Management Agent](https://arxiv.org/abs/0903.0353)

## Composing whole games in parallel

An earlier KFOL manuscript defines an *independent tensor* of two games. Both games are played. Each has its own arena and roles, each decision sees the history allowed within its component, and the composite retains both tuples of terminal goals. The manuscript also defines a sequential product in which the right component can see the left component's moves. A third construction lets the right side learn only that a boundary was reached. These are three different rules for what a client can learn from execution order. The archived source can be read locally with `git -C ../KFOL show 2307361:extensions.tex`, especially lines 429–562 and 793–799. [KFOL's independent tensor](https://github.com/elazarg/KFOL/blob/2307361de0f3120094e87b0c6811cad32b4a663c/extensions.tex#L483-L500) · [The three boundary cases](https://github.com/elazarg/KFOL/blob/2307361de0f3120094e87b0c6811cad32b4a663c/extensions.tex#L793-L799)

This suggests a source construct taking ordinary *game procedures* as operands. Consider a tournament whose rules keep the two semifinals separate until both finish.

~~~text
west, east = parallel {
    match(Alice, Bob)
    match(Carol, Dan)
}
announce(west.winner, east.winner)
return final(west.winner, east.winner)
~~~

Each match can have several rounds, draws and a different finishing time. A player sees the usual progress of their own match. The parent receives two typed results, in source order, after both matches finish. The announcement determines what the finalists subsequently learn. A referee could play out the entire west match first as long as no east decision gains a signal from that choice of schedule. A simple test puts a fresh fair bit in the west match and asks an east player to guess it. With separate players, no prior signal about the draw and no cross-match disclosure, the success probability is one half under every guessing policy. Showing the bit to the east player before the guess makes success probability one achievable.

For a first design, admit disjoint participants and separately allocated spending authority in the branches. Both can read the starting tournament rules. Each can spend its own stake. The caller can combine the results, compute a bonus for a joint outcome, or fund the final. Independence of observations alone licenses no claim that the two equilibria or reward laws factor. If Alice plays on both boards, she remembers both experiences. The faithful combined client needs a rule for when each observation reaches her and may coordinate her two decisions. KFOL's draft treats identifying roles and aggregating their goals as operations of their own. Its Battleship sketch illustrates why the rule that ends the entire game on the first fleet sunk also needs to be specified. [Role identification](https://github.com/elazarg/KFOL/blob/2307361de0f3120094e87b0c6811cad32b4a663c/extensions.tex#L564-L590) · [Battleship](https://github.com/elazarg/KFOL/blob/2307361de0f3120094e87b0c6811cad32b4a663c/extensions.tex#L720-L732)

A simultaneous bid is one round ending in one tuple of actions. An independent parallel match starts two entire procedures and ends in a pair of results. Two single-choice branches with disjoint bidders can implement a joint bid when the enclosing procedure publishes the pair at the agreed boundary. Keeping the concise joint-request syntax also covers games where the author simply wants to collect one move per role. If whole-game parallel composition is available from the outset, the early public-information convention needs a scope: moves can be public at their own table while the other table is still playing. General private cards and selective disclosure can still come later.

The current KFOL development gives a more direct precedent for the one-round case. Its typed round accepts one action per role and selects a continuation for the whole tuple. Its separately named *parallel sum* plays a sealed two-bit round and selects at most one of two continuations. The older tensor is the relevant precedent for running both games. [Round datatype](../../KFOL/KFOL/Definitions/Rounds.lean) · [Sealed rounds and the scalar parallel sum](../../KFOL/overleaf/sections/appendix-sealed.tex)

## Four ways to write the same game

Consider two players trying to occupy one open space. Each chooses Stay or Enter. A sole entrant gets the space. If both enter, a fair coin decides the occupant. A player values occupying it at 3 points and incurs a cost of 1 whenever they enter. The game requires chance **after** the choices in the contested case. Publishing the coin before the choices gives players a new signal.

| Source design | What the author writes for the contest | Where it works well, and what it costs |
|---|---|---|
| **Typed procedure with game effects** | `a, b = simultaneous { A: StayOrEnter, B: StayOrEnter }`, then `match (a,b)`. In the contested branch, `sample(fair(A,B))`. | Reads in playing order. A loop or helper reuses the same commands. A compiler needs a representation of suspended control and typed local variables for replay, analysis and projection. |
| **State machine with a joint transition** | Define `active(Open) = {A,B}`, `menu(Open,p) = {Stay,Enter}`, and `step(Open,(Enter,Enter)) = uniform(Won(A),Won(B))`. | Excellent when the game repeats a transition rule, or a solver frequently clones states. A one-off sequence such as offer, accept, settle requires named phases and carried fields. Global state and player information need distinct types. |
| **Global protocol projected to roles** | Each entrant sends a decision to the referee. The referee gathers both, resolves the contest, and sends the result. Each player's local protocol permits one send followed by receipt of the result. | The strongest starting point when who must communicate with whom is the subject. Routine arithmetic and allocation need a data language alongside the protocol. A projection must specify which branch distinctions each recipient can observe. |
| **Composable game components** | Compose `Decision(A) ⊗ Decision(B)` with a stochastic resolver and an outcome valuation. | Makes simultaneous composition and reuse in different incentive contexts explicit. An author tracing a stateful board game must understand component interfaces, including how later utility feeds back into earlier choices. Ordinary functions suffice for many rule-reuse cases. |

A host-language embedding is a separate choice from these four. A shallow library with typed callbacks gets to playable examples quickly. A Lean embedded syntax could reuse finite types and express proof obligations. Opaque host continuations make a static protocol extractor, persistent suspended games, and readable diagnostics harder. My choice for this project is a **deep embedding or small standalone front end** that produces the same first-order typed syntax. By deep embedding I mean representing even the branches as typed data the compiler can inspect. Use stable control locations, explicit bound variables and inspectable branch successors. A typed request/continuation model is useful for explaining the interpreter even if its storage representation is a program counter and locals. [Interaction trees](https://arxiv.org/abs/1906.00046)

## A candidate language contract

**Ordinary computation.** Records, variants, exhaustive matching, finite collections, pure functions, local mutation and bounded iteration have their usual meanings. The game controls chance through `sample` and interaction through `choose`. Helpers that perform these operations declare a game effect. Pure helpers can compute legal squares, resolve a tie, or value a final allocation. Pure code has no access to clocks, input streams or ambient randomness. A game procedure may call another game procedure and resume with its result. The caller supplies the eventual strategic context.

**Input.** `choose p from M` requests a value of the type of the nonempty menu `M`. A joint request takes a record of role-indexed menus, which may have different types. It freezes the pre-round state, obtains one answer per participating role, and resumes once with the whole record. The joint answer has product type. A player who chooses two quantities with a shared budget receives one structured menu of feasible pairs. Two players who can both claim the same lot each receive a legal claim action. The resolver handles the collision. A peer's submission never causes a menu to shrink midway through the round. Missing answers leave the reference interpreter waiting. Games where opting out pays something expose it as a choice.

**Observations.** In the initial language completed choices, draws and outcomes are public, while pending peer answers are hidden. Pure implementation steps do not introduce observations. A strategy receives the public events and its own past decisions in order. Give events a recipient field internally from the start. Extending this to a deal of private cards changes who receives the draw. It should leave the types of `choose`, the strategy API, and the settlement engine usable. Distinguish the authority that supplies a value, the parties that learn it, and the parties whose preferences depend on it. A card can be drawn by chance, seen by Alice, and affect Bob's utility.

**What the author describes.** In a sealed-bid auction, ask Alice and Bob for bids in one simultaneous round. Both see the bid range. Each knows their own bid once submitted. When the round closes, the game can announce the pair of bids, or, with selective disclosure, announce just the sale price and winner. Simultaneity answers whether Bob can react to Alice's bid while bidding. The announcement answers what Bob can use in a later round. These are independent rules.

An *information set* belongs in the derived analysis. It groups decision histories that the acting player cannot distinguish. Under perfect recall, the exporter can form those groups from the requests, observations and own actions the player has experienced. The same bid request can belong to different groups if Bob saw different private valuations earlier. Conversely, two different branches in the referee's procedure can produce the same experience for Bob. This lets the game author describe dealing a card, requesting a bid or announcing a winner without naming groups of possible executions.

**Assets.** Give each asset kind its own unit. A game starts with an explicit endowment or authorized escrow and may pay only from it. Use a conserved ledger for fungible quantities and an owner for each unique item. For closed games the total supply of each kind before and after a transition agrees and balances stay nonnegative. If a game needs issuance or consumption, model that authority and operation. A numeric bid is an amount, freely copyable. A transfer is a checked change of ownership. For the first implementation I would use opaque funded accounts and checked transfers. Linear handles are a plausible source-level extension when prizes themselves move through several reusable procedures. Linear typing alone does not prove that a split preserves the quantity.

**Rewards.** A reward records an increment in a named, typed stream, indexed by player and game stage. Examples are points scored, effort spent, and rounds survived. An economic transfer may imply a reward under a particular model. The mechanism should record that relation once if intended. A reward log is available to the analyst. Showing a score to a player is an observation with specified timing. In a discounted game, discount once per **declared game period**. Splitting a helper into two calls or sampling a tie-break must preserve the discount on subsequent earnings.

**Utilities as in-program assertions.** Write `utility p = expression` as a pure specification attached to an outcome, with access to relevant inputs, final ownership and named rewards. It asserts how the model values that play. Erasing it preserves legal play, observations, and payouts. A first checked fragment can demand a total numeric valuation for every player at every terminal outcome of a game submitted for expected-utility analysis. A game form can run before anyone supplies those valuations. Reusable procedures may return outcomes for the enclosing game to value. Utility can also be a parameter, e.g. the value of a particular prize. If the intended use is to assert only inequalities over unspecified preferences, that calls for a family of admissible utility functions and quantification over that family. Numerical equilibrium claims then need explicit assumptions about risk. A boolean property such as “truthful bidding is weakly dominant” is a separate query against the declared utility and deviation model. Neither type of assertion filters executions.

**The mathematical reading.** A strategy for player i maps a history of that player's observations and own actions to a distribution over the legal menu there. Define it even away from the path predicted for actual play. Given one such policy per role and an initial distribution, interpreting the program induces a law of traces. Expected terminal utility under that law gives the usual finite-game payoff. Hold the other policies fixed and replace i's whole policy to evaluate a unilateral deviation. Private randomization at a joint request uses independent random draws conditional on the players' information under an ordinary behavioral profile. Correlation can still arise through earlier observations or correlated private types. A mediator issuing privately correlated recommendations is a different game input and should be expressible when private signals arrive. With zero player requests the same interpreter gives the ordinary generative probabilistic-program special case.

## Four pressure tests

The examples are proposed source notation. Helpers such as board updates, resource operations and summation have the contracts described in the text. Each example tests a different part of the design.

### 1. Simultaneous choices inside an ordinary loop

~~~text
game OddsEvens(Even, Odd, rounds: Nat):
    for t in 0 ..< rounds:
        e, o = simultaneous { Even: Bit, Odd: Bit }
        point = if e == o then 1 else -1
        reward Even.points += point
        reward Odd.points  += -point

    utility p = sum(p.points)
~~~

One round has four terminal action pairs. Equal bits score +1 for Even and unequal bits score +1 for Odd. Independent fair bits give each player expected utility zero and neither can gain by changing their bit distribution. If Odd sees Even's bit before choosing, Odd can always choose the opposite bit and get +1. A renderer, a solver export and a hosted game must agree about this difference. An extensive-form export may serialize the two choices internally by putting both of Odd's decision nodes in one information set with the same two actions. In the *sequential* variant the same two Odd nodes belong to distinct singleton information sets, one for each visible bit. Two `choose` statements should express exactly that variant. The scoring rule and its four terminal values are identical in both games. [VegasCore motivating example](../../VegasCore/overleaf/sections/intro.tex) · [Gambit extensive form](https://gambitproject.readthedocs.io/en/stable/gui.efg.html)

The loop also exposes a choice of objective. Replacing the last line with a discounted sum over rounds changes how much future points matter. It does not create a currency or require changes to the clients' allowed actions.

### 2. Actual tic-tac-toe

~~~text
game TicTacToe(X, O):
    var board = Board.empty(3, 3)
    for turn in 0 ..< 9:
        p = if turn.isEven then X else O
        square = choose p from board.emptySquares()
        board.place(p, square)
        if board.hasLine(p):
            return Won(p)
    return Draw

    utility p on Won(q) = if p == q then 1 else -1
    utility p on Draw   = 0
~~~

Here the utility clauses specify both return variants regardless of where the return occurs. A menu contains squares that are empty on the current board. A validated selection can have a type indexed by this request, so it cannot be reused on a later turn. A simple first implementation validates the square at the referee boundary and passes a checked value to `place`. The loop bound follows from placing one mark per move. Every active turn has a nonempty menu and play stops immediately on a win.

As an independent check, exhaustive enumeration from the empty board, with X first, distinct squares, and no symmetry reduction, produced 131,184 X wins, 77,904 O wins and 46,080 draws. These count complete move histories. They make a more discriminating interpreter test than checking that some run finishes in a draw. A generic human client can render the list of legal coordinates. A board widget can use the same public board and typed request.

### 3. A second-price auction with an actual prize

This example uses the **later private-observation extension**. Its public-values version works with the initial language by publishing both draws. The seller has authorized transfer of one lot, each bidder has authorized spending up to two coins, and role A wins ties. `funded` denotes assets already placed under the referee's authority by setup. An auction with a participation choice would put that choice before this procedure.

~~~text
game Auction(A, B, Seller)
    funded { A: 2 Coin, B: 2 Coin, Seller: Lot }:

    va = sample uniform({1, 2}) visible to A
    vb = sample uniform({1, 2}) visible to B
    a, b = simultaneous { A: 0..2 Coin, B: 0..2 Coin }
    winner, price = if a >= b then (A, b) else (B, a)

    transfer price from winner to Seller
    transfer Lot from Seller to winner
    return Sold(winner, price)

    utility A = units(coinChange(A)) + (if owns(A, Lot) then va else 0)
    utility B = units(coinChange(B)) + (if owns(B, Lot) then vb else 0)
    utility Seller = units(coinChange(Seller))
~~~

The pure function `units` converts a signed coin amount to its numeric value in one-coin units. Bidder valuations use the same utility scale. Unspent funds remain the bidder's property and are released on close. `coinChange` is the difference from that bidder's starting endowment. Here bid pairs are disclosed only after both submissions are final, as in the public-round default. Each raw draw goes only to its owner. A published bid can still convey the valuation, for example when a bidder is known to bid truthfully. A variant disclosing only winner and price would also change the bid-result recipients. Explicit terminal disclosure matters when the auction is called from another game.

For values (2,1) and bids (2,1), A gets the lot, the seller receives one coin, balances are (1,2,1) for (A,B,Seller), and utilities are (1,0,1). Changing A's value from 2 to 1 with the same submitted bids reduces A's utility to 0 and preserves the settlement. For a bidder of value v facing bid b, winning gives v − b, losing gives 0, and a tie at v = b is immaterial to utility. Truthful bidding is therefore a best response to every rival bid. Some alternative reports always tie it in this discrete auction. An independent enumeration checked both roles, both values, all three opponent bids and all three own bids. The largest gain over truthful bidding across those 36 comparisons was zero. The proof uses the rival's bid as the price. Replacing just the payment rule by first price makes shading profitable. A with value 2 facing bid 0 can win a tie at 0 and save two coins compared with bidding 2. [Kotlin first-price example](../../vegas/examples/PrivateValueAuction.vg) · [Paper's second-price example](../../VegasCore/overleaf/sections/intended.tex)

### 4. A stochastic game with more than two players

Consider a shared channel. Each sender has a battery. A sender can wait or spend one charge to transmit. Exactly one transmission can succeed in a slot, and even a sole transmission can be lost. This adapts the concurrent channel example in PRISM-games. The quantities here are successful deliveries and spent charge. Their relative value is a utility assumption. [Concurrent channel model](https://www.prismmodelchecker.org/games/modelling.php)

~~~text
game Channel(senders: Players, slots: Nat):
    var charge = map(p in senders => 2)
    for t in 0 ..< slots:
        actions = simultaneous for p in senders:
            choose p from (if charge[p] > 0 then {Wait, Send} else {Wait})
        tx = {p in senders where actions[p] == Send}
        for p in tx:
            charge[p] -= 1
            reward p.effort += 1
        if tx.size == 1 and sample(bernoulli(3/4)):
            reward tx.only().delivered += 1

    utility p = 3 * sum(p.delivered) - sum(p.effort)
~~~

The loop generalizes a fixed tuple of simultaneous answers to a map indexed by a finite group of roles. The guard short-circuits, so the draw occurs only for a sole sender. For one slot a sole sender has expected net utility 5/4, two senders each get −1, and a waiting sender gets 0. That makes collision resolution directly observable in the analysis. For many slots a solver can exploit the current battery vector and remaining horizon when evaluating suitable state-based policies. The source semantics still permits policies that remember earlier public play. Discounted delivery, hidden channel noise, or a public cheap-talk phase before sending are distinct variants, each requiring a local edit to the game.

## Clients and the observation boundary

A game compiler can generate clients at three levels of ambition.

1. **A generic playable client.** From each request derive its role, the presentation data visible to that recipient, its action schema and its legal values. Render an enum as buttons or a board square through a custom widget. A bot supplies a policy through the same request API. This works even when an earlier choice determines the next request.
2. **A role-specific typed endpoint.** Project an inspectable procedure into the states visible to each player. For the auction, the bidder receives its value, submits one bid, then awaits the published result. A `BidRequest` carries a one-use reply capability. The referee validates role, request instance, admissibility and phase, and treats duplicate deliveries of the same accepted submission idempotently. This admits hand-written clients. A generated widget is one consumer.
3. **A strategic client.** Fill the decision callback with a supplied policy, or with one computed for a supported game and objective. It needs actions for every reachable request under the allowed deviations of others. A claim of sequential rationality requires additional off-path strategy and belief conditions. Endpoint protocol conformance establishes communication properties. A claim about incentives requires an analysis of utility and deviations. [Hu and Yoshida](https://mrg.cs.ox.ac.uk/publications/hybrid-session-verification-through-endpoint-api-generation/) · [VegasCore's client theorem scope](../../VegasCore/docs/semantic-client-compiler.md)

For example, the projected interface for a bidder could look like this. A bot can implement the same handler as a human UI. The type of the answer depends on the request. The transport can validate the request token at runtime in a language without linear types.

~~~text
onBid(request: BidRequest, view: BidderView) -> WaitingForResult:
    bid = strategy.choose(view, request.menu)
    return request.submit(bid)

onSold(result: Sold, view: BidderView) -> Done
~~~

A good projection test uses two histories differing only in the rival bidder's private value. Given the same own value, a bidder should receive the same bid request, menu, identifiers as observable data, and sequence of prompts. A hidden branch that sends one of two visibly different menus discloses the branch. The compiler can merge locally indistinguishable branches, require an explicit observation, or report that the requested projection fails. If a game's rules conceal whether a square is occupied, offer the player `Attempt(square)` and specify what a failed attempt costs and reveals. Quietly removing occupied squares from the menu implements a different game. This condition applies to the arrival of a prompt, balances and reward notifications as well as to their payloads. [Local menu adequacy](../../GameTheory/GameTheory/Protocol/Information.lean) · [GDL-II percepts](https://cdn.aaai.org/ojs/7647/7647-13-11177-1-2-20201228.pdf)

A mediated server can collect simultaneous replies in any arrival order, show each responder an acknowledgment of their own submission, and release the joint result only when complete. The source assumption is that players receive only the modeled signals before deciding. A progress counter showing how many peers have submitted, an option to withdraw after seeing an acknowledgment, or a clock correlated with a private branch may give a player more strategies. If elapsed time is part of the intended game, expose it as a signal. Exact realization of arbitrary imperfect-information games with observable clocks has substantive limits. [Timeability of extensive-form games](https://arxiv.org/abs/1502.03430)

## From a readable program to an analyzable one

A small executable core could run deterministic statements until it reaches a draw, a joint request, or a returned outcome. Resource changes, reward records and declared observations accumulate along the run. A live runner takes one branch. An exact explorer forks at a finite draw or decision and snapshots the continuation. A solver exporter groups decisions by the player's observation and own-action history. A source location identifies a decision in the code, but cannot by itself identify an information set. Conversely, exposing the full machine snapshot to a bot would give it a stronger policy than the exported game allows.

| Question | First appropriate analysis | Limit to record |
|---|---|---|
| Can a terminal branch overspend? Does a win always stop play? | Check primitive transfers and invariants at each step. Exhaustively explore the small finite instances. For generic sizes, prove an inductive invariant. | Finite samples or a successful playthrough establish neither universal property. |
| What happens under these player policies? | Fix the profile and enumerate the probability law, or simulate and estimate a statistic. | A trace law under one profile does not determine available deviations. |
| Is truthful bidding weakly dominant? Is this an equilibrium? | Compare unilateral alternatives at fixed opponent behavior for the stated solution concept. Small finite games can export to Gambit. An OpenSpiel adapter can expose states lazily. | Dominance quantifies over the opponents' strategies. Nash fixes them to the candidate profile. Best responses with private information must use legal player-local policies. |
| Is there an exploitable dependency or a profitable deviation in a repeated game? | A fixed decision skeleton may admit a factored influence diagram. A public-state concurrent game with rewards may fit PRISM-games. | Check which observations, menus, utility aggregation and solution concept the target supports. Joint actions are not automatically simultaneous observations in a serialized target. [MAIDs](https://ijcai.org/proceedings/2001/139) · [PRISM-games](https://www.prismmodelchecker.org/games/) |
| What happens with unbounded bargaining, quitting or play without absorption? | Give infinite plays an explicit evaluation and require conditions for its existence. Compare finite-horizon, discounted or long-run criteria only where justified. | A finite stepper can execute a prefix. A cutoff changes the strategic question. Uniform equilibrium across sufficiently long horizons is another distinct property. [Sibling UniformEquilibrium project](../../UniformEquilibrium/README.md) |

For a first correspondence result, show that for **every** legal profile the finite source interpreter and its game export induce the same law on player-visible histories, menus, resource outcomes and rewards, and the same expected utilities. Include a mapping back from exported player strategies to source strategies on the relevant histories. This is what excludes an exporter that adds an illicit contingent choice while reproducing the honest simulation. A sound account of a distributed implementation would further need to specify the messages, delays and deviations available in that implementation. [VegasCore's distinction between play and deviations](../../VegasCore/overleaf/sections/intro.tex)

## Which decisions to settle first

I would first write Odds–Evens and tic-tac-toe as procedures, play them through role-local clients, and derive an extensive game from the same requests. Check that permuting arrival order preserves the joint round, that the sequential Odds–Evens variant has the additional profitable response, and that the board interpreter produces the terminal-history counts above. Add the funded public-values auction next and check conservation separately from truthful bidding. Then add private draws and require the two bidders' projected views to pass the indistinguishability test. This ordering exercises simultaneity immediately and the future visibility boundary before specializing any client to hidden information.

Two design choices deserve experiments before committing to syntax. First, write the same auction as an ordinary procedure called by a resale game. Can the caller reuse allocation and settlement and supply a new utility without duplicating the auction? Second, try a game where which request occurs depends on hidden information. Does a generic request renderer reveal exactly what the rules allow, and can a generated static endpoint express the same experience? If either takes infrastructure visible on every line of the source, simplify the surface before broadening the backend set.
