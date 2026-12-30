from fractions import Fraction as F
from random import Random

from las import api, audit, description, evaluation, interchange, limits, runtime, spaces
from las.kernel import InvalidGame
from research.contracts.orchard import extract
from .support import Case, EXAMPLES

ORCHARD = EXAMPLES / "games/orchard.las"


class ContinuingPlay(Case):
    def test_stream_declaration_and_yearly_table(self):
        m = api.load(ORCHARD)
        self.assertEqual(description.describe(m["orchard"])["objective"],
                         {"stream": "fruit", "kind": "sum", "discount": {"rational": "1/3"}})
        self.assertEqual(description.describe(m["yield_per_year"])["objective"],
                         {"stream": "fruit", "kind": "lower_average"})
        self.assertIsNone(runtime.begin(m["seasons"].game).progress)
        table = extract(m, "seasons")
        self.assertEqual(table, extract(m, "orchard"))
        self.assertEqual(table, extract(m, "yield_per_year"))
        self.assertEqual(table[True, True, False], (6, 0, False))
        self.assertEqual(table[False, True, True], (1, 1, False))
        self.assertEqual(table[True, False, False], (0, 0, True))
        with limits.search(steps=20):
            with self.assertRaises(limits.Inconclusive):
                evaluation.evaluate(m["orchard"].game, m["every_year"])
            with self.assertRaises(limits.Inconclusive):
                audit.check(m["yield_per_year"].game)

    def test_both_objectives_against_independent_reward_sequences(self):
        for discount in (0, F(1, 3), F(1, 2), F(4, 5), 1):
            m = api.load(ORCHARD, parameters={"patience": discount})
            pick, wait = m["every_year"], m["wait_for_six"]
            game = m["orchard"].game
            switch = api.profile(game, {"North": pick}, default=wait)
            for policy, stream in [(pick, [(1, 1)]), (wait, [(0, 0), (3, 3)]), (switch, [(2, 0)])]:
                discounted = runtime.begin(game)
                mean = runtime.begin(m["yield_per_year"].game)
                self.assertEqual(discounted.progress.values, (0, 0))
                self.assertIsNone(mean.progress.values)
                for year in range(1, 15):
                    for _ in range(5):
                        discounted = discounted.sample(Random(1), policy)
                        mean = mean.sample(Random(1), policy)
                    self.assertEqual(discounted.state, mean.state)
                    self.assertEqual(mean.progress.periods, year)
                    self.assertEqual(discounted.progress.periods, year)
                    for i in range(2):
                        pay = [stream[t % len(stream)][i] for t in range(year)]
                        self.assertEqual(mean.progress.values[i], F(sum(pay), year))
                        self.assertEqual(discounted.progress.values[i],
                                         sum(x * discount ** t for t, x in enumerate(pay)))

    def test_partial_periods_replay_and_no_terminal_score_at_cutoff(self):
        m = api.load(ORCHARD)
        game = m["yield_per_year"].game
        p = m["every_year"]
        for steps, expected in [(0, None), (3, None), (5, (1, 1)), (8, (1, 1)), (10, (1, 1))]:
            trace = interchange.sample(game, p, steps=steps)
            self.assertFalse(trace["finished"])
            self.assertNotIn("utilities", trace)
            self.assertEqual(trace["progress"]["periods"], steps // 5)
            position = interchange.replay(game, trace, p)
            self.assertEqual(position.progress.values, expected)
            self.assertIsInstance(position, runtime.Referee)
        trace["progress"]["values"]["North"] = 4
        with self.assertRaisesRegex(InvalidGame, "recorded result"):
            interchange.replay(game, trace)

    def test_ending_forms_and_their_valuations(self):
        m = api.load(self.file("test", """
            form flow(A, B):
                x = choose(A, "units", (1, 2))
                reward(A, "goods", x)
                reward(B, "other", 100)
                tick(3)
                reward(B, "goods", 1/2)
                reward(A, "goods", -1/3)
                tick()
                return x
            test = value(flow, average("goods"))
            soon = value(flow, scores("goods", discount=1/2))
            total = value(flow, scores("goods"))
        """))
        answers = {"test": (F(5, 12), F(1, 8)), "soon": (F(47, 24), F(1, 16)),
                   "total": (F(5, 3), F(1, 2))}
        for label, want in answers.items():
            game = m[label].game
            prefix = runtime.begin(game).advance({"A": 2})
            while isinstance(prefix, runtime.Referee):
                result = prefix.advance()
                if isinstance(result, runtime.Result):
                    self.assertEqual(result.utilities, want)
                    self.assertEqual(result.outcome.result, 2)
                prefix = result
            self.assertEqual(audit.analyze(game).replies["A"].value, want[0])

    def test_an_average_requires_a_period_and_no_pending_reward_at_return(self):
        self.reject('return average("x")', "at least one period")
        self.reject('tick()\nreward(A, "x", 1)\nreturn average("x")', "close the final")
        self.assertEqual(runtime.run(self.game('tick()\nreturn average("x")')).utilities, (0, 0))
        with self.assertRaisesRegex(InvalidGame, "discount"):
            self.load("""
                form f(A):
                    return 1
                test = value(f, scores("p", discount=3/2))
            """)


class Profiles(Case):
    def test_mix_named_and_uniform_policies_without_listing_a_trillion_bids(self):
        m = api.load(EXAMPLES / "games/auction.las")
        game = m["auction"].game
        position = runtime.begin(game).advance(5).advance().advance(8).advance()
        a, b = position.decisions
        policies = {"A": m["truthful"]}
        strategy = api.profile(game, policies)
        policies.clear()
        self.assertEqual(a.distribution(strategy), ((5, 1),))
        self.assertIsInstance(b.distribution(strategy), spaces.IndexedLaw)
        self.assertEqual(b.distribution(strategy).size, 10**12 + 1)
        with self.assertRaisesRegex(InvalidGame, "player"):
            api.profile(game, {"unknown": m["truthful"]})

    def test_no_uniform_policy_on_open_space(self):
        m = api.load(EXAMPLES / "games/divide.las")
        game = m["divide"].game
        with self.assertRaises(spaces.NoSampler):
            runtime.run(game, api.profile(game, {"Responder": m["bargain"]}))
