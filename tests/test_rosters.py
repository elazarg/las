from fractions import Fraction as F
from random import Random

from las import api, audit, description, evaluation, interchange, limits, runtime
from las.contracts import contract
from las.kernel import InvalidGame
from .support import Case, EXAMPLES

COMMONS = EXAMPLES / "games/commons.las"


class Rosters(Case):
    def test_collective_action_and_individual_deviation(self):
        for n in range(1, 7):
            for factor in (2, 3):
                m = api.load(COMMONS, parameters={"size": n, "multiplier": factor})
                game = m["commons"].game
                report = audit.analyze(game, m["contribute"])
                self.assertEqual(report.histories, 2 ** n)
                self.assertEqual(game.players, tuple(f"P{i+1}" for i in range(n)))
                for p in game.players:
                    self.assertEqual(report.replies[p].baseline, factor - 1)
                    self.assertEqual(report.replies[p].gain, max(0, 1 - F(factor, n)))
                switch = evaluation.deviate(game, m["contribute"], "P1", m["keep"])
                self.assertEqual(switch.gain, 1 - F(factor, n))

    def test_no_joint_action_listing_to_play_or_evaluate_a_policy(self):
        m = api.load(COMMONS, parameters={"size": 200})
        game = m["commons"].game
        with self.assertRaises(limits.Inconclusive):
            audit.analyze(game)
        with limits.search(histories=1):
            result = evaluation.deviate(game, m["contribute"], "P199", m["keep"])
        self.assertEqual(result.gain, F(99, 100))
        self.assertEqual(result.changed.histories, 1)
        log = interchange.sample(game, rng=Random(7))
        end = interchange.replay(game, log)
        self.assertEqual(end.outcome.rounds, 1)
        self.assertEqual(len(end.utilities), 200)

    def test_equivalent_to_the_same_roles_named_individually(self):
        group = self.load("""
            jury = ("Carol", "Bo")
            game test(Chair, *jury):
                fund("Coin", jury, (2, 1), Chair=0)
                votes = collect([request(p, "vote", (0, 1)) for p in jury])
                for i in range(2):
                    pay("Coin", jury[i], Chair, votes[i])
                return payoff(jury, votes, Chair=sum(votes))
        """)
        written = self.load("""
            game test(Chair, Carol, Bo):
                fund("Coin", Carol=2, Bo=1, Chair=0)
                simultaneous:
                    x = choose(Carol, "vote", (0, 1))
                    y = choose(Bo, "vote", (0, 1))
                pay("Coin", Carol, Chair, x)
                pay("Coin", Bo, Chair, y)
                return payoff(Chair=x+y, Carol=x, Bo=y)
        """)
        self.assertEqual(group.players, ("Chair", "Carol", "Bo"))
        self.assertEqual(description.describe(group)["players"], written.players)
        self.assertEqual(group.funds, written.funds)
        contract(group.game).require(contract(written.game))
        end = runtime.begin(group.game).advance({"Carol": 1, "Bo": 0}).advance().advance()
        self.assertEqual(end.utilities, (1, 1, 0))

    def test_roster_survives_valuation_public_optimization_and_composition(self):
        m = api.load(self.file("club", """
            members = roles("V", 3)
            form ballots(*members):
                fund("Coin", members, 2)
                a = choose(members[0], "vote", (0, 1), to=members)
                return a
            def common(x):
                return payoff(members, x)
            club = value(ballots, common)
            pair = together(left=club, right=club(V1="Other"))
        """))
        players = ("V1", "V2", "V3")
        table = m["club"]
        self.assertEqual(table.game.players, players)
        self.assertEqual(table.funds, {("Coin", p): 2 for p in players})
        self.assertEqual(audit.check(table.game, outcomes=True).outcomes,
                         {(0, 0, 0): 1, (1, 1, 1): 1})
        self.assertEqual(audit.analyze(table.game).replies["V1"].gain, F(1, 2))
        product = m["pair"]
        self.assertEqual(description.describe(product)["players"], ["Other", *players])
        self.assertEqual(product.analyze().histories, 4)
        self.assertEqual(audit.check(product.game).histories, 4)

    def test_generated_names_never_shadow_a_constant(self):
        m = self.load("""
            P1 = 10
            members = roles("P", 2)
            game test(*members):
                return payoff(members, P1)
        """)
        self.assertEqual(runtime.run(m.game).utilities, (10, 10))

    def test_invalid_role_or_amount_declarations(self):
        for code, message in [
            ("game test(*missing):", "named roster"),
            ("g = (1,)\ngame test(*g):", "tuple of role names"),
            ("g = ()\ngame test(*g):", "at least one role"),
            ('g = ("A", "A")\ngame test(*g):', "duplicate role"),
            ('g = ("A",)\ngame test(A, *g):', "duplicate role"),
            ('g = ("A",)\ngame test(g, *g):', "shadow"),
            ('g = roles("P", -1)\ngame test(*g):', "nonnegative"),
            ('g = ("A",)\ngame test(*g):\n    fund("X", g, 2, A=3)', "repeated funding"),
            ('g = ("A",)\ngame test(*g):\n    fund("X", g, (1,2))', "one amount per owner"),
            ('g = ("A",)\ngame test(*g):\n    fund("X", g, (1/2,))', "expected an integer"),
            ('g = ("A",)\ngame test(*g):\n    return payoff(g, 1, A=2)', "duplicate payoff"),
            ('g = ("A",)\ngame test(*g):\n    return payoff(g, ())', "one amount per owner"),
            ('g = ("A",)\ngame test(*g):\n    return payoff(g, ("x",))', "exact number"),
        ]:
            with self.subTest(code=code), self.assertRaisesRegex(InvalidGame, message):
                runtime.run(self.load(code + '\n    return payoff(A=0)').game)
