# Trial 15 · Who leads, who decides and who sees the hand?

[Walkthrough](../../docs/bridge.md) · [Rules](../../examples/bridge) ·
[Proof](../../research/contracts/Bridge.lean) · [Tests](../../tests/test_bridge.py)

The question is whether ordinary procedures suffice for a game whose
auction decides the roles, whose turn order depends on play and whose
first public card changes a hand from private to visible. Team play
adds two simultaneous executions of those same rules on one deal.

## Reproduce

Run these checks from the repository root with Python 3.10 or later. They use only the standard library.

~~~sh
python3 -m unittest tests.test_bridge tests.test_subsets tests.test_language
python3 -m trials.15.check
./bin/las simulate examples/bridge/bridge.las --strategy practice --seed 7
./bin/las simulate examples/bridge/teams.las --param boards=3 --strategy practice --seed 7 --report swing
~~~

The optional proof checks with the Lean standard library.

~~~sh
lean +leanprover/lean4:v4.37.1 research/contracts/Bridge.lean
~~~

`./bin/las check examples/bridge/bridge.las` is expected to give an
inconclusive result and exit 3. The very first hand exceeds the default
history budget. A single play takes one transition for that draw.

## Control flow

The rule reference is the [World Bridge Federation's laws](https://www.worldbridge.org/regulations/2017-laws-of-duplicate-bridge/).

| Rules | Reference | Checks |
|---|---|---|
| Deck, seats and board cycle | [Laws 1–2](https://www.worldbridge.org/wp-content/uploads/2016/12/2017LawsofDuplicateBridge-paginated.pdf#page=17) | Sorted, disjoint hands, exact deal probability, dealer and vulnerability |
| Auction and declarer | [Definitions and Laws 17–19, 22](https://www.worldbridge.org/wp-content/uploads/2016/12/2017LawsofDuplicateBridge-paginated.pdf#page=25) | Minimum and maximum auctions, doubles through passes, higher bids, first partner to bid the final strain |
| Dummy and trick play | [Laws 41–45](https://www.worldbridge.org/wp-content/uploads/2016/12/2017LawsofDuplicateBridge-paginated.pdf#page=37) | Disclosure after the lead, control of both hands, follow suit, discards, trumps, next leader |
| Scoring | [Laws 77–78](https://www.worldbridge.org/wp-content/uploads/2016/12/2017LawsofDuplicateBridge-paginated.pdf#page=57) | Each raw score row, the sign for each partnership and every IMP boundary |

A maximum auction takes 319 calls. Delay the opening for three passes.
For each of 35 bids, allow a bid, double and redouble, with two passes
after each. A final pass ends the auction. This gives `3 + 35 × 9 + 1`.
A fourth opening pass or a third consecutive pass after any non-pass
would have stopped an earlier prefix. Each new bid strictly increases
and each can be doubled and redoubled only once. Card play adds another
52 choices, giving **371 decisions**.

The two-room test puts all 13 clubs in North, diamonds in East, hearts
in South and spades in West. The open room plays 1NT by North for −350.
The closed room either passes out or plays 4H by North for +510. The
open room has exactly the same 56 requests, menus and player views
throughout both runs. Its last 52 choices take place alone when the
closed room passes out. Only the final comparison changes, from −8 to
−13 IMPs for Red.

## Value of seeing dummy

[check.py](check.py) checks the two layouts, the exact probability of
each, East's initial menu and signals, and pairwise card comparisons
for each hand size from 2 to 13. A card in either high hand beats every
competing card of its suit. The [Lean proof](../../research/contracts/Bridge.lean)
uses this fact to cover all legal continuations. The connection to the
interpreter is checked by examples and direct inspection.

| Tricks | Histories per rule | East before a peek is allowed | East with a peek |
|---:|---:|---:|---:|
| 2 | 16 | 1 | 2 |
| 3 | 864 | 3/2 | 3 |
| 13 | 496,437,282,983,993,258,004,185,088,000,000,000 | 13/2 | 13 |

The script counts histories by dynamic programming. Once the winning
hand is fixed, each trick can be described by the suit that hand plays.
There are only two such suits. Each low hand can follow just one of
them. Track the remaining length and one suit count in each of these
three hands. The fourth hand is always void, with every remaining card
legal. Multiply by the number of distinct cards for each choice of suit.
On trick one allow only the suit shared with East. Sum both possible
suits of the opening lead and both layouts.

The exhaustive auditor checks those counts and best replies on two and
three tricks. For every size the profile evaluator visits two histories
per policy. The full 52-card case also goes through the ordinary board
procedure. After `1NT` and three passes East has identical requests in
the two worlds. The script tries all 26 combinations of layout and
opening card, then uses the first legal card for the rest of the board.

## Optional independent referee

[OpenSpiel](https://github.com/google-deepmind/open_spiel/tree/master/open_spiel/games/bridge)
is used only by [crosscheck.py](crosscheck.py). The comparison used
`open_spiel==2.0.2`. To reproduce it, install that package in a separate
environment and run the module using that environment's Python.

~~~sh
python3 -m venv out/spiel
out/spiel/bin/python -m pip install open_spiel==2.0.2
out/spiel/bin/python -m trials.15.crosscheck
~~~

The test translates the same hands to both engines, disables OpenSpiel's
double-dummy shortcut, checks every controller and legal menu, sends
the same action to both referees, then compares all four signed scores.

| Cases | Boards | Decisions |
|---|---:|---:|
| 35 bids × 3 multipliers × 2 vulnerabilities × 14 possible trick totals | 2,940 | 167,580 |
| Shuffled hands with random legal calls and plays | 256 | 16,039 |
| Four passes and the maximum auction | 2 | 375 |
| **Total** | **3,198** | **183,994** |

The prescribed deals assign the top card in each of the first twelve
tricks to the intended winner. The last trick uses four aces of different
suits. The previous winner leads with the trump ace, or any ace at no
trump. The comparison checks the intended trick count on each board.

All cases agreed. These tests concern legal moves, controllers and scores
on those paths. Observations, the two-room protocol, chance probabilities
and strategic conclusions have separate checks. No exhaustive result for
the unrestricted game follows from this comparison.
