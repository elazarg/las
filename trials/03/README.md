# Trial 03 · Can callers change the rules around a commitment?

**One of the two fresh games passed the frozen trial.** The richer return value let a caller change the refund rule without changing play. Splitting commitment from opening let another caller insert an observer decision. The other game exposed a missing rule about when players are allowed to open.

[Predictions and selection](protocol.md) · [Frozen library](../../las/commitments.py) · [Client code](clients.py) · [Tests](check.py) · [Recorded results](results.txt)

## What a caller can express

A game calls `commit_and_open` and gets an immutable result indexed by player. An opened zero or false remains an ordinary value. Both forms of withdrawal give a missing value. The public sets `result.declined` and `result.withheld` distinguish their timing. The object is hashable so it can be returned directly from a game, explored under different policies and used in probability calculations.

The new payout rule can live entirely in a pure function.

~~~python
def distribute(result):
    if result.declined:
        return stakes
    return dial_award(result)
~~~

An intervention that can end play early needs a place to act. This is the body of the alternative protocol in [clients.py](clients.py).

~~~python
audience = (*audience, OBSERVER)
pending = yield from commit(*requests, audience=audience)
if pending.declined:
    cancel, = yield one(OBSERVER, "cancel", BOOL)
    yield Show(audience, "cancelled", cancel)
    if cancel:
        pending.cancel()
        return None
return (yield from pending.open_in(open_in))
~~~

The dial rules take a protocol as an argument. They can use either procedure. The observer knows who committed when deciding whether to cancel, and cannot condition on the hidden rotations. The outer match gives the observer zero stake and refunds everyone on cancellation. The match constructor must know both of those financial facts. It has no access to the pending submissions.

## Held-out results

I used the predeclared filename hash to select two of seven candidates in the same syntax family as trial 02. The frozen comparison uses the local Vegas compiler's saved EFG trees. It matches participants in the first joint move by role and preserves later order. The development lottery check accepts the issuer first among simultaneous commitments and rejects an actual reversal of the openings. The working sample is small and I was the only implementer and evaluator.

| Check | SpinTheDial | RumorForwarding |
|---|---|---|
| Baseline behavior | 81/81 histories, 42 decision information sets | Failed with 75 histories against 65 |
| Refund only for initial declines | 8 of 25 old result groups required incompatible payouts. All 36 new groups determined their payouts. | Unscored after baseline failure |
| Observer may cancel before any opening | 81 original paths and 9 additional cancellations | Unscored after baseline failure |

In SpinTheDial a player can open any of four rotations. Consider P2 opening zero while P1 never opens. If P1 declined at commitment time, both players get 100. If P1 committed but withheld, P1 gets 50 and P2 gets 150. The old result is the same pair in both cases. All eight conflicts have this shape, with either role absent and four choices for the other. The new public result resolves each case. Exploration checked that every revised payment followed the rule, that views stayed identical and that the public messages determined the result. The nine cancellation paths come from five initial submissions per role including refusal, minus the sixteen profiles with both participating.

In RumorForwarding, A first chooses whether to send. B and C subsequently commit. When A explicitly chooses false, C still gets to commit but can only quit at the opening. Every one of the ten extra paths allowed C to open a value on this branch. Restricting C's initial commitment would also change the game. When A quits, Vegas treats the guard on the absent value as discharged.

## Development findings after the freeze

**Restrict a single decision.** A [local handler](guarded.py) narrows C's opening to the existing Quit action on that branch. It leaves the earlier choices intact. This version passes all 65 paths and 61 information sets, resolves 9 conflicting groups out of 21 to zero out of 40, and admits 15 observer cancellations. A hidden permission that changes a player's menu is rejected by the explorer. These results do not change the frozen score.

The handler relies on the generated prompt text and generator forwarding. The caller should eventually be able to name an opening directly. The current `withheld` set means committed without an opening. It gives no evidence that the player had permission to open. A penalty tied to voluntary refusal would need a further distinction.

**Mutable handles and replay.** The [smallest reproduction](replay.py) has a single voter and five histories. Two procedures call `commit` and `open_in`. With `yield from` the generator creates a fresh pending handle for each replay. Building the two procedures separately and connecting them with kernel `bind` replays the second procedure with a consumed handle. Exploration reports "commitments already resolved" on a legal branch. Composing the procedures with a higher-order function before calling `build` preserves all five histories, including traces and views.

The handle checks duplicate use at runtime. Python does not enforce that it is consumed, prevent a trusted author from looking inside it, or provide branch-local ownership automatically. The limitation is specific to this interpreter's replay strategy. A future comparison could test immutable handles with ownership recorded in the game state. The same two composition orders would then need to agree while genuinely duplicated openings still fail.

## Reproduce

Run from the repository root. The frozen check explicitly asserts the known ten-path mismatch. The later experiments are separate commands.

~~~sh
python3 -m trials.03.development
python3 -m trials.03.check
python3 -m trials.03.guarded
python3 -m trials.03.replay
~~~

The [sample hashes](sample.txt) identify the Vegas files. [First run hashes](first-run.sha256) cover the client, frozen trial and saved exports before the guard and replay probes. The three trials use related material. These games now count as development examples.
