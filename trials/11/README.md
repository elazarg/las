# Trial 11 · Scheduling multi-round procedures

**The same two procedures can generate identical action paths and payoffs
while giving one player 165 decision views in one schedule and 93 in another.**
The distinction is whether that player knows the other person's reveal
before deciding whether to reveal.

This finding came from a follow-up. The original [frozen test](protocol.md)
**missed its prediction**. Both selected references failed their funding
checks. The follow-up uses their scores as preferences and checks no balances.

[Language guide](../../docs/las.md#multi-round-calls) · [Lockstep](../../las/language.py) · [Explicit schedule](../../las/schedule.py) · [Source programs](../../examples/las)

## The abstraction

A procedure runs up to a decision and waits for its reply. The caller
chooses which waiting procedures answer together. The branch still controls
who gets asked, what they can do, who sees each answer and what it returns.
The operators differ in what the caller needs to know.

| Form | What the caller promises | Where it works |
|---|---|---|
| `simultaneous(f(), g())` | Each procedure has exactly one decision round. | Bids and a reserve price |
| `lockstep(f(), g())` | Each unfinished procedure takes its next turn. Either can finish first. | Two offers whose acceptance stages are optional |
| `schedule(((x, y), x, y), x=f(), y=g())` | Both decide, then x, then y. Each branch must have the specified number of rounds. | Simultaneous commitments followed by ordered openings |

These calls share the enclosing game, accounts and player histories.
`together` still serves the separate purpose of running complete games with
independent ledgers and additive utility. Scheduling alone gives no rule for
combining equilibrium values.

## Before selection

In [the exchange](../../examples/las/barter.las), two people each offer an
item to the other. The [library](../../examples/las/swaps.las) takes the
item, seller and buyer as arguments. Each price of zero ends just that
procedure. No such case appears in the caller.

~~~python
book, lamp = lockstep(offer(Ada, Bo, "Book"),
                      offer(Bo, Ada, "Lamp"))
~~~

All 25 histories agreed with the [control](manual.las) on views, menus,
rounds, traces, balances, utilities and uniform weights. Sixteen paths
have both buyers deciding simultaneously, eight have one buyer, and one
has no buyers. Running the calls sequentially gives identical terminal
balance and payoff distributions under uniform play. It takes two to four
rounds instead of one to two.

The [development tests](development.py) also compared four groupings on
72 histories. With fixed left-to-right order, every phase of a nested
lockstep concatenates the pending requests of the same unfinished leaves.
Each reply goes back to its original leaf. A finished group returns its
tuple immediately. For pure grouping with no intervening logic, flattening
the result tuples therefore preserves the phases and order of effects.
This is an implementation argument and finite check, not a formal proof.
Arbitrary reordering can change disclosures or spending order.

Two independently held commitments also survived 25 paths of cancellation
or opening. A branch that overlaps another player's decision only in round
two is rejected when that path is explored. All 34 previously valid game
exports matched the trial 10 front end and the invalid committee still failed.
See [development results](development.txt).

## Frozen results

The [selection rule](select.py) kept all remaining non-chance Vegas examples
with multiple yields. I inspected keyword counts before freezing, then
opened the [selected sources](sample.txt). The sibling compiler's normal EFG
export rejected both. The first diagnostic witnesses are shown below.

| Reference | Pot | Promised | Trigger |
|---|---:|---:|---|
| [HiddenReserve](HiddenReserve.txt) | 200 | 270 | Reserve 3, bid 3, seller accepts and opens |
| [TwoRobotCorridor](TwoRobotCorridor.txt) | 200 | 380 | Both courteous, both choose time zero and open |

Per protocol those failures terminate the funded comparison. No replacement
was drawn. [The replay](check.py) verifies frozen hashes and recorded
diagnostics. It does not regenerate the external failures. This leaves no
evidence from that sample for the prediction of a native lockstep match.

## After selection · isolate the decisions

[ScoreTree.java](ScoreTree.java) calls the sibling compiler's parser, type
checker and IR translator on the unchanged sources. It requires the expected
conservation failure before asking the Gambit backend for the diagnostic
utility tree. It never writes an executable contract. The two included
trees are not evidence of solvency. The LAS translations use `payoff` and
no money. The [comparison](diagnostic.py) checks action paths, menu order,
information partitions at decisions, uniform probabilities and net scores.

* [Hidden reserve](../../examples/las/hidden_reserve.las) is sequential.
  The seller commits, the buyer bids, the seller accepts or declines and
  then opens. The ordinary procedure matched all 312 histories and the
  265 seller and two buyer decision views.
* [The corridor](../../examples/las/corridor.las) has two declarations
  per robot. Each declaration involves two moves per robot, a commitment
  and a possible opening. Vegas orders the openings. The second robot
  can see whether the first revealed. The newly added explicit schedule
  matched all 289 histories and both information partitions.

~~~python
a, b = schedule(((left, right), left, right,
                 (left, right), left, right),
                left=robot(R1, players),
                right=robot(R2, players))
~~~

Substituting `lockstep(robot(R1, players), robot(R2, players))` asks both
robots to open at once in each stage. The same procedures, menu order,
action paths and scoring rules yield the following [comparison](diagnostic.txt).

| Schedule | Rounds | R1 decision views | R2 decision views | Either player's best utility against uniform play |
|---|---:|---:|---:|---:|
| Ordered openings | 6 | 93 | 165 | 1195/12 |
| Joint openings | 4 | 93 | 93 | 1195/12 |

Consider a rule for R2 when both robots committed to a courtesy choice.
**Reveal my choice if and only if R1 revealed theirs.** Can a player
implement this using only their observations? The [test](diagnostic.py)
groups every required answer by R2's view at that decision. In the ordered
game R2 knows its own choice and sees true, false or refusal from R1.
Each of the six views calls for a single answer. With joint openings R2
knows only its own choice. Each of its two views would require both
opening and refusing on different paths. No strategy can follow the rule
on every path. The test asks whether the strategy exists, regardless of
whether it would be profitable.

The [control](timing.py) spells out the six phases in the earlier syntax.
Its full LAS trace matches the scheduled program. Five malformed schedules
are rejected. The alternative joint-opening game shows why comparing
outcomes or one best-response value is insufficient to test information.

The explicit schedule still depends on the number and order of the library's
decisions. A library edit that swaps two decisions without changing the
count would pass that check. The schedule names branches, not semantic
events inside them. This is the main remaining limitation. The added syntax
was designed after seeing the reference and needs a new held-out test.

## Reproduction

Run from the repository root with Python 3.10 or later.

~~~sh
python3 -m trials.11.development
python3 -m trials.11.check
python3 -m trials.11.diagnostic
python3 -m trials.11.timing
~~~

To regenerate the source selection and diagnostic trees, a separate built
Vegas checkout is needed at `../vegas`. The following commands use its local
test classpath and write to a temporary directory. The standard export is
expected to report the funding error. The Java diagnostic requires a JDK
compatible with the sibling build.

~~~sh
python3 trials/11/select.py | diff -u trials/11/sample.txt -
sha256sum -c trials/11/sample.txt
classpath=$(grep 'name="java.class.path"' ../vegas/target/surefire-reports/TEST-vegas.ExamplesValidationTest.xml | cut -d'"' -f4)
out=$(mktemp -d)
javac -cp "$classpath" -d "$out" trials/11/ScoreTree.java
while read -r digest file; do
    cp "$file" "$out"
    java -cp "$classpath" vegas.MainKt "$out/$(basename "$file")" --efg
    java -cp "$out:$classpath" ScoreTree "$file" > "$out/score.efg"
    diff -u "trials/11/$(basename "$file" .vg).scores.efg" "$out/score.efg"
done < trials/11/sample.txt
~~~
