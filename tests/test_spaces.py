from fractions import Fraction as F
from random import Random

from las import api, audit, limits, runtime, spaces
from las.kernel import InvalidGame
from las.play import Finished, start
from las.protocols import QUIT, Submission
from .support import Case, EXAMPLES

CAP = 10 ** 30


class Intervals(Case):
    def test_auction(self):
        m = api.load(EXAMPLES / "games/auction.las")
        game = m["auction"].game
        root = runtime.begin(game)
        hi = 10 ** 12
        self.assertEqual(spaces.size(root.event.law), hi + 1)
        self.assertEqual(root.event.law[-1], (hi, F(1, hi + 1)))
        for v in [-1, hi + 1, False, True, 0.0, F(1, 2)]:
            with self.assertRaises(InvalidGame):
                root.advance(v)
        bid = root.advance(hi).advance().advance(42).advance()
        self.assertEqual([d.view for d in bid.decisions],
                         [(("show", "value", hi),), (("show", "value", 42),)])
        for v in [True, 0.0, F(3, 2), hi + 1, "12"]:
            with self.assertRaises(InvalidGame):
                bid.advance({"A": v, "B": 42})
        result = bid.advance({"A": F(hi), "B": 42}).advance().advance().advance()
        self.assertEqual(result.utilities, (hi - 42, 0, 42))
        self.assertEqual(result.outcome.balance("Coin", "Seller"), 42)
        self.assertEqual(result.outcome.balance("Lot", "A"), 1)
        self.assertEqual(runtime.run(game, m["truthful"], rng=Random(7)),
                         runtime.run(game, m["truthful"], rng=Random(7)))
        with self.assertRaises(limits.Inconclusive):
            audit.check(game)

    def test_exact_strategies_and_intervals_larger_than_machine_int(self):
        m = api.load(self.file("huge", f"""
            cap = {CAP}
            game huge(A):
                xs = integers(-cap, cap)
                assert len(xs) == 2 * cap + 1 and 0 in xs and False not in xs
                assert min(xs) == -cap and max(xs) == cap and sum(xs) == 0
                assert sum(upto(cap)) == cap * (cap + 1) / 2
                x = choose(A, "amount", xs)
                return payoff(A=x)
            strategy spread(p, name, menu, view):
                return mix(menu)
            strategy positive(p, name, menu, view):
                return mix(upto(cap))
            strategy ends(p, name, menu, view):
                return mix((-cap, cap), (1, 2))
            strategy bad(p, name, menu, view):
                return mix(upto(cap + 1))
        """))
        game = m["huge"].game
        self.assertEqual(runtime.run(game, rng=Random(0)),
                         runtime.run(game, m["spread"], rng=Random(0)))
        self.assertGreaterEqual(runtime.run(game, m["positive"]).utilities[0], 0)
        self.assertIn(runtime.run(game, m["ends"]).utilities[0], (-CAP, CAP))
        with self.assertRaisesRegex(InvalidGame, "illegal action"):
            runtime.run(game, m["bad"])
        with self.assertRaisesRegex(InvalidGame, "invalid strategy"):
            runtime.run(game, lambda *args: {True: F(1)})
        turn = start(game, "A")
        self.assertIsInstance(turn.submit(-CAP), Finished)
        with self.assertRaisesRegex(InvalidGame, "already answered"):
            turn.submit(CAP)
        with self.assertRaises(limits.Inconclusive):
            audit.analyze(game)

    def test_interval_loop_needs_only_its_next_item(self):
        game = self.game(f"""
            for i in range({CAP}):
                if i == 3:
                    return payoff(A=i, B=0)
            return payoff(A=0, B=1)
        """)
        self.assertEqual(runtime.run(game).utilities, (3, 0))

    def test_large_option_and_commitment(self):
        game = self.game(f"""
            pending = commit((request(A, "amount", upto({CAP})),), (A, B))
            opened = open_in(pending, (A,))
            a = opened[A]
            return payoff(A=0 if a == None else a, B=0)
        """)
        turn = start(game, "A")
        self.assertEqual(spaces.size(turn.menu), CAP + 2)
        self.assertEqual((turn.menu[1], turn.menu[-1]), (Submission(1), QUIT))
        for x in (1, Submission(-1), Submission(False)):
            with self.assertRaises(InvalidGame):
                turn.submit(x)
        follow = turn.submit(Submission(CAP))
        self.assertEqual(follow.menu, (Submission(CAP), QUIT))
        self.assertIsInstance(follow.submit(Submission(CAP)), Finished)
        self.assertEqual(start(game, "A").submit(QUIT).menu, (QUIT,))
        optional = self.game(f"""
            move = choose(A, "amount", options(upto({CAP})))
            return payoff(A=0, B=0)
        """)
        self.assertIsInstance(start(optional, "A").submit(QUIT), Finished)

    def test_joined_menu_checked_before_cartesian_expansion(self):
        game = self.game(f"""
            x, y = collect(request(A, "x", upto({CAP})), request(B, "y", upto({CAP})))
            return payoff(A=x, B=y)
        """)
        self.assertEqual(runtime.begin(game).advance({"A": 3, "B": 5}).utilities, (3, 5))
        with self.assertRaises(limits.Inconclusive):
            audit.check(game, max_histories=2)


class SharedTables(Case):
    def test_joint_action_preserves_fields(self):
        table = self.load(f"""
            game part(A):
                n = choose(A, "offer", upto({CAP}))
                reward(A, "score", n / 2)
                return scores("score")
            test = together(z=part, a=part)
        """)
        position = runtime.begin(table.game)
        d, = position.decisions
        self.assertEqual(spaces.size(d.menu), (CAP + 1)**2)
        self.assertEqual(d.menu[CAP + 2], (("a", "offer", 1), ("z", "offer", 1)))
        for x in [d.menu[0][::-1], (("a", "offer", True), ("z", "offer", 0)), ()]:
            with self.assertRaises(InvalidGame):
                position.advance({"A": x})
        child = position.advance({"A": (("a", "offer", 3), ("z", "offer", 3))})
        self.assertEqual(child.advance().advance().utilities, (3,))
        self.assertIsInstance(runtime.run(table.game), runtime.Result)
        self.assertIsInstance(start(table.game, "A").submit(d.menu[-1]), Finished)
        with self.assertRaises(limits.Inconclusive):
            table.analyze()

    def test_factored_attaining_policy_without_global_actions(self):
        parts = ", ".join(f"t{i}=part" for i in range(65))
        table = self.load(f"""
            game part(A, B):
                x = choose(A, "serve", (0, 1), to=B)
                y = choose(B, "receive", (0, 1))
                return payoff(A=x, B=1 if y == x else 0)
            test = together({parts})
        """)
        with limits.search(histories=4):
            report = table.analyze()
        self.assertEqual(report.histories, 4 ** 65)
        for i, p in enumerate(("A", "B")):
            reply = report.replies[p]
            self.assertEqual((reply.baseline, reply.value), (F(65, 2), 65))
            result = runtime.run(table.game, reply.policy, rng=Random(9))
            self.assertEqual(result.utilities[i], 65)
