# Trial 05 · Can the right to decide change hands?

**Control, information and payment can move independently.** In a held-out ultimatum game the responder could delegate acceptance while keeping the proceeds. With no briefing the agent lost 25 units of expected value for the responder. A single bit could recover all 25 under the original payoff rule. The same bit lost value when the payment for rejection changed.

[Protocol written before selection](protocol.md) · [Decision rights](../../las/rights.py) · [Held-out clients](clients.py) · [Checks](check.py) · [First results](results.txt)

## The library boundary

A right packages a request with the consequences agreed when it was issued. A caller can exercise it, transfer it, or let it expire when the grant provides an expiry rule. Each operation consumes the original handle. Transfer returns a new handle. The issuer can give the next holder information explicitly.

~~~python
def brief(principal, agent):
    yield Show((agent,), "briefing", amount)

right = yield from grant(ACCEPT, on_delegate=brief)
agent_right = yield from right.delegate(AGENT)
answer = yield from agent_right.exercise()
~~~

The caller supplies the scope containing `amount`. Omitting the briefing leaves the agent with its own history. A menu computed from the decision maker's view now sees the agent's view. A fixed menu still offers the same actions. The library does not infer what the principal intended to disclose.

In the [two development examples](../../examples/decision_rights.py) the same operation has different consequences.

| Rule | Who decides after transfer? | What moves with the decision? |
|---|---|---|
| Outstanding offer | The agent accepts, declines or waits | The buyer still pays and receives the lot. An expiry procedure releases the lot from escrow. |
| Inspection | The new holder chooses whether to peek | The inspection token follows the holder, and a peek reveals the card to that holder. |

The original 10 offer and 32 inspection histories match exactly, including balances, views and traces. The [development checks](development.py) also test delegated acceptance, separate compilation, expiry, local menus, a stale alias and an unresolved obligation. The new library uses the [trial 04 interpreter](../../las/handles.py) unchanged.

## Held-out results

Two games were selected by fixed filename hash from six candidates with multiple public decisions. The independent reference is the local Vegas compiler's EFG export. I wrote the translations and scored them. One game passed, one was incomplete. Both are now development material.

**UltimatumGame.** The proposer offers 0 through 200 or quits. The responder accepts, rejects for a gross payout of 100, or quits. If the proposer quits, the responder gets the full 200 regardless of their action. Both deposited 100. The reference includes a responder choice even on this last branch. The comparison matched all 606 paths and 203 decision information sets, including menus, net utilities, balances and uniform probabilities.

The last request and payout rule stay fixed. The [delegation procedure](agency.py) changes who answers and whether the agent receives the offer. The wrapper adds the agent with zero stake and zero utility. The test assumes the agent acts for the responder. It does not establish an incentive to do so.

| Controller | Distinguishable situations before answering | Best expected net payoff to responder |
|---|---:|---:|
| Responder | 202 | 2575/101 |
| Agent with no briefing | 1 | 50/101 |
| Agent told the offer | 202 | 2575/101 |

Earlier decisions are uniform, including the proposer's quit. The [measurement](measure.py) groups legal continuations by the controller's pre-decision view, maximizes conditional returns within each group, then replays a maximizing policy. It also verifies that the selected policy attains the computed value. The full briefing restores the original partition of histories at the final request.

A blind agent can always reject. Its net payoff to the responder is zero on ordinary offers and 100 on the proposer's quit. Accepting every offer ties that expectation. Seeing the offer allows the agent to take the gains on amounts 101 through 200 and avoid the losses below 100. Those gains sum to 5050 over 202 equally likely prefixes, exactly 25. The experiment concerns one decision with a fixed prior. It makes no equilibrium claim.

**ClaimFraud.** The reference backend rejected a reachable terminal. With no accident, a claim, inflation and no investigation, the written payments are 120 and 90 from deposits of 200. The LAS witness independently triggers the pot check. There is no reference tree. The witness covers this funding conflict only. The full chance and timeout model remains unscored.

## Follow-up · Value preservation versus freedom to choose

The frozen analysis found that two recommendations cover all optimal final decisions in the original game. The [separate adviser experiment](adviser.py) implements one bit. Send true when there is a numeric offer at least as high as the rejection payment. The agent follows the bit. On a proposer quit the bit is false and either action earns the full pot.

| Gross payment for rejection | Full briefing | Best with the original bit | Follow a bit using the current threshold |
|---|---:|---:|---:|
| 100 | 2575/101 | 2575/101 | 2575/101 |
| 120 | 3680/101 | 3575/101 | 3680/101 |

The old bit merges offers of 110 and 130. When rejection pays 120 the first calls for rejection and the second for acceptance. Even an agent optimizing anew with the old signal loses 105/101. Changing the threshold restores the optimum. This follow-up changed the award rule in an experimental variant, leaving the held-out game unchanged.

A library author should specify which promise a briefing makes. Preserving every possible response requires distinctions a single optimal policy can discard. If a briefing encodes a recommendation, changing the economic rule may force a change to the briefing. The caller can instead provide the offer and leave the agent's policy free. These alternatives differ even under the original payout rule, where the two best achievable payoffs agree.

## Limits and reproduction

The referee is trusted. A grant supplies authority over a request inside the modeled game. It provides neither authentication nor a proof that a briefing is authorized. The menu audit catches incompatible prompts, but an explicit disclosure can still reveal a secret. A transferred right covers a single decision and its resolver. In the offer example the resolver handles all remaining waits, so a caller cannot reassign the next reply mid-negotiation through the original right.

Run from the repository root. The last command is the follow-up. The [first run manifest](first-run.sha256) excludes it.

~~~sh
python3 -m trials.05.development
python3 -m trials.05.check
python3 -m trials.05.adviser
~~~
