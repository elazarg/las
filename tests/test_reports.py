from collections import Counter
from fractions import Fraction as F
from io import StringIO
from random import Random

from las import api, audit, efg, evaluation, interchange, runtime, values
from las.contracts import contract
from las.kernel import InvalidGame
from las.play import start
from .support import Case, EXAMPLES


class Reports(Case):
    def test_only_the_referee_can_see_a_report(self):
        def game(log):
            return self.game(f"""
                x = draw("bit", (0, 1))
                {log}
                y = choose(A, "guess", (0, 1), possible=(x, (0, 1)))
                return payoff(A=1 if x == y else 0, B=0)
            """)

        before = game("")
        after = game('report("truth", x)')
        contract(before).require(contract(after))
        self.assertEqual(audit.analyze(after).replies["A"].value, F(1, 2))
        self.assertEqual(start(after, "A", seed=7, verify=True).view, ())
        self.assertEqual(audit.check(after, timing=True).decisions, {"A": 1})
        self.assertEqual(runtime.begin(after).advance(0).advance().decisions,
                         runtime.begin(after).advance(1).advance().decisions)
        a, b = StringIO(), StringIO()
        efg.write(before, a)
        efg.write(after, b)
        self.assertEqual(a.getvalue(), b.getvalue())

    def test_sequences_preserve_types_order_and_absence(self):
        game = self.game("""
            branch = draw("branch", (1, 2, 3, 4))
            if branch == 1:
                report("x", False)
                report("x", True)
            if branch == 2:
                report("x", 0)
                report("x", 1)
            if branch == 3:
                report("x", None)
            report("other", branch)
            return payoff(A=0, B=0)
        """)
        result = evaluation.evaluate(game, report="x")
        self.assertEqual(len(result.law), 1)
        self.assertEqual(len(result.reports), 4)
        for seq in [(), (False, True), (0, 1), (None,)]:
            self.assertEqual(result.reports[seq], F(1, 4))
        self.assertIsNone(evaluation.evaluate(game).reports)
        self.assertEqual(evaluation.evaluate(game, report="never").reports, {(): 1})

    def test_marginal_laws_alone_can_lose_the_link_between_score_and_report(self):
        def measure(expr):
            game = self.game(f"""
                x = draw("bit", (0, 1))
                report("guess", {expr})
                return payoff(A=x, B=0)
            """)
            return evaluation.evaluate(game, report="guess")

        exact, reversed_guess = measure("x"), measure("1 - x")
        self.assertEqual(exact.law, reversed_guess.law)
        self.assertEqual(exact.reports, reversed_guess.reports)
        self.assertNotEqual(exact.joint, reversed_guess.joint)
        for result, expected in [(exact, 1), (reversed_guess, 0)]:
            correct = sum(p for (row, (guess,)), p in result.joint.items()
                          if row.utilities[0] == guess)
            self.assertEqual(correct, expected)

    def test_prefix_replay_and_clocks(self):
        game = self.game("""
            tick(2)
            report("score", record(x=1/2))
            tick(3)
            report("score", record(x=2))
            return payoff(A=0, B=0)
        """)
        data = interchange.sample(game, rng=Random(3))
        midway = interchange.replay(game, data, through=2)
        self.assertEqual(runtime.elapsed(midway.state), 2)
        self.assertEqual(runtime.reports(midway.state, "score"), (values.record(x=F(1, 2)),))
        result = interchange.replay(game, data)
        self.assertEqual(result.outcome.rounds, 0)
        self.assertEqual(runtime.elapsed(result.outcome), 5)
        self.assertFalse(result.outcome.rewards)
        self.assertEqual(runtime.reports(result.outcome, "score")[-1], values.record(x=2))
        data["events"][1]["value"] = 0
        with self.assertRaisesRegex(InvalidGame, "event 2"):
            interchange.replay(game, data)

    def test_independent_tables_retain_report_origin(self):
        table = self.load("""
            game read(A):
                report("x", 7)
                return payoff(A=1)
            joint = together(inner=read)
            test = together(left=joint, right=read)
        """)
        sample = interchange.sample(table.game)
        end = interchange.replay(table.game, sample)
        seen = runtime.reports(end.outcome, "x")
        self.assertEqual(seen, (values.record(table=("left", "inner"), value=7),
                                values.record(table=("right",), value=7)))
        self.assertEqual(end.utilities, (2,))
        self.assertEqual(evaluation.evaluate(table.game, report="x").reports, {seen: 1})

    def test_auction_revenue_and_efficiency(self):
        def revenue(result):
            prices = Counter()
            for row, p in result.law.items():
                prices[row.utilities[-1]] += p
            return prices

        m = api.load(EXAMPLES / "games/auction.las", parameters={"cap": 2})
        game = m["auction"].game
        uniform = evaluation.evaluate(game, report="loss")
        change = evaluation.deviate(game, m["truthful"], "A", m["bid_zero"], report="loss")
        self.assertEqual(uniform.expected[-1], F(5, 9))
        self.assertEqual(uniform.expected[-1], change.baseline.expected[-1])
        self.assertEqual(revenue(uniform), {0: F(5, 9), 1: F(3, 9), 2: F(1, 9)})
        self.assertEqual(revenue(uniform), revenue(change.baseline))
        self.assertEqual(uniform.reports, {(0,): F(2, 3), (1,): F(2, 9), (2,): F(1, 9)})
        for row, (loss,) in uniform.joint:
            views = dict(row.views)
            a, b = views["A"][0][-1], views["B"][0][-1]
            self.assertEqual(sum(row.utilities) + loss, max(a, b))
        self.assertEqual(change.baseline.reports, {(0,): 1})
        self.assertEqual(change.changed.reports, {(0,): F(8, 9), (1,): F(1, 9)})
        self.assertEqual(change.gain, F(-1, 9))

    def test_no_opaque_right_or_illegal_value_in_a_report(self):
        self.reject('report("", 0)', "nonempty")
        self.reject('report("leak", payoff(A=0, B=0))', "public data")
        self.reject('right = grant(request(A, "x", (1,)))\nreport("x", right)', "ordinary data")
