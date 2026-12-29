# Typing game programs that people can play

A game definition should tell the referee how to run a play and tell each participant what they can do. These are different perspectives on the same procedure. A third perspective, the analyst's, can see an entire play and ask what a player could gain by behaving differently. The language gets simpler if these perspectives have different types and share one definition of a move.

My recommendation is to specify **one decision per player per round**, whose answer may be a structured value. Derive the usual single-player move from a one-player round. Give each request a type that the recipient can interpret from their experience *before* the request. Give the referee separate authority to disclose a fact, transfer an asset, or record a reward. Most code between these operations can use ordinary values and functions. Game-theoretic properties, including honesty, are questions about this well-typed program.

This is a proposed design for finite, mediated games with perfect recall. The notation below is illustrative. The numerical results come from independent exact finite models. The type judgments and compiler properties are proposals. The broader design alternatives, including Gala, Pauly and KFOL, are in the [original survey](game-programs.md).

## Start with a game that needs several features at once

A seller owns a good. A buyer has put one coin in escrow. The good is equally likely to have high or low quality. Only the seller learns the quality before play. The seller makes a claim, and the buyer decides whether to buy at the posted price. A seller who misrepresents the quality incurs a personal disutility of k. The good is worth two coins to the buyer if high and zero if low. The seller assigns it no residual value.

~~~text
game Market(Seller, Buyer; lot: Item, funds: Escrow<1 Coin>, k: Nonnegative):
    itemId  = lot.id
    quality = deal Seller from uniform({Low, High})
    claim   = move Seller from {Low, High}
    answer  = move Buyer from {Buy, Pass}

    if answer == Buy:
        pay 1 Coin from funds to Seller
        give lot to Buyer
    else:
        give lot to Seller
    refund funds to Buyer

    utility Seller = units(netCoins(Seller)) - k * indicator(claim != quality)
    utility Buyer  = units(netCoins(Buyer)) + indicator(owns(Buyer, itemId)) * worth(quality)
~~~

Here `itemId` is a copyable identifier captured on entry. The operation `give` consumes the authority to allocate the item. Net cash is measured relative to the pre-escrow endowment. A refund closes the account, including when its remaining balance is zero. At the branch join the escrow has remaining balance zero or one. The local binding can hide this index as “some remaining balance n” because `refund` accepts `Escrow<n Coin>` for every n. Both paths still return one spend authority to the join. A checker that requires identical numeric balances on both paths would reject a natural settlement. Both moves publish their answers to this table when complete. The buyer sees the claim. A buyer's belief about quality can legitimately change as a result. The terminal analysis can read the quality even in a game that never sends it directly to the buyer.

Three small edits have different meanings.

| Edit | What changes |
|---|---|
| Replace the seller's move with `announce quality to table`. | The referee certifies the quality. The seller loses the opportunity to lie. Even an identical transcript under truthful play hides that strategic difference. |
| Replace the buyer's menu with `{Buy, Pass} if quality == High else {Pass}`. | The menu reveals quality before the decision. Reject this as a buyer-local request. If disclosure is intended, write the disclosure where it occurs. |
| Increase k from 0 to 2. | All legal plays, transfers and client protocols remain available. The incentives change. If k were a monetary fine, the program would need an authorized funded payment and rules for what the players learn about it. |

Against a buyer who purchases exactly on a high claim, a low-quality seller gains (1-k) from lying. A high-quality seller prefers truth. Against truthful reporting, buying high and passing low is a best response. Thus the truthful profile is an equilibrium for k ≥ 1. With the fair prior the maximum *ex ante* gain from a seller deviation is max(1−k, 0)/2. Enumerating all four deterministic reporting policies and all four deterministic buying policies reproduces these best-response calculations. The endpoints should allow every one of those policies to play. This example uses the informed sender and strategically interpreted message familiar from signaling games. [Crawford and Sobel, Strategic Information Transmission](https://econweb.ucsd.edu/~vcrawfor/CrawfordSobel82EMT.pdf) · [Exact checks](../research/interaction_checks.py)

## Which constructs earn their place?

| Authored operation | Meaning and useful equivalences |
|---|---|
| `sample D` | The referee draws from an explicitly specified distribution. Drawing once and reusing the value preserves correlation. Drawing twice from fresh randomness can produce different values. |
| `move p from menu` · `round { p: menu, q: menu }` | Build typed requests, collect one answer per participating player from a common pre-round state, and resume with the answer record. The public form publishes the completed record to the table. A one-entry round gives the ordinary move. |
| `announce e to group` | The referee delivers this expression to these recipients at this point. This can release a derived result such as a price while keeping its inputs private. A private deal combines a draw with delivery to its owner. |
| `pay`, `give`, `refund` | Library operations on funded accounts and owned items. The asset API alone may change ownership. Its receipt policy specifies who learns the amount and when. |
| `reward` · `utility` | Record a stage event, then state a preference over outcomes or histories. A utility clause is pure and erasable from play. An explicitly displayed score is an observation. |
| Procedure call · `parallel` | A call passes typed parameters and returns a value to the calling referee. An isolated parallel block takes disjoint participants and spending authorities and returns both results. The caller specifies publication and the objective of the combined game. |

**A useful internal factoring is to make the request a value.** An inert request describes its owner, action schema and menu. It can be built with records or by mapping over a public roster. One effect collects a group of these descriptions. In the expanded private-information language, collection gives each mover its own answer and binds the result at the referee. The separate publication effect explains both ordinary public moves and auctions that reveal only the price. In a public-only first version the collection-and-publication pair can be a single surface operation. Use `sample` with the public-result convention of that fragment. The later `deal` uses the internal draw without the public delivery. This avoids annotating every line of a board game with an audience.

Applicative composition is a good model for assembling requests whose shape is fixed before any answers arrive. It supplies no game rule about observation. Moving two adjacent public turns into the same collection, even when their menus have no data dependency, removes the second mover's ability to respond to the first. A selective applicative can expose a static inventory of *possible* requests under branching. Sending all of those requests changes who gets to act. Keep the source's order and round boundaries. [McBride and Paterson, Applicative Programming with Effects](https://doi.org/10.1017/S0956796807006326) · [Mokhov et al., Selective Applicative Functors](https://doi.org/10.1145/3341694)

## What the type checker needs to know

Separate ordinary data, **evidence of what each player has received**, and **authority over assets**. A referee may know a reserve price, a bidder may know their own cash balance, and the escrow service may have the authority to transfer the cash. No one of these facts implies either of the others. Evidence of a received value can be reused. Spending authority cannot be duplicated. The following are implementation judgments. Most can be inferred around the ordinary source notation above.

| Construct | Proposed typing rule | Example accepted or rejected |
|---|---|---|
| A request to p | Its presence, meaningful label, serializable action type and menu must be determined by p's declared pre-request view or by an explicit observation delivered before it. Check that every enabled menu is inhabited and agrees with the referee's admitted actions. | Accept `0..myBudget` when the player knows their budget. Reject `0..rivalReserve` while the rival reserve is hidden. Reject `1..myBudget` at zero even though the budget is locally known. |
| A group of requests | Determine the participants and each local schema before accepting any replies. Use one possibly dependent answer record per strategic player. Every tuple of individually legal answers must have a continuation. | Two players can both contest the last seat. Resolve the collision after collection. A player dividing three tokens between two contests gets a single menu of pairs with sum at most three. |
| A conditional | Ordinary private computation is unrestricted at the referee. At a branch guarded by a secret, compare what each uninformed endpoint must see and do. It must be able to follow the same projected interaction until an authorized observation distinguishes the paths. | A private distinction may change the internal bookkeeping while both branches ask Bob the same question. A distinction that only sometimes asks Bob to play discloses itself. A conservative checker can require common visible code to be factored outside the branch. |
| A disclosure | A deliberately published expression can use referee data. Record the value, recipients and occurrence in the declared observation history. A recipient must also know any type indices required to interpret the message. | Revealing the winning bidder need not reveal all bids. Sending a `Vector<Card, hiddenHandSize>` whose length appears on the wire also reveals the size. Expose that size deliberately or use an interface with a genuinely fixed visible shape. |
| An asset operation | Asset kinds must agree. An owned lot has exactly one destination on each branch. Paying q requires q ≥ 0 and a source balance of at least q at that prefix. Check refund or residual ownership on every exit. | In a capped second-price auction, price ≤ winning bid ≤ winner's escrow discharges solvency. A surcharge of one overdraws the winner when both bid the cap. Debits and credits still sum to zero. |
| A utility assertion | A pure, total expression at the enclosing analysis boundary may read the outcome, private types and rewards. Erasing the expression preserves the play and its client observations. A procedure with several exits must cover each outcome variant when analyzed as a closed game. | The seller's lying disutility is legal. Branching a later client request on an erased utility would give the annotation an operational meaning. Make the underlying game quantity and its disclosure explicit if the rules use it. |

A minimal internal signature makes the separation concrete. Here `v` is the role's history at the boundary, including disclosures already delivered, and the schema and its displayed alternatives are functions of `v`. The family is defined even when two possible histories reach different lines in the game code.

~~~text
nextPrompt[p] : (v : View[p]) -> Option<RequestSchema>
reply[p]      : (v : View[p], s : RequestSchema) -> Dist<ValidAnswer(s)>
resolve       : (world : RefereeState, answers : LegalRound(world)) -> Next
~~~

At a live request the runner calls the policy with `s = nextPrompt[p](v).value`. In the finite fragment a schema supplies an action type, a validator and a nonempty menu. The referee must prove that the accepted replies are exactly those carried by its local component of `LegalRound(world)` at every compatible boundary. `Dist` describes a behavioral policy for analysis. A human can supply a single validated answer. The strategy signature provides no argument for a rival's private state. A transport token identifies the current request to the server and is subject to the same observation check as any other field.

The menu rule has a subtle implementation requirement. Group histories by what p was meant to know **before generating the prompt**. Grouping after adding the generated menu to the view would certify its own leaks. A hidden reserve of one or two, with the same public history in each case, is enough to falsify such a check. Include histories reached by low-probability draws and legal deviations. A contract that spends correctly only when everyone bids truthfully is an ill-funded contract.

There is direct precedent for these judgments. Bocchi et al. distinguish *history sensitivity* (a participant has enough information to meet a constraint) and *temporal satisfiability* (choices leave a viable continuation). The local GameTheory definitions independently separate information-local menus, agreement with legality, and progress. KFOL explicitly checks visibility of dependencies in a communicated type. Toninho and Yoshida can transmit accompanying witnesses to make a dependent message interpretable. In a game, adding that witness can change the game. Specify it in the observation rule. [Multiparty contracts](https://mrg.cs.ox.ac.uk/publications/a-theory-of-design-by-contract-for-distributed-multiparty-interactions/concur.pdf) · [Execution protocol](../../GameTheory/GameTheory/Protocol/Execution.lean) · [Information-local menus](../../GameTheory/GameTheory/Protocol/Information.lean) · [KFOL disclosure rules](../../KFOL/overleaf/sections/disclosure.tex) · [Dependent endpoint projection](https://mrg.cs.ox.ac.uk/publications/certifying-data-in-multiparty-session-types/main.pdf)

### Choosing an information-flow discipline

**Reader annotations on every value** catch direct misuse and are simple for straight-line code. Types such as “known to Seller” help define a role-local expression context. Their limit is control flow. Both arms of a private conditional can produce a `Bool`, while the decision to send one, or its distribution, discloses the condition.

**Location-aware choreography** makes the delivery and the recipients explicit. MultiChor uses multiply located values and enclaves to control which parties need to learn a branch choice. Wys⋆ specifies multiparty computations using both results and traces of observable events. A reference referee can borrow those two ideas without requiring its source author to write distributed code. A projected game endpoint must learn exactly the branch distinctions authorized by the game. Automatically sending a branch tag to make projection succeed can hand a bidder a profitable signal. [MultiChor](https://arxiv.org/abs/2406.13716) · [Wys⋆](https://link.springer.com/chapter/10.1007/978-3-030-17138-4_5)

**I would combine a local context for each recipient with explicit referee releases and projected decision requests.** Use ordinary scope for values and infer the reader evidence of pure expressions from their inputs. A role can use the values in its own history to select *any* legal answer. The game declares who receives that answer. This permits signaling, including deception. An authorized release can reveal an expression of private data. Its audience need not gain access to its arguments. The compiler's obligation is to preserve the authorized transcript under every legal policy. Inferring a value from an announced price or from an opponent's strategy is part of playing the game. Delimited release supplies a precedent for being precise about which function of a secret may be disclosed. [Sabelfeld and Myers, A Model for Delimited Information Release](https://www.cs.cornell.edu/andru/papers/isss03.pdf)

A first implementation can check reader sets, data and control dependencies, and structural agreement of local protocols. For a bounded finite game it can also compare projected behavior when a syntactic check is inconclusive. Comparing only method names or event supports is insufficient. A displayed bit with probability 1/3 on one hidden branch and 2/3 on another has the same type and support in both. Even comparing marginals fails. Suppose the endpoint sends a fair pad followed by the pad XOR a private bit. Each transmission is fair on its own. Their pair determines the bit. To authorize such a signal, specify its law or its construction in the game. To validate an implementation, compare the *joint* player-visible transcript with the specified one. Wys⋆'s distinction between values and observable traces, and the interpreted-systems tradition of making actions functions of local state, are complementary guides. [Wys⋆](https://link.springer.com/chapter/10.1007/978-3-030-17138-4_5) · [MCMAS](https://link.springer.com/article/10.1007/s10009-015-0378-x)

## Four interactions that should influence the core

### One owner can coordinate several answers

Ana submits two bits x and y. Bob simultaneously submits a bit g. Ana wins precisely when x = y = 1−g. A policy that picks 00 or 11 with equal probability secures 1/2. Bob can cap Ana's win probability at 1/2 by guessing fairly. If a generated client forces independent draws for Ana's two fields, with probabilities p and q of zero, its guarantee becomes min(pq, (1−p)(1−q)). This is at most the geometric mean, √(p(1−p)q(1−q)), hence at most 1/4. Independent fair bits attain the bound.

A serialization with two fields is fine. Two separately sampled policy callbacks silently reduce Ana's strategy space. The endpoint should receive one record-shaped request and may coordinate its components. Separate strategic players may still act dependently through common earlier signals. Under ordinary behavioral strategies their *fresh private draws* factor conditional on the full pre-round history. Probabilistic independence merits its own reasoning and cannot be inferred from having two variable names or two pieces of state. [A Probabilistic Separation Logic](https://arxiv.org/abs/1907.10708)

### The same menu can belong to a player or to chance

In Monty Hall the guest picks door 0. The host knows the car location and must open a different door showing a goat. The menu `unopenedGoatDoors` is meaningful in the host's view. If the car is behind door 0, let t be the probability the host opens door 2. If it is behind door 1 the host must open 2. With the car behind 2 the host must open 1. With a uniform car location, switching always wins with probability 2/3 before seeing the opened door. Conditional on seeing door 2, switching wins with probability 1/(1+t). That conditional probability can be 1, 2/3 or 1/2 under three perfectly legal host policies.

This gives a design rule for generalizing probabilistic programs. A distribution belongs to `sample`. A menu belongs to a player request. Both have typed outcomes and can use the same pure function to construct their support. Assigning a uniform distribution to a player because a simulation needs a default belongs in the *supplied policy*, outside the game. Otherwise the analyzer would fix exactly the strategic discretion that can explain an observation. [Vegas Monty Hall example](../../vegas/examples/MontyHallChance.vg) · [Finite calculations](../research/interaction_checks.py)

### Parallel composition needs three separate checks

For two disjoint semifinals, each branch may see the common tournament rules, select actions using its table's history, and spend its assigned stake. Both typed results return to the referee. In checking the composition, ask three independent questions:

1. **Who acts and remembers?** If one person occupies roles in both branches, two independently projected clients can understate the player's memory and ability to coordinate. Either supply one joint decision at explicit stages or use distinct participants for the isolated-match construct.
2. **What observations cross?** A public random draw before the matches can correlate both results. A live scoreboard inside one match can reveal the other match's progress. Only the former is admitted by the isolated composition with shared initial public data. Conditional independence of actions or results needs additional hypotheses about draws and policies.
3. **Who can spend what?** Split an escrow before handing authority to two branches. Read-only sharing of the published initial prize amount is fine. Sharing two independent promises to spend the same coin can leave both branches individually plausible and the composite insolvent.

Once both results return, the caller can reward the pair jointly, for example by giving a prize only for two wins. Even full isolation of play does not imply separate optimization of the two results. Expose a component's outcome and resource contract so that a caller can supply the continuation that values it. A choice between one coin now and a ticket reverses when a caller redeems the ticket for three coins. Open games make this dependence on the continuation precise. Nomos supplies an independent precedent for typing the transfer of unique assets alongside a communication protocol. [Open games](https://doi.org/10.1145/3209108.3209165) · [Nomos](https://www.cs.cmu.edu/~fp/papers/csf21.pdf) · [KFOL comparison and original tensor](game-programs.md#composing-whole-games-in-parallel)

### Rewards compose with time and with private observations

For a path with n elapsed game periods and discounted reward R, followed by a path with m periods and reward S discounted relative to its own start, the combined summary is (n+m, R+δⁿS). Count periods at the author's specified game boundaries. At δ = 1/2, suppose n is equally likely to be 1 or 2, and a later prize is equally likely to be 2 or 0. If the prize of 2 follows the short path its present expected value is 1/2. If it follows the long path the value falls to 1/4. Both marginals agree. A running procedure produces one realized outcome together with its duration and effects. An analytical summary under a fixed profile needs their joint law whenever their association can matter downstream. A strategic summary must also retain how that law changes when a player changes policy. Sutton, Precup and Singh's temporally extended actions are a precedent for duration-dependent continuation values. [Between MDPs and semi-MDPs](https://people.eecs.berkeley.edu/~russell/classes/cs294/f05/papers/sutton%2Bal-1999.pdf)

The cash ledger can emit a receipt, and the game can announce a point total between rounds. Each is a signal to whoever receives it. An analysis-only effort cost or a terminal utility can stay in the analyst's record. For an additive-reward backend, explicitly map rewards or terminal utility to its return convention. Feeding in cash changes as stage rewards *and* the entire net cash again in terminal utility double-counts them. [OpenSpiel returns API](https://openspiel.readthedocs.io/en/stable/api_reference.html)

## A finite checking and evaluation strategy

1. Elaborate the surface to typed pure computations, draws, round requests, observation events, asset operations, reward records and returns. Infer role-local contexts and resource use across procedure calls. Give each source decision a stable internal identity for diagnostics. Its location is private implementation data unless the request explicitly exposes it.
2. Check menu inhabitation, subset refinements, total resolution of joint replies, and solvency on every legal branch. Use enum exhaustiveness, interval reasoning and branch facts first. For small instances, enumerate reachable states and strictly positive chance successors with **all** legal choices available. For a parameterized loop or an arithmetic obligation outside the automatic fragment, accept a checked invariant or report the unresolved obligation. A malformed wire submission can be rejected by the server. An admissible source action that would leave the referee stuck is a definition error.
3. Derive each endpoint from the authored observations and requests. Compare branch projections from the same pre-request view, including termination, the observable names and shapes of messages, and any visible receipt or error. Merge equal local continuations. When a safe merge requires algebra beyond the checker, allow refactoring or a proof. Public-by-default play is the first fragment. Private chance and selective disclosure can be exercised in finite models before they become public syntax.
4. Give compiler correctness a strategic test. For each supplied profile, preserve the joint law across payoff-relevant types, player-visible histories, actions, allocations, rewards and outcomes. Establish that each actual endpoint transcript, including its on-wire labels, request tokens, order and modeled timing, can be simulated from that role’s declared view using only allowed randomness. Prove this interactively at decision boundaries so a later observation cannot be used to simulate an earlier message. Then backtranslate a unilateral target deviation that uses everything the actual endpoint exposes into a legal source policy with the same relevant distribution against the unchanged opponents. Cover off-path decisions too. Finite tests can expose violations. A general correspondence theorem requires proof, and a deployment with visible physical clocks, external communication or strategic nonresponse needs a model of those features.

The type system should establish that a declared game makes sense for *every* legal play. It can guarantee that the buyer receives an interpretable menu, an accepted purchase transfers a real funded coin, and changing the seller's utility annotation leaves both clients alone. It should permit games with bluffing, multiple equilibria, and an unprofitable legal move. Those are precisely the cases where strategic analysis has work to do.

Run `python3 research/interaction_checks.py` from the project root to reproduce the seven finite checks. They exercise the signaling game, menu locality, joint transcript leakage, coordinated actions, Monty Hall, solvency, and discounted composition. The analysis above supplies the general bound for coordinated actions. The script evaluates its two attaining policies. [Check source](../research/interaction_checks.py)
