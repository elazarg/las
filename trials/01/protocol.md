# Trial 01 protocol

## Question and prediction

Can the frozen procedural resource library describe unfamiliar finite games, and how much does it add to plain procedures? All games used in las up to this freeze, including upgrade, inspection and offer, are development material.

I predict at least two of the three selections will pass behavioral and contract checks without changing las. I predict the same game procedures can serve both clients unchanged in at least two cases, with a median of at most 50% additional nonblank, noncomment lines for the contract client. I expect checking an explicit round limit to catch an extra decision round in every admitted game. These are separate predictions.

## Selection and scope

Use the 41 top-level .vg files in ../vegas/examples as the sampling frame. Exclude names containing auction, tictactoe, monty, odds, market, quota or prisoners (case insensitive) because of development examples or prior exposure in local documentation. Sort the rest by SHA-256 of the UTF-8 string "las-trial-01/" followed by the filename. Take the first three without replacement or substitution. Save the input hashes. This is a deterministic local holdout, selected by the implementer. No independent selector, blinding or guarantee against training exposure.

Freeze the current las/*.py and all example source, this protocol and selection script by hash before selection. Use the local Python standard library and the frozen public game interfaces. No changes to those files before recording the outcome. No custom interpreter, precomputed game tree or external oracle during play. Allow source and test debugging, record first failures. Budget one working session and at most 10,000 complete histories per target. Retain larger or unsupported games as incomplete. Count one trial per file.

Measure the finite, legal, mediated rules in the source, including strategic choices, chance, visibility, utilities and stated asset flows. Exclude transport, cryptographic operations, implicit backend aborts and physical time. Record scope mismatches and missing features. Preserve source-defined choices to quit. Fix the reading of each task and a separate reference calculation before writing the translations. Report any ambiguity. Passing here is limited to these checks.

## Measurements

* Check all legal paths against an independently written reference calculation for action tuples, weights, disclosures and payoffs, including assets when present. Check request structure and local histories. Check total probability under uniform decisions. Any missing required behavior fails the game.
* Use one game definition with two clients, ordinary play and resource review. Check a complete live run against exploration. For the resource client declare at least a tight upper bound on joint decision rounds and a result-dependent or information property from the source. Test an inserted redundant round with a singleton action just before return. Record whether ordinary exploration admits it and whether the contract rejects it. Record any special cases or workarounds.
* For comparable tasks count nonblank noncomment physical lines in each plain game module including its imports, and additional lines in a separate contract module including imports. Exclude test harnesses and reference code. Report paired raw numbers and median relative overhead, range and sample standard deviation where defined. Record any new shared helper lines separately. Two clients of one game test reuse, not statistical independence.
* Separately judge whether a reader can locate who moves, who learns, and how settlement follows from the rules. Identify any duplication, awkward coupling or clearer library abstraction. This single evaluator's qualitative judgment cannot estimate inter-rater variance. No language rankings from three tasks.
