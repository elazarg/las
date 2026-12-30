from fractions import Fraction as F
from random import Random
from shutil import copyfile

from las import api, evaluation, runtime
from research.paper import figures
from .support import Case


class Paper(Case):
    def listing(self, name):
        figure = figures.FIGURES[name]()
        code = figure.split(r"\begin{lstlisting}[style=LAS]" + "\n", 1)[1].split(
            "\n" + r"\end{lstlisting}", 1)[0]
        self.assertEqual(code, figures.source(name))
        self.assertIn(r"\label{fig:las-" + name + "}", figure)
        self.assertNotIn("strategy ", code)
        return self.file(name, code), figure

    def test_standalone_bit_games(self):
        path, figure = self.listing("odds")
        for name, gain in [("odds", 0), ("hidden", 0), ("posted", 26)]:
            self.assertEqual(api.entry(path, name).analyze().replies["Odd"].gain, gain)
        self.assertIn("Posted & $2$ & $2$ & $100$ & $126$ & $26$", figure)

    def test_standalone_auction(self):
        path, figure = self.listing("auction")
        game = api.entry(path, parameters={"cap": 2}).game
        self.assertEqual(evaluation.evaluate(game, report="loss").reports[(1,)], F(2, 9))
        self.assertIn("Uniform & $5/9$ & $2/3$ & $2/9$ & $1/9$", figure)

    def test_standalone_stream(self):
        path, figure = self.listing("orchard")
        table = api.entry(path, "yield_per_year")

        def wait(player, prompt, menu, view):
            return {bool(view and view[-1][2]): 1}

        pos = runtime.run(table.game, wait, steps=20, rng=Random(1))
        self.assertEqual(pos.progress.values, (F(3, 2), F(3, 2)))
        self.assertIn("Wait & Wait & $0$, $3$, $0$, $3$ & $10/9$ & $3/2$", figure)

    def test_bridge_listings_with_their_sibling_modules(self):
        for name in ("cards.las", "table.las", "auction.las", "scoring.las"):
            copyfile(figures.BRIDGE / name, self.root / name)
        path, figure = self.listing("teams")
        m = api.load(path, parameters={"boards": 3})
        result = runtime.run(m["teams"].game, m["practice"], rng=Random(7))
        self.assertEqual(result.utilities[0], 5)
        self.assertIn("$3$ & $150$ & $-100$ & $6$", figure)
        path, figure = self.listing("lead")
        self.assertEqual(api.entry(path, "exposed").analyze().replies["East"].value, 2)
        self.assertIn("$13$ & Before & $13/2$ & $13$ & $13/2$", figure)
