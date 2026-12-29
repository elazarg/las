"""Replay the frozen seat experiment on both previously unused games."""

from fractions import Fraction as F
from hashlib import sha256
from importlib import import_module
from pathlib import Path

from las.participation import export
from las.recruitment import seats
from las.source import entry
from .validation import biased, contest


def main():
    here = Path(__file__).parent
    for filename in ("frozen.sha256", "reference.sha256", "first-run.sha256"):
        for line in (here / filename).read_text().splitlines():
            digest, name = line.split()
            assert sha256(Path(name).read_bytes()).hexdigest() == digest, name

    oracle = import_module("trials.03.oracle")
    for file, name, first in [("escrow", "EscrowContract", ("Buyer",)),
                              ("lights", "DoubleFlipLights", ("P1", "P2"))]:
        path = here / (name + ".efg")
        assert sum(line.startswith("t ") for line in path.read_text().splitlines()) <= 300
        game = entry(f"examples/las/{file}.las").game
        paths, views = oracle.compare(game, path, first)
        print(name, "matched Vegas on", paths, "histories and", views, "decision views.")
        base = export(game)
        role = game.players[0]
        seat = seats(base)[role]
        print(role, "value against uniform play", seat.value,
              "and against biased play", seats(base, biased)[role].value)
        print("  Apply minus pass against a certain applicant",
              seat.advantage(chance=F(1, 2), cost=F(1, 3), outside=0))
        histories = contest(game, role)
        print(f"  {histories} histories with recruitment. Both candidates matched all three quotes.")
        print("  Full optimization and forced choices replayed for the first candidate.")


if __name__ == "__main__":
    main()
