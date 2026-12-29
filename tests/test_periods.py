from fractions import Fraction as F
from random import Random

from las import api, audit, interchange, runtime
from las.contracts import contract
from las.effects import Tick
from las.kernel import Reward
from las.play import start
from .support import Case, EXAMPLES


class Periods(Case):
    def test_same_form_different_time_preferences(self):
        m = api.load(EXAMPLES / "games/work.las")
        for job, pay, present, duration in [("Quick", 3, 1, 1), ("Slow", 6, F(3, 4), 2)]:
            def run(name):
                pos = runtime.begin(m[name].game).advance({"Worker": job})
                while isinstance(pos, runtime.Referee):
                    pos = pos.advance()
                return pos
            form, total, discounted = map(run, ("jobs", "work", "impatient"))
            self.assertEqual((form.outcome.result, form.utilities), (job, None))
            self.assertEqual(form.outcome, total.outcome)
            self.assertEqual(total.outcome, discounted.outcome)
            self.assertEqual(runtime.elapsed(form.outcome), duration)
            self.assertEqual(total.utilities, (pay,))
            self.assertEqual(discounted.utilities, (present,))
        self.assertEqual(m["work"].analyze().replies["Worker"].value, 6)
        self.assertEqual(m["impatient"].analyze().replies["Worker"].value, 1)

    def test_helper_calls_and_decisions_do_not_advance_game_time(self):
        game = self.game("""
            reward(A, "income", 1)
            choose(A, "ready", (True,))
            show(B, "signal", 1)
            draw("noise", (0,))
            later(A)
            return scores("income", discount=1 / 2)
        """, """
            def later(p):
                reward(p, "income", 2)
                tick(3)
                reward(p, "income", 4)
                reward(p, "points", 500)
        """)
        result = runtime.run(game)
        self.assertEqual((result.outcome.rounds, runtime.elapsed(result.outcome)), (1, 3))
        self.assertEqual(result.utilities, (F(7, 2), 0))
        self.assertEqual(start(game, "B").view, (("show", "signal", 1),))
        entry, = contract(game).law
        self.assertEqual(entry.timeline[:3], ((0, Reward("A", "income", 1)),
                                            (1, Reward("A", "income", 2)), (1, Tick(3))))

    def test_early_and_late_credit_are_distinct_even_when_undiscounted(self):
        def score(actions):
            return self.game(actions + '\nreturn scores("p")')
        now = score('reward(A, "p", 1)\ntick()')
        later = score('tick()\nreward(A, "p", 1)')
        self.assertEqual(runtime.run(now).utilities, runtime.run(later).utilities)
        self.assertIn("game time", contract(now).difference(contract(later)))

    def test_independent_table_clocks_and_exact_replay(self):
        table = self.load("""
            game fast(A):
                tick()
                reward(A, "s", 8)
                return scores("s", discount=1/2)
            game slow(A):
                tick(3)
                reward(A, "s", 8)
                return scores("s", discount=1/2)
            test = together(left=fast, right=slow)
        """)
        game = table.game
        record = interchange.sample(game, rng=Random(7))
        result = interchange.replay(game, record)
        self.assertEqual(result.utilities, (5,))
        self.assertEqual(runtime.elapsed(result.outcome, ("left",)), 1)
        self.assertEqual(runtime.elapsed(result.outcome, ("right",)), 3)
        self.assertEqual(table.analyze().replies["A"].value, 5)
        self.assertEqual(audit.analyze(game).replies["A"].value, 5)

    def test_bad_amounts(self):
        self.reject('tick(0)', 'positive')
        self.reject('tick(1 / 3)', 'integer')
        self.reject('return scores("pay", discount=True)', 'exact number')
        self.reject('return scores("pay", discount=3/2)', 'discount')
        self.reject('return scores("pay", duration=1)', 'unknown named')
