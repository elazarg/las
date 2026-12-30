"""Lower LAS declarations and groups to the common statement grammar.

Only the first token of a logical line can introduce new syntax. In
particular, comments, string contents and calls named 'game' are untouched.
Source lines survive lowering for diagnostics.
"""

import ast
import io
import tokenize

from .compiler import arguments, expect
from .kernel import InvalidGame


def _headers(source):
    lines = source.splitlines(keepends=True)
    tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    declarations, groups = {}, {}
    start = True
    for i, token in enumerate(tokens):
        if token.type in (tokenize.INDENT, tokenize.DEDENT, tokenize.COMMENT, tokenize.NL):
            continue
        if start and token.type == tokenize.NAME:
            name = token.string
            row, col = token.start
            following = tokens[i+1]
            if name in ("game", "form", "strategy") and not col and following.type == tokenize.NAME:
                declarations[row] = name
                lines[row-1] = "def" + lines[row-1][token.end[1]:]
            elif name == "param" and not col and following.type == tokenize.NAME:
                declarations[row] = name
                lines[row-1] = lines[row-1][following.start[1]:]
            elif name in ("simultaneous", "lockstep") and following.string == ":":
                groups[row] = name
                line = lines[row-1]
                lines[row-1] = line[:col] + "with " + line[col:]
        start = token.type == tokenize.NEWLINE
    return "".join(lines), declarations, groups


def _declaration(fn, kind):
    expect(not fn.decorator_list, fn, f"{kind} already declares the entry")
    roster = None
    if kind in ("game", "form") and fn.args.vararg:
        roster = fn.args.vararg
        expect(not roster.annotation, roster, "expected *name for a roster")
        fn.args.vararg = None
    names = arguments(fn)
    annotation = ast.Name(id=kind, ctx=ast.Load())
    if kind == "strategy":
        fn.decorator_list = [ast.copy_location(annotation, fn)]
        return
    roles = [ast.copy_location(ast.Name(id=n, ctx=ast.Load()), a)
             for n, a in zip(names, fn.args.args, strict=True)]
    if roster:
        ref = ast.copy_location(ast.Name(id=roster.arg, ctx=ast.Load()), roster)
        roles.append(ast.copy_location(ast.Starred(value=ref, ctx=ast.Load()), roster))
    header = ast.Call(func=annotation, args=roles, keywords=[])
    fn.decorator_list = [ast.copy_location(header, fn)]
    fn.args.args = []
    while fn.body and isinstance(fn.body[0], ast.Expr):
        call = fn.body[0].value
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                and call.func.id == "fund"):
            break
        fn.decorator_list.append(call)
        fn.body.pop(0)
    expect(fn.body, fn, "expected rules after the funding declarations")


class _Groups(ast.NodeTransformer):
    def __init__(self, groups):
        self.groups = groups

    def visit_With(self, node):
        if node.lineno not in self.groups:
            return node
        name = self.groups[node.lineno]
        expect(len(node.body) >= 2, node, f"{name} needs at least two calls")
        names, calls = [], []
        for row in node.body:
            expect(isinstance(row, ast.Assign) and len(row.targets) == 1
                   and isinstance(row.targets[0], ast.Name) and isinstance(row.value, ast.Call),
                   row, f"each {name} line must bind a name to one call")
            names.append(row.targets[0])
            calls.append(row.value)
        target = ast.Tuple(elts=names, ctx=ast.Store())
        expr = ast.Call(func=ast.Name(id=name, ctx=ast.Load()), args=calls, keywords=[])
        return ast.copy_location(ast.Assign(targets=[target], value=expr), node)


def parse(text, filename):
    try:
        source, declarations, groups = _headers(text)
        tree = ast.parse(source, filename=filename)
    except tokenize.TokenError as exc:
        raise InvalidGame(f"{filename}: {exc}") from exc
    for child in ast.walk(tree):
        if hasattr(child, "lineno"):
            child.file = filename
    lines = text.splitlines()
    for node in tree.body:
        if declarations.get(node.lineno) == "param" and not node.col_offset:
            expect(isinstance(node, ast.Assign) and len(node.targets) == 1
                   and isinstance(node.targets[0], ast.Name), node, "expected param name = default")
            node.parameter = True
        elif isinstance(node, ast.FunctionDef):
            first = node.decorator_list[0] if node.decorator_list else node
            node.definition = "\n".join(lines[first.lineno-1:node.end_lineno])
            if node.lineno in declarations:
                _declaration(node, declarations[node.lineno])
    if groups:
        tree = _Groups(groups).visit(tree)
    ast.fix_missing_locations(tree)
    for child in ast.walk(tree):
        if hasattr(child, "lineno"):
            child.file = filename
    return tree
