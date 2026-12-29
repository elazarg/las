"""Independent reference from the Vegas compiler's Gambit export, specific to trial 01."""

from fractions import Fraction
from pathlib import Path
import re


def tree(name):
    lines = (Path(__file__).parent / (name + ".efg")).read_text().splitlines()
    players = tuple(re.findall('"([^"]+)"', lines[0])[1:])
    nodes = iter(lines[3:])

    def read(path, mass):
        fields = next(nodes)
        head, body = fields.split("{")
        entries = body.split("}")[0].replace('"', '').split()
        if head.startswith("t "):
            yield path, tuple(map(int, entries)), mass
            return
        assert head.startswith("p ")
        player, info = map(int, head.split()[2:4])
        for entry in entries:
            yield from read(path + [(players[player-1], info, tuple(entries), entry)],
                            mass / len(entries))

    leaves = list(read([], Fraction(1)))
    assert next(nodes, None) is None
    return players, leaves


def public_events(name, actions):
    if name == "BribedArbitrator":
        return (("bribe", actions[0]), ("ruling", actions[1]))
    # Initial abandonment is distinguishable from refusing a later opening.
    return (("committed", tuple(a != "Quit" for a in actions[:2])),
            ("publication", actions[2]), ("attestation", actions[3]))


if __name__ == "__main__":
    for name in ("BribedArbitrator", "DataAvailability"):
        roles, paths = tree(name)
        print(name, roles, len(paths), sum(m for _, _, m in paths))
        assert all(sum(u) == 0 for _, u, _ in paths)
