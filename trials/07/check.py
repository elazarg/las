"""Compare unchanged .las programs to external evidence. No game adapters."""

from hashlib import sha256
from importlib import import_module
from pathlib import Path

from las.best_response import best_response, expected
from las.kernel import InvalidGame, explore
from las.source import entry

oracle = import_module("trials.03.oracle")
here = Path(__file__).parent
folder = Path("examples/las")


def main():
    for manifest in ("frozen.sha256", "reference.sha256", "first-run.sha256"):
        for line in (here / manifest).read_text().splitlines():
            digest, path = line.split()
            assert sha256(Path(path).read_bytes()).hexdigest() == digest, path

    committee = entry(folder / "committee.las")
    try:
        explore(committee.game)
    except InvalidGame as exc:
        assert "non-player accounts" in str(exc)
        print("CommitteeVoting incomplete. Vegas export failed. LAS rejected an unclosed pot.")
    else:
        raise AssertionError("unbalanced payout accepted")

    turns = entry(folder / "centipede.las")
    paths, infos = oracle.compare(turns.game, here / "Centipede.efg", ("Alice",))
    print(f"Centipede matched Vegas on {paths} histories and {infos} decision views.")
    for name, program in [("centipede", turns), ("meeting", entry(folder / "meeting.las"))]:
        report = program.analyze()
        game = program.game
        assert len(explore(game)) == report.histories <= 1200
        for player, reply in report.replies.items():
            full = best_response(game, player, report.profile)
            assert (reply.baseline, reply.value) == (full.baseline, full.value)
            assert expected(game, reply.policy)[player] == reply.value
            print(name, report.histories, player, "baseline", reply.baseline,
                  "best", reply.value, "gain", reply.gain)
    print("Unrestricted search and replay match the source analyses.")


if __name__ == "__main__":
    main()
