# How a game becomes a program

The test for a language feature is whether an author can say who gets to
do what, a player can actually do it, and an analyst can reconstruct
the choice, its alternatives and the information on which it was made. A useful library should also say what a
caller can still rely on after a change to its implementation.

[Try the language](las.md) · [Run the experiments](../trials/12/README.md) ·
[Earlier designs](../EXPERIMENTS.md)

## The smallest working example

~~~text
game pennies(Even, Odd):
    bits = (0, 1)
    simultaneous:
        x = choose(Even, "bit", bits)
        y = choose(Odd, "bit", bits)
    score = 1 if x == y else -1
    return payoff(Even=score, Odd=-score)
~~~

Under uniform play, both players earn zero and neither can improve. Change
just the middle of the game.

~~~python
x = choose(Even, "bit", bits, to=Odd)
y = choose(Odd, "bit", bits, knows=x)
~~~

The same four pairs earn the same four scores. Odd can now choose the
opposite bit and earn one every time. Removing `to=Odd` while keeping
`knows=x` fails the audit. Removing both makes the first answer private.
That changes the rounds while giving Odd the same opportunities as in
the joint game. Sequencing, disclosure and the knowledge available at a
decision are three separate questions.

The [126/74 version](../examples/games/odds.las) gives a useful test of
a proposed implementation. Translate every profile of the simultaneous
game to the posted one by letting Odd ignore the delivery. If the
probabilities of answering one are `p` and `q`, the probabilities of
`00, 01, 10, 11` in either game are

~~~text
(1-p)(1-q),  (1-p)q,  p(1-q),  pq.
~~~

Thus the translated profiles preserve the distribution of answer pairs
and their payoffs. They do change the transcript. A deviation by Odd in
the posted game can condition on the first bit. At `p = q = 1/2` that
deviation earns 126 instead of 100. No single independent bias does
that against a fair Even. To transfer an equilibrium result one needs
an argument about deviations available to each player in the target.
[These examples](../tests/test_syntax.py) also isolate a change in who
controls an event, holding the payoff distribution under fair play fixed.

## What a game supplies

A rule can describe its next interaction even when a solver cannot
enumerate the whole game. The [referee](../las/runtime.py) exposes the
current event, its local decision interfaces and a continuation. Each
legal reply produces another position. A trajectory records what actually
happened. An exhaustive audit compares histories, including paths the
chosen players would never take. A strategy profile supplies probabilities
at player nodes. Only the chance law belongs to the rules.

[OpenSpiel's game and state interfaces](https://openspiel.readthedocs.io/en/latest/concepts.html)
distinguish a game from one history and its possible transitions.
[PettingZoo's parallel API](https://pettingzoo.farama.org/api/parallel/)
accepts joint actions and reports rewards, terminations and truncations.
LAS makes a joint request a single event even when only a subset of
players acts. A round ends after all of those actors have answered.
A simulation cutoff returns a position that can continue. Giving it a
terminal payoff would change the incentives of a game like the
[rally](../examples/games/rally.las).

The [space interface in Gymnasium](https://gymnasium.farama.org/api/spaces/)
separates membership from sampling. LAS needs a further distinction.
Validating one bid is a comparison, sampling a uniform bid needs an
integer ticket, and listing all the alternatives for a solver costs at
least the number of bids. The [auction](../examples/games/auction.las)
has `(10^12 + 1)^4` complete histories and a short play. A bound on the
third operation should leave the first two available.

## Effects and ordinary calls

| The author writes | What the referee needs | What the player sees |
|---|---|---|
| `draw` | A finite law with positive rational weights | Only declared deliveries |
| `choose` or `collect` | One nonempty menu per acting player in a joint round | Their own request, then their answer |
| `show` | Recipients, label and data | The labeled value if addressed to them |
| `pay` | An asset, source, destination and funded amount | A delivery only if the game specifies one |
| `reward` | A player, stream and signed exact amount | A delivery only if the game specifies one |
| `report` | A label and value for a private analysis | No message or score |
| `tick` | A positive integer number of periods | No physical or implicit clock |

`to=` adds a disclosure, including after a joint request has closed.
A pure valuation attaches preferences to a result. Use an explicit
return value for duration, effort, private types or scores whenever a
later rule needs them. In particular, factoring a computation into more
helpers cannot, by itself, advance an economic period. Only `tick`
does that. [The jobs example](../examples/games/work.las) gives different
optimal decisions under two valuations of one form.

[Pauly's mechanism language](https://arxiv.org/abs/cs/0211002) shows how a
simultaneous assignment fits into an imperative program. [Gala](https://ijcai.org/proceedings/1995/153)
separates the referee's description of play from what each player knows.
LAS combines an ordinary procedural surface with explicit delivery.
A dependency graph cannot infer whether to hide the first answer in
the example above. Making every assignment a public step would constrain
how the author could refactor the program.

The [compiler](../las/compiler.py) resolves names in source order, infers
which procedures are pure and lowers control flow to a short instruction
sequence. The [machine](../las/machine.py) runs to a return or the next
effect. It saves the current frame there, so exploring two answers resumes
two copies of the same computation. This separation follows the idea of
[handling an operation with its continuation](https://lmcs.episciences.org/705).
The finite game kernel already had the operations and a representation
of resumable programs. The older small commitment and delegation helpers
still use local generator replay. A caller's LAS code does not restart.

This also makes scheduling an operation on ordinary calls. Each branch
stops at its next joint request. A group can combine the requests, split
the answers and continue the branches. The semantics of the three
schedulers differ only in which branches must be waiting at each barrier.
Preparations, disclosures and transfers have a specified order. A prompt
guard such as `left.pledge` protects the caller against a library asking
the wrong question in the right round. It cannot ensure that the answers
will be used in the same way.

## The two interfaces

The referee owns the code, local variables, complete trace, balances and
pending responsibilities. A player sees their own ordered sequence of
deliveries and answers. A strategy receives only that prefix, the role,
the current prompt and the current menu. The [play interface](../las/play.py)
uses the same four fields. A successful answer consumes the current turn.
[Play records](records.md) retain private draws, policies, claims and
source locations for an analyst. A player-facing request omits them.
The [tree exporter](../las/efg.py) and [sequence form](../las/audit.py)
derive their information sets from those same prefixes.

For every player and local prefix the audit checks that all visits agree on
the next event. It can be a particular prompt with an ordered menu, a
delivery under a particular label with varying payload, or completion.
This deliberately prevents the mere arrival of a prompt, a missing menu
item or a sudden end from carrying an implicit private signal. If the
signal is intended, send it. Include it in the player's view before the
branch. The shape of an explicit payload can itself convey information.

This distinction between legal joint actions and local menus also occurs
in the sibling GameTheory library, in `GameTheory/Protocol/Execution.lean`
and `GameTheory/Protocol/Information.lean`. [Factored-observation
games](https://arxiv.org/abs/1906.11110) motivate treating the scheduling
of observations carefully. LAS keeps perfect recall. Outside a synchronized
product it supplies no clock. A player can receive their next request after
a variable number of other players' moves. The audit of a synchronized product checks
local round predictability first, because the other table can give the
player a way to count rounds.

A player's `knows=x` is a claim that `x` is a function of the prefix.
`possible=(x, xs)` specifies its exact image on that prefix. Across all
visits, even in different branches of the source, both the asserted set
and the actual set have to agree. This is a support check. A game can
pass it and still provide a very accurate hint. A statement about a
strategy's likelihood of telling the truth belongs to a profile analysis.

## What to take from Lorenz

The sibling Lorenz project asks whether a client can predict its costs
from a provider's public promises. See `../lorenz/docs/Goal.md`,
`Modules.md` and `Resumption.md` in that checkout. The earlier LAS
experiments on [paired readers](../research/v-duet/README.md) and
[paired reservations](../research/v2-batch/README.md) expose the same
problems of cancellation and what will be available to the next call.

Three choices transfer directly.

1. Keep a pending obligation opaque. Give the caller a way to finish or
   cancel it. A commitment must be opened or cancelled. A transferred
   decision right leaves the previous owner without authority.
2. Account for the most expensive prefix and the state handed to the
   continuation. A zero net change can still require collateral.
3. Hold the client fixed and actually try a second implementation,
   including a deliberately faulty one. Report which promise fails.

The [ownership pass](../las/ownership.py) follows a handle through
a tuple, procedure, branch, early return and loop. It checks the two arms
of a conditional even when one is unreachable. It is conservative about
branches that leave different live names and owners stored in general
collections. The interpreter independently checks consumption on each
path. Copying an amount, role name, or menu is harmless. Spending an amount
requires the ledger check. A scheduler supplies no additional funds.

For one account in a fixed trace, let `p` be its largest prefix deficit
(including the empty prefix) and `d` the total debit, which can be negative.
To leave reserve `r`, the minimum entry balance is `max(p, d + r)`. A second
trace requiring `q` with debit `e` gives the combined summary
`(max(p, d + q), d + e)`. Across alternatives take componentwise maxima for
a common reserve. When the desired reserve depends on an exit, keep separate
summaries with `funding(game, classify=...)`. A self-payment debits before
crediting. The [proofs](../research/contracts/README.md) cover these formulas.

A resource bound alone says little about the strategic opportunities
created by a library. The original [open bids client](../examples/las/open_bids.las)
still settles exactly the same draws and bids when an implementation sends
each player their rival's valuation. The buyers have different information
about winning. That changes incentives at the original decision. This is why
LAS also checks the joint law below. Lorenz can address implementation costs
for an eventual backend. LAS works at the level of moves, signals and stakes.

## What replacement preserves

`relink` rebuilds a selected client twice, redirecting one dependency
throughout the second build. Both games must pass the audit. The
[comparison](../las/contracts.py) requires the same ordered roles, opening
funds and mapping from each player's pre-decision history to a labeled,
ordered menu. Then it compares a finite table.

* Each key includes every role's full transcript, the ordered decision
  rounds, nonzero closing balances, the vector of utilities and the stream
  of ticks and rewards tagged with the number of completed decision rounds. Order
  within one joint decision is internal. Each player's order of messages
  remains significant, including after their final choice.
* For a form without a valuation, retain the referee's result and account
  peaks in place of utilities. A later valuation can use the result or
  compute a net change.
* The coefficient of a key is the sum of the products of chance
  probabilities on its paths. Each legal action contributes a factor of
  one at this stage. The coefficients need not sum to one.

[Private reports](records.md#measure-something-privately) are left out.
A referee can log hidden data without changing any player's opportunities.
An analyst who needs that information can request its joint distribution
with the rows above under a specified profile.

Why does this work for every strategy? Fix a result `z`. Every recorded
answer gives its owner, the earlier part of their own history, the prompt
and the action. The common menu map recovers the rest of the request.
So every private path projecting to `z` has exactly the same behavioral
probability factors, possibly in a different order. If their product is
`B(z)` and the stored chance coefficient is `C(z)`, the probability of
the result is `C(z) × B(z)`. This is exactly what `Contract.distribution`
computes. Replacing one player's strategy just changes some of those factors.
Equal tables preserve every such probability, hence expected utilities,
deviation gains and whether a proposed profile is a Nash equilibrium.

Conversely, with the same menus a changed coefficient changes the
probability of that row even under uniform play, which gives every move
positive probability. This argument requires the *whole joint row*.
Individual signal frequencies, a uniform expected payoff, and even a list
of optimal values discard information. The [signal experiment](../trials/12/signals.py)
shows the difference on a family small enough to enumerate by hand.

The semantic claim has boundaries.

- These are named interfaces. Renaming a signal or reordering a menu
  might preserve a game up to a translation of strategies, yet break a
  real player program. [Behavioral equivalence of extensive game
  structures](https://arxiv.org/abs/1911.02918) studies a different
  relation via reduced strategies and terminal paths.
- A comparison concerns the chosen client, entry and finite inputs.
  Closed games forget private draws, transfer histories and computation
  costs except through the stated fields. Equal forms admit a shared
  valuation. A new client that asks another question, spends the balance
  differently or interleaves a procedure with a new opponent needs a new
  check. [Open games](https://arxiv.org/abs/1603.04641) and their
  [Bayesian extension](https://arxiv.org/abs/1910.03656) motivate making
  downstream preferences explicit.
- The trusted endpoint has no physical clock, introspection or side
  channel. Analysts may inspect the complete table. Giving a player the
  analyst's transcript would change the game.

## Analysis

For a supplied profile, keep the probability of each player's own
sequence of actions. Pair each joint sequence at a leaf with its
chance-weighted payoffs. To optimize for one player, multiply by the other
players' realization probabilities and work back from the last decisions
of that player. Compare alternatives *after* aggregating all histories
in a view. Optimizing separately on each private path lets a player
respond to information they never received.

Perfect recall gives each decision a unique preceding own sequence.
This lets the [solver](../las/participation.py) reuse the same finite
representation across profiles. The construction follows the sequence-form
approach described by [Koller and Pfeffer](https://ai.stanford.edu/~koller/Papers/Koller%2BPfeffer%3AAIJ97.pdf).
The optimizer can change an entire policy, including actions after an
earlier deviation. At an unreached view the conditional payoff query
has no value. The unilateral optimum at the root can still use that view.

## Reusing a public position

The [public game optimization](../las/public.py) has a narrow entry
condition. The compiler must find a scored game with only pure calculations
and direct single-player choices with `to=`. At each reachable choice
the delivery must send the selected answer under the prompt label to
every other player. The actor already has the answer. A claim, a chance
draw, a private delivery, a transfer or a call to an effectful helper
takes the ordinary route. A failed check is replayed through that route
for a full diagnostic.

Two histories first diverge at a particular answer. Every player learns
it before the next decision. Perfect recall then prevents those histories
from sharing a decision view. Thus the audit may count suffixes by
program counter, remaining step budget and local state, including loop
cursors. An old binding overwritten by the pending answer is discarded
only if the request does not read it. Reusing a suffix still counts its
decisions and leaves for each history leading to it.

For each player independently, the value against uniform opponents is the
maximum child value at their own turn and the average at every other turn.
An optimal reply can follow the transitions using only the player's local
events. Explicit disclosure of their own answer contributes an extra event
which the reply also checks. A nonuniform policy may use earlier moves
even when the referee has forgotten them. It goes through the full solver.
The [board experiment](../trials/12/board.py) checks both the values and
the playable replies against the full history table.

## Extensive form output

The exporter uses [Gambit's prefix order and information-set
identifiers](https://gambitproject.readthedocs.io/en/stable/formats.efg.html)
and [rational numbers](https://gambitproject.readthedocs.io/en/stable/formats.html).
For a joint request, emit one player node at a time. Look up every
information set using the player's **pre-round** history. The printed
prefix may already contain a peer's answer. It never changes that lookup.
A delivery influences future information sets. The format carries no LAS
terminal transcript or account history. A form needs a valuation first.

The [independent reader](../trials/12/trees.py) reconstructs moves,
probabilities, utilities and the partition of decision nodes in both
directions. That checks the strategically relevant projection. It does
not establish compatibility with every external parser. For library
replacement, use the stronger LAS comparison.
