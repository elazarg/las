"""Static information for designers and tools. No entry procedure is run."""

from .api import Product
from .values import require


def _procedures(roots):
    seen = set()

    def visit(fn):
        if id(fn) in seen:
            return
        seen.add(id(fn))
        yield {
            "name": fn.name, "source": fn.site, "parameters": fn.params,
            "pure": fn.pure,
            "uses": {name: called.site for name, called in fn.uses},
            "sites": [{"source": at, "kind": kind, "expression": text}
                      for at, kind, text in fn.sites],
        }
        for _, called in fn.uses:
            yield from visit(called)

    for root in roots:
        yield from visit(root)


def describe(table):
    """Return a JSON-compatible inventory. A listed site may be conditional."""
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
        return {"kind": "together", "players": sorted(players), "funds": funds,
                "tables": components}
    roots = [table.function]
    if table.valuation is not None:
        roots.append(table.valuation)
    return {
        "kind": "form" if table.form else "game",
        "players": table.function.params,
        "funds": [{"asset": asset, "owner": owner, "amount": n}
                  for (asset, owner), n in table.funds.items()],
        "entry": table.function.site,
        "valuation": table.valuation.site if table.valuation else None,
        "procedures": list(_procedures(roots)),
    }


def lines(name, detail):
    yield f"{detail['kind']} {name}({', '.join(detail['players'])})"
    for entry in detail["funds"]:
        yield f"  {entry['asset']}  {entry['owner']} = {entry['amount']}"
    for procedure in detail.get("procedures", ()):
        if procedure["source"] != detail["entry"]:
            label = "valuation" if procedure["source"] == detail["valuation"] else "def"
            yield f"  {label} {procedure['name']}({', '.join(procedure['parameters'])})"
        for rule in procedure["sites"]:
            yield f"    {rule['source']}  {rule['expression'] or rule['kind']}"
    for label, component in detail.get("tables", {}).items():
        for line in lines(label, component["game"]):
            yield "  " + line
