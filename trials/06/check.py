"""Replay the two translations and three compositions from trial 06."""

from hashlib import sha256
from importlib import import_module
from pathlib import Path

from las.__main__ import example
from las.kernel import explore
from .clients import privacy_noise, random_leader
from .laws import experiment, schedule

oracle = import_module("trials.03.oracle")
here = Path(__file__).parent


def verify(manifest):
    for line in (here / manifest).read_text().splitlines():
        digest, path = line.split()
        assert sha256(Path(path).read_bytes()).hexdigest() == digest, path


def main():
    for manifest in ("frozen.sha256", "reference.sha256", "first-run.sha256"):
        verify(manifest)
    games = {}
    for name, game, participants in [
        ("PrivacyNoise", privacy_noise(), ("Querier",)),
        ("RandomLeader", random_leader(), ("V1", "V2", "V3")),
    ]:
        path = here / (name + ".efg")
        if sum(line.startswith("t ") for line in path.read_text().splitlines()) > 10000:
            print(name, "over standalone limit")
            continue
        paths, infos = oracle.compare(game, path, participants)
        print(f"{name} matched Vegas on {paths} histories and {infos} decision views.")
        if not schedule(game):
            print(name, "unpredictable schedule")
            continue
        games[name] = game
    games["market"] = example("settlement", "market")
    for a, b in [("PrivacyNoise", "market"), ("RandomLeader", "market"),
                 ("PrivacyNoise", "RandomLeader")]:
        print(a, "+", b)
        if a not in games or b not in games:
            print("  excluded component")
            continue
        left, right = games[a], games[b]
        if len(explore(left)) * len(explore(right)) > 3000:
            print("  over pair limit")
            continue
        seats = dict(zip(right.players[:2], left.players[:2], strict=True))
        assert not (set(right.players[2:]) & set(left.players))
        experiment(left, right, {"right": seats})


if __name__ == "__main__":
    main()
