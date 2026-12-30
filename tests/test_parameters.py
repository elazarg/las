from fractions import Fraction as F

from las import api, audit, description, limits, runtime
from las.contracts import relink
from las.kernel import InvalidGame
from .support import Case, EXAMPLES

GAMES = EXAMPLES / "games"


class Parameters(Case):
    def test_one_file_can_supply_large_and_small_instances(self):
        file = GAMES / "auction.las"
        for cap in (0, 1, 2, 4):
            with self.subTest(cap=cap):
                m = api.load(file, parameters={"cap": cap})
                table = m["auction"]
                self.assertEqual(table.funds["Coin", "A"], cap)
                self.assertEqual(table.funds["Coin", "B"], cap)
                self.assertEqual(description.describe(table)["parameters"]["cap"]["value"], cap)
                report = audit.analyze(table.game, m["truthful"])
                self.assertEqual(report.histories, (cap + 1)**4)
                self.assertTrue(all(r.gain == 0 for r in report.replies.values()))
        with self.assertRaises(limits.Inconclusive):
            api.entry(file).analyze()
        self.assertEqual(api.load(file)["cap"], 10**12)

    def test_static_report_preserves_large_balances_and_parameter_values(self):
        table = api.entry(GAMES / "auction.las", parameters={"cap": 10**30})
        report = description.describe(table)
        exact = {"integer": str(10**30)}
        self.assertEqual(report["parameters"]["cap"]["value"], exact)
        self.assertEqual(report["funds"][0]["amount"], exact)
        self.assertIn(f"  Coin  A = {10**30}", list(description.lines("auction", report)))

    def test_same_parameter_in_strategy_and_rules(self):
        file = self.file("numbers", """
            param n = 2
            limit = n * 2
            game numbers(A):
                x = choose(A, "bid", upto(limit))
                return payoff(A=x)
            strategy last_bid(p, name, menu, view):
                return limit
        """)
        m = api.load(file, parameters={"n": 3})
        self.assertEqual(runtime.run(m["numbers"].game, m["last_bid"]).utilities, (6,))
        self.assertEqual(m["numbers"].analyze().histories, 7)
        self.assertEqual(api.entry(file).analyze().histories, 5)

    def test_named_parameters_in_an_import_graph_and_replacement(self):
        library = """
            param n = 17
            def count():
                return n
        """
        left, right = self.file("left", library), self.file("right", library)
        client = self.file("client", """
            from left import count
            param n = 2
            game client(A):
                return payoff(A=n + count())
        """)
        settings = {"n": 10, "left.n": 3}
        before, after = relink(client, left, right, parameters=settings)
        self.assertEqual(before.law, after.law)
        self.assertEqual(next(iter(before.law)).utilities, (13,))
        self.assertEqual(settings, {"n": 10, "left.n": 3})
        self.assertEqual(api.entry(client).analyze().replies["A"].baseline, 19)
        with self.assertRaisesRegex(InvalidGame, "unknown parameter"):
            api.entry(client, parameters={"right.n": 3})

    def test_parameter_syntax_and_kinds(self):
        file = self.file("test", '''
            param enabled = True
            param scale = 1 / 2
            param prize = "Take"
            param n = 100
            text = """abc
            param ignored = 42"""
            game test(A):
                return payoff(A=n * scale if enabled and prize == "Take" else 0)
        ''')
        settings = {"scale": F(1, 3), "n": 75}
        self.assertEqual(runtime.run(api.entry(file, parameters=settings).game).utilities, (25,))
        for k, value in [("ignored", 1), ("text", "new"), ("prize", 5), ("enabled", 0),
                         ("scale", 0.5), ("n", F(1, 2)), ("n", False), ("n", None)]:
            with self.subTest(name=k), self.assertRaisesRegex(InvalidGame, "parameter"):
                api.load(file, parameters={k: value})
        for code in ["param cap", "param x = y = 0", "param x = (1, 2)"]:
            with self.subTest(code=code), self.assertRaisesRegex(InvalidGame, "param"):
                api.load(self.file("invalid", code))

    def test_no_parameter_override_for_a_plain_constant(self):
        with self.assertRaisesRegex(InvalidGame, "unknown parameter"):
            api.load(GAMES / "auction.las", parameters={"amounts": 1})
        with self.assertRaisesRegex(InvalidGame, "winning margin"):
            api.entry(GAMES / "rally.las", parameters={"margin": 0}).game
        table = api.entry(GAMES / "rally.las", parameters={"margin": 1})
        self.assertEqual(table.analyze().histories, 4)
