from fractions import Fraction as F
from itertools import product
from random import Random

from las import api, audit, limits, runtime, spaces
from las.kernel import InvalidGame
from las.play import start
from las.protocols import QUIT, Submission
from .support import Case, EXAMPLES

GAMES = EXAMPLES / "games"


class OpenMoves(Case):
    def test_offer_is_a_rational_not_a_price_grid(self):
        m = api.load(GAMES / "divide.las")
        game = m["divide"].game
        root = runtime.begin(game)
        proposal, = root.decisions
        self.assertIsNone(proposal.size)
        self.assertIsNone(start(game, "Proposer").size)
        for x in (0, 1, F(1, 3), F(1, 10**50 + 17)):
            self.assertTrue(proposal.accepts(x))
            reply = root.advance({"Proposer": x}).advance()
            self.assertEqual(reply.decisions[0].view, (("show", "offer", x),))
            self.assertEqual(reply.advance({"Responder": True}).utilities, (1 - x, x))
        turn = start(game, "Proposer", opponents=m["bargain"])
        for x in (True, 0.5, -1, F(1001, 1000), None, (1,)):
            self.assertFalse(proposal.accepts(x))
            with self.assertRaises(spaces.IllegalAction):
                turn.submit(x)
        self.assertEqual(turn.submit(F(2, 7)).view, (("answer", "offer", F(2, 7)),))
        with self.assertRaisesRegex(spaces.NoSampler, "Proposer.offer"):
            runtime.run(game)
        with self.assertRaisesRegex(limits.Inconclusive, "no finite listing"):
            audit.analyze(game, m["bargain"])
        self.assertIn(runtime.run(game, m["bargain"]).utilities, [(0, 0), (F(1, 2), F(1, 2))])

    def test_scalar_spaces(self):
        for label, allowed, denied in [
            ("integers()", (-1, 0, 10**80), (False, None, "3", 0.5, F(1, 2))),
            ("integers(1)", (1, 2), (True, 0, -1, F(3, 2))),
            ("rationals()", (-3, F(1, 3)), (False, 1.5, "3")),
            ("rationals(-1 / 2)", (-F(1, 2), 42), (-F(2, 3),)),
            ("strings()", ("", "hi", "🐝"), (False, 0, ())),
        ]:
            game = self.game(f'x = choose(A, "x", {label})\nreturn payoff(A=0, B=0)')
            req, = runtime.begin(game).decisions
            with self.subTest(label=label):
                self.assertIsNone(req.size)
                self.assertTrue(all(req.accepts(x) for x in allowed))
                self.assertFalse(any(req.accepts(x) for x in denied))
        self.reject('x = choose(A, "x", rationals(2, 1))', 'empty rational')
        self.reject('x = draw("x", rationals())', 'probability law')

    def test_checkable_predicate_and_legal_support(self):
        m = api.load(GAMES / "districts.las")
        root = runtime.begin(m["districts"].game)
        decision, _ = root.decisions
        self.assertTrue(decision.accepts((33, 34, 33)))
        for x in [(33, 33, 33), (0, 0), (101, -1, 0), (True, 0, 99)]:
            self.assertFalse(decision.accepts(x))
        self.assertEqual(root.advance({"Red": (100, 0, 0), "Blue": (1, 2, 97)}).advance().utilities,
                         (1, 2))
        with self.assertRaises(spaces.NoSampler):
            root.sample(Random())
        with self.assertRaises(limits.Inconclusive):
            audit.check(root.game)
        self.assertEqual(runtime.run(root.game, m["concentrate"]).utilities, (F(3, 2), F(3, 2)))

    def test_private_arguments_cannot_be_implicitly_captured(self):
        predicate = 'def affordable(x, limit):\n    return x < limit'
        for rule, reason in [('where(integers(), affordable)', "first argument"),
                             ('where(integers(), missing)', "pure legality"),
                             ('where(integers(), 0)', "predicate")]:
            with self.assertRaisesRegex(InvalidGame, reason):
                self.table(f'x = choose(A, "x", {rule})', predicate)
        with self.assertRaisesRegex(InvalidGame, "pure legality"):
            self.table('x = choose(A, "x", where(integers(), bad))',
                       'def bad(x):\n    return draw("coin", (True,False))')
        game = self.game('x = choose(A, "x", where(integers(), bad))',
                         'def bad(x):\n    return 1')
        with self.assertRaisesRegex(InvalidGame, "expected a Boolean"):
            runtime.begin(game).decisions[0].accepts(10)

    def test_predicate_visible_to_strategy_and_rechecked_for_illegal_moves(self):
        m = api.load(self.file("test", """
            def even(x):
                return x % 2 == 0
            numbers = where(integers(), even)
            game test(P):
                x = choose(P, "x", numbers)
                return payoff(P=x)
            strategy good(p, label, menu, view):
                assert 1 not in menu and 2 in menu
                return 2
            strategy bad(p, label, menu, view):
                return mix((2, 3))
        """))
        game = m["test"].game
        self.assertEqual(runtime.run(game, m["good"]).utilities, (2,))
        with self.assertRaisesRegex(InvalidGame, "illegal action"):
            runtime.run(game, m["bad"])

    def test_legal_refusals_and_staged_openings(self):
        game = self.game("""
            t = commit((request(A, "offer", rationals(0, 1)),), (A, B))
            r = open_in(t, (A,))
            return payoff(A=0, B=0)
        """)
        turn = start(game, "A")
        self.assertTrue(turn.accepts(QUIT))
        self.assertFalse(turn.accepts(Submission(-1)))
        offer = Submission(F(1, 3))
        self.assertEqual(turn.submit(offer).menu, (offer, QUIT))
        table = self.load("""
            game local(A):
                x = choose(A, "x", options(integers()))
                return payoff(A=0)
            test = together(a=local, b=local)
        """)
        decision, = runtime.begin(table.game).decisions
        self.assertIsNone(decision.size)
        self.assertTrue(decision.accepts((("a", "x", QUIT), ("b", "x", Submission(37)))))
        self.assertFalse(decision.accepts((("a", "x", QUIT), ("b", "x", Submission(True)))))

    def test_finite_vectors_can_still_be_analyzed(self):
        game = self.game("""
            x = choose(A, "signal", vector(3, (0, 1)))
            return payoff(A=sum(x), B=0)
        """)
        req, = runtime.begin(game).decisions
        self.assertEqual(req.size, 8)
        self.assertEqual(list(req.menu), list(product((0, 1), repeat=3)))
        self.assertFalse(req.accepts((False, 1, 1)))
        optimum = audit.analyze(game).replies["A"]
        self.assertEqual((optimum.baseline, optimum.gain), (F(3, 2), F(3, 2)))
        self.assertEqual(runtime.run(game, optimum.policy).utilities, (3, 0))
        vector = self.game("""
            x = draw("signal", vector(100, (0, 1)))
            return payoff(A=sum(x), B=0)
        """)
        self.assertEqual(spaces.size(runtime.begin(vector).event.law), 2**100)
        self.assertIn(runtime.run(vector).utilities[0], range(101))
        with self.assertRaises(limits.Inconclusive):
            audit.check(vector)

    def test_menu_representation_cannot_disclose_a_hidden_bit(self):
        self.reject("""
            bit = draw("bit", (True, False))
            choices = vector(1, (0, 1)) if bit else ((0,), (1,))
            x = choose(A, "guess", choices)
            return payoff(A=x[0], B=0)
        """, "different next events")

    def test_integer_mixture_with_huge_support_in_an_open_domain(self):
        path = self.file("test", """
            game test(P):
                x = choose(P, "bid", integers(0))
                return payoff(P=x)
            strategy random_bid(p, label, menu, view):
                return mix(upto(1000000000000))
        """)
        m = api.load(path)
        self.assertGreaterEqual(runtime.run(m["test"].game, m["random_bid"]).utilities[0], 0)
