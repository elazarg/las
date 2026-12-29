# First frozen trial

**Two of three selected games passed.** BribedArbitrator and DataAvailability matched the local Vegas compiler's game trees. Puzzle is incomplete. Its unrestricted integer inputs exceed the finite explorer's domain and its literal payouts cannot be funded by its written deposits.

[Protocol and predictions](protocol.md) · [Selection](sample.txt) · [Target readings](targets.md) · [First results](results.txt) · [Checks](check.py)

Run from the repository root with Python 3.10 or later. The check uses the saved reference trees and verifies the frozen language and reference hashes. Reselecting requires the sibling Vegas checkout.

~~~sh
python3 -m trials.01.check
python3 trials/01/select.py | diff -u trials/01/sample.txt -
~~~

## Predictions and observations

| Prediction before selection | Observation |
|---|---|
| At least two games pass behavior and contract checks | 2/3 passed. Both finite games passed on the first comparison. |
| The same procedure serves ordinary execution and contract review in at least two games | 2/3. Both use the same [16-line deposit and payout library](pot.py) unchanged. |
| Median additional contract lines at most 50% | 16.8% among the two complete translations. |
| Every admitted game rejects an inserted extra round under its declared limit | 2/2. Plain exploration admitted both changes. Review reported three rounds against two and four against three. |

| Target | Complete paths | Decision information sets | Plain lines | Contract lines | Added |
|---|---:|---:|---:|---:|---:|
| [BribedArbitrator](arbitrator.py) | 20/20 | 5 | 22 | [4](arbitrator_contract.py) | 18.2% |
| [Puzzle](puzzle.py) | Unbounded | Unchecked | — | — | — |
| [DataAvailability](availability.py) | 25/25 | 20 | 26 | [4](availability_contract.py) | 15.4% |

Both finite games agree on the legal actions, information partitions at decisions, leaf probabilities under uniform choices, net utilities and balances. Each also passes the separate public transcript assertions. The compiler provides no independent check on terminal message formatting. Vegas generated both trees from copied inputs outside the sibling repo. No changes to las or its examples were needed.

The sample standard deviation of relative overhead is 1.98 percentage points. Both contracts take the same four physical lines. The variation comes from the denominators. Line counts depend on formatting, contract strength and author. They measure adding a checker to the same game, so there is no evidence here that writing a game is easier in one syntax than another.

### Failure record

The reference backend stopped on Puzzle with “Cannot enumerate IntType; use RangeType or BoolType”. The unbounded pairs include a legal answer of 2 and 3 for 6. On that witness las rejected the 100-unit withdrawal with only 50 supplied. Adding a solver stake or choosing a finite number range would change the source. The witness tests just this accounting problem. It does not implement Puzzle. There is no finite pass fraction for this file.

### Readability judgment

I found the sequential arbitrator easy to follow. Its two public moves and two quit priorities are adjacent, and the common library makes the deposit obligation visible. The judge's compound answer requires splitting an export label to recover the two fields. A structured action with a separate label encoder would keep that detail out of the rules.

In DataAvailability the single joint collection and the two ordered openings make the timing legible. The author has to decode the hidden value from a string, issue a forced singleton after a quit and remember to publish commitment presence. These three details belong together in a reusable procedure if another game needs them. The outcome table is easier to audit than the commitment protocol. Both contract clients expose what must eventually be learned, but their assertions say little about premature disclosure.

### Evidence limits

I selected by a predeclared filename hash, wrote the translations and interpreted the output. Only the compiler trees are independently generated. The sample is small and comes from a single related language. Both successful games use identical endowments and share the same library. One author cannot establish variation across authors or agreement about elegance. The trial tests adding review to ordinary code. No claim about other languages or about random unseen workloads follows.

The sample now belongs to the development set. A future trial should reserve a new corpus, freeze both the language and reusable game libraries, and have independent authors implement the same client changes. Record the edits to shared code as well as the difference in client size. For subjective scoring, hide author and variant labels where possible and ask several readers to identify the decision maker, authorized observations and payout on a named edge case. Record accuracy, disagreement and time separately from preference.
