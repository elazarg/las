# What do the tables prove?

The language runs without Lean. These two independent developments use
Lean 4.37.1 and its standard library. Run them from the LAS root with
the toolchain installed.

~~~sh
lean +leanprover/lean4:v4.37.1 research/contracts/Funding.lean
lean +leanprover/lean4:v4.37.1 research/contracts/Contracts.lean
python3 -m research.contracts.replay
~~~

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
exercise those boundaries. These are finite table theorems, with no
formal verification of a LAS compiler, solver or network endpoint.
