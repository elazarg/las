from fractions import Fraction as F
from itertools import product

from las import api, audit
from las.contracts import contract
from las.kernel import InvalidGame
from .support import Case, EXAMPLES

GAMES = EXAMPLES / "games"


class Surface(Case):
    def test_economic_bounds_and_short_circuit(self):
        table = self.load("""
            cap = 3
            game test(A, B):
                fund("Coin", A=2 * cap, B=0)
                x = choose(A, "amount", upto(cap))
                assert 0 <= x <= cap
                if 0 < x <= cap / x:
                    pay("Coin", A, B, x)
                return net("Coin")
        """)
        self.assertEqual(table.funds["Coin", "A"], 6)
        self.assertEqual(audit.check(table.game, outcomes=True).outcomes, {(0, 0): 3, (-1, 1): 1})

    def test_control_and_observation(self):
        s = api.load(GAMES / "control.las")
        for name, gain in [("control", 0), ("discretion", F(1, 2))]:
            reply = s[name].analyze().replies["Player"]
            self.assertEqual(reply.baseline, F(1, 2))
            self.assertEqual(reply.gain, gain)

        s = api.load(GAMES / "odds.las")
        joint, hidden, posted = (s[name].game for name in ("odds", "hidden", "posted"))
        for game, gain in [(joint, 0), (hidden, 0), (posted, 26)]:
            report = audit.analyze(game)
            self.assertEqual(report.replies["Even"].baseline, 100)
            self.assertEqual(report.replies["Odd"].baseline, 100)
            self.assertEqual(report.replies["Odd"].gain, gain)
        self.assertEqual(audit.analyze(posted, s["react"]).replies["Odd"].baseline, 126)
        with self.assertRaisesRegex(InvalidGame, "no 'bit' in this view"):
            audit.analyze(joint, s["react"])

        def projection(game, p, q):
            def independent(role, name, menu, view):
                bias = p if role == "Even" else q
                return {0: 1 - bias, 1: bias}

            law = contract(game).distribution(independent)
            return {(tuple(h[-1][2] for _, h in row.views), row.utilities): m
                    for row, m in law.items()}

        for p, q in product((0, F(1, 3), F(1, 2), 1), repeat=2):
            self.assertEqual(projection(joint, p, q), projection(posted, p, q))
            self.assertEqual(projection(joint, p, q), projection(hidden, p, q))

    def test_both_spellings_have_identical_meaning(self):
        explicit = self.table("""
            x, y = simultaneous(choose(A, "bid", (0, 1)), choose(B, "bid", (0, 1)))
            pay("Chip", A, B, x + y)
            return net("Chip")
        """, funds='@fund("Chip", A=2, B=0)')
        surface = self.load("""
            game test(A, B):
                fund("Chip", A=2, B=0)
                simultaneous:
                    x = choose(A, "bid", (0, 1))
                    y = choose(B, "bid", (0, 1))
                pay("Chip", A, B, x + y)
                return net("Chip")
        """)
        contract(explicit.game).require(contract(surface.game))

    def test_form_and_block_in_library(self):
        self.file("pair", """
            def play(a, b):
                lockstep:
                    x = choose(a, "turn", (1, 2))
                    y = choose(b, "turn", (0, 1))
                return x, y

            form moves(
                    Left, Right):
                return play(Left, Right)
        """)
        game = self.load("""
            from pair import moves
            def score(pair):
                return payoff(Left=pair[0], Right=pair[1])
            test = value(moves, score)
        """).game
        self.assertEqual(audit.check(game).histories, 4)

    def test_strings_comments_and_original_lines(self):
        data = self.load('''
            # game ignored():
            game test(A):
                text = """station
            game omitted(X):
            simultaneous:
            order"""
                assert text == "station\\ngame omitted(X):\\nsimultaneous:\\norder"
                return payoff(A=0)
        ''')
        self.assertEqual(audit.check(data.game).histories, 1)
        with self.assertRaisesRegex(InvalidGame, "test.las:4: unbound name"):
            self.load('''game test(A, B):
    simultaneous:
        x = choose(A, "x", (0,1))
        y = choose(B, "y", upto(x))
    return payoff(A=x, B=y)''')

    def test_reject_ambiguous_headers_and_groups(self):
        for text, message in [
            ('game test(A, B=0):\n    return net("C")', 'plain parameters'),
            ('game test(A):\n    fund("C", A=1)', 'rules after'),
            ('strategy test(A):\n    return 1', 'strategy'),
            ('@game(A)\ngame test(A):\n    return payoff(A=1)', 'already declares'),
            ('game test(A):\n    with simultaneous:\n        x = 1', 'unsupported statement'),
            ('game test(A):\n    simultaneous:\n        x = choose(A, "x", (1,))', 'at least two'),
            ('game test(A):\n    lockstep:\n        x = 0\n        y = 1', 'must bind'),
        ]:
            with self.subTest(text=text), self.assertRaisesRegex(InvalidGame, message):
                self.load(text)
