# Trial 09 · Can we value a seat before choosing who will fill it?

Freeze the two analysis modules, LAS implementation, validation functions,
development checks and this protocol before selecting the remaining eligible
sequential and joint Vegas games. Use the trial 07 rule excluding both prior
targets. Retain failures without replacement. All earlier examples and the
trial 08 mechanisms are development material.

1. Translate each new target in LAS. Require an independent export and
   agreement with the trial 03 reference comparison on roles, menus, decision
   information sets, labeled histories, weights, payouts and implied balances.
   Cap reference size at 300 histories for repeated exhaustive optimization.
   Report any error including a game failing its own budget rule.
2. Price the first declared seat **before** adding recruitment. Then put that
   seat up for a lottery between two new candidates. Unselected candidates
   have outside value zero. All applicants pay 1/3 utility even on a loss.
   Assume no information or effects from recruitment reach the local game,
   and other roles use fixed policies on their original local views. All
   winners inherit the original role's starting resources and preferences.
3. Compare the reduced price, the separately exported expanded contest and
   fresh full optimization on that contest using validation.contest. Include
   rival application rates 0 and 1 with uniform incumbent play, and 1/3
   with nonuniform incumbent play. Check both action values by replay,
   also the unrestricted best value, baseline and a constructed optimal reply.

Prediction: at least one held-out target passes all three stages, all
admissible targets agree exactly, and no new game-specific code is needed
beyond the standalone LAS translation and naming the first decision makers.
Score expressibility separately from eligibility. The Vegas evidence tests
the base game only. The lottery is an experimental wrapper. External validity
is limited by the selection and by having one author write and score the games.
