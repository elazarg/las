"""Frozen comparison. Both external exports stop before a legal funded tree exists."""
from pathlib import Path
from hashlib import sha256

HERE = Path(__file__).parent


def main():
    for manifest in ("frozen.sha256", "reference.sha256"):
        for line in (HERE / manifest).read_text().splitlines():
            digest, path = line.split()
            assert sha256(Path(path).read_bytes()).hexdigest() == digest, path
    for game, awards in [("HiddenReserve", (100, 170)), ("TwoRobotCorridor", (190, 190))]:
        diagnostic = (HERE / (game + ".txt")).read_text()
        difference = sum(awards) - 200
        assert "Pot conservation violation" in diagnostic
        assert f"sum(utility) + burn = {difference} " in diagnostic
        print(f"{game}: failed export. {sum(awards)} promised, 200 deposited.")
    print("0 of 2 eligible for comparison. Native-match prediction unmet.")


if __name__ == "__main__":
    main()
