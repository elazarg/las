# What do the tables prove?

The language runs without Lean. These five developments use
Lean 4.37.1 and its standard library. Run them from the LAS root with
the toolchain installed.

~~~sh
lean +leanprover/lean4:v4.37.1 research/contracts/Funding.lean
lean +leanprover/lean4:v4.37.1 research/contracts/Contracts.lean
lean +leanprover/lean4:v4.37.1 research/contracts/Deviations.lean
lean +leanprover/lean4:v4.37.1 research/contracts/Orchard.lean
lean +leanprover/lean4:v4.37.1 research/contracts/Bridge.lean
python3 -m trials.15.check
python3 -m research.contracts.replay
python3 -m research.contracts.odds
python3 -m research.contracts.orchard
~~~

## Which deviations survive a translation?

[Deviations.lean](Deviations.lean) models a game by a payoff function
and a relation saying which profile changes a player can make alone.
Let `s` be an equilibrium and `t` its translation. Suppose each player's
baseline utility agrees. An original change **covers** a target change
by the same player if the original change earns at least as much.

- `transfer` proves that if every unilateral target change is covered,
  `t` is a Nash equilibrium. The two profiles can inhabit different types.
  Neither strategy space has to be enumerable.
- `transfer_iff` gives the converse under the same assumptions when
  staying with the original policy counts as a legal change. If `t` is
  an equilibrium, staying at `s` already covers each target change.
  The covering reply need only match the utility bound.
- `Odds.same_law` proves that for every pair of rational biases, ignoring
  a posted bit preserves the entire distribution of answer pairs.
  `joint_nash` proves that fair play is a Nash equilibrium before posting.
  `reacts_alone`, `gain` and `best_reaction` show that Odd alone can gain
  exactly 26 against fair Even, and cannot gain more. `uncovered` proves
  the failure of the coverage condition.

[odds.py](odds.py) extracts all four leaves of each of three
[LAS entries](../../examples/games/odds.las). Python checks the actors,
bit menus, lack of additional chance, answer order and shape of the
views. It sends the resulting decision round counts, Odd's signal and
both awards to Lean. Lean checks them on every bit pair. It verifies
that without a signal every response to observations induces a single
bias. When the first bit is delivered, the extracted table admits a
different response for each bit. The replay checks the equilibria and
the gain against the resulting tables and reports theorem dependencies.
The translated law concerns the two answers and awards. The observations
themselves change.

## What can we say without a last year?

[Orchard.lean](Orchard.lean) proves a best reply for every finite
horizon in [a continuing game](../../docs/orchard.md). South picks
only ripe fruit. North can use any action list. The bound attaches a
bonus of one to the ripe state. One year of harvest plus the discounted
next bonus never exceeds two plus the current bonus.

- `best_reply` shows that picking every year attains the bound for all
  rational discount factors from zero to one and all lengths.
- `first_year` bounds the shortfall from waiting at the first decision
  by at least two minus the discount factor.
- `two_years` gives the total harvests for every number of two-year
  cycles under mutual waiting and a unilateral change.

[orchard.py](orchard.py) checks the two possible ripeness signals and
four action pairs against the executable form and both valuations.
Lean verifies the observed table against its transition function and
instantiates the theorems. Identifying the flag as sufficient state for
all future iterations and the real limit argument are separate steps
in the [worked example](../../docs/orchard.md#what-is-checked).

## When does one lead determine the whole score?

[Bridge.lean](Bridge.lean) models [two special layouts at no trump](../../docs/bridge.md#what-is-an-early-look-worth).
`Legal` requires a card from each hand, following suit if possible,
and a winner with the highest card of the suit led. `Play` removes the
four cards and gives the winner the next lead.

- `preserved` and `runs` show that a leader whose cards all outrank
  competing cards of the same suit keeps winning.
- `outcome` applies this to every legal nonempty prefix in the two
  layouts. East can lead only clubs or diamonds. East–West takes either
  every trick or none, according to the suit held by West.
- `hidden`, `visible` and `best` give the expected return under a fair
  split for arbitrary rational probabilities of leading a club. Equal
  probabilities in the two worlds give half the available tricks. With
  distinct observations East can win them all.

[Trial 15](../../trials/15) checks the hands and opening observations
against LAS. The correspondence of the two models and the interpreter
are outside Lean. The result concerns the constructed layouts with this
fixed contract, without an assumption about an opponent's card choices.

## A continuation can spend money

[Funding.lean](Funding.lean) projects a finite payment history onto one
account. Each gate withdraws an amount, then credits an amount. A payment
of two coins from an account to itself has zero net cost and needs two
coins to start. Every reserve below is nonnegative.

* `replay` characterizes successful concrete replay with a desired
  closing balance. The exact threshold is the maximum of the peak
  deficit and the total debit plus that reserve.
* `append` and `seq_required` justify sequential composition of the
  summaries. `join_required` handles a common reserve after a branch.
* `all_reserves` characterizes a provider that never needs more initial
  funding, for any such reserve. It must weakly reduce both the peak
  and the total debit. A lower peak alone could still leave the next
  procedure short of cash.

In Python, `las.contracts.receipt` projects the original transfer trace.
`funding` can classify terminal outcomes before joining demands, so an
upgrade payable by a winner can use the result of the preceding sale.
This arithmetic assumes the paths given. Changing funding can change
the program an author writes, including the available bids.

## A continuation can value a result

[Contracts.lean](Contracts.lean) starts with two finite lists of paths
per result. Each path has its exact chance coefficient and a list of
decision and action identifiers. One identifier stands for the player,
pre-decision view, prompt, ordered menu and answer. Every result also
lists the moves recovered from its transcripts.

* `factor` uses permutation of move occurrences to factor behavioral
  probabilities out of a sum of hidden paths.
* `Row.Valid` checks recovery on both sides and equality of the summed
  chance coefficients. `Row.preserves` gives equality under every
  assignment of rational move weights. `Row.of_full_support` gives
  the converse when the common product is nonzero.
* `continuation` allows any rational valuation of a result. `gain`
  preserves the difference between any two policies. In particular
  one player can deviate at every decision.

[replay.py](replay.py) compiles the actual first-price sale with three
providers. It groups paths by `las.contracts.project`, recovers the
answers both from the referee's sequence and from each player's history,
and assigns numerical identifiers. It passes only these finite data and
the proof statements to Lean on standard input. No LAS label becomes Lean
source.

For [split draws](../../examples/library/orders_split.las), each of 64
results has one original path with chance coefficient 1/4 and four
replacement paths with coefficient 1/16 each. The replacement serializes
the bidders in reverse order. Lean checks every row using `decide +kernel`
and proves equality of policy gains for the complete table. For
[swapped disclosures](../../examples/library/orders_swapped.las), a
specific original row with no replacement path fails validity. The
replay checks that negative claim as well. Both generated theorems
report only `propext`, `Classical.choice` and `Quot.sound`.

## Boundary of the proofs

The source translation, exploration, grouping of joint results,
identification of moves and comparison of menus are Python computations.
An incorrectly exported table would describe the wrong game to Lean.
The [differential and enumeration tests](../../trials/12/README.md)
exercise those boundaries. The general transfer criterion is independent
of the representation of plays. Its specific applications here concern
rational policies and finite outcomes. The compiler, solver and any
network endpoint remain outside the formal proofs.
