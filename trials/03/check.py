"""Run python3 -m trials.03.check. The second baseline is an expected mismatch."""

from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from las.kernel import Show, explore, law
from las.protocols import QUIT
from .clients import DIAL, OBSERVER, RUMOR, dial, dial_award, match, rumor, rumor_award
from .oracle import compare, reference


HERE = Path(__file__).parent


def verify():
    for name in ("frozen.sha256", "reference.sha256"):
        for line in (HERE / name).read_text().splitlines():
            digest, path = line.split()
            assert sha256(Path(path).read_bytes()).hexdigest() == digest, path


def profile(outcome):
    before, after = [], []
    declined = set()
    for e in outcome.trace:
        if e[1:2] != ("answer",) or e[0] == OBSERVER:
            continue
        player, _, prompt, reply = e
        if prompt.startswith("commit ") and reply == QUIT:
            declined.add(player)
        (after if prompt.startswith("open ") else before).append(e)
    return tuple(before), frozenset(declined), tuple(after)


def changes(factory, players):
    baseline = explore(factory())
    revised = explore(factory(refund_declines=True))
    assert sum(law(factory()).values()) == 1
    old, new = defaultdict(set), defaultdict(set)
    public = {}
    unchanged = Counter()
    eligible = set()
    for (o, net, mass), (other, paid, weight) in zip(baseline, revised, strict=True):
        assert (o.views, o.result, mass) == (other.views, other.result, weight)
        before, declined, after = profile(o)
        assert declined == o.result.declined
        assert paid == ((0,) * len(players) if declined else net)
        for p in players:
            assert other.balance("wei", p) == (100 if declined else o.balance("wei", p))
        status = tuple(e[0] for e in o.trace if isinstance(e[0], Show))
        assert public.setdefault(status, o.result) == o.result
        opened = getattr(o.result, "forwarding", o.result)
        old[getattr(o.result, "sent", None), opened.entries].add(paid)
        new[o.result].add(paid)
        unchanged[before, after, net, o.result] += 1
        if declined:
            eligible.add(before)
    assert all(len(v) == 1 for v in new.values())
    print(f"  Conflicting awards: old {sum(len(v) > 1 for v in old.values())}/{len(old)},"
          f" new 0/{len(new)} public results")

    proceed, cancelled = Counter(), Counter()
    for outcome, net, _ in explore(factory(intervene=True)):
        before, declined, after = profile(outcome)
        view = dict(outcome.views)[OBSERVER]
        answers = [(i, event[2]) for i, event in enumerate(view) if event[0] == "answer"]
        assert len(answers) == int(bool(declined))
        if answers:
            index, cancel = answers[0]
            assert index == 1 and view[0][:2] == ("show", "committed")
            flags = tuple((p, e[3] != QUIT) for e in before
                          for p in (e[0],) if e[2].startswith("commit "))
            assert view[0][2] == flags
        else:
            cancel = False
        assert net[-1] == 0 and outcome.balance("wei", "Pot") == 0
        if cancel:
            assert not after and not any(net) and outcome.result is None
            assert len(view) == 3 and view[-1] == ("show", "cancelled", True)
            cancelled[before] += 1
        else:
            proceed[before, after, net[:-1], outcome.result] += 1
    assert cancelled == Counter(eligible) and proceed == unchanged
    print(f"  Observer continuation: {proceed.total()} original paths, {cancelled.total()} cancellations")


def mismatch():
    paths = explore(match(RUMOR, rumor, rumor_award))
    _, leaves = reference.read_tree(HERE / "RumorForwarding.efg")
    assert len(paths) == 75 and len(leaves) == 65
    observed = {tuple((e[0], reference.label(e[2], e[3])) for e in o.trace if e[1:2] == ("answer",))
                for o, _, _ in paths}
    expected = {tuple((p, answer) for p, _, _, answer in moves) for moves, _, _ in leaves}
    assert expected <= observed
    extra = observed - expected
    assert len(extra) == 10 and all(a[0] == ("A", "false") and a[-1][1] != "Quit" for a in extra)
    print("RumorForwarding incomplete: 75 histories vs 65. All 10 extras open C after A chose false.")


if __name__ == "__main__":
    verify()
    def spin(**options):
        return match(DIAL, dial, dial_award, **options)

    print("SpinTheDial matched histories and information sets:",
          compare(spin(), HERE / "SpinTheDial.efg", DIAL))
    changes(spin, DIAL)
    mismatch()
    verify()
