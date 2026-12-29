# Can a game author state the rule once?

A sender chooses a route in secret and can later refuse to disclose it. A lottery entrant chooses a number under the same rules. In both games, who opens first matters. The rule for opening a commitment should have a name, a declaration of who sees it and a result that another procedure can use.

[Protocol fixed before selection](protocol.md) · [Library](../../las/protocols.py) · [Selected games](sample.txt) · [Behavior and substitution tests](check.py)

## What the author writes

In [CongestionRouting](routing.py) the two senders each decide whether to use a shared route.

~~~python
def routes(order=roles, audience=roles):
    chosen = yield from commit_and_open(
        *(Request(sender, "use shared route", USE_SHARED) for sender in roles),
        open_in=order, audience=audience,
    )
    return chosen[S1], chosen[S2]
~~~

The procedure can run inside a funded match or a larger interaction. Its caller gets two booleans, with a missing value for a refusal. The caller has no need to implement the hidden submissions, forced replies after quitting, announcement of participation, or the checks that an opening matches the commitment.

The match supplies the financial rule separately.

~~~python
def game(order=roles, award=distribute):
    return pot_game(dict.fromkeys(roles, STAKE), lambda: routes(order), award, asset="wei")
~~~

The [award function](routing.py) gives a sender a 15-unit advantage for being alone on the shared route. A sole quitter loses 50. The library collects the deposits, requires distribution of the full pot to the declared roles, applies settlement and evaluates each role's net receipts. An author who wants another utility function would need a different wrapper or a replacement utility. The interaction itself has no deposits or preferences.

[ThreeWayLotteryBuggy](lottery.py) uses the same two library procedures with three participants and integer tickets. The issuer opens first, followed by Alice and Bob. Its distribution has a subtle priority. When Alice and Bob both quit, the issuer receives 34 even if the issuer quit too. That priority is explicit in the game's first payout branch. In both clients, the economic rule uses typed values and no transcript parsing.

## What transferred

I developed the library against [DataAvailability](availability.py) from trial 01, then froze it, the language and the [comparison tool](oracle.py). I selected two unseen clients by hash from ten files matching a syntax heuristic for simultaneous choices with nullable answers. The public reference trees were generated from local Vegas inputs using the existing compiled Vegas exporter. This deliberately tests transfer within a family. The issuer's payout rule was preserved as written, including the behavior labeled buggy.

| Check | Routing | Lottery |
|---|---:|---:|
| Legal histories matching the reference | 25/25 | 343/343 |
| Decision information sets matched in both directions | 20 | 159 |
| Reverse opening order without touching payout code | Passed | Passed |
| Replace distribution with refunds while preserving all player views | Passed | Passed |
| Reuse the same interaction in an unfunded observer game | 29 histories | 370 histories |

Both clients used the frozen library unchanged. Reversal changed just the order argument. The test compares the opened results and net payments with multiplicities, while checking that the prompts actually reverse. It makes no claim that a strategic player would choose the same way in the two games. The refund test changes just the award argument. An observer can then use the original interaction without either financial rule. The [third client](check.py) adds the observer to the audience, calls the interaction, and asks for endorsement precisely when everybody opened. It preserves every participant's original local history. All three changes used ordinary procedure calls.

**The first lottery comparison failed.** The reference lists the simultaneous commitments in alphabetical order, while my first client listed the issuer first. The comparison tool keyed paths by the order of those entries. I added `sorted(roles)` in the lottery client to satisfy the frozen comparison. That is an artifact of the test visible in the game. A future comparator should compare a joint move by player and preserve order for sequential openings. Sorting the openings too would change the game. Routing matched on its first comparison.

**Directness judgment.** The author names the participants, action domains, audience, opening order, deposits and distribution. The reusable interaction hides a meaningful policy too. Its name alone does not say that participation is public or that withdrawal is allowed twice. Those defaults have to be learned from the library. The lottery still contains the serialization workaround. Both clients also translate a role-indexed dictionary into a positional result, then unpack it for settlement. I would prefer a named return value that the caller could pass straight to the award function. This assessment is from the implementer. There was no reader study.

## Where the boundary failed

After recording the trial, I asked if changing a withdrawal rule could be confined to settlement. Suppose declining to commit cancels the match and refunds both stakes, while refusing to open after committing still carries the penalty.

| S1's action | S2 opens | Old result | Required S1 payment |
|---|---|---|---:|
| Declines to commit | Shared | `(None, True)` | 100 |
| Commits, then withholds | Shared | `(None, True)` | 50 |

**No function of the old result can implement this change.** The caller lost a public distinction. Four of the nine old result pairs have conflicting required payouts. This is an abstraction failure even though the library passed both selected games.

The [follow-up experiment](withdrawal.py) tested returning a value, `DECLINED`, or `WITHHELD` for each player. The library already announces participation. Combining that fact with the public openings was enough for all 16 revised result pairs across all 25 paths. The original unannounced choices stay hidden. This experiment reconstructs the candidate return value from the transcript for testing. The frozen API still returns `None` for both refusals. The revised interface needs a fresh client before we can assess how well it generalizes.

## Reproduce

Run from the repo root. The fixtures are included. Only the last command needs the sibling Vegas source.

~~~sh
python3 -m trials.02.development
python3 -m trials.02.check
python3 -m trials.02.withdrawal
python3 trials/02/select.py | diff -u trials/02/sample.txt -
~~~

The first two successful translations are now development examples. The [frozen manifest](frozen.sha256) identifies the tested library. [First run files](first-run.sha256) exclude the withdrawal follow-up. For future trials, record which rules must be repeated and which changes force a client to recover hidden or discarded facts. A useful counterexample is a pair of plays that have the same returned result and require different actions from the caller.
