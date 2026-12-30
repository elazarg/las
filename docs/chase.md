# What is it worth to see the pursuer?

[Chase](../examples/games/chase.las) is a two-player pursuit game.
Tracker starts at the origin. Runner starts in a uniformly chosen other
square. Each turn both players can stay put or step north, east, south
or west. They decide simultaneously. Meeting on the same square ends
the chase. Crossing paths is safe. Each player gets 1 for winning and
−1 for losing.

Play Tracker on the default 8×8 board. The `dodge` policy moves Runner
as far as possible from Tracker's last known position. The second
command gives the referee's account of a match on a much larger board.

~~~sh
./bin/las play examples/games/chase.las --player Tracker --strategy dodge --seed 7
./bin/las simulate examples/games/chase.las --strategy dodge --seed 7 --param side=1000000000000 --trace
~~~

The rules use a single integer draw to locate Runner. They consider at
most five destinations per move, whatever the size of the board. A
larger board changes the range of the draw and the coordinates. A play
still needs at most twelve turns at the default horizon.

## One change to the rules

Tracker hears the distance to Runner, measured in horizontal and vertical
steps. Runner knows Tracker's starting square. After that we can change
what Runner learns by setting `visible`.

~~~text
simultaneous:
    tracker = choose(Tracker, "track", moves(tracker), knows=tracker)
    runner = choose(Runner, "flee", moves(runner), knows=runner)

if visible:
    show(Runner, "track", tracker)
else:
    show(Runner, "caught", tracker == runner)
show(Tracker, "distance", distance(tracker, runner))
~~~

The two positions in the `knows` claims are the old positions.
Each player chooses before either position is updated. If play
continues, Runner knows either Tracker's new square or just that
capture failed. A player can remember their own moves in both versions.

## Count histories, then compute odds

Shrink the same game to two turns on a 2×2 board. Start both players on
the policy that chooses uniformly at each request.

~~~sh
./bin/las check examples/games/chase.las --param side=2 --param turns=2 --outcomes
./bin/las law examples/games/chase.las --param side=2 --param turns=2
~~~

On this board, two distinct squares have three legal destinations each
and two in common. Of the nine pairs of moves, two end in capture.
There are three possible starting squares for Runner.

| End of play | Histories | Tracker wins | Probability per history |
|---|---:|---:|---:|
| First turn | 6 | 6 | 1/27 |
| Second turn | 189 | 42 | 1/243 |

That gives 48 wins in 195 histories. The chance of capture is
**6/27 + 42/243 = 32/81**. Any first-turn win has nine times the
probability of a particular second-turn finish. Tracker's expected
payoff is therefore −17/81.

## Which moves can Runner make depend on Tracker?

~~~sh
./bin/las analyze examples/games/chase.las --param side=2 --param turns=2
./bin/las analyze examples/games/chase.las --param side=2 --param turns=2 --param visible=False
~~~

| What Runner sees after moving | Runner decision views | Uniform payoff | Best payoff against uniform Tracker |
|---|---:|---:|---:|
| Tracker's square | 24 | 17/81 | 1 |
| Capture status | 12 | 17/81 | 5/9 |

To see why, move Runner to the square diagonally opposite the origin on
turn one. It is reachable from every possible start and Tracker cannot
reach it. With sight, Runner can again move diagonally opposite Tracker's
last position and escape for certain.

Without sight, Runner must use the same second-turn rule for all three
possible Tracker positions. For each of Runner's three destinations,
two of those positions allow Tracker to reach it with probability 1/3.
The capture risk is **2/9**, giving a payoff of **5/9**. Any other
first move already risks immediate capture with probability 1/3, so it
cannot do better.

On a 3×3 board Runner can escape for two turns even without sight.
From any start, move to distance at least two from the origin and then
to distance at least three. Growing the board changes the value of this
information. Both results concern a best reply to the specified opponent.

The [independent calculation](../trials/13/chase.py) scans each small
grid directly. It groups the surviving Tracker positions according to
what Runner can see before minimizing capture risk. It also computes the
uniform odds and both one-turn best replies separately from the LAS
interpreter.

~~~sh
python3 -m trials.13.chase
~~~
