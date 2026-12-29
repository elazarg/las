"""Run python3 -m trials.04.check from the repository root."""

from collections import Counter
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from random import Random

from las.kernel import InvalidGame, equally_likely, explore, play
from las.protocols import QUIT, Submission
from .clients import channel, staking
from .composition import CHAIR


HERE = Path(__file__).parent
oracle = import_module("trials.03.oracle")


def verify():
    for manifest in ("frozen.sha256", "reference.sha256"):
        for line in (HERE / manifest).read_text().splitlines():
            digest, path = line.split()
            assert sha256(Path(path).read_bytes()).hexdigest() == digest, path


def uniform(game):
    menus = {}

    def choose(p, prompt, menu, view):
        assert menus.setdefault((p, view), (prompt, menu)) == (prompt, menu)
        return equally_likely(p, prompt, menu, view)

    paths = Counter(explore(game, choose))
    assert sum(mass * n for (_, _, mass), n in paths.items()) == 1
    return paths, menus


def compare_styles(client, chair):
    direct = client.game(chair=chair)
    split = client.game(separate=True, chair=chair)
    expected = explore(direct)
    assert Counter(expected) == Counter(explore(split))
    assert uniform(direct) == uniform(split)
    for index in (0, -1):
        def select(p, prompt, menu, view):
            return menu[index]
        run = play(direct, select, Random(0))
        assert run == play(split, select, Random(0))
        assert any(run == (o, net) for o, net, _ in expected)
    return expected


def answers(outcome, chair):
    return tuple(e for e in outcome.trace if e[1:2] == ("answer",) and (e[0] == CHAIR) == chair)


def check_chair(baseline, supervised):
    original = Counter()
    profiles = set()
    for o, net, mass in baseline:
        path = answers(o, False)
        original[path, o.result, net, mass] += 1
        profiles.add(tuple(e for e in path if e[2].startswith("commit ")))

    approved, cancelled = Counter(), Counter()
    for o, net, mass in supervised:
        assert net[-1] == 0 and o.balance("wei", "Pot") == 0
        path = answers(o, False)
        submissions = tuple(e for e in path if e[2].startswith("commit "))
        initial, final = (e[3] for e in answers(o, True))
        chair_view = dict(o.views)[CHAIR]
        flags = tuple((p, reply != QUIT) for p, _, _, reply in submissions)
        assert chair_view[:4] == (
            ("answer", "commit approve", initial),
            ("show", "committed", ((CHAIR, initial != QUIT),)),
            ("show", "committed", flags),
            ("answer", "open approve", final),
        )
        if final.value is True:
            assert initial == final
            approved[path, o.result, net[:-1], mass] += 1
        else:
            assert path == submissions and o.result is None and not any(net)
            assert len(chair_view) == 5
            cancelled[submissions, initial, final] += 1
    decline_paths = ((QUIT, QUIT), (Submission(True), QUIT),
                     (Submission(False), QUIT), (Submission(False), Submission(False)))
    assert approved == original
    assert cancelled == Counter((p, a, b) for p in profiles for a, b in decline_paths)
    print(f"Chair: {approved.total()} approvals and {cancelled.total()} cancellations"
          f" across {len(profiles)} main commitment profiles.")


def funding_failure():
    payouts = staking.distribute({"Validator": False, "Watcher": False})
    assert sum(payouts.values()) == 310
    for separate in (False, True):
        for chair in (False, True):
            game = staking.game(separate=separate, chair=chair)
            assert sum(game.funds.values()) == 300
            try:
                explore(game)
            except InvalidGame as error:
                assert "full pot" in str(error)
            else:
                raise AssertionError("invalid distribution admitted")
    print("StakingSlashing incomplete: 310 owed, 300 funded. Both composition styles reject it.")


if __name__ == "__main__":
    verify()
    funding_failure()
    counts = oracle.compare(channel.game(), HERE / "MicropaymentChannel.efg", channel.order)
    print("MicropaymentChannel matched histories and information sets:", counts)
    base = compare_styles(channel, False)
    supervised = compare_styles(channel, True)
    check_chair(base, supervised)
    print(f"Both styles agree on {len(base)} original and {len(supervised)} supervised histories,"
          " menus, uniform laws and live checks.")
    verify()
