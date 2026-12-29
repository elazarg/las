# Trial 13 · Describe first, analyze when possible

This is a development study. The point of comparison is the first public
release of LAS. These are design targets and counterexamples chosen before
changing the language. They are already known to the implementer.

1. The reader should be able to point at the owner of a bit, the point
   where it is disclosed and the shared valuation. The same uniform
   distribution and the same scoring rule should allow different deviations.
   Test a fair draw against a player-controlled bit. Then test joint and
   sequential Odds and Evens with winner and loser payments of 126 and 74.
2. A referee should be able to start a session, play, branch at an actual
   move or sample a path without enumerating other histories. Run the same
   source in the existing analyzer where the instance is small. Compare
   local histories, choices, weights, payments and terminal outcomes.
3. Try a game with a huge bid interval, a game that exceeds 256 events
   and a game with no fixed last round. A resource limit should stop an
   analysis with an inconclusive result. It should never change the game,
   award a payoff to an unfinished play or certify hidden information.
4. Keep an explicit way to ask for a complete audit before playing. On a
   deliberately broken off-path branch distinguish a successful play from
   a proof of a good game. Check simultaneous answers and private data at
   the actual endpoint.
5. Preserve the earlier examples and replay the earlier studies. Document
   remaining expressive and implementation limits separately.
