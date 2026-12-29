# Trial 08 · Who wants the seat?

**A candidate who declines may still get the benefit if someone else joins.**
That makes the invitation policy part of the game. With the same two people,
job and bond, asking both at once can leave the job empty. Asking just one
can fill it for sure.

[LAS recruitment library](../../examples/las/recruit.las) · [Job and callers](../../examples/las/maintenance.las) · [Predictions](protocol.md) · [Exact checks](check.py) · [Results](results.txt)

## Who is a player?

For a closed analysis, start with the people whose choices or welfare we
intend to model. In the example, `@game(Ada, Bo)` declares two residents.
Both have a utility even when nobody applies. Neither is initially a worker.

| Question | What the program specifies |
|---|---|
| Who could act? | The enclosing game supplies a finite roster and their initial resources. |
| Who is eligible? | The caller passes a tuple of candidates to recruitment. Other people can still be affected. |
| Who is asked, and what do they know? | The procedure chooses the order or draws a name, shows terms and requests consent. |
| Who takes the role? | A selection rule returns a person or `None`. Applying here is binding if selected. |
| What becomes obligatory? | Only the appointee posts the bond. The job specifies which action returns or forfeits it. |

A library should be able to take a person as an argument to a role. It need
not know how that person was recruited. For example, the two calls below
are ordinary procedure calls in [maintenance.las](../../examples/las/maintenance.las).

~~~python
worker = lottery(people, terms)
show(people, "appointed", worker)
if worker == None:
    return 0, 0
own, other = maintain(worker, bond, cost_a if worker == a else cost_b)
~~~

The public announcement lets each resident know whether to expect a request.
The lottery keeps individual applications private except for what selection
itself implies. The queue uses the unmodified [first_take](../../examples/las/turns.las)
procedure. A queue exposes earlier answers. The single invitation names
one randomly selected candidate and offers no fallback.

An open call such as “anyone can join” describes eligibility. By itself it
gives no probability of an arrival, no population size, no private costs and
no behavior. An execution service could wait for arrivals until a deadline.
A finite analysis can instead condition on a roster, draw an eligible subset
from a larger roster or take an arrival process as an explicit assumption.
A chance draw of a willing arrival takes the willingness as given. To study
a change in terms, put the decision to accept inside the game. If discovery,
waiting, multiple identities or competing opportunities matter, they need
their own model. This experiment assumes two distinct known people, adequate
collateral and no cost of applying or of locking funds.

## How this relates to Vegas

[Vegas #39](https://github.com/elazarg/vegas/issues/39) puts the fallback of
a failed join in the context before the action. This is a useful rule for
what resources and information a caller may use on failure. No deposit or
secret from the missing person is available. The
[later discussion of obligations](https://github.com/elazarg/vegas/issues/39#issuecomment-3695060025)
raises the separate problem of a promise that goes unfulfilled after others
have acted. Here, abandonment resolves the outstanding obligation when it
happens. Earlier actions stand.

The [bond proposal](https://github.com/elazarg/vegas/issues/39#issuecomment-3703746077)
suggests separating collateral from the game's ordinary stakes. I modeled a
single obligation with a bond, an escrow and a sink. There is no game pot or
free exit after appointment. Passing is free before appointment. The sink
receives forfeited funds and confers no benefit on the other resident.
These are explicit game rules. LAS does not currently reserve or protect a
bond at the interpreter level, authenticate identities or enforce consent
for arbitrary transfers. The tests audit these particular programs.

## The experiment

Both residents receive 6 units of utility if the work gets done. The worker
also bears a private effort cost, 0 or 11 with equal probability, learned
after appointment. Completing returns the bond. Abandoning costs the bond
and produces no benefit. Everyone has utility zero if the job stays vacant.

With a bond of 1 the worker completes cheap jobs and abandons expensive ones.
With a bond of 6, even expensive work costs the worker less than abandoning
it (net utilities −5 versus −6). Solving that continuation gives the
following reusable table of expected utility for one resident.

| Bond | Nobody appointed | I am appointed | The other resident is appointed |
|---|---:|---:|---:|
| 1 | 0 | 5/2 | 3 |
| 6 | 0 | 1/2 | 6 |

The three values suffice here because the cost is fresh, and the selected
worker's optimal later behavior and both payoffs given the appointment do
not otherwise depend on how the seat was filled. Mixing those values by
appointment probabilities reproduced the full payoffs and best unilateral
values on all 24 pure entry profiles across three mechanisms and two bonds.

### Simultaneous applications

Suppose the other person applies with probability p. Write S for my expected
payoff if selected and O if the other person is selected. Passing gives pO.
Applying gives (1−p)S + p(S+O)/2 because ties use a fair lottery. The
symmetric independent equilibrium has p = 2S/(S+O) for these values.
With both residents playing that strategy, the vacancy probability is
(1−p)². The exact LAS solver checked deviations that can change both
the entry decision and later service choices.

| Bond | Each applies | Seat filled | Completion given filled | Overall completion |
|---|---:|---:|---:|---:|
| 1 | 10/11 | 120/121 | 1/2 | 60/121 ≈ 49.6% |
| 6 | 2/13 | 48/169 | 1 | 48/169 ≈ 28.4% |

**Equilibrium selection matters.** At each bond there are also two pure
equilibria in which exactly one named resident volunteers. Those fill the
seat for sure, and raising the bond increases completion from 1/2 to 1.
The drop above is specific to symmetric independent play.

### Invitation order

With just one random invitation, declining leaves the seat vacant. The
candidate accepts because S is positive. With public sequential offers,
the last person would accept for the same reason. The first passes because
O exceeds S. Both mechanisms fill the seat with probability 1 under this
reasoning. At bond 6, completion is certain.

My first queue check mistakenly asserted that backward induction gave the
only Nash entry profile. The exact check found a second one. If Ada takes
the job, Bo can plan to refuse without ever being asked. Forcing Ada to
pass shows Bo would strictly prefer to take it at that point. The revised
test distinguishes these two checks and keeps the original predictions.

### What does the candidate know?

At bond 6, give both residents their independent private costs before asking.
A low-cost resident gains 3 by applying against a rival who applies only at
low cost. A high-cost resident loses 21/4 in expectation by applying.
These type-dependent strategies are an equilibrium. Completion occurs if at
least one cost is low, with probability 3/4. Selecting volunteers has changed
the distribution of costs among workers. The unconditional continuation
table above now gives the wrong answer. A reusable summary would have to
retain the information relevant at entry.

## Reproduction

~~~sh
python3 -m trials.08.check
python3 -m las.run play examples/las/maintenance.las --game lottery6 --player Ada --seed 9
~~~

Replace the entry name with `lottery1`, `queue1`, `queue6`, `one1`, `one6`
or `informed6`. The interactive runner plays the other resident uniformly.
The equilibrium policies are in the trial checker. The checker also audits
every legal history for consent, correct assignment, bond flows and payoffs.
This is a controlled example with predictions written before running the
comparison. It is not a held-out game or an empirical prediction about
actual participation. The trial 07 language and libraries remain unchanged.
