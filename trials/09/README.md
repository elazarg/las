# Trial 09 · What would make me apply?

**We can solve for the value of playing a role once and then offer it to
different populations.** Under a fair lottery with independent downstream
play, an applicant only needs the value of the role, their outside option,
the cost of applying and their chance of winning if they apply.

[Predictions](protocol.md) · [Participation interface](../../las/participation.py) · [Role lottery](../../las/recruitment.py) · [Frozen results](results.txt)

## One role, two pools

In the [auction](../../examples/las/auction.las), role A earns 2/3 in
expectation by bidding optimally against a uniform rival. Suppose three
people, including me, are eligible for A. Applying costs 3/8 even if I lose
the lottery. My outside option is zero. Kai and Lee are the other applicants
I might face. The eventual rival bidder is a separate person.

| Kai applies | Lee applies | Expected competing applications | My chance if I apply | Apply minus pass | Best choice |
|---:|---:|---:|---:|---:|---|
| Always | Never | 1 | 1/2 | −1/24 | Pass |
| Independently with probability 1/2 | Independently with probability 1/2 | 1 | 7/12 | +1/72 | Apply |

In the second row I sometimes win unopposed. My probability of selection
is 1/4 × 1 + 1/2 × 1/2 + 1/4 × 1/3. The two pools have the same names,
size and expected competition. These are alternative assumptions about
others' behavior. No equilibrium claim is needed to compare my incentives.

This was a [follow-up](pool.py). The [full 433-history game](pool.txt)
confirmed both decisions. The initial follow-up check incorrectly assumed
the baseline candidate would bid optimally if appointed. I corrected that
check to use uniform bidding for the baseline. The alternative values and
the best reply both allow optimal bids.

## A contract for a seat

Let V be the original role's optimal expected utility against a fixed
profile of other players. The role becomes available through a fair lottery.
A person who passes or loses keeps their outside utility x. Every applicant
incurs cost c. If K other people apply, selection has probability 1/(1+K).
Use the distribution of K given the candidate's observations and conditional
on applying. Write q for the resulting selection probability.

**Apply minus pass = q × (V − x) − c.**

On being selected, any subsequent strategy a candidate uses can earn at
most V. Their extra recruitment history carries no information about the
fresh game and the other players ignore it. They can achieve V by following
the original best reply. On losing they keep x. Weighting these two outcomes,
subtracting the application cost, and comparing with passing gives the formula.
The scalar can be reused without exploring a new game for every pool.

For n candidates including me, each rival independently applying with
probability p, averaging 1/(1+K) gives q = (1 − (1−p)ⁿ)/(np) for p > 0
and q = 1 for p = 0. This follows by integrating (1−p+pt)ⁿ⁻¹ from 0 to 1.
The law of K can also be supplied directly. No guess about the population
is made by the library.

The executable [Contest](../../las/recruitment.py) wrapper draws each person's
private outside option uniformly from the supplied alternatives, solicits
simultaneous applications, and announces the selected person or vacancy.
A winning candidate inherits the role's utility and funded accounts.
The application cost is a utility cost. The wrapper neither collects a fee
from a personal account nor verifies that a candidate can afford the original
stake. Incumbents receive zero if the role stays vacant. When the role is
filled, the original game runs with its own observation history. The wrapper
uses the shared-player machinery from trial 06.

## When a single number is insufficient

In [trial 08](../08/README.md) a resident can benefit from someone else's
appointment. Giving everyone a fixed outside value would erase this incentive.
The general interface takes the game **including** recruitment. It reports
each invitation from the perspective of the player who sees it, keeping
private observations separate and grouping hidden histories together.

1. The exporter audits the whole program once. A player's last decision view
   and action identify all of their earlier decisions by perfect recall.
   The exporter groups terminal histories by these sequences across players,
   retaining chance mass and chance-weighted utility sums. The exported
   object has no game or program callbacks.
2. For a supplied behavioral profile, multiply each player's action
   probabilities along each sequence. Weighting the cells by all other
   players' probabilities leaves the candidate free to deviate.
3. Working backward, sum indistinguishable histories before maximizing.
   Accumulate both payoffs and reach mass. For each legal answer divide its
   weighted value by the incoming mass. These values optimize later play
   separately after each answer. The invitation's probability also includes
   the candidate's earlier choices under the supplied profile.

An unreached invitation has probability zero and no conditional estimate.
Change the strategy that keeps it off the path to examine it. A reachable
invitation can still price an answer that its owner normally never chooses.
This representation can be as large as the original tree. It lets us vary
behavior without rerunning the source. Only the seat formula dispenses with
enumerating the recruitment game in the first place.

The [development checks](development.py) reproduced the two trial 08 mixed
equilibria and the +3 and −21/4 conditional incentives for low and high costs.
They also compared against exhaustive pure plans for the market, repeated
turns, private costs and the backup who is never called. For example, a
buyer who hears a uniformly random claim about hidden quality values buying
at zero under either claim. Optimizing after seeing the true quality would
incorrectly give the buyer information.

## Held-out test

The implementation, comparator and test procedure were frozen before
opening either [selected game](sample.txt). I translated and evaluated both.
They passed on the first comparison, with no changes to LAS or the recruitment
wrapper. The escrow translation uses [optional decisions](../../examples/las/choices.las).
The lights translation uses the [sealed ballot](../../examples/las/ballots.las).
In each case the first declared role was made available to two candidates.

| New game | Base histories / decision views | Role | Value vs uniform play | Value vs biased play | Histories with recruitment |
|---|---:|---|---:|---:|---:|
| [Escrow](../../examples/las/escrow.las) | 27 / 13 | Buyer | 425/9 | 785/18 | 109 |
| [Double Flip Lights](../../examples/las/lights.las) | 81 / 42 | P1 | 30 | 350/9 | 325 |

Both base games matched independent Vegas exports on action paths, menus,
decision partitions, uniform probabilities, utilities and implied balances.
Vegas checks only the underlying game. Recruitment was added in LAS.

The [validation](validation.py) compared both candidates' conditional values
against the seat formula in three scenarios per game. With uniform incumbent
play, the rival always applied or always passed. In the third scenario the
rival applied with probability 1/3, and incumbent menu weights were proportional
to their one-based positions. All 12 comparisons agreed exactly. For the
first candidate in each scenario the original solver also optimized over the
full game. Replay confirmed the best reply and each forced entry alternative.
See the [recorded results](results.txt). This is a small author-scored sample.

## Reproduce

~~~sh
python3 -m trials.09.development
python3 -m trials.09.check
python3 -m trials.09.pool
~~~

The middle command verifies source and test hashes and uses the included
EFG files. With the sibling Vegas checkout, `python3 trials/09/select.py`
reproduces the selection. These targets now belong to the development set.

## Bounded follow-up · who applies?

I used the original second-price auction to test forming a game as well as
pricing a seat. With truthful bidding, role A is worth 1/4. Two candidates
each have an outside option of zero. Applying costs 3/16. If the other
person applies with probability p, applying is worth (1 − p/2)/4 − 3/16.
The expression vanishes at p = 1/2.

[The check](formation.py) found that either candidate can apply alone, or
both can apply independently with probability 1/2. These give vacancy
probabilities 0, 0 and 1/4 respectively. The full solver allowed each player
to change every decision, including how to bid after appointment. Nobody
could gain in any of the three profiles. This checks the four pure entry
profiles and the interior symmetric candidate under truthful bidding. It
does not enumerate every possible bidding equilibrium.

~~~sh
python3 -m trials.09.formation
~~~
