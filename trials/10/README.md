# Trial 10 · Can the caller decide which library calls happen together?

**A caller can synchronize procedures without knowing how many players each
one asks, what their menus contain, or how it handles the replies.** The
contract is that each procedure reaches exactly one decision round on every
path, and the procedures in a group ask distinct players.

[Language guide](../../docs/las.md#simultaneous-procedure-calls) · [Front end](../../las/blocks.py) · [Frozen protocol](protocol.md) · [Checks](check.py) · [Results](results.txt)

## What changed

[An order](../../examples/las/orders.las) draws a private value, asks for a
bid, and shows the bid to the other bidder. The same procedure works in
two [first-price auctions](../../examples/las/open_bids.las).

~~~python
left = order(A, B, "valueA")
right = order(B, A, "valueB")
~~~

In sequential play B knows A's bid when deciding. With the two calls in one
round B knows only B's own private value.

~~~python
left, right = simultaneous(order(A, B, "valueA"),
                           order(B, A, "valueB"))
~~~

Both auctions have 64 legal histories and the same expected utilities under
uniform play. B has eight decision views in sequence and two in the group.
Against uniform bidding, B's best expected utility is 3/8 in sequence and
1/4 in the group. The grouped auction agrees with an independently written
explicit round on every menu, view, referee trace, balance, payoff and weight.

This is a development example. I first tried a second-price auction with
values 1 and 2. Seeing the other bid left the best value unchanged. I
switched to a first-price rule with values 1 and 3 to illustrate an actual
consequence of the information change. This example was designed before
the held-out selection.

## Why the grouping works

An eligible call runs up to its first round. It supplies an ordered tuple
of requests and a continuation that accepts the corresponding tuple of
answers. Complete the preparations from left to right. Then concatenate the
requests, collect one joint answer, split that answer at the original tuple
boundaries and resume the continuations from left to right. Each returns
one ordinary result to the caller. Existing handle checks remain in force.

With fixed left-to-right order and the same flattened result shape, nesting
eligible groups this way preserves the ordered preparations, the single
request tuple and all the resumptions. The [development check](development.py)
compares a flat group, both parenthesizations, and a two-actor branch against
one three-person round. In one version each branch exercises a decision
right. All agree. Ten invalid groupings fail, including one that attempts a
second request only after a particular first answer.

The order of effects within each phase matters. A preparation can tell a
different player something before *any* decision. Post-round transfers can
depend on balances left by earlier transfers. This operator makes no general
commutativity or transaction guarantee. It also cannot hide an explicit
disclosure. The one-round requirement is checked on paths during exploration.
The current front end reuses the frozen LAS evaluator, referee and procedures.
It has a separate module loader and command so earlier snapshots stay runnable.

## Held-out study

The [selector](select.py) chose all three files matching the declared features
in the sibling GameTheory example collection. I counted matches before the
freeze, then read the names and game definitions. [Source hashes](sample.txt)
pin the selection. I wrote the translations, [explicit controls](manual.las)
and Python readings of the Lean definitions. The checks run without Lean.
They do not compare against a compiled Lean oracle or prove a correspondence.
The bit game structurally overlaps earlier odds/evens work.

| Source | What matched | What the abstraction bought |
|---|---|---|
| ElectronicMail | All 12 histories, four decision views, the prior on three worlds and both payoffs. The message-following policy earns the first player −1/3. Always staying earns 0. | [Each call](../../examples/las/mail.las) gives just its recipient a signal, then asks for a decision. The caller owns the correlation between signals. |
| FOSG | All four ordered Boolean outcomes and both players' pre-choice menus. The source has no utility. We test the returned pair directly and attach neutral and opposing agreement preferences in separate callers. | For [two bare choices](../../examples/las/two_bits.las), a single collect is simpler. The same bit procedure is reused in the next game. |
| StochasticUniform | Both initial states and horizons 0, 1, 2 and 3. Each start has 1, 6, 36 and 216 histories respectively. Public state transitions, action histories, weights and normalized payoffs match. | [A branch](../../examples/las/signals.las) packages a move with its score. The [caller](../../examples/las/stochastic.las) needs the moves for transitions and the scores for aggregation. |

The last row is a restricted family. LAS expresses the integer sum of stage
rewards. The test divides by the horizon using exact fractions, with zero
for the empty history. The current source language does not directly
express that average. We checked finite instances and did not establish
a result for all horizons. The first two targets directly match the named
interactions. All three grouped programs matched their explicit LAS controls
on full observations, traces, utilities and weights. All 27 earlier valid
game exports retained their semantics and the known invalid committee
continued to fail funding.

## Follow-up · returning an obligation

The [reserve sale](../../examples/las/reserve_sale.las) is a stronger example
of a library boundary. Its [bidding library](../../examples/las/bidding.las)
can keep a pair of binding submissions sealed while another procedure
obtains the seller's reserve price. The caller receives a pending handle and
an optional price. An ordinary collect would require the caller to recreate
the registration and opening of commitments.

The [follow-up](obligations.py) checks all 59 paths. On the nine cancellations
the seller declines, the handle is consumed and neither bid opens. The 50
remaining paths open the submissions in order with the usual refusal options.
Removing or duplicating cancellation fails the existing single-use checks.
This example was written after the frozen study.

## Reproduction

~~~sh
python3 -m trials.10.development
python3 -m trials.10.check
python3 -m trials.10.obligations
~~~

The first two commands rely on prior frozen manifests included in the
distribution. Regenerating the sample requires the sibling GameTheory
checkout. No build or network access is needed for the LAS checks.
