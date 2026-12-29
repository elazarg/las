# Trial 06 • Do separately optimal policies remain optimal together?

Freeze the two library modules, solver validation, laws and selection rule before
opening the targets. The auction, market, odds and quota are development cases.
Use the first file per stratum from select.py, in sequential then joint order.
Keep misses, empty strata and reference failures. No replacements.

Translate each target into an ordinary standalone game, without reference to
its partner. Use the trial 03 oracle and a fresh Vegas EFG to check menus,
players, information partitions, paths, probabilities, balances and utilities.
Record any differences and exclude failed translations from the primary test.
Limit evaluation to 10,000 paths per standalone game and 3,000 per pair.
Report exclusions including failures of the sufficient schedule check in laws.py.

Combine each passing game with the existing settlement market. Assign Seller
and Buyer to its first and second declared players. If both pass, also combine
the first with the second, sharing the first two players of each in declaration
order. Keep additional roles distinct. No game-specific code in the composition,
view projection, strategies or optimizer.

Prediction: at least one held-out pair will pass with a strictly profitable
deviation, and every eligible pair will satisfy the following exact equalities.

* Each complete pair of histories occurs with its original local views,
  separate balances, summed utilities and maximum round count. The joint
  probabilities multiply under both uniform and history-dependent biased
  independent play. Reversing argument order preserves the menus and observable
  outcomes, allowing different internal serialization of the two tables.
* For every player and both profiles, the unrestricted joint best-response
  value and gain equal the sums of the respective local quantities. Replay both
  the optimizer's joint policy and the independently lifted local maximizers.

The joint optimizer can condition on both histories and pick arbitrary legal
pairs. Only opponents are fixed to independent local policies. The separate
ledgers, the absence of cross-table information from chance or opponents,
predictable event timing and additive preferences are substantive hypotheses.
This trial tests the implementation and applicability on small games. It
does not establish a general theorem by sampling. Assess whether the caller
can name the two games and map the roles without rewriting their internals.
