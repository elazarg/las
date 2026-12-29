# Can two suspended readers yield a pair?

[Duet](duet.vlib) imports V's existing Drain. Each turn takes the last
word from each input, pairs the two words and returns a successor. A
caller can stop between turns and recover both remaining prefixes. If
either reader has finished, the turn returns both arrays intact. If the
second reader finishes after the first has yielded, the procedure cancels
the first reader and puts its last word back.

For example, [one.v](one.v) starts with [10,20] and [30]. The first turn
yields (20,30). The second tries to read 10 but returns it to the first
array because the second is empty. The final arrays are [10], [] and the
recorded output [20,30]. V verifies portable admission at 99 steps, 32 cells
and two frames. With the selected provider, 61 steps and two frames deliver
those arrays at every size from 11 cells up.

## A proof lost at a call

[primed-rejected.vlib](primed-rejected.vlib) pushes one word onto each
input and requests one turn. A completion would mean some input was empty.
V rejects the assertion that a pair must be yielded. Two controls isolate
the failure.

* [Inlining](inline.vlib) the start and step decisions proves the yield.
  This version still imports the underlying Drain operations.
* [exclusions.vlib](exclusions.vlib) leaves the caller body unchanged.
  On either completion arm V proves that the corresponding input has
  length at least one and at most zero. All four inequalities are
  conditional on taking the respective arm. Logically they exclude both.
  The checker does not turn those bounds into a proof of the remaining
  exit. Discarding branches with incompatible lower and upper bounds
  before checking a required tag would be worth testing.

## What Lean established

[Duet.lean](Duet.lean) uses V's procedure embedding. The automatic case
printer stopped at Bool.rec, so the proof supplies an explicit equation
checked by kernel_rfl. Duet.certified covers every pair of input buffers
and every free-cell argument to the step semantics. Yielding returns the
two last words and the exact preceding sequences. Completion requires
an empty side and preserves both input sequences. Duet.primed applies
that law to buffers after a push on each side. It proves the pair consists
of the pushed words and both original sequences remain. Funding is a
separate obligation. Both theorems use only propext, Classical.choice
and Quot.sound.

V's proof embedding takes a self-contained file. [combined.vlib](combined.vlib)
uses the same procedure bodies as the two source files with declarations
grouped and imports removed. The replay checks this identity, equality of
the exported interfaces and matching traces. The theorem covers the
combined source. The correspondence with the separately linked client
has only been tested. The theorem makes no promise about other providers
that satisfy the same V clauses.

## Checks

From LAS with the sibling V checkout built, run

~~~sh
python3 research/v-duet/replay.py
(cd ../v && lake env lean ../las/research/v-duet/Duet.lean)
~~~

The [replay](replay.py) varies both input lengths from zero through three
and the requested number of turns from zero through four. It checks exact
words and cancellation against a Python model and compares both source
forms. The faulty provider restores zero on the second reader's completion.
It passes the V interface check and fails the exact delivery check.
See [results](results.txt). This is exploratory work informed by V's Drain
and stack examples. There was no independent task selection.
