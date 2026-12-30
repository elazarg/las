# Trial 13 · Describe first, analyze when possible

[Protocol](protocol.md) · [Source](replay.py) · [Guide](../../docs/las.md)

The development question was whether an author could use one set of rules
for ordinary play and for analysis, including games where the existing
exact analyzer could give no answer.

## Reproduction

Run from the repository root with Python 3.10 or newer.

~~~sh
python3 -m unittest discover
python3 -m trials.13.replay
python3 -m trials.13.chase
python3 -m trials.12.compatibility
python3 -m las.cli analyze examples/games/odds.las
python3 -m las.cli analyze examples/games/odds.las --game posted
python3 -m las.cli simulate examples/games/rally.las --seed 2 --steps 6 --runs 3 --trace
python3 -m las.cli simulate examples/games/auction.las --seed 7 --strategy truthful --trace
~~~

The following two commands are expected to exit with code 3.

~~~sh
python3 -m las.cli check examples/games/auction.las
python3 -m las.cli analyze examples/games/rally.las --max-steps 20
~~~

## Results

- The [syntax tests](../../tests/test_syntax.py) check both control and
  disclosure. Under uniform play the controlled bit is worth 1/2 more to
  its owner as a best reply than the chance bit. The second player gains
  26 from responding to a posted bit. See the [calculation](../../docs/design.md#the-smallest-working-example)
  for arbitrary independent biases.
- The position replay agrees with the exhaustive audit on 62 exports,
  3,679 legal histories and 1,662 player decision views. It branches through
  the public referee API, checking prompts, menus, transcripts, decision
  rounds, terminal results, utilities, balances, the full event log and
  chance weights with multiplicity. It visits the siblings in reverse order.
  It compares the uniform profile evaluator's exact joint law with the
  one computed from the full contract. The drivers share the event semantics. This tests the interfaces
  and their traversal, and cannot catch every error in the shared code.
- The replay includes unvalued forms. It skips the known invalid committee,
  the large [board experiment](../12/board.py), the large auction and
  the indefinite rally, the rational pie division and the allocation
  predicate, the default 8×8 pursuit game and the continuing orchard. The earlier [compatibility test](../12/compatibility.py)
  compares directly with the previous interpreter on 39 exports with
  3,359 histories and one expected rejection.
- With the seed above the rally finishes twice and stops once at a tie.
  The stopped prefix has rewards and views, with no invented terminal
  score. The large auction draws two private values, asks for simultaneous
  bids, settles the price and transfers the lot. Uniform sampling and
  answer checks use direct indexing.
- [Duration and endpoint tests](../../tests/test_runtime.py) include 1,200
  events on a single finished path and a prefix of a game with no return.
  They also include an invalid unplayed branch. A valid path goes through.
  A requested audit finds the fault. [Menu tests](../../tests/test_spaces.py)
  cover integer intervals beyond machine word sizes, refusal, sealed
  commitments and 65 simultaneous binary decisions by a shared player.
  Under the assumptions of [trial 06](../06/README.md), separate analyses
  suffice to compute and play the joint best reply in the last example.

## Further tests after the initial protocol

[Move spaces](../../tests/test_moves.py) separate validation of an actual
move from the availability of any uniform sampler or finite listing.
[Evaluation](../../tests/test_evaluation.py) tests the laws of individual
policies and specified unilateral changes. On five finite exports it
compares these laws directly with the full contract. For the scored games
it also plays the strategies computed by the exhaustive solver and checks
their actual gains. The [worked examples](../../docs/arguments.md) include
a rational offer with a profitable deviation and a threat at an unreached
decision.

[Play records](../../tests/test_interchange.py) replay every prefix of
eight sample plays and check the endpoint projections separately.
[Game time](../../tests/test_periods.py) checks that the same form can
support opposite preferences over payment dates. It also checks table
clocks and the relative order of periods and rewards in comparisons.

The [parameter tests](../../tests/test_parameters.py) vary the large
auction's cap over 0, 1, 2 and 4. In each case the exact history count
is `(cap + 1)^4` and the computed truthful profile has zero gains.
The test makes no assertion covering every auction size.

[Chase](../../docs/chase.md) has a [separate check](chase.py).
A direct calculation on the grid agrees with both one-turn best replies
on sides 2 through 7. It also checks the count of paths and the capture
probability on three multiple-turn games. On a 2×2 board and with two
turns, seeing Tracker's move changes Runner's best payoff against uniform
Tracker from 5/9 to 1. On a 3×3 board both are 1. A [play and replay
test](../../tests/test_chase.py) uses a board of side one trillion.

[Roster tests](../../tests/test_rosters.py) check the public good at
sizes 1 through 6 with two different multipliers. For 200 members a
one-history budget per policy still suffices to find the individual
gain of 99/100 from keeping a contribution. Other checks compare a
group declaration with individually named roles and exercise funding,
composition, private votes and separate valuations.

[Private report tests](../../tests/test_reports.py) compare games with
and without logging and check their player views, best replies and EFG
exports. A pair of games has identical report and utility distributions
separately, yet the two joint distributions have disjoint support.
The [auction calculation](../../docs/records.md#measure-something-privately)
checks the link between realized utilities and loss for every outcome.

[Continuing play](../../tests/test_streams.py) checks two objectives
against three pairs of policies over fourteen years at each of five
discount factors. It tests unfinished periods, closed forms that do
return, replay and role-specific policies. The [orchard proof](../../docs/orchard.md)
is an argument for arbitrary horizons in the two-state model.

These examples are selected demonstrations. They provide no bound on
analysis cost, no guarantee that arbitrary code terminates and no evidence
that unfamiliar readers prefer one spelling of the rules.
