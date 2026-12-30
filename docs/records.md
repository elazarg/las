# Take a play apart

These interfaces are for a trusted game designer or analyst. An entire
record contains private information. To send a player their own request,
use the [player interface](las.md#python-interface) or
`las.interchange.decision(turn)`. That function includes only the role,
prompt, menu and local view.

## Before play

~~~sh
./bin/las describe examples/games/auction.las --json
~~~

The inventory contains parameter defaults and current values, opening
funds, roles and the source of the
entry, valuation, named policies and helper procedures. Each procedure
has its original LAS definition, constants used in its body, call targets
and a list of rule sites. Each site carries a file and line, kind, an
expression and any named arguments the compiler identified. An expression
such as `knows=a` gives the name in the source. It makes no claim about
the value of `a` at runtime.

`together` entries have a nested inventory per table, including the map
from roles to seats. A procedure is listed once per inventory, even when
called many times. An inventory describes the source. It cannot say
whether a site is reached, how often it runs or whether a claim holds.

## Record a play

~~~sh
./bin/las simulate examples/games/auction.las --strategy truthful --seed 7 --json > auction.json
~~~

The document names the entry, players in utility order, initial funds,
parameter values, profile and seed. Each element of `runs` is a separate play.

- `events` preserves execution order. A draw has a chance law and value.
  A joint decision is one `round`. It contains each request with its
  pre-round view, menu, policy distribution, actual answer and any
  analyst-only knowledge claims. A `show` names its recipients. A `pay`
  names an asset and both accounts. A `reward` names a player and score
  stream. A `tick` records periods on one game's clock.
  A `report` retains a private measurement, its label and its table path.
- `views` and `balances` show each role's own transcript and the ledger
  at the end of the recorded prefix. `rounds` counts completed decisions
  with simultaneous requests counted together.
- `finished` distinguishes terminal plays from prefixes. A finished game
  has `utilities` by player. A completed unvalued form has `result`.
  A prefix has `next`, the pending event with no fabricated reply.
  For a [declared stream objective](las.md#games-that-continue-forever),
  a prefix also has `progress` with the objective, elapsed periods and
  a subtotal or running average. Its `values` are null for an average
  before any period has closed. There is no `utilities` field at a cutoff.

Recording uses the actual distributions supplied during play. A policy
is called once for each of its decisions. A strategic choice with a
uniform policy and a uniform chance event remain distinct in the log.

## Measure something privately

In [Auction](../examples/games/auction.las), the efficiency loss is
the difference between the larger private value and the winner's
value. The referee knows both values. Each bidder sees only their own
and the announcement of the winner and price.

~~~text
winner_value = a if winner == A else b
report("loss", max((a, b)) - winner_value)
~~~

`report` saves a value for the analyst. It sends no message and changes
no payoff, balance, decision round or game clock. It counts as a referee
event for stepping and replay. Use `show` to give a player information.
Use `reward` to add an amount to a score stream.

~~~sh
./bin/las simulate examples/games/auction.las --strategy truthful --seed 7 --runs 20 --report loss
./bin/las evaluate examples/games/auction.las --param cap=2 --report loss
./bin/las evaluate examples/games/auction.las --param cap=2 --strategy truthful --report loss --deviation A=bid_zero
~~~

The first command samples twenty plays at the default size. The last
two compute probabilities for the small instance. Here is what the
policies imply when both values are uniform on 0, 1 and 2.

| Bidding policies | Expected revenue | Loss 0 | Loss 1 | Loss 2 |
|---|---:|---:|---:|---:|
| Both uniform | 5/9 | 2/3 | 2/9 | 1/9 |
| Both truthful | 5/9 | 1 | 0 | 0 |
| A bids zero, B truthful | 0 | 8/9 | 1/9 | 0 |

The first two rows have the same **distribution of prices**. In both
cases bids are independent and uniform, and the price is their minimum.
Only in the second row do the bids always send the lot to someone who
values it most. In the last row loss occurs just when A values the lot
at 2 and B at 1. At a B value of zero, A wins the tie.

`--report loss` groups plays by their whole sequence of `loss` reports.
A play with one report of zero gives `(0,)`. A play without a matching
report gives `()`, even if the label was misspelled. A reported `None`
gives `(None,)`. Each sequence gets the probability of its plays. This
avoids giving long games more weight just because they log more events.
Simulation lists unfinished prefixes separately.

In Python, `runtime.reports(state, "loss")` accepts a position's `state`
or a completed `outcome`. Each value from a component of `together`
comes with its table path in a `record(table=..., value=...)`. In an
exact evaluation `reports` gives the distribution of sequences.
`joint` preserves how a report relates to the views, scores and
balances on the same play.

~~~python
from fractions import Fraction
from las.api import entry
from las.evaluation import evaluate

game = entry("examples/games/auction.las", parameters={"cap": 2}).game
result = evaluate(game, report="loss")
assert result.reports[(1,)] == Fraction(2, 9)
for row, (loss,) in result.joint:
    views = dict(row.views)
    a = views["A"][0][2]
    b = views["B"][0][2]
    assert sum(row.utilities) + loss == max(a, b)
~~~

A private log can change without changing the game played by the
participants. `compare` and `relink` omit these reports, and the
Gambit export omits them too. Check the report law separately if a
client needs a particular statistic.

## Return to a decision

The first four events of [Auction](../examples/games/auction.las) are
two private value draws and their deliveries. Hold them fixed and try a
different pair of bids. This example is self-contained.

~~~python
from random import Random
from las.api import load
from las.interchange import replay, sample
from las.runtime import Referee

m = load("examples/games/auction.las")
game, bids = m["auction"].game, m["truthful"]
run = sample(game, bids, rng=Random(7))
actual = replay(game, run, bids)
before = replay(game, run, through=4)
assert all(d.accepts(0) for d in before.decisions)

changed = before.advance({"A": 0, "B": 0})
while isinstance(changed, Referee):
    changed = changed.advance()

assert actual.outcome.balance("Coin", "Seller") > 0
assert changed.outcome.balance("Coin", "Seller") == 0
~~~

To read the file above, use `run = json.loads(Path("auction.json").read_text())["runs"][0]`
with the standard library's `json` and `pathlib.Path`. Replay takes the
original game, checks draws and joint actions against the rules and
reconstructs the observations and effects. Pass a profile as the third
argument to check the recorded policies and that each choice is in their
support. With no profile the probabilities attached to player decisions
are ignored. A full replay also checks the recorded result. A requested
prefix checks just those events.

Keep the source revision and the same parameters with a record. Source locations are checked,
so even a line number change can break a replay. This is a reproducibility
check under trusted inputs. It cannot establish how a recorded random
value was generated or whether other histories satisfy the rules.

A different pair of bids at this particular position is a counterfactual
about a play. For a change in one player's **policy** over their possible
views, use [`evaluate --deviation`](arguments.md#3-what-can-a-single-deviation-establish).

## Values and move descriptions

| LAS value | JSON representation |
|---|---|
| Boolean, small integer, string or `None` | JSON Boolean, number, string or null |
| Integer with absolute value at least 2⁵³ | `{"integer":"100000000000000000000"}` |
| Nonintegral rational | `{"rational":"1/3"}` |
| Tuple | JSON array |
| Record | `{"record":{"winner":"A","price":4}}` |
| Submission or refusal | `{"submission":4}` or `{"submission":null}` |
| Compact integer interval | `{"interval":[0,1000000000000]}` with inclusive bounds |
| Interval with changes | The same object with `updates` holding index and value pairs |

`las.interchange.data` and `read` encode and decode individual values.
A menu supplies `kind` and `size`. Size is null when the author supplied
no listing. A `finite` menu has `values`. A `vector` and a `subsets` menu
each carry `length` and a source menu `entries`. A subset answer uses
distinct entries in source order. A `where` menu identifies its base, predicate and
parameters. Other descriptions include integer and rational bounds,
strings, optional submissions and table fields. A law supplies exact
`probabilities` as value and probability pairs, a `uniform` menu, or a
menu with relative `weights`. Compact menus and weights stay compact.
