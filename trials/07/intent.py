"""Follow-up. Compare the exported rules to an explicit stop-on-take interpretation."""

from collections import Counter
from pathlib import Path

from las.kernel import explore
from las.source import entry


def paths(name):
    return explore(entry(Path("examples/las") / (name + ".las")).game)


def main():
    exported = paths("centipede")
    direct = paths("take")
    sale = paths("markdown_sale")
    assert Counter(u for _, u, _ in exported) == Counter({
        (0, 0): 1, (-40, 40): 1, (100, -100): 8, (-100, 100): 13})
    assert [(o.rounds, u) for o, u, _ in direct] == [
        (1, (10, -10)), (2, (-20, 20)), (3, (30, -30)), (4, (-40, 40)), (4, (0, 0))]
    assert [u for _, u, _ in sale] == [(0, 0, 3), (0, 1, 2), (2, 0, 1), (0, 0, 0)]
    for (o, _, _), owner in zip(sale, ("A", "B", "A", "Seller"), strict=True):
        assert o.balance("Lot", owner) == 1
    for name, cases in (("export", exported), ("take", direct), ("sale", sale)):
        print(name, len(cases), "histories. Rounds and net utilities",
              sorted({(o.rounds, u) for o, u, _ in cases}))


if __name__ == "__main__":
    main()
