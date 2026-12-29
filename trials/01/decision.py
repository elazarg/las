"""Development experiment after trial 01. No changes to the frozen library."""

from collections import defaultdict
from dataclasses import replace

from las.kernel import InvalidGame, explore
from . import arbitrator, availability
from .timing import delay_bribe, leak_commitment


def at_request(game, player, prompt, fact, expected):
    """Check the exact set of feasible fact values at each matching decision."""
    groups = defaultdict(list)
    for outcome, _, _ in explore(game):
        view = dict(outcome.views)[player]
        for i, event in enumerate(view):
            if event[:2] == ("answer", prompt):
                groups[view[:i]].append(outcome)
    if not groups:
        raise InvalidGame(f"no request for {player} / {prompt}")
    for prefix, outcomes in groups.items():
        possible = {fact(o) for o in outcomes}
        for o in outcomes:
            required = expected(o)
            if possible != required:
                raise InvalidGame(f"{player} / {prompt} after {prefix}: "
                                  f"expected {sorted(required)}, got {sorted(possible)}")


def bribe(game):
    at_request(game, "Judge", "ruling", lambda o: o.result[0], lambda o: {o.result[0]})


def producer_commitment(game):
    def committed(o):
        return next(value for kind, name, value in dict(o.views)["Producer"]
                    if (kind, name) == ("answer", "commit"))

    def allowed(o):
        publication, _ = o.result
        if committed(o) == "Quit":
            return {"Quit"}
        if publication == "Quit":
            return {"Hidden(true)", "Hidden(false)"}
        return {f"Hidden({publication})"}

    at_request(game, "Validator", "attestation", committed, allowed)


if __name__ == "__main__":
    for game, check, mutate in ((arbitrator.game, bribe, delay_bribe),
                                (availability.game, producer_commitment, leak_commitment)):
        check(game)
        try:
            check(replace(game, program=mutate(game.program)))
        except InvalidGame as error:
            print(f"Rejected {mutate.__name__}: {error}")
        else:
            raise AssertionError("missed a change to the information partition")
