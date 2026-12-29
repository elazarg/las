# Trial 12 · What can a game library change?

This is a development study. The [questions](protocol.md) were written
before the implementation. The earlier LAS games, the Lorenz experiments
and the swapped-bidder counterexample were already known. The new examples
were chosen to exercise the design. They provide no independent estimate
of how easily a new author will learn it.

## Results

| Question | Check | Result |
|---|---|---|
| Do the earlier games still mean the same thing? | [Two front ends](compatibility.py) | 39 exports, 3,359 legal histories agreed. Both rejected the committee's unclosed account. |
| Can the author check knowledge at a decision? | [Information tests](../../tests/test_contracts.py) | Late, excess and branch-specific signals were caught. A very biased draw passed the correct support claim. |
| Which replacement passes? | [First-price sale](../../examples/las/open_bids.las) | Splitting chance branches and reversing a joint round passed. Swapping the recipients failed with the same requested menus and the same fixed-draw payoffs. |
| Does changing the continuation matter? | [Second-price sale](../../examples/library/auction.las) | Adding the upgrade raised B's funding requirement from 1 to 2 and changed the gain from deviating against truthful play from 0 to 1/4. |
| Do optimal replies agree with direct enumeration? | [Compare every pure policy](../../tests/test_analysis.py) | Agreement on seven small cases, including a mixed profile, a funded card game and off-path decisions. |
| Does the extensive form preserve information? | [Independent reader](trees.py) | 51 game exports, 3,634 histories, 1,643 decision views. Both directions of the information-set map agreed. |
| Do the earlier interaction calculations survive in source? | [Seven cases](../../tests/test_interactions.py) | All seven reproduced, including coordinated fields, strategic doors and discounted rewards. |

The corpus totals count each name exported by each file, so they include
re-exports. The comparison with trial 11 covers menus, full traces,
observations, weights, balances, schedules, scores and each player's
uniform baseline and optimum. Both front ends use the old kernel. A
kernel bug could affect both. The EFG reader reconstructs the textual
tree and compares it to a separate traversal through that kernel. It skips
unvalued forms, the known invalid example and the large board. It was
tested without a Gambit installation.

## A stronger counterexample than a changed menu

In one legal result A saw 1, B saw 3, both bid 0 and A won the tie. The
payoffs were (1, 0, 0). The original chance coefficient for this result
was 1/4. After the [wrong replacement](../../examples/library/orders_swapped.las)
it is zero. To produce the same signals the replacement must give A a
true value of 3, so the zero bid earns 3 instead. With uniform opponents
A can reach 5/8 in the original and only 1/2 in the replacement.

In the [successful replacement](../../examples/library/orders_split.las)
there are four private ways to produce that original result. Each has
weight 1/16. Reversing which bidder is visited first inside this round
changes the order of two policy factors. Both players still receive the
same information at their decision and at completion. The 64 original
and 256 replacement histories produce identical tables. The [Lean
replay](../../research/contracts/README.md) checks the finite arithmetic.

## Exhaust all one-bit hints

Choose a fair secret bit and a fair noise bit. A provider shows a function
of the two bits to a guesser who tries to recover the secret. There are
16 functions and four pure guessing policies. [signals.py](signals.py)
compares a direct four-world calculation, actual play and the distribution
reconstructed from the table. It then checks all 120 unordered pairs.

| Equality being tested | Pairs |
|---|---:|
| Uniform expected score | 120 |
| Available prompts and menus by pre-decision history | 91 |
| Optimal score | 44 |
| Expected score under every pure policy | 27 |
| Complete signal, answer and payoff distribution under every pure policy | 10 |
| LAS contract | 10 |

The last two tests agree pair by pair. Changing the distribution of an
irrelevant hint can preserve every score while changing a player's
experience. The stronger check deliberately notices this change. The
[design argument](../../docs/design.md#what-replacement-preserves) explains
why table equality covers mixed strategies too.

## Play, probabilities and conditional choices

The [three-rank game](../../examples/library/three_cards.las) uses the
two-player rules of [Kuhn poker](https://webdocs.cs.ualberta.ca/~holte/Publications/aaai2005poker.pdf#page=2).
The strategy is the endpoint of the equilibrium family with a certain
bet on the highest first card, using the probabilities in [Hoehn's
analysis](https://webdocs.cs.ualberta.ca/~games/poker/publications/hoehn.msc.pdf#page=29).
On 30 histories with six decision views per player, the first player earns
−1/18, the second earns 1/18 and neither can gain alone. Against uniform
play the respective gains are 3/8 and 13/24. The test enumerates all
64 pure policies per player against the proposed mixed profile.

In [doors.las](../../examples/library/doors.las) a guest starts at door 0.
The host can choose which goat to reveal. If the host opens door 2 when
free to choose with probability 0, 1/2 or 1, the conditional value of
switching after seeing door 2 is 1, 2/3 or 1/2. The unconditional value of
switching is always 2/3. The automatic host has no such strategic freedom.

[board.py](board.py) uses two bit masks and a recursion over 5,478 distinct
positions. The LAS program uses immutable tuples and counts all move
orders. Both yield 131,184 X wins, 77,904 O wins and 46,080 draws. X
earns 187/630 under uniform play. Against a uniform opponent X's optimum
is 191/192 and O's is 874/945. Each optimum is computed against the
other player's fixed uniform strategy. This calculation does not solve
the game against an optimizing opponent.

The [public-position calculation](../../docs/design.md#reusing-a-public-position)
agrees with both methods. Replaying each compact policy against the full
table of 180,361 X and 114,417 O decision views also attains the predicted
score. The fast route took a few seconds for the board. The full replay
below deliberately retains every view. A separate [fallback test](../../tests/test_public.py)
introduces a private decision partway through play and checks that the
ordinary audit still reports an information leak.

## Reproduction

Run at the repository root with Python 3.10 or newer. The last command
is the slow one. The full board analysis takes roughly two minutes and
about a gigabyte in the development run. Small games use much less.

~~~sh
python3 -m unittest discover
python3 -m trials.12.compatibility
python3 -m trials.12.signals
python3 -m trials.12.trees
python3 -m trials.12.board
~~~

To see the successful and failing replacements, run the following. The
second command intentionally has a nonzero exit status.

~~~sh
python3 -m las.cli relink examples/las/open_bids.las examples/las/orders.las examples/library/orders_split.las
python3 -m las.cli relink examples/las/open_bids.las examples/las/orders.las examples/library/orders_swapped.las
~~~

## What remains open

The audit is exhaustive for one finite game and fails on an exhausted
step budget. Exponential trees, explicitly enumerated menus and product
tables are real limits. The player API assumes a trusted referee and
no observable wall clock. A failing projection means the source must
declare an appropriate message or change its control flow. The checker
does not infer whether the author intended the disclosures they wrote.
A successful linked check cannot certify every possible future caller.
