# Trial 12 · What can a game library change?

Design and development study. The author has already seen the LAS corpus,
the Lorenz paired reader and batch examples, and the swapped-valuation
counterexample. This is not a held-out sample. Record failures as well as
successes. Leave the eleven earlier trials and their frozen inputs intact.

## Questions before implementation

1. Can a small procedural source cover the reference games without
   host callbacks or replaying a generator from the beginning of the game
   at every choice? Compare the new and previous front ends on all games
   in `examples/las`, including early returns, commitments, simultaneous
   preparations, scheduled reveals and shared-player tables. Require
   equality of menus by local view, complete traces, weights, balances,
   rounds and utilities. Keep the invalid committee invalid.
2. Can an author state that a player can deduce a value, or must still
   consider a set of values possible, **at the decision**? Reject claims
   that hold only when conditioned on an unobserved branch. Reproduce a
   late signal and an extra signal. An assertion may not remove a branch.
3. Can a client change a dependency without changing any player's
   opportunities? Require an exact comparison for a fixed finite client.
   Accept a refactoring and a private chance split. Reject a changed
   correlation, payoff, menu, terminal disclosure and an underfunded
   path. Include a failure that preserves every player's set of prompts,
   views and menu values and the payoffs at fixed draws and actions.
4. Does a profile expose deviations, including at decisions the profile
   itself would skip? Compare the exact optimizer against enumeration of
   complete pure policies in small examples. In a first-price sale,
   swapping the private values between bidders should reduce A's best
   utility against uniform bids from 5/8 to 1/2.
5. Can the same game yield playable requests and an extensive form?
   Check information sets, probabilities and outcomes with an independent
   reader. Joint choices must remain simultaneous when serialized.
6. Can a reader write the pressure tests in `docs/game-programs.md`?
   Include a real nine-move board game with early wins, a stochastic
   multiplayer channel, a simultaneous game and a funded auction.
   Check board terminal counts against the existing independent counts.

Hold fixed the interpretation of a player's view as their own answers
and explicitly delivered values, with perfect recall. Assume a trusted
clock-free referee. A finite linked comparison has no quantification over
other callers. A knowledge claim concerns possibilities over legal
histories, with no assumption about opponents' strategies.
