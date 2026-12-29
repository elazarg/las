# Trial 04 · Ownership across replay

The [previous experiment](../03/replay.py) exposed a difference between composing two Python generators and composing their separately built game programs. Both wrote the same rules. Only one survived replay. The [new interpreter layer](../../las/handles.py) makes the lifetime of a pending submission part of the play history.

[Predictions](protocol.md) · [Game clients](clients.py) · [Composition library](composition.py) · [Tests](check.py) · [Frozen result](results.txt)

## What the author writes

The following is the single-voter example from [the development checks](development.py).

~~~python
from las.handles import managed
from las.kernel import Domain, Game, Request, bind, explore
from las.procedural import build
from las.staged import commit

def first():
    vote = Request("A", "vote", Domain(bool, (True, False)))
    return (yield from commit(vote, audience=("A",)))

def second(pending):
    return (yield from pending.open_in(("A",)))

program = bind(build(first)(), build(second))
game = managed(Game(("A",), {}, program, lambda outcome: (0,)))
assert len(explore(game)) == 5
~~~

A can commit either value and then open or withhold, or decline at the start and receive a forced quit. Both composition styles now give the same five histories. The program can pass the pending handle between modules. Apply `managed` once around the complete game, after composing its parts. Use `yield from pending.cancel()` to discard a commitment.

The [staged library](../../las/staged.py) also accepts a guard such as `pending.open_in(("B", "C"), allow={"C": sent is not False})`. Its result distinguishes those who declined, those blocked from opening and those who voluntarily withheld. In the earlier RumorForwarding example this replaces the handler that looked for a generated prompt string. The result is available to the referee. The library announces participation and opening values, without separately announcing the reason for each missing value.

## How the interpreter works

The generator yields `Store(payload)` to get an immutable handle and `Take(handle)` to retrieve the payload exactly once. For commitments the payload contains the audience and sealed submissions. The interpreter resolves these two internal effects while constructing the next ordinary game step. They create no player decisions or disclosures. Each resumption retains the previous table of live handles. A change creates a new table, so consuming a handle in one possible future cannot remove it from a sibling future.

The table also rejects a second use through an alias, a lookup from another isolated table and an unfinished obligation at terminal return. Inner procedure returns can still pass live handles to callers. Parallel branches have separate tables and must finish with no outstanding resources. The model currently provides no explicit transfer into or out of an isolated branch.

This remains a runtime check for trusted Python authors. The table copies references to payloads, so payloads must be immutable or treated as immutable. Python does not statically identify a missed cancellation. Keep handles private to the referee and resolve them before returning an outcome. The implementation copies the live dictionary on each change. The ordinary explorer's step limit counts game effects, so it cannot interrupt an infinite sequence of purely internal operations.

## Results on two fresh clients

The selection script drew two of five remaining candidates in the same family by a fixed filename hash. Reference trees came from the local Vegas export. I implemented both translations. Only the base games had an independent source. The chair rule is an additional composition experiment. [Input digests](sample.txt) and [first run files](first-run.sha256) identify the trial.

| Target | Reference | Composition |
|---|---|---|
| MicropaymentChannel | All 115 legal histories and 65 decision information sets matched | Direct calls and separately built stages agreed on the 115 base and 259 supervised histories. |
| StakingSlashing | Export failed conservation. The original game is incomplete. | Both styles rejected the original distribution with and without a chair. No reference equivalence claimed. |

For the channel, equality includes request menus at each local history, full traces, views, results, balances, utilities, the exact law under uniform decisions and live runs choosing the first or last available answer.

The chair commits before the two parties and opens after their commitments. This consumes the older handle while the newer one remains live. An opened approval leads to the original 115 paths. Four other chair histories cancel the channel on each of 36 main commitment profiles. All 144 cancellations refund the deposits without asking either party to open. The chair's pre-opening view contains only its own action and participation flags.

The client states the role names, requests and payout rule once. The [protocol](composition.py) chooses the composition style and the chair intervention. Its `collect` procedure returns two handles and `resolve` uses them. The separately built version needs a small adapter to run a kernel program inside the generator-based pot library. A single way to call a procedure would remove that distinction from library code.

**Interpretation.** One client passed the whole trial. The agreement on that client and the five-history regression support keeping Python for these procedures. The tests do not prove a general law of composition. The old mutable handle and the difference in how cancellation is written remain visible in the earlier version so its failure can still be reproduced.

## Separate diagnostic after the trial

StakingSlashing deposits 300. When both players choose false, it awards 120 to Validator, 100 to Watcher and 90 to Protocol. Vegas rejected that terminal with a surplus of 10 in net utility. The LAS pot library independently rejected the distribution.

For a [diagnostic variant](residual.py) I assigned the remainder to Protocol. In a temporary copy of the Vegas input the honest-validator branch pays Protocol 90 when monitored and 80 otherwise. All other outcomes stay unchanged. This is one possible rule change, with no claim about the author's intended correction. The modified game matched 25 histories and 20 information sets. Both compositions also agreed on the 61 supervised histories. This result is excluded from the frozen score.

## Reproduce

Run from the repository root with the saved fixtures.

~~~sh
python3 -m trials.04.development
python3 -m trials.04.check
python3 -m trials.04.residual
~~~

The first command exercises replay, aliases, cancellation, closure, isolated tables and the earlier game references. The second verifies the frozen checksums and checks the original funding rejection explicitly. The third uses only the modified diagnostic fixture.
