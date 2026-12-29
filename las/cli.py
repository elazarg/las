"""Write, play and compare finite games in LAS."""

import argparse
from collections import Counter
from pathlib import Path
import sys

from . import api, audit, efg
from .contracts import contract, funding, relink
from .kernel import InvalidGame, equally_likely
from .play import interactive


def inspect_rounds(game):
    counts = audit.check(game).schedules
    print(f"{counts.total()} legal histories. + groups decisions. → starts the next round.")
    for schedule, count in counts.most_common():
        phases = [" + ".join(f"{p}.{label}" for p, label in phase) for phase in schedule]
        print(f"{count:5}    " + (" → ".join(phases) or "(no decisions)"))


def check(game, outcomes=False, timing=False):
    report = audit.check(game, outcomes=outcomes, timing=timing)
    print(f"{report.histories} legal histories. Decision views per player")
    for p in game.players:
        print(f"  {p}  {report.decisions[p]}")
    if outcomes:
        print("Unweighted histories by result" if isinstance(game, api.FormGame)
              else "Unweighted histories by payoff in role order")
        for score, n in report.outcomes.most_common():
            print(f"  {n}    " + "  ".join(map(str, score)))


def views(game, player):
    if player not in game.players:
        raise InvalidGame("choose a player from " + ", ".join(game.players))
    entries = []

    def collect(p, prompt, menu, view):
        if p == player:
            entries.append((view, prompt, menu))

    audit.check(game, decision=collect)
    print(f"{len(entries)} decision views for {player}")
    for history, prompt, menu in entries:
        print(f"  {history!r} → {prompt} {menu!r}")


def _frequencies(game, strategy, player):
    if player is None and strategy is equally_likely and isinstance(game, api.ChoiceGame):
        from .public import uniform_scores
        result = uniform_scores(game)
        if result is not None:
            return result
    totals = Counter()
    for row, mass in contract(game).distribution(strategy).items():
        if player is not None:
            outcome = dict(row.views)[player]
        elif row.utilities is None:
            outcome = row.returned
        else:
            outcome = row.utilities
        totals[outcome] += mass
    return totals


def law(game, strategy, label, player):
    if player is not None and player not in game.players:
        raise InvalidGame("choose a player from " + ", ".join(game.players))
    totals = _frequencies(game, strategy, player)
    if player is not None:
        title = f"final views for {player}"
    elif isinstance(game, api.FormGame):
        title = "referee results"
    else:
        title = "payoffs for " + ", ".join(game.players)
    print(f"{label} probabilities of {title}")
    for outcome, mass in totals.most_common():
        if player is not None:
            text = repr(tuple(outcome))
        elif isinstance(game, api.FormGame):
            text = repr(outcome[0])
        else:
            text = "  ".join(map(str, outcome))
        print(f"  {mass}    {text}")


def resources(game):
    report = funding(game)
    print(f"{report.histories} legal histories. Minimum funding for these transfers")
    for (asset, account), demand in sorted(report.demands[None].items()):
        deltas = sorted(report.changes[None][asset, account])
        if not demand.peak and deltas == [0]:
            continue
        start = game.funds.get((asset, account), 0)
        changes = ", ".join(f"{v:+}" for v in deltas)
        print(f"  {asset} {account}  needs {demand.peak}  funded {start}  net {{{changes}}}")


def analyze(table, strategy, label, at):
    if strategy == equally_likely and at is None:
        analysis = table.analyze()
        histories, replies, offers = analysis.histories, analysis.replies, ()
    else:
        interface = audit.export(table.game)
        report = interface.against(strategy, at=at)
        histories, replies, offers = interface.histories, report.replies, report.offers
    print(f"{histories} legal histories. {label} baseline.")
    for p, r in replies.items():
        print(f"{p}    baseline {r.baseline}    best {r.value}    gain {r.gain}")
    if all(r.gain == 0 for r in replies.values()):
        print("Nash equilibrium. No player can improve by changing their strategy alone.")
    for offer in offers:
        print(f"  {offer.player}.{at} after {offer.view!r}  reach {offer.probability}")
        if offer.values is None:
            print("    unreached")
        else:
            print("    " + "  ".join(f"{x!r} {v}" for x, v in offer.values.items()))


def _dispatch(args):
    if args.command == "relink":
        before, after = relink(args.file, args.old, args.new, args.game)
    else:
        symbols = api.load(args.file)
        name = args.game or Path(args.file).stem
        table = api.select(symbols, name)
        strategy = equally_likely
        label = "Uniform"
        if getattr(args, "strategy", None) is not None:
            label = args.strategy
            strategy = symbols.get(label)
            if not isinstance(strategy, api.Strategy):
                raise InvalidGame(f"expected a @strategy named {label!r}")
        if args.command == "play":
            return interactive(table.game, args.player, args.seed, strategy)
        if args.command == "analyze":
            return analyze(table, strategy, label, args.at)
        if args.command == "law":
            return law(table.game, strategy, label, args.player)
        if args.command == "rounds":
            return inspect_rounds(table.game)
        if args.command == "views":
            return views(table.game, args.player)
        if args.command == "resources":
            return resources(table.game)
        if args.command == "efg":
            return efg.write(table.game, sys.stdout, title=name)
        if args.command == "check":
            return check(table.game, args.outcomes, args.timing)
        before = contract(table.game)
        after = contract(api.entry(args.other, args.other_game).game)
        before.require(after)
    print(f"Same game contract for this client. {before.histories} and {after.histories} "
          f"histories, {len(before.menus)} decision views, {len(before.law)} observable results.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for action, help_text in [
        ("check", "audit all legal histories"),
        ("play", "play one role against a strategy or uniform opponents"),
        ("analyze", "compute exact expected payoffs and best unilateral replies"),
        ("law", "compute exact probabilities of results or one player's final views"),
        ("views", "inspect one player's decision histories and menus"),
        ("rounds", "list decision schedules with history counts"),
        ("resources", "infer minimum funding and possible changes per account"),
        ("compare", "compare two closed games under all local strategies"),
        ("relink", "replace an imported library and compare the client's game"),
        ("efg", "write the checked game in Gambit extensive form to stdout"),
    ]:
        cmd = commands.add_parser(action, help=help_text)
        cmd.add_argument("file", help="path to a .las file")
        cmd.add_argument("--game", help="game name, defaults to the file stem")
        if action in ("views", "play"):
            cmd.add_argument("--player", required=True)
        if action == "law":
            cmd.add_argument("--player", help="show the distribution of this player's views")
        if action in ("analyze", "play", "law"):
            cmd.add_argument("--strategy", help="a named @strategy in this module")
        if action == "analyze":
            cmd.add_argument("--at", help="conditional values at this prompt")
        if action == "play":
            cmd.add_argument("--seed", type=int)
        if action == "check":
            cmd.add_argument("--outcomes", action="store_true", help="count histories by result")
            cmd.add_argument("--timing", action="store_true",
                             help="check predictable local event rounds for use with together")
        if action == "compare":
            cmd.add_argument("other", help="other .las file")
            cmd.add_argument("--other-game", help="game in the other file")
        if action == "relink":
            cmd.add_argument("old", help="original imported .las file")
            cmd.add_argument("new", help="replacement .las file")
    args = parser.parse_args(argv)
    try:
        _dispatch(args)
    except InvalidGame as exc:
        parser.exit(2, f"las: {exc}\n")
    except RecursionError:
        parser.exit(2, "las: program exceeds the interpreter's nesting limit\n")
    except (EOFError, KeyboardInterrupt):
        print("\nSession ended.")


if __name__ == "__main__":
    main()
