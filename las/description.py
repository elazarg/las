"""Static information for designers and tools. No entry procedure is run."""

from . import interchange, spaces
from .api import Product, StreamValue
from .values import require


def _procedures(roots):
    seen = set()

    def rules(domain):
        if isinstance(domain, spaces.Restricted):
            yield domain.rule
            yield from rules(domain.base)
        if isinstance(domain, spaces.Vector):
            yield from rules(domain.entries)

    def visit(fn):
        if id(fn) in seen:
            return
        seen.add(id(fn))
        yield {
            "name": fn.name, "source": fn.site, "parameters": fn.params,
            "pure": fn.pure, "definition": fn.definition,
            "constants": {k: ({"moves": interchange.menu(v)} if isinstance(v, spaces.Space)
                              else interchange.data(v)) for k, v in fn.constants},
            "uses": {name: called.site for name, called in fn.uses},
            "sites": [{"source": at, "kind": kind, "expression": text, "arguments": dict(args)}
                      for at, kind, text, args in fn.sites],
        }
        for _, called in fn.uses:
            yield from visit(called)
        for _, val in fn.constants:
            for rule in rules(val):
                yield from visit(rule)

    for root in roots:
        yield from visit(root)


def describe(table):
    """Return a JSON-compatible inventory. A listed site may be conditional."""
    params = {p.name: {"source": p.source, "default": interchange.data(p.default),
                       "value": interchange.data(p.value)} for p in table.parameters}
    if isinstance(table, Product):
        players, funds, components = set(), [], {}
        for name, child in table.parts.items():
            detail = describe(child)
            roles = detail["players"]
            seats = {p: p for p in roles} | table.seats.get(name, {})
            require(seats.keys() == set(roles) and len(set(seats.values())) == len(roles),
                    "assign existing roles to distinct players within each table")
            players.update(seats.values())
            components[name] = {"seats": seats, "game": detail}
            for account in detail["funds"]:
                funds.append(account | {"owner": name + ":" + account["owner"]})
        return {"kind": "together", "players": sorted(players), "funds": funds, "parameters": params,
                "tables": components}
    roots = [table.function]
    objective = None
    if isinstance(table.valuation, StreamValue):
        objective = interchange.objective(table.valuation.objective)
    elif table.valuation is not None:
        roots.append(table.valuation)
    return {
        "kind": "form" if table.form else "game",
        "players": table.players,
        "parameters": params,
        "funds": interchange.balances(table.funds.items()),
        "entry": table.function.site,
        "objective": objective,
        "valuation": table.valuation.site if table.valuation else None,
        "procedures": list(_procedures(roots)),
    }


def profile(strategy):
    """A named policy and any helper procedures it calls."""
    return list(_procedures((strategy.function,)))


def lines(name, detail):
    yield f"{detail['kind']} {name}({', '.join(detail['players'])})"
    for key, param in detail["parameters"].items():
        yield f"  param {key} = {interchange.read(param['value'])}"
    for entry in detail["funds"]:
        yield f"  {entry['asset']}  {entry['owner']} = {interchange.read(entry['amount'])}"
    if rule := detail.get("objective"):
        expr = (f"average({rule['stream']!r})" if rule["kind"] == "lower_average" else
                f"scores({rule['stream']!r}, discount={interchange.read(rule['discount'])})")
        yield f"  {detail['valuation']}  {expr}"
    for procedure in detail.get("procedures", ()):
        if procedure["source"] != detail["entry"]:
            label = "valuation" if procedure["source"] == detail["valuation"] else "def"
            yield f"  {label} {procedure['name']}({', '.join(procedure['parameters'])})"
        for rule in procedure["sites"]:
            yield f"    {rule['source']}  {rule['expression'] or rule['kind']}"
    for label, component in detail.get("tables", {}).items():
        for line in lines(label, component["game"]):
            yield "  " + line
