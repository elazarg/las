# Trial 06 · Can a player reuse a best response?

**In the privacy game and the election, the Owner can use either game's history to decide what to do in the other. Playing the two separately computed best responses still earns as much as the best joint plan.**

The opponents must keep playing their respective local strategies independently.
The player trying to improve can use every legal pair of actions and correlate
the two answers. For example, an Owner who also votes can use the query to
decide whether to open their vote. In this pairing, the Owner encounters 37
distinguishable situations requiring a decision. The two component strategies
cover just 3 and 13. Under uniform play they earn the full attainable improvement
of **130/9 + 50/27 = 440/27**.

[Protocol frozen before selection](protocol.md) · [Composition](../../las/together.py) · [Solver](../../las/best_response.py) · [Tests](laws.py) · [First results](results.txt)

## What the author writes

The two [clients](clients.py) are ordinary standalone games. One collects a
query and a response. The other uses the existing staged commitment library to
collect three bits and open them in sequence. Neither author needs to describe
how the other game uses time, money, information or actions.

~~~python
from importlib import import_module
from las.together import Together

games = import_module("trials.06.clients")
both = Together(query=games.privacy_noise(), vote=games.random_leader(),
                seats={"vote": {"V1": "Owner", "V2": "Querier"}})
~~~

A role keeps its name unless the caller maps it to another player. Here V3
only votes. Within one table the role mapping must be injective. Equal names
across tables share a player, so a caller should rename coincidentally equal
names when the roles belong to different people.

* The nth rounds happen together. A completed table makes no further requests.
  A player due at both tables gets one choice from the Cartesian product of
  the two menus. Each field carries its table, local prompt and answer.
* Each table derives its menus from its own local view. A player receives the
  combined view, with messages ordered by table name within a round. Separate
  ledgers keep one table's pot out of reach of the other. Utilities add.
* `both.independent(query=f, vote=g)` lifts existing strategies. The library
  projects each player's view and restores the local role, prompt and menu.
  An ordinary LAS policy on `both.game` can instead inspect the entire combined
  view and return any distribution over legal answers.
* `Together` yields a game that the existing finite explorer can run.
  It uses the kernel's internal transition functions. No interpreter changes
  or rewrites of the component games were needed.

The caller has to choose which roles coincide, and whether adding their
utilities makes sense. In the market pairs, one utility point is weighted
equally with one unit of net payout in the new game. This is a modeling choice.

## Why the optimum adds

Fix a player and a profile of independent table-local opponents. Assume finite
perfect-recall games with independent chance, separate resources and additive
utility. Require each player's local view to determine the next kind of event
and, for an observation or decision, its round. The ordinary audit checks the
event signature including the menu. The schedule check adds the round.

1. The player can play the separate best replies together. This attains the
   sum of their values.
2. Take any joint deviation. Focus on the privacy game. A player who sits
   only at that table could privately simulate the election, including the
   other voters and their random choices. Feed the joint strategy the real
   privacy events and simulated election events in their prescribed order.
   Send the privacy answers to the real table and the votes to the simulator.
   The schedule check makes it possible to do this using the player's own
   local history. Even the absence of an event at a given round needs no
   access to a hidden local state.
3. The real privacy opponents react only to their own table. The simulation
   therefore gives the same marginal distribution over privacy histories as
   the joint deviation. Fixing the simulator's and deviator's random tapes
   gives a local deterministic plan. Averaging over tapes cannot beat the
   best such plan. The same argument bounds the election payoff. Summing
   these bounds proves the reverse inequality.

Thus both the best payoff and the gain over the independent baseline add.
In particular, a product of local Nash equilibria is a Nash equilibrium
against unrestricted unilateral deviations. This argument also works for
more tables by simulating all the others. It makes no claim about coalitions
or about every joint equilibrium factoring. Opponents who react to activity
elsewhere, shared credit, correlated draws or a bonus for winning both games
would require a different argument.

This is a mathematical argument under the stated assumptions, accompanied by
finite implementation tests. It is neither a mechanized proof nor a claim of
a new game-theory result.

## What was measured

After freezing the implementation and [selection rule](select.py), I wrote
both translations and scored them against the local Vegas compiler's EFG
export. The two new games passed the existing trial 03 comparison on their
first run. It checks every labeled decision path, menu, information partition
at decisions, uniform mass, payoff and implied terminal balance. It cannot
distinguish disclosures after a player's final decision. The combined games
were tested by LAS itself against the standalone results.

| New game | Complete histories | Decision views | Reference detail |
|---|---:|---:|---|
| PrivacyNoise | 7 | 4 | A false query forces the Owner to quit. A Querier who quits still leaves the Owner a menu, with a fixed payout. |
| RandomLeader | 125 | 87 | Three simultaneous commitments precede public openings. V3 receives a higher payout if any bit is missing. |

The tests kept all selected games and all three pairings. Each row below
reports gains in player order under uniform independent play. The
[results](results.txt) also give exact gains under a second, history-dependent
policy with positive weight on every action.

| Pair | Histories | Players | Gains |
|---|---:|---|---|
| PrivacyNoise + market | 56 | Owner, Querier | 269/18, 740/9 |
| RandomLeader + market | 1,000 | V1, V2, V3 | 127/54, 50/27, 50/27 |
| PrivacyNoise + RandomLeader | 875 | Owner, Querier, V3 | 440/27, 2270/27, 50/27 |

All **16 player/profile comparisons** passed. The joint solver optimized over
combined views. Both its own policy and the lifted local best replies attained
the computed value on replay. The tests also compared each pair of complete
local histories, projected views, balances, summed utilities, round counts and
probability weights. Reversing keyword order preserved menus and observed
outcomes. The referee can serialize internal transfers and draws differently.

The solver traverses the tree with uniform choices for the deviator. Removing
the probabilities of those choices leaves the weight contributed by chance
and opponents. Each decision view remembers the preceding own decision and
answer, so the solver can accumulate those weighted payoffs backwards,
maximizing once per view. This keeps hidden states within a view together.
It avoids enumerating complete plans.

[Development checks](development.py) compare this calculation against exhaustive
plan enumeration on small games and a negative-payoff example. In the auction
and market, A and B both bid and also trade with each other. Their separate
equilibrium strategies still allow zero gain from deviation in the 288-history
joint game. An additional test correlates actions across two bit games,
reducing the support from 16 histories to 4. A hidden delay that leaks
through grouping decisions fails the audit.

## Follow-up library experiment

After the frozen trial I packaged the calculation in [las.factored](../../las/factored.py).
An analysis contains the game, a baseline strategy, best replies and history
count. A caller can combine analyses again. The following works in the
context of [reuse.py](reuse.py).

~~~python
from importlib import import_module
from las.factored import analyze, combine

games = import_module("trials.06.clients")
query = analyze(games.privacy_noise())
vote = analyze(games.random_leader())
both = combine(query=query, vote=vote,
               seats={"vote": {"V1": "Owner", "V2": "Querier"}})
reply = both.replies["Owner"]
print(reply.gain)                  # 440/27
# reply.policy is a playable profile in which only the Owner deviates.
~~~

`analyze` audits the game, checks timing and solves against the supplied
profile (uniform by default). `combine` computes the product's values and
builds its policies from those summaries without searching the joint tree.
Use only analyses returned by these functions, with pure callbacks and
unchanged game data. Recompute after a policy or utility change.

The [follow-up checks](reuse.txt) compare full search and replay to the
composed answers. For the Owner the product of the two local plan counts is
6,912. An unrestricted plan can assign answers to the 37 combined views in
14,215,144,014,964,850,688 ways. These counts include choices on paths a plan
may itself prevent. They measure the freedom in the policy interface.
The solver visits histories and decision views.

A three-game test used a quota game and two bit games with different policies.
Both parenthesizations and a flat combination agreed on values and baselines,
and all constructed replies attained them. The nested views have different
field names and structure. Reusing the election analysis twelve times gives
a derived V1 gain of 200/9 on a game with 125¹² histories. That last figure
comes from the law alone. The full tree was never enumerated. Playing a
large product can still be expensive because a simultaneous menu is explicit.

## Reproduction

Run from the LAS root with Python 3.10 or later, with assertions enabled.

~~~sh
python3 -m trials.06.development
python3 -m trials.06.check
python3 -m trials.06.reuse
~~~

The middle command verifies the frozen module, client and reference hashes
and uses the checked-in EFGs. With the sibling Vegas checkout available,
`python3 trials/06/select.py` reproduces the two source entries in
[sample.txt](sample.txt). The selection hashes and source semantics are
specific to that checkout. This is a small, author-scored sample with repeated
components. Both targets now belong to the development set.
