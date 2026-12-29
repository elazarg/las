"""LAS procedure scheduling. Check, inspect rounds, analyze or play a game."""

import argparse
import ast
from collections import Counter
from pathlib import Path

from las.blocks import _Batch, _Lower
from las.kernel import (Done, InvalidGame, Round, _choices, _initial, _policies,
                        explore)
from las.run import interactive
from las.source import (EFFECTS, PURE, Product, Table, _definition, _expect,
                        _fail, _product)


class _Lockstep(_Batch):
    """Resume each unfinished procedure to its next decision, then ask once."""

    def run(self, *args):
        results = [None] * len(args)
        # None starts a fresh generator. Later sends are tuples, even for one actor.
        active = [(i, call(*values), None) for i, (call, values)
                  in enumerate(zip(self.members, args, strict=True))]
        phase = 1
        while active:
            waiting, requests, owners = [], [], {}
            for i, branch, reply in active:
                try:
                    effect = branch.send(reply)
                    while not isinstance(effect, Round):
                        effect = branch.send((yield effect))
                except StopIteration as finished:
                    results[i] = finished.value
                    continue
                start = len(requests)
                for request in effect.requests:
                    p = request.player
                    if p in owners:
                        _fail(self.site, f"lockstep round {phase}: branches {owners[p]} and "
                              f"{i+1} both ask {p}")
                    owners[p] = i + 1
                    requests.append(request)
                waiting.append((i, branch, slice(start, len(requests))))
            if not waiting:
                break
            answers = yield Round(tuple(requests))
            active = [(i, branch, answers[part]) for i, branch, part in waiting]
            phase += 1
        return tuple(results)


class _Schedules(_Lower):
    def visit_Call(self, node):
        if not isinstance(node.func, ast.Name) or node.func.id != "lockstep":
            return super().visit_Call(node)
        _expect(len(node.args) >= 2 and not node.keywords, node,
                "lockstep needs two or more procedure calls")
        # Use the same lexical binding, argument and nesting checks as simultaneous.
        group = ast.copy_location(ast.Call(func=ast.Name(id="simultaneous", ctx=ast.Load()),
                                           args=node.args, keywords=[]), node)
        group.file = node.file
        call = super().visit_Call(group)
        batch = self.scope[call.func.id]
        self.scope[call.func.id] = _Lockstep([], batch.params, {}, (), batch.members, node)
        return call


class _Modules:
    """Per-load sibling scope. Keep the older frozen parsers independently runnable."""

    def __init__(self, root):
        self.root = root
        self.loaded = {}
        self.active = set()

    def read(self, path):
        path = path.resolve()
        if path in self.loaded:
            return self.loaded[path]
        if path.parent != self.root or path.suffix != ".las" or path in self.active:
            raise InvalidGame(f"cyclic or invalid LAS import: {path}")
        self.active.add(path)
        try:
            tree = ast.parse(path.read_text(), filename=str(path))
        except (OSError, SyntaxError) as exc:
            raise InvalidGame(str(exc)) from exc
        for n in ast.walk(tree):
            if hasattr(n, "lineno"):
                n.file = path.name
        scope = {}
        for node in tree.body:
            for name, value in self.declarations(node, scope):
                _expect(name not in scope and name not in PURE and name not in EFFECTS
                        and name not in ("simultaneous", "lockstep", "together"),
                        node, f"duplicate or reserved name {name}")
                scope[name] = value
        self.active.remove(path)
        self.loaded[path] = scope
        return scope

    def declarations(self, node, scope):
        if isinstance(node, ast.ImportFrom):
            _expect(not node.level and node.module and node.module.isidentifier(), node,
                    "import a sibling LAS module")
            other = self.read(self.root / (node.module + ".las"))
            for item in node.names:
                _expect(item.name in other, node, f"unknown import {item.name}")
                yield item.asname or item.name, other[item.name]
        elif isinstance(node, ast.FunctionDef):
            lower = _Schedules(scope)
            lower.visit(node)
            yield node.name, _definition(node, lower.scope)
        elif (isinstance(node, ast.Assign) and len(node.targets) == 1
              and isinstance(node.targets[0], ast.Name)):
            yield node.targets[0].id, _product(node.value, scope)
        else:
            _fail(node, "expected an import, procedure, game or composition")


def load(path):
    path = Path(path).resolve()
    return _Modules(path.parent).read(path)


def entry(path, name=None):
    name = name or Path(path).stem
    value = load(path).get(name)
    if not isinstance(value, (Table, Product)):
        raise InvalidGame(f"{path}: expected a game named {name}")
    return value


def schedules(game):
    """Count legal histories per ordered sequence of joint prompts. Analyst only."""
    explore(game)
    counts = Counter()

    def visit(node, state, history):
        if isinstance(node, Done):
            counts[history] += 1
            return
        if isinstance(node.effect, Round):
            history += (tuple((r.player, r.name) for r in node.effect.requests),)
        for child, updated, _ in _choices(game, node, state, lambda *_: None,
                                          lambda reqs: _policies(reqs, None)):
            visit(child, updated, history)

    visit(game.program, _initial(game), ())
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "rounds", "analyze", "play"):
        cmd = commands.add_parser(name)
        cmd.add_argument("file")
        cmd.add_argument("--game")
        if name == "play":
            cmd.add_argument("--player", required=True)
            cmd.add_argument("--seed", type=int)
    args = parser.parse_args()
    try:
        program = entry(args.file, args.game)
        if args.command == "play":
            interactive(program.game, args.player, args.seed)
        elif args.command == "rounds":
            counts = schedules(program.game)
            print(f"{counts.total()} legal histories. Same round +   Next round →")
            for schedule, count in counts.most_common():
                phases = [" + ".join(f"{p}.{label}" for p, label in phase) for phase in schedule]
                print(f"{count:5}    " + (" → ".join(phases) or "(no decisions)"))
        elif args.command == "analyze":
            report = program.analyze()
            print(f"{report.histories} legal histories. Uniform baseline.")
            for p, r in report.replies.items():
                print(f"{p}    baseline {r.baseline}    best {r.value}    gain {r.gain}")
        else:
            rounds = [o.rounds for o, _, _ in explore(program.game)]
            print(f"{len(rounds)} legal histories. Rounds {min(rounds)} to {max(rounds)}.")
    except InvalidGame as exc:
        parser.error(str(exc))
    except (EOFError, KeyboardInterrupt):
        raise SystemExit("\nSession ended.") from None


if __name__ == "__main__":
    main()
