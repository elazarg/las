"""Check, analyze or play a standalone LAS game."""

import argparse
from random import Random

from las.kernel import InvalidGame, explore, play
from las.source import entry


def interactive(game, player, seed):
    if player not in game.players:
        raise InvalidGame("choose a player from " + ", ".join(game.players))
    explore(game)
    rng = Random(seed)
    printed = 0

    def events(view):
        nonlocal printed
        for kind, label, value in view[printed:]:
            print(f"  {kind} {label}  {value!r}")
        printed = len(view)

    def choose(p, label, menu, view):
        if p != player:
            return rng.choice(menu)
        events(view)
        print(f"{player} / {label}")
        for i, value in enumerate(menu, 1):
            print(f"  {i}. {value!r}")
        while True:
            number = input("Choice: ").strip()
            if number.isascii() and number.isdecimal() and len(number) <= len(str(len(menu))):
                if 1 <= int(number) <= len(menu):
                    return menu[int(number) - 1]
            print("Enter a listed number.")

    outcome, _ = play(game, choose, rng)
    events(dict(outcome.views)[player])
    print("Game complete.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "analyze", "play"):
        cmd = sub.add_parser(name)
        cmd.add_argument("file", help="path to the .las source")
        cmd.add_argument("--game", help="entry name, defaults to the filename stem")
        if name == "play":
            cmd.add_argument("--player", required=True)
            cmd.add_argument("--seed", type=int)
    args = parser.parse_args()
    try:
        table = entry(args.file, args.game)
        if args.command == "play":
            interactive(table.game, args.player, args.seed)
        elif args.command == "check":
            game = table.game
            paths = explore(game)
            print(f"{len(paths)} legal histories, {max(o.rounds for o, _, _ in paths)} "
                  f"rounds at most. Players {', '.join(game.players)}.")
        else:
            report = table.analyze()
            print(f"{report.histories} legal histories. Opponents play independently and uniformly.")
            print(f"{'player':16} {'baseline':>12} {'best':>12} {'gain':>12}")
            for p, r in report.replies.items():
                print(f"{p:16} {str(r.baseline):>12} {str(r.value):>12} {str(r.gain):>12}")
    except InvalidGame as exc:
        parser.error(str(exc))
    except (EOFError, KeyboardInterrupt):
        raise SystemExit("\nSession ended.") from None


if __name__ == "__main__":
    main()
