# Five arguments you can run

A picture of a single play leaves out the other moves a player could have
made. A distribution of plays adds frequencies. To argue about incentives
we also need to know which changes a player can make alone, and which
facts they can use in making them. These examples hold different parts of
a game fixed to isolate those questions.

[Run LAS](../README.md) · [Language guide](las.md) · [Design](design.md)

## 1. Who controls the bit?

[Control](../examples/games/control.las) pays a player `1 - bit`. Nature
can draw the bit or the player can choose it. The result is visible to
the player in both games.

~~~sh
./bin/las analyze examples/games/control.las
./bin/las analyze examples/games/control.las --game discretion
~~~

Both pay 0 and 1 with equal probability under fair play. In the first,
the player has no decision to change. In the second the player can always
choose 0 and earn 1. A simulator that treats each choice as a fair draw
will reproduce the proposed payoff distribution while erasing the gain
of **1/2**. This is why `draw` belongs in the rules and a mixed strategy
belongs to the player.

## 2. What does the second player know?

[Odds and Evens](../examples/games/odds.las) has three implementations of
the same scoring function. Matching bits pay Even 126 and Odd 74.
Different bits reverse those awards.

| Entry | First decision | Information at Odd's move | Odd's best payoff against fair Even |
|---|---|---|---:|
| `odds` | Joint | Neither bit | 100 |
| `hidden` | Even | Neither bit | 100 |
| `posted` | Even | Even's bit | 126 |

~~~sh
./bin/las rounds examples/games/odds.las
./bin/las rounds examples/games/odds.las --game hidden
./bin/las views examples/games/odds.las --game hidden --player Odd
./bin/las views examples/games/odds.las --game posted --player Odd
./bin/las evaluate examples/games/odds.las --game posted --deviation Odd=react
~~~

There are two rounds in both sequential games. Odd has one decision view
in `hidden` and two in `posted`. In `hidden` both values of the first bit
must remain possible at Odd's request. In `posted` the delivery determines
which response to use. An auditor can test either claim.

For every original pair of independent biases, use those same biases in
`posted` and ignore the first bit when choosing the second. The
[probability calculation](design.md#the-smallest-working-example)
proves that this translation preserves all four pairs of answers and
their payoffs. Yet the translated fair profile gives Odd a deviation with
gain **26**. In the original game every bias against fair Even still
matches half the time. No original strategy reproduces that deviation's
payoff against fair Even.

For an equilibrium preservation argument, fix a translated profile.
For each player and each possible change to their implementation policy,
look for an allowed change in the original game earning at least as much
against the corresponding opponents. Together with preservation of the
baseline utility, that suffices. The example identifies exactly where
this argument can fail. The [library comparison](design.md#what-replacement-preserves)
uses a stronger condition when the named local interfaces agree.

The [Lean argument](../research/contracts/README.md#which-deviations-survive-a-translation)
proves this criterion and the counterexample for rational biases. Its
[replay](../research/contracts/odds.py) checks the projections of all
twelve LAS leaves. The source compiler and projection are tested Python
code. With Lean 4.37.1 installed, run the following from the repo root.

~~~sh
python3 -m research.contracts.odds
~~~

## 3. What can a single deviation establish?

In [Divide](../examples/games/divide.las) every rational share from zero
through one is legal. The responder accepts a share of at least half.
A proposer offers a third or a half with equal probability.

~~~sh
./bin/las evaluate examples/games/divide.las --strategy bargain --deviation Proposer=halve --outcomes
~~~

The two original outcomes are rejection with payoff 0 and agreement with
payoff 1/2. Offering half every time earns the proposer **1/4 more**.
The responder follows the same rule throughout. This is an exact
counterexample to equilibrium, given these total legal policies and the
specified game. The program evaluated three paths and made no claim
about other possible offers.

A failed attempt to improve would leave the question open. A simulation
of those same paths estimates a frequency. The exact calculation
multiplies the supplied probabilities. A search for a best reply has yet
another obligation, to cover every legal alternative.

## 4. What happens off the path?

In [Entry](../examples/games/entry.las) staying out pays `(0, 2)`. Entry
and accommodation pay `(1, 1)`. Fighting after entry pays `(-1, -1)`.
The `threat` profile specifies staying out and fighting if entry occurs.

~~~sh
./bin/las analyze examples/games/entry.las --strategy threat --at fight
./bin/las evaluate examples/games/entry.las --strategy threat --deviation Entrant=enter
./bin/las evaluate examples/games/entry.las --strategy enter --deviation Incumbent=threat
~~~

The threat profile is a Nash equilibrium. Changing only the entrant
costs that player 1. Changing only the incumbent leaves the entrant out.
The report marks `fight` as unreached.

Now fix a different profile in which entry occurs and the incumbent
accommodates. Switching to a fight costs the incumbent 2. This also
follows directly from the two terminal awards after entry. The original
threat fails the optimality check at that proper subgame. A Nash result
at the root alone cannot settle that question.

## 5. What belongs to the continuation?

A [sale](../examples/library/sale.las) draws two private values and asks
for simultaneous bids. In one [client](../examples/library/auction.las)
the game ends there. In a second client the winner can buy an upgrade.

~~~sh
./bin/las analyze examples/library/auction.las --strategy truthful --at bid
./bin/las analyze examples/library/auction.las --game upgrade --strategy truthful --at bid
./bin/las resources examples/library/auction.las --game upgrade
~~~

The same truthful bids have zero unilateral gain in the first client.
In the second, B can gain **1/4**. A wins ties. Outbidding A at a value
of one can now secure the upgrade. The continuation also increases B's
minimum funding from one coin to two. To judge the library, specify both
the strategic context and the funds needed to reach its exits.

## Scope of the evidence

These are local mediated games. In a deployment, timing, interruption,
messages sent outside the game and control over randomness may offer
additional opportunities. Include those as moves or observations when
they matter. A result about a LAS program concerns the opportunities it
describes. The [test record](../trials/13/README.md) separates the
calculations, implementation checks and remaining assumptions.
