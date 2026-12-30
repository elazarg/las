# An orchard with no last year

In [Orchard](../examples/games/orchard.las) two neighbours decide each
year whether to pick. The trees bear two fruit, or six if nobody picked
last year. If both pick, they split the fruit. A lone picker gets it all.
Both neighbours learn whether the fruit will be ripe next year.

~~~text
form seasons(North, South):
    ripe = False
    while True:
        simultaneous:
            n = choose(North, "pick", (False, True), knows=ripe)
            s = choose(South, "pick", (False, True), knows=ripe)

        fruit = 6 if ripe else 2
        reward(North, "fruit", harvest(n, s, fruit))
        reward(South, "fruit", harvest(s, n, fruit))
        ripe = not (n or s)
        show((North, South), "ripe", ripe)
        tick()

orchard = value(seasons, scores("fruit", discount=patience))
yield_per_year = value(seasons, average("fruit"))
~~~

`harvest` computes the picking rule above. `patience` defaults to 1/3.
Both objectives are available before the first decision. The form runs
forever. No one has to invent a last year to state what a play is worth.

## Play four years

There are five referee events per year. One joint request, two rewards,
one delivery and one tick. Ask for twenty events.

~~~sh
./bin/las simulate examples/games/orchard.las --strategy every_year --steps 20
./bin/las simulate examples/games/orchard.las --strategy wait_for_six --steps 20
./bin/las simulate examples/games/orchard.las --game yield_per_year --strategy wait_for_six --steps 20
./bin/las simulate examples/games/orchard.las --game yield_per_year --strategy wait_for_six --policy North=every_year --steps 20
~~~

The policies `every_year` and `wait_for_six` respectively pick every
year and pick only on seeing ripe fruit. Use `--policy` to give one
role a different policy. South continues to use exactly the same rule
in the last two commands.

| North | South | North's first four harvests | Discounted subtotal | Average so far |
|---|---|---|---:|---:|
| Always pick | Always pick | 1, 1, 1, 1 | 40/27 | 1 |
| Wait for six | Wait for six | 0, 3, 0, 3 | 10/9 | 3/2 |
| Always pick | Wait for six | 2, 2, 2, 2 | 80/27 | 2 |

Each run is unfinished. To inspect or resume it use
[the referee interface](las.md#python-interface). A cutoff after the
second reward but before the tick will include both rewards in the
discounted subtotal. The average covers only closed periods.

## Which policy pair do both prefer?

The three reward patterns repeat. After both pick, the initial state
returns. After both wait, they pick together next year and then the
initial state returns. With one picker every year, the fruit never
ripens and the other neighbour keeps waiting.

Let `d` be the discount factor, with `0 ≤ d < 1`. Under mutual picking
each player earns `1 / (1 - d)`. Mutual waiting earns
`3d / (1 - d²)`. These are the sums of the two geometric series.
Waiting together pays more exactly when `d > 1/2`. At `d = 1/3` the
two totals are **3/2** and **9/8**. Under the long-run average the
preferences reverse. The two yields per player are **1** and **3/2**.

## Can one neighbour do better alone?

Yes. Fix South's rule to wait for six. A North who always picks earns
two every year. This is a best reply for every finite horizon, and the
same bound carries over to both continuing objectives.

Give the ripe state a bonus of 1 and the initial state a bonus of 0.
For either decision by North, with South following the stated policy,

~~~text
fruit earned now + d × next bonus  ≤  2 + current bonus.
~~~

To check it, start with ripe fruit. South picks, so North gets at most
three and the next bonus is zero. Otherwise North can take two now,
or wait and create a bonus worth at most one. Multiply the inequality
for each year by that year's discount weight and add them up.
Intermediate bonuses cancel. The initial bonus is zero and the final
bonus is nonnegative. North's subtotal is at most that of two per year.
Always picking attains that bound. The argument covers each realized
sequence, including one produced by a randomized policy.

For `d < 1` the rewards are bounded and the series converge. Taking the
limit gives **2 / (1 - d)**. At `d = 1` divide the finite bound by the
number of years. Every average is at most **2**, and always picking
earns exactly **2**. Thus the cooperative pair fails to be an equilibrium
even when both prefer it to mutual picking.

## What is checked?

[Orchard.lean](../research/contracts/Orchard.lean) proves the bound and
its attainment for arbitrary action lists and rational `0 ≤ d ≤ 1`.
It also proves that waiting in the first year leaves a gap of at least
`2 - d` over every nonempty finite horizon, and verifies the two-year
totals for any number of cycles.

[The replay](../research/contracts/orchard.py) reads the eight transitions
from LAS, including each reward and next public signal, at the first
decision and all four second-year histories. It checks that the
policies use the appropriate signals on these views and their successors.
Lean verifies the resulting table against its model. With Lean 4.37.1
installed, run the replay from the repository root.

~~~sh
python3 -m research.contracts.orchard
~~~

The source loop carries just the ripeness flag into the following
year's rules. This last observation follows by reading the source.
The replay alone cannot establish that a later iteration of arbitrary
code behaves the same way. The translation from the interpreter to
the table and the passage to limits are outside the Lean proof.
