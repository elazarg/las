"""Inspect and run the finite game language examples."""

import argparse
from collections import Counter
from fractions import Fraction
from importlib import import_module
from random import Random

from examples.procedures.resources import EXPERIMENTS, inspect
from las.kernel import explore, law, play


FORMS = ("procedural", "expressions", "machines", "guarded", "choreography",
         "dataflow", "components", "owned_terms")
PROCEDURES = ("procedural", "public", "sealed", "local", "scoped", "settlement",
              "forked", "statements", "resources")
LANGUAGES = tuple(dict.fromkeys(PROCEDURES + FORMS))
GAMES = ("odds", "market", "auction", "quota", "parallel")
RESOURCE_GAMES = GAMES + tuple(EXPERIMENTS)


def example(language, name):
    if language == "resources":
        return inspect(name).game
    package = "examples.procedures" if language in PROCEDURES[1:] else "examples"
    return import_module(f"{package}.{language}").EXAMPLES.game(name)


def check(languages=PROCEDURES):
    for name in GAMES:
        reference = None
        for language in languages:
            game = example(language, name)
            branches = explore(game)
            paths = Counter(branches)
            if reference is None:
                reference = paths
            elif paths != reference:
                raise AssertionError(f"{language} differs on {name}")
            probabilities = law(game)
            if sum(probabilities.values()) != 1:
                raise AssertionError(f"{language} loses probability mass on {name}")
            played = play(game, lambda _, __, menu, ___: menu[0], Random(0))
            if played not in probabilities:
                raise AssertionError(f"{language} played a trace outside its exploration")
        print(f"{name:8} {sum(reference.values()):3} legal complete histories in all {len(languages)} variants")
    if "resources" in languages:
        for name in EXPERIMENTS:
            report = inspect(name)
            print(f"{name:10} {report.histories:3} legal complete histories in resources")


def show(language, name):
    game = example(language, name)
    branches = explore(game)
    probabilities = law(game)
    utility = [Fraction() for _ in game.players]
    for (_, payoffs), probability in probabilities.items():
        for index, payoff in enumerate(payoffs):
            utility[index] += probability * payoff
    print(f"{language} / {name}  ·  {len(branches)} legal complete histories")
    print("Expected utility under uniform decisions")
    for player, payoff in zip(game.players, utility, strict=True):
        print(f"  {player}  {payoff}")


def show_view(view):
    for kind, name, value in view:
        print(f"  {kind} {name}: {value!r}")


def interactive(language, name, player, seed):
    game = example(language, name)
    if player not in game.players:
        raise SystemExit(f"Choose a role from {', '.join(game.players)}")
    explore(game)
    rng = Random(seed)
    printed = 0

    def choose(owner, prompt, menu, view):
        nonlocal printed
        if owner != player:
            return rng.choice(menu)
        show_view(view[printed:])
        printed = len(view)
        print(f"{owner} / {prompt}")
        for index, answer in enumerate(menu, 1):
            print(f"  {index}. {answer!r}")
        while True:
            reply = input("Choice: ").strip()
            if reply.isascii() and reply.isdecimal() and len(reply) <= len(str(len(menu))):
                index = int(reply)
                if 1 <= index <= len(menu):
                    return menu[index - 1]
            print("Enter a listed number.")

    try:
        outcome, _ = play(game, choose, rng)
    except (EOFError, KeyboardInterrupt):
        print("\nSession ended.")
        return
    show_view(dict(outcome.views)[player][printed:])
    print("Game complete.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check_parser = commands.add_parser("check", help="compare all legal paths")
    check_parser.add_argument("--group", choices=("procedures", "forms", "all"),
                              default="procedures")
    resources = commands.add_parser("resources", help="infer and check resource contracts")
    resources.add_argument("game", choices=RESOURCE_GAMES)
    for command in ("show", "play"):
        subparser = commands.add_parser(command)
        subparser.add_argument("language", choices=LANGUAGES)
        subparser.add_argument("game", choices=RESOURCE_GAMES)
        if command == "play":
            subparser.add_argument("--player", required=True)
            subparser.add_argument("--seed", type=int)
    args = parser.parse_args()
    if args.command == "check":
        check({"procedures": PROCEDURES, "forms": FORMS, "all": LANGUAGES}[args.group])
    elif args.command == "resources":
        print(args.game, *inspect(args.game).describe(), sep="\n")
    elif args.game in EXPERIMENTS and args.language != "resources":
        parser.error(f"{args.game} is available only in the resources variant")
    elif args.command == "show":
        show(args.language, args.game)
    else:
        interactive(args.language, args.game, args.player, args.seed)


if __name__ == "__main__":
    main()
