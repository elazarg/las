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
- `views` and `balances` show each role's own transcript and the ledger
  at the end of the recorded prefix. `rounds` counts completed decisions
  with simultaneous requests counted together.
- `finished` distinguishes terminal plays from prefixes. A finished game
  has `utilities` by player. A completed unvalued form has `result`.
  A prefix has `next`, the pending event with no fabricated reply.

Recording uses the actual distributions supplied during play. A policy
is called once for each of its decisions. A strategic choice with a
uniform policy and a uniform chance event remain distinct in the log.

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
no listing. A `finite` menu has `values`. A `vector` includes its length
and component space. A `where` menu identifies its base, predicate and
parameters. Other descriptions include integer and rational bounds,
strings, optional submissions and table fields. A law supplies exact
`probabilities` as value and probability pairs, a `uniform` menu, or a
menu with relative `weights`. Compact menus and weights stay compact.
