# Resource contracts for finite game procedures

A second-price auction hands its caller a winner and a price. Can the caller offer the winner an upgrade priced anywhere from zero to the remaining balance? Two conditions matter. The winner must have the money. The winner must also be able to work out the offered menu from what they have seen.

[Game sources](../examples/procedures/resources.py) · [Resource checker](../las/resources.py) · [Development checks](../research/resource_checks.py)

~~~sh
python3 -m las resources auction
python3 -m las resources upgrade
python3 -m las resources inspection
python3 -m las resources offer
python3 -m research.resource_checks
~~~

## A receipt that depends on the result

[V's receipt example](../../v/examples/receipt.v) distinguishes the fuel needed to start a call from the charge determined by its return value. In las, a reviewer can group histories by a projection of the referee's result. The auction returns two valuations, a winner and a price. Discard the valuations when grouping. They matter for utility, but the last two fields determine the change to each account.

~~~python
sale = review(game, classify=lambda result: result[2:],
              limits={"rounds": exact(1), "draws": exact(2)},
              changes=lambda sale: sold(*sale))

def upgrade(result, receipt):
    winner = result[2]
    remaining = sale.game.funds[COIN, winner] + receipt.delta(COIN, winner)
    extra, = yield one(winner, "upgrade", quota_menu(remaining))
    yield Transfer(COIN, winner, SELLER, extra)
    return *result, extra

program = sale.then(build(upgrade))
~~~

Grouping by winner alone loses the exact debit. In that case asking for an exact delta fails. A receipt is evidence available to the referee. Publishing it would be an additional game rule. The combined game goes through the full explorer again.

| Development game | Histories | Inferred result |
|---|---:|---|
| Auction | 36 | A needs 2 coins. B needs 1 because ties favor A. The public price tells all three roles the losing bid. |
| Upgrade | 88 | Both bidders need 2. B can now spend the second coin after a win. |
| Inspection | 32 | The deck needs one card even though its final change is zero. On a peek, only the inspector knows which card returned to the deck. |
| Offer | 10 | Acceptance or refusal can finish after two or three decisions. Expiry always takes three, including the initial price choice. |

The original auction funds each bidder with two coins. The smaller inferred requirement for B describes transfers in the original game with its fixed menus. A separate rule requiring every bid to be fully collateralized would have to be stated explicitly.

**A counterexample to using the financial receipt alone.** A bids one and wins. The other bid could be zero or one. If the auction announces just the winner, A sees the same history in both cases. The upgrade menus would be 0 through 2 and 0 through 1. The existing projection check rejects this even though every transfer is funded.

## Different resources need different checks

* **Rounds and decisions.** One joint collection counts as one round and one decision per participating player. Forced singleton choices count. The isolated product counts collections across both branches. This metric measures neither elapsed time nor the longest parallel branch. Exact and upper bounds quantify over every legal history.
* **Funding and settlement.** The largest prefix deficit of each account gives the required entry amount for that fixed trace family. A declared funding map caps these amounts. An explicit exit change map specifies every net change, with omitted accounts unchanged. The kernel also checks actual balances during play. The offer holds the lot in escrow during up to two buyer replies. Acceptance releases it to the buyer with payment. Decline and expiry restore it to the seller.
* **Rights.** A disclosure right can move between accounts. Each delivery of the protected label must consume one paid use for each recipient. Used and expired rights cannot be reclaimed. The inspection game additionally requires the right to close on every exit. The check only protects the stated label. A referee could disclose correlated information under another label.
* **Knowledge.** Give the checker a fact function on complete outcomes. It finds all values of the fact consistent with each player's full local history across all legal plays. Only then does it group the counts by referee exit. A private return tag cannot narrow the player's possibilities by itself. One possible value means the player can deduce the fact. More than one gives no guarantee about probabilities. A bit can remain possible while becoming very unlikely.

These are exhaustive checks on concrete instances. The checker does not infer arbitrary facts of interest, prove contracts for all game sizes, or protect against an untrusted Python author. The counts depend on replayable procedures and a finite explorer. Changing the initial game or adding a continuation requires fresh checks.

## What the trial missed

The [first held-out comparison](../trials/01/README.md) measured the two finite games against independently generated game trees. After saving the results, I made two changes that leave action sequences, payoffs and the declared terminal knowledge intact. The frozen contracts accepted both. The information sets at decision time changed.

| Follow-up change | Decision information sets in reference | After change | What a player can do differently |
|---|---:|---:|---|
| Delay the bribe announcement until after the ruling | 5 | 2 | The judge can no longer condition the ruling on the bribe. |
| Reveal the producer's initial commitment to the validator | 20 | 23 | When the producer committed and later refused to open, the validator can distinguish the two hidden values. |

A [development experiment](../trials/01/decision.py) groups histories by each player's view **immediately before the named request**. The judge must have exactly one possible bribe. A validator who saw a commitment followed by refusal must still consider both values possible. These checks reject both changes while accepting the original games.

~~~sh
python3 -m trials.01.check
python3 -m trials.01.timing
python3 -m trials.01.decision
~~~

This follow-up is a hypothesis for a future library. A declaration about what must remain possible at a decision may be as useful as one about what a player must learn by return. The two cases that inspired it are now development material. A new comparison should test it on unseen clients, with the expected sets fixed independently of the implementation. The experiment does not establish secrecy against statistical inference or catch a decision silently omitted on some paths.
