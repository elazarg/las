"""Post-trial counterexamples. These changes preserve final knowledge of public results."""

from collections import Counter
from dataclasses import replace

from las.kernel import Done, Round, Show, Step, bind, explore, perform
from . import arbitrator, arbitrator_contract, availability, availability_contract
from .reference import tree


def delay_bribe(node):
    if isinstance(node, Done):
        return node
    if isinstance(node.effect, Show) and node.effect.name == "bribe":
        after = node.resume(None)
        return bind(after, lambda result: Step(node.effect, lambda _: Done(result)))
    return replace(node, resume=lambda reply: delay_bribe(node.resume(reply)))


def leak_commitment(node):
    if isinstance(node, Done):
        return node
    if isinstance(node.effect, Round):
        def early(answers):
            leak = Show(("Validator",), "producer commitment", answers[0])
            return bind(perform(leak), lambda _: node.resume(answers))
        return replace(node, resume=early)
    return replace(node, resume=lambda reply: leak_commitment(node.resume(reply)))


def measure(game):
    decisions, leaves = set(), Counter()
    for outcome, payoffs, mass in explore(game):
        for player, view in outcome.views:
            for index, event in enumerate(view):
                if event[0] == "answer":
                    decisions.add((player, view[:index]))
        path = tuple(e[3] for e in outcome.trace if e[1:2] == ("answer",))
        leaves[path, payoffs, mass] += 1
    return len(decisions), leaves


def compare(name, game, check, change):
    _, reference = tree(name)
    expected = len({(p, info) for path, _, _ in reference for p, info, _, _ in path})
    changed = replace(game, program=change(game.program))
    before, baseline = measure(game)
    after, mutant = measure(changed)
    assert baseline == mutant and expected == before and before != after
    assert check(game).knows == check(changed).knows
    print(f"{name}: review accepted {change.__name__}, decision information sets {before} -> {after}")


if __name__ == "__main__":
    compare("BribedArbitrator", arbitrator.game, arbitrator_contract.check, delay_bribe)
    compare("DataAvailability", availability.game, availability_contract.check, leak_commitment)
