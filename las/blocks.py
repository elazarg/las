"""LAS front end with simultaneous calls to one-round procedures."""

import argparse
import ast
import inspect
from dataclasses import dataclass
from pathlib import Path

from las.kernel import InvalidGame, Round, explore
from las.run import interactive
from las.source import (EFFECTS, PURE, Procedure, Product, Table, _definition, _expect,
                        _fail, _product)


def _joint(calls, site):
    """Suspend each branch at its sole request. Release replies as one batch."""
    waiting = []
    requests = []
    for i, branch in enumerate(calls, 1):
        try:
            effect = next(branch)
            while not isinstance(effect, Round):
                effect = branch.send((yield effect))
        except StopIteration:
            _fail(site, f"branch {i} returned before asking for a decision")
        requests.extend(effect.requests)
        waiting.append((branch, len(effect.requests)))

    owners = set()
    for req in requests:
        if req.player in owners:
            _fail(site, f"{req.player} would decide twice in one round")
        owners.add(req.player)
    replies = yield Round(tuple(requests))
    results = []
    start = 0
    for i, (branch, n) in enumerate(waiting, 1):
        try:
            effect = branch.send(replies[start:start+n])
            while not isinstance(effect, Round):
                effect = branch.send((yield effect))
        except StopIteration as final:
            results.append(final.value)
        else:
            _fail(site, f"branch {i} asked for a second round")
        start += n
    return tuple(results)


@dataclass(frozen=True)
class _Batch(Procedure):
    """A private procedure in the caller's scope with one tuple per argument list."""
    members: tuple
    site: ast.Call

    def run(self, *args):
        branches = (member(*values) for member, values in zip(self.members, args, strict=True))
        return (yield from _joint(branches, self.site))


class _Lower(ast.NodeTransformer):
    """Resolve each call statically, leaving value checking to the LAS interpreter."""

    def __init__(self, symbols):
        self.scope = symbols.copy()

    def visit_Call(self, node):
        if not isinstance(node.func, ast.Name) or node.func.id != "simultaneous":
            return self.generic_visit(node)
        _expect(len(node.args) >= 2 and not node.keywords, node,
                "simultaneous needs two or more procedure calls")
        members, arguments = [], []
        for raw in node.args:
            arg = self.visit(raw)
            _expect(isinstance(arg, ast.Call) and isinstance(arg.func, ast.Name)
                    and not arg.keywords, raw, "expected a positional procedure call")
            name = arg.func.id
            proc = self.scope.get(name)
            if isinstance(proc, Procedure):
                _expect(len(arg.args) == len(proc.params), raw, f"wrong arity for {name}")
                members.append(proc.run)
            elif name in EFFECTS:
                try:
                    inspect.signature(EFFECTS[name]).bind(*arg.args)
                except TypeError as exc:
                    _fail(raw, f"{name}: {exc}")
                members.append(EFFECTS[name])
            else:
                _fail(raw, f"expected a procedure or decision, got {name}")
            bundle = ast.copy_location(ast.Tuple(elts=arg.args, ctx=ast.Load()), raw)
            bundle.file = raw.file
            arguments.append(bundle)
        # A space prevents a source identifier from capturing this private name.
        key = f"batch {len(self.scope)}"
        self.scope[key] = _Batch([], tuple(range(len(members))), {}, (), tuple(members), node)
        call = ast.copy_location(ast.Call(func=ast.Name(id=key, ctx=ast.Load()),
                                          args=arguments, keywords=[]), node)
        call.file = node.file
        return call


def load(path):
    """Resolve sibling modules with the same lowering applied to imported procedures."""
    root = Path(path).resolve().parent
    modules, active = {}, set()

    def read(file):
        if file in modules:
            return modules[file]
        if file in active or file.parent != root or file.suffix != ".las":
            raise InvalidGame(f"cyclic or invalid LAS import: {file}")
        active.add(file)
        try:
            tree = ast.parse(file.read_text(), filename=str(file))
        except (SyntaxError, OSError) as exc:
            raise InvalidGame(str(exc)) from exc
        for child in ast.walk(tree):
            if hasattr(child, "lineno"):
                child.file = file.name
        symbols = {}

        def define(name, obj):
            _expect(name not in symbols and name not in PURE and name not in EFFECTS
                    and name not in ("together", "simultaneous"), node,
                    f"duplicate or reserved name {name}")
            symbols[name] = obj

        for node in tree.body:
            if isinstance(node, ast.ImportFrom):
                _expect(not node.level and node.module and node.module.isidentifier(), node,
                        "import a sibling LAS module")
                other = read((root / (node.module + ".las")).resolve())
                for item in node.names:
                    _expect(item.name in other, node, f"unknown import {item.name}")
                    define(item.asname or item.name, other[item.name])
            elif isinstance(node, ast.FunctionDef):
                lower = _Lower(symbols)
                lower.visit(node)
                define(node.name, _definition(node, lower.scope))
            elif (isinstance(node, ast.Assign) and len(node.targets) == 1
                  and isinstance(node.targets[0], ast.Name)):
                define(node.targets[0].id, _product(node.value, symbols))
            else:
                _fail(node, "expected an import, procedure, game or composition")
        active.remove(file)
        modules[file] = symbols
        return symbols

    return read(Path(path).resolve())


def entry(path, name=None):
    name = name or Path(path).stem
    value = load(path).get(name)
    if not isinstance(value, (Table, Product)):
        raise InvalidGame(f"{path}: expected a game named {name}")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "analyze", "play"):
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
        elif args.command == "analyze":
            analysis = program.analyze()
            print(f"{analysis.histories} legal histories. Uniform baseline.")
            for p, r in analysis.replies.items():
                print(f"{p}    baseline {r.baseline}    best {r.value}    gain {r.gain}")
        else:
            paths = explore(program.game)
            rounds = [o.rounds for o, _, _ in paths]
            print(f"{len(paths)} legal histories. Rounds {min(rounds)} to {max(rounds)}.")
    except InvalidGame as exc:
        parser.error(str(exc))
    except (EOFError, KeyboardInterrupt):
        raise SystemExit("\nSession ended.") from None


if __name__ == "__main__":
    main()
