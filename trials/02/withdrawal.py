"""Post-trial test of what the returned routing result can express."""

from collections import defaultdict
from enum import Enum

from las.kernel import explore
from .routing import S1, S2, STAKE, distribute, game


class Refusal(Enum):
    DECLINED = "declined to commit"
    WITHHELD = "declined to open"


def public_result(outcome):
    # Prototype the proposed return type using only public messages. This
    # decoding belongs to the experiment, never to the author's payout rule.
    view = dict(outcome.views)[S1]
    messages = [v for kind, _, v in view if kind == "show"]
    status = dict(messages[0])
    openings = dict(messages[1:])
    return tuple(openings[p] if openings[p] is not None else
                 Refusal.WITHHELD if status[p] else Refusal.DECLINED for p in (S1, S2))


def award(result):
    # Declining to participate cancels the match. Withholding invokes the old penalty.
    if Refusal.DECLINED in result:
        return {S1: STAKE, S2: STAKE}
    return distribute(tuple(None if x is Refusal.WITHHELD else x for x in result))


if __name__ == "__main__":
    payouts = defaultdict(set)
    revised = defaultdict(set)
    for o, _, _ in explore(game()):
        # Independent reference using the original actions on the referee trace.
        commitments = [e[3].value for e in o.trace
                       if e[1:2] == ("answer",) and e[2].startswith("commit ")]
        assert len(commitments) == 2
        required = {S1: STAKE, S2: STAKE} if None in commitments else distribute(o.result)
        payouts[o.result].add(required[S1])
        result = public_result(o)
        revised[result].add(required[S1])
        assert award(result) == required
    ambiguous = {result: amounts for result, amounts in payouts.items() if len(amounts) > 1}
    assert ambiguous == {(None, True): {50, 100}, (None, False): {50, 100},
                         (True, None): {100, 150}, (False, None): {100, 150}}
    for result, amounts in ambiguous.items():
        print(f"routes returned {result}, but the new rule requires S1 payouts {sorted(amounts)}")
    assert len(revised) == 16 and all(len(values) == 1 for values in revised.values())
    print(f"All {len(revised)} public results determine the revised award.")
