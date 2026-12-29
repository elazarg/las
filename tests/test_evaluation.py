from fractions import Fraction as F

from las import api, audit, limits
from las.contracts import contract
from las.evaluation import deviate, evaluate
from las.kernel import InvalidGame, equally_likely
from .support import Case, EXAMPLES, LIB, OLD

GAMES = EXAMPLES / "games"


class Evaluation(Case):
    def test_profile_and_one_deviation(self):
        m = api.load(GAMES / "divide.las")
        result = deviate(m["divide"].game, m["bargain"], "Proposer", m["halve"])
        self.assertEqual(result.baseline.expected, (F(1, 4), F(1, 4)))
        self.assertEqual(result.changed.expected, (F(1, 2), F(1, 2)))
        self.assertEqual(result.gain, F(1, 4))
        self.assertEqual((result.baseline.histories, result.changed.histories), (2, 1))
        with self.assertRaises(limits.Inconclusive):
            audit.analyze(m["divide"].game, m["bargain"])

    def test_unbounded_game_with_a_terminating_profile(self):
        m = api.load(GAMES / "rally.las")
        game = m["rally"].game
        report = evaluate(game, m["straight"])
        self.assertEqual(report.histories, 1)
        self.assertEqual(report.expected, (-2, 2))
        row, = report.law
        self.assertEqual([n for n, reward in row.rewards], [1, 2])
        with self.assertRaises(limits.Inconclusive):
            evaluate(game)
        with self.assertRaises(limits.Inconclusive):
            evaluate(api.entry(GAMES / "auction.las").game)

    def test_finite_laws_match_the_full_contract(self):
        for path, name, profile in [
            (LIB / "market.las", "market", "trust"),
            (LIB / "auction.las", "upgrade", "truthful"),
            (LIB / "three_cards.las", "three_cards", "bluff"),
            (LIB / "two_bits.las", "two_bits", "heads"),
            (OLD / "fair.las", "fair", None),
        ]:
            m = api.load(path)
            p = m[profile] if profile else equally_likely
            game = m[name].game
            with self.subTest(game=name):
                actual = evaluate(game, p)
                self.assertEqual(actual.law, contract(game).distribution(p))
                if name == "two_bits":
                    self.assertIsNone(actual.expected)
                    with self.assertRaisesRegex(InvalidGame, "valuation"):
                        deviate(game, p, "Left", p)
                else:
                    full = audit.analyze(game, p)
                    self.assertEqual(actual.expected,
                                     tuple(full.replies[role].baseline for role in game.players))
                    for role, reply in full.replies.items():
                        result = deviate(game, p, role, reply.policy)
                        self.assertEqual(result.gain, reply.gain)

    def test_player_response_must_be_local_and_shared(self):
        game = self.game("""
            x = choose(A, "x", (0, 1))
            y = choose(B, "y", (0, 1))
            return payoff(A=x + y, B=y)
        """)
        calls = []

        def default(p, prompt, menu, view):
            calls.append((p, view))
            return {0: F(1, 2), 1: F(1, 2)}

        change = deviate(game, default, "A", lambda *_: {1: 1})
        self.assertEqual(calls, [("A", ()), ("B", ())])
        self.assertEqual(change.gain, F(1, 2))
        with self.assertRaisesRegex(InvalidGame, "choose a player"):
            deviate(game, default, "C", default)
        inconsistent = self.game("""
            n = draw("n", (1, 2))
            x = choose(A, "x", upto(n))
            return payoff(A=x, B=0)
        """)
        with self.assertRaisesRegex(InvalidGame, "different requests"):
            evaluate(inconsistent)

    def test_zero_weight_branch_can_be_reached_by_a_deviation(self):
        game = self.game("""
            x = choose(A, "x", (0, 1))
            if x == 1:
                y = choose(B, "y", (2, 3))
                return payoff(A=y, B=-y)
            return payoff(A=1, B=-1)
        """)
        def base(player, prompt, menu, view):
            return {0: 1, 1: 0} if player == "A" else {2: 1}

        with limits.search(histories=1):
            change = deviate(game, base, "A", lambda *_: {1: 1})
            self.assertEqual(change.gain, 1)
            self.assertEqual(change.changed.histories, 1)
            with self.assertRaises(limits.Inconclusive):
                audit.check(game)

    def test_empty_off_path_does_not_certify_sequential_rationality(self):
        m = api.load(GAMES / "entry.las")
        game = m["entry"].game
        report = audit.export(game).against(m["threat"], at="fight")
        self.assertEqual([r.gain for r in report.replies.values()], [0, 0])
        offer, = report.offers
        self.assertEqual(offer.probability, 0)
        self.assertIsNone(offer.values)
        self.assertEqual(deviate(game, m["threat"], "Entrant", m["enter"]).gain, -1)
