# Trial 07 · Games and libraries written entirely in LAS

**A single imported procedure can control who gets to decide next and when
play stops.** Both an alternating take-or-pass game and a sale at falling
prices use [first_take](../../examples/las/turns.las). The procedure returns
a pair of payouts to the first caller and a buyer and price to the second.

That example came **after** the frozen trial. It illustrates a distinction
the held-out test exposed between matching a reference and expressing a rule.

[Protocol](protocol.md) · [Selector](select.py) · [First results](results.txt) · [Language guide](../../docs/las.md)

## Frozen results

The interpreter, operations, existing LAS libraries and reference comparator
were frozen before opening the two selected games. One of two targets passed
all three criteria. The other failed reference generation. I wrote the
translations and ran the checks. This sample provides no independent measure
of how easy other authors would find the language to learn.

| Target | Standalone result | Frozen library use | Composition |
|---|---|---|---|
| [Centipede](../../examples/las/centipede.las) | 23 histories and 24 decision views match the [Vegas EFG](Centipede.efg) | The four turns use `optional`, with `deposit` and `award` for money | [Meeting](../../examples/las/meeting.las) imports both games unchanged. All 184 histories checked. |
| [CommitteeVoting](../../examples/las/committee.las) | Incomplete. Both implementations reject funding. | `optional` for the chair and `sealed` for the members are exercised before rejection. | Excluded under the protocol. |

The reference comparison checks action labels, menus, partitions of histories
at decisions, net utilities, implied final balances and uniform probabilities.
It cannot check an announcement after the recipient's final decision. In
the Centipede and market combination the two players can use both histories.
Under uniform play, Alice's best net payoff is 201/2 and Bob's is 100/3 when
each optimizes alone. The composed analyses agree with unrestricted search
and replay of each best reply. No game-specific Python adapters were used.

In the [failed committee export](CommitteeVoting.txt), the chair proposes
true and the members reveal false and true. Payouts are 130, 100 and 50.
The 300-unit pot retains 20. The LAS program leaves those payouts intact,
and the check on `net("wei")` rejects the outstanding balance. The failure
prevents a full comparison of information and decisions. No replacement
game was selected.

## The problem with a faithful Centipede

The reference's written payouts suggest that if Alice takes immediately,
Alice gets 110 and Bob 90. In the exported game that choice forces Bob to
quit on the next turn. The quit fallback pays Alice the entire 200.
The export contains **no history** paying 110 and 90. The same issue affects
the next two early takes. All 23 paths have four decisions, including forced
replies. Of these, 21 award one player the entire pot.

The LAS translation can reproduce this by controlling whether a turn offers
ordinary moves alongside the option to quit. Expressing those guards requires
tracking previous refusals and passes. The `optional` procedure captures a
real interaction, but a reader still has to reconstruct the exporter's
control flow to see why the menus change.

## Follow-up on intent

The [second interpretation](../../examples/las/take.las) makes an explicit
choice. Taking ends play immediately and the players can only take or pass.
These are different rules. Its five paths give the four stated splits and
the equal split on four passes. It is not a successful reproduction of the
EFG and is excluded from the frozen results.

The same procedure runs a [declining-price sale](../../examples/las/markdown_sale.las).
Changing an offer changes ordinary data. Changing the action that follows
acceptance changes the caller. Neither requires touching the turn protocol.
The [checks](intent.py) assert the stopping round and payout of every take
path, and the payout and final owner of the lot on every sale path.
In the follow-up I initially miscounted the split between the two full-pot
payouts by hand. Counting the EFG leaves directly gave 8 for Alice and 13
for Bob, which the LAS program reproduces.

## Reproduction

~~~sh
python3 -m trials.07.development
python3 -m trials.07.check
python3 -m trials.07.intent
~~~

Development checks cover the older auction and market, their synchronized
product, the privacy game and election, the broker example, a quota loop
and 13 invalid programs. The frozen comparison verifies hashes in this
directory. The sibling Vegas checkout is needed only to regenerate the
sample or the external evidence. These games are now development material.
