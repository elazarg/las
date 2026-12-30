"""Describe, play, simulate and analyze games in LAS."""

import argparse
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
from random import Random
import sys

from . import api, audit, description, efg, evaluation, interchange, limits, render, runtime, spaces
from .contracts import contract, funding, relink
from .effects import Report, Tick
from .kernel import InvalidGame, Reward, Round, Show, Transfer, equally_likely
from .play import interactive
from .values import Scores, require


def describe(symbols, name, table, as_json):
    strategies = [k for k, v in symbols.items() if isinstance(v, api.Strategy)]
    detail = description.describe(table)
    if as_json:
        policies = {k: description.profile(symbols[k]) for k in strategies}
        print(json.dumps({"name": name, "strategies": strategies, "policies": policies, **detail},
                         indent=2))
        return
    for line in description.lines(name, detail):
        print(line)
    if strategies:
        print("Strategies  " + ", ".join(strategies))
    print("Static inventory. A listed site may be conditional or unreachable.")


def _event(row):
    effect = row[0]
    if len(row) == 4 and row[1] == "answer":
        return f"{effect}.{row[2]} = {render.value(row[3])}"
    if effect == "draw":
        return f"draw {row[1]} = {render.value(row[2])}"
    if isinstance(effect, Show):
        return f"show {effect.name} = {render.value(effect.value)} to {', '.join(effect.audience)}"
    if isinstance(effect, Transfer):
        return f"pay {effect.amount} {effect.asset}  {effect.source} → {effect.target}"
    if isinstance(effect, Reward):
        return f"reward {effect.player}  {effect.stream} {effect.amount}"
    if isinstance(effect, Tick):
        at = ".".join(effect.table)
        return f"tick {effect.periods}" + (f" at {at}" if at else "")
    if isinstance(effect, Report):
        at = ".".join(effect.table)
        return f"report {effect.name} = {render.value(effect.value)}" + (f" at {at}" if at else "")
    return str(effect)


def _transition(before, after):
    state = after.outcome if isinstance(after, runtime.Result) else after.state
    events = state.trace[len(before.state.trace):]
    if isinstance(before.event, Round):
        print(f"  round {state.rounds}  " + " + ".join(map(_event, events)))
    else:
        for event in events:
            print("  " + _event(event))


def simulate(table, strategy, label, args):
    game = table.game
    require(args.runs > 0, "expected a positive number of runs")
    rng = Random(args.seed)
    if args.json:
        samples = [interchange.sample(game, strategy, rng=rng, steps=args.steps)
                   for _ in range(args.runs)]
        print(json.dumps({"name": args.game or Path(args.file).stem, "players": game.players,
                          "funds": interchange.balances(game.funds.items()), "profile": label,
                          "parameters": {p.name: interchange.data(p.value) for p in table.parameters},
                          "seed": args.seed, "runs": samples}, indent=2))
        return
    scores, readings, stopped = Counter(), Counter(), 0
    for i in range(args.runs):
        if args.trace:
            print(f"Referee trace {i + 1}")
        play = runtime.run(game, strategy, rng=rng, steps=args.steps,
                           observe=_transition if args.trace else None)
        if isinstance(play, runtime.Result):
            scores[play.utilities if play.utilities is not None
                   else audit.View((play.outcome.result,))] += 1
        else:
            stopped += 1
            if (args.runs == 1 or args.trace) and (progress := play.progress) is not None:
                values = ("no completed period" if progress.values is None else "    ".join(
                    f"{p} {v}" for p, v in zip(game.players, progress.values, strict=True)))
                kind = ("subtotal" if isinstance(game.objective, Scores) else "average")
                print(f"  Prefix {kind}    periods {progress.periods}    {values}")
        if args.report is not None:
            done = isinstance(play, runtime.Result)
            state = play.outcome if done else play.state
            readings[done, audit.View(runtime.reports(state, args.report))] += 1
    print(f"{label} sample. {args.runs} runs, {args.runs - stopped} finished, {stopped} unfinished.")
    if scores:
        form = isinstance(game, api.FormGame)
        print("Counts by result" if form else "Counts by payoff for " + ", ".join(game.players))
        for result, count in scores.most_common():
            text = render.value(result[0]) if form else "  ".join(map(str, result))
            print(f"  {count}    {text}")
    if readings:
        print(f"Counts by report sequence for {args.report}")
        for (done, values), count in readings.most_common():
            print(f"  {count}    {'finished' if done else 'prefix'}    {render.value(tuple(values))}")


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
        print(f"  {render.value(tuple(history))} → {prompt} {render.menu(menu)}")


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
            text = render.value(tuple(outcome))
        elif isinstance(game, api.FormGame):
            text = render.value(outcome[0])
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
            print("    " + "  ".join(f"{render.value(x)} {v}" for x, v in offer.values.items()))


def _strategy(symbols, name):
    strategy = symbols.get(name)
    if not isinstance(strategy, api.Strategy):
        raise InvalidGame(f"expected a strategy named {name!r}")
    return strategy


def evaluate(game, strategy, label, symbols, args):
    if args.deviation is None:
        results = [(label, evaluation.evaluate(game, strategy, report=args.report))]
        change = None
    else:
        actor, eq, name = args.deviation.partition("=")
        require(eq and actor and name, "expected --deviation Role=strategy")
        change = evaluation.deviate(game, strategy, actor, _strategy(symbols, name), report=args.report)
        results = [(label, change.baseline), (f"{actor} switches to {name}", change.changed)]
    print("Exact for these policies. Only histories with positive probability were visited.")
    for title, result in results:
        print(f"{title}    {result.histories} reached histories")
        if result.expected is not None:
            print("  Expected payoff    " + "    ".join(
                f"{p} {u}" for p, u in zip(game.players, result.expected)))
        if args.outcomes or result.expected is None:
            totals = Counter()
            for row, mass in result.law.items():
                totals[row.returned if row.utilities is None else row.utilities] += mass
            for row, mass in totals.most_common():
                text = render.value(row[0]) if result.expected is None else "  ".join(map(str, row))
                print(f"  {mass}    {text}")
        if result.reports is not None:
            print(f"  Probabilities of report sequences for {args.report}")
            for values, mass in result.reports.most_common():
                print(f"  {mass}    {render.value(tuple(values))}")
    if change is not None:
        print(f"{change.player}    gain from this change {change.gain}")


def _parameters(items):
    result = {}
    for item in items:
        name, eq, text = item.partition("=")
        require(eq and all(part.isidentifier() for part in name.split(".")),
                "expected a parameter name and value, for example cap=3")
        require(name not in result, f"duplicate parameter {name}")
        try:
            if text in ("True", "False"):
                value = text == "True"
            elif text.startswith('"'):
                value = json.loads(text)
            elif "/" in text:
                a, b = text.split("/", 1)
                value = Fraction(int(a), int(b))
            else:
                value = int(text)
        except (ValueError, ZeroDivisionError) as exc:
            raise InvalidGame(f"invalid value for parameter {name}, expected an integer, "
                              "ratio, Boolean or double-quoted string") from exc
        result[name] = value
    return result


def _dispatch(args):
    parameters = _parameters(args.param)
    if args.command == "relink":
        before, after = relink(args.file, args.old, args.new, args.game, parameters=parameters)
    else:
        symbols = api.load(args.file, parameters=parameters)
        name = args.game or Path(args.file).stem
        table = api.select(symbols, name)
        strategy = equally_likely
        label = "Uniform"
        if getattr(args, "strategy", None) is not None:
            label = args.strategy
            strategy = _strategy(symbols, label)
        if getattr(args, "policy", None):
            policies = {}
            for entry in args.policy:
                actor, eq, policy = entry.partition("=")
                require(eq and actor and policy, "expected --policy Role=strategy")
                require(actor not in policies, f"duplicate policy for {actor}")
                require(args.command != "play" or actor != args.player,
                        "a human player supplies their own moves")
                policies[actor] = _strategy(symbols, policy)
                label += f", {actor}={policy}"
            strategy = api.profile(table.game, policies, default=strategy)
        if args.command == "play":
            return interactive(table.game, args.player, args.seed, strategy, verify=args.checked)
        if args.command == "describe":
            return describe(symbols, name, table, args.json)
        if args.command == "simulate":
            return simulate(table, strategy, label, args)
        if args.command == "evaluate":
            return evaluate(table.game, strategy, label, symbols, args)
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
        other = api.entry(args.other, args.other_game, parameters=_parameters(args.other_param))
        after = contract(other.game)
        before.require(after)
    print(f"Same game contract for this client. {before.histories} and {after.histories} "
          f"histories, {len(before.menus)} decision views, {len(before.law)} observable results.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for action, help_text in [
        ("describe", "list roles, funding and rule sites without playing"),
        ("play", "play one role against a strategy or uniform opponents"),
        ("simulate", "sample plays or prefixes under a strategy"),
        ("evaluate", "evaluate specified policies exactly on their reachable histories"),
        ("check", "audit all legal histories"),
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
        cmd.add_argument("--param", action="append", default=[], metavar="NAME=VALUE",
                         help="set a declared parameter for this instance, repeatable")
        if action not in ("describe", "simulate"):
            cmd.add_argument("--max-steps", type=int, default=limits.DEFAULT.steps,
                             help="exact search budget in referee events per path")
            cmd.add_argument("--max-histories", type=int, default=limits.DEFAULT.histories,
                             help="exact search budget in completed histories")
            cmd.add_argument("--max-iterations", type=int, default=limits.DEFAULT.iterations,
                             help="loop iterations per uninterrupted call or comprehension during search")
        if action == "describe":
            cmd.add_argument("--json", action="store_true", help="write the inventory as JSON")
        if action in ("views", "play"):
            cmd.add_argument("--player", required=True)
        if action == "law":
            cmd.add_argument("--player", help="show the distribution of this player's views")
        if action in ("analyze", "play", "law", "simulate", "evaluate"):
            cmd.add_argument("--strategy", help="a named strategy in this module")
            cmd.add_argument("--policy", action="append", default=[], metavar="ROLE=STRATEGY",
                             help="set the policy of a single player, repeatable")
        if action == "analyze":
            cmd.add_argument("--at", help="conditional values at this prompt")
        if action == "evaluate":
            cmd.add_argument("--report", metavar="LABEL", help="show the law of a private report sequence")
            cmd.add_argument("--deviation", metavar="ROLE=STRATEGY",
                             help="compare one unilateral change to the supplied profile")
            cmd.add_argument("--outcomes", action="store_true", help="show exact outcome probabilities")
        if action in ("play", "simulate"):
            cmd.add_argument("--seed", type=int)
        if action == "play":
            cmd.add_argument("--checked", action="store_true", help="audit every path before play")
        if action == "simulate":
            cmd.add_argument("--runs", type=int, default=1, help="number of independent plays")
            cmd.add_argument("--steps", type=int, help="stop a play after this many referee events")
            output = cmd.add_mutually_exclusive_group()
            output.add_argument("--trace", action="store_true", help="print the private referee trace")
            output.add_argument("--json", action="store_true", help="write private play records as JSON")
            output.add_argument("--report", metavar="LABEL", help="count private report sequences")
        if action == "check":
            cmd.add_argument("--outcomes", action="store_true", help="count histories by result")
            cmd.add_argument("--timing", action="store_true",
                             help="check predictable local event rounds for use with together")
        if action == "compare":
            cmd.add_argument("other", help="other .las file")
            cmd.add_argument("--other-game", help="game in the other file")
            cmd.add_argument("--other-param", action="append", default=[], metavar="NAME=VALUE",
                             help="set a parameter of the second game, repeatable")
        if action == "relink":
            cmd.add_argument("old", help="original imported .las file")
            cmd.add_argument("new", help="replacement .las file")
    args = parser.parse_args(argv)
    searching = (args.command not in ("describe", "simulate")
                 and (args.command != "play" or args.checked))
    try:
        if not searching:
            _dispatch(args)
        else:
            with limits.search(steps=args.max_steps, histories=args.max_histories,
                               iterations=args.max_iterations):
                _dispatch(args)
    except limits.Inconclusive as exc:
        parser.exit(3, f"las: analysis inconclusive, {exc}. No verdict on the game.\n")
    except spaces.NoSampler as exc:
        parser.exit(4, f"las: {exc}. Supply a strategy with explicit moves.\n")
    except InvalidGame as exc:
        parser.exit(2, f"las: {exc}\n")
    except RecursionError:
        if searching:
            parser.exit(3, "las: analysis inconclusive, interpreter nesting limit reached.\n")
        parser.exit(2, "las: program exceeds the interpreter's nesting limit\n")
    except (EOFError, KeyboardInterrupt):
        print("\nSession ended.")


if __name__ == "__main__":
    main()
