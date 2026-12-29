from collections import Counter

from las import api, audit
from las.kernel import InvalidGame, equally_likely, explore
from las.limits import Inconclusive
from las.public import analyze_uniform, summarize, uniform_scores
from .support import Case


class PublicGames(Case):
    def both(self, body):
        game = self.game(body)
        self.assertIsInstance(game, api.ChoiceGame)
        # A terminal callback requires all prefixes and disables state sharing.
        full = audit.check(game, terminal=lambda *_: None, outcomes=True, timing=True)
        self.assertEqual(summarize(game, 256, True), full)
        self.assertEqual(audit.check(game, outcomes=True), full)
        scores = Counter()
        for _, outcome, mass in explore(game, equally_likely):
            scores[outcome] += mass
        self.assertEqual(uniform_scores(game), scores)
        reference = audit.export(game).against()
        fast = analyze_uniform(game)
        self.assertEqual(fast.histories, full.histories)
        for i, p in enumerate(game.players):
            old, new = reference.replies[p], fast.replies[p]
            self.assertEqual((old.baseline, old.value), (new.baseline, new.value))
            realized = sum(payoff[i] * mass for _, payoff, mass in explore(game, new.policy))
            self.assertEqual(realized, new.value)
        return full

    def test_positions_can_repeat_with_different_histories(self):
        summary = self.both("""
            total = 0
            for i in range(8):
                x = choose(A if i % 2 == 0 else B, "bit", (0, 1), to=(A, B))
                total = total + x
            return payoff(A=total, B=-total)
        """)
        self.assertEqual(summary.histories, 256)
        self.assertEqual(summary.decisions, {"A": 85, "B": 170})
        self.assertEqual(summary.outcomes[4, -4], 70)

    def test_old_binding_can_change_next_request(self):
        summary = self.both("""
            x = 3
            for i in range(3):
                x = choose(A, "amount", upto(x), to=B)
            return payoff(A=x, B=0)
        """)
        self.assertEqual(summary.histories, 20)
        self.assertEqual(summary.outcomes[3, 0], 1)

    def test_early_returns_and_optional_rounds(self):
        self.both("""
            for i in range(3):
                move = choose(A, "offer", ("Stop", "Pass", "Try"), to=B)
                if move == "Stop":
                    return payoff(A=i, B=0)
                if move == "Try":
                    choose(B, "try", (False, True), to=A)
            return payoff(A=-1, B=1)
        """)

    def test_late_private_delivery_disables_sharing(self):
        body = """
            visible = choose(A, "public", (True, False), to=B)
            number = choose(A, "number", (0, 1), to=B if visible else A)
            x = choose(B, "bid", (0, 1), to=A)
            return payoff(A=x, B=number)
        """
        game = self.game(body)
        self.assertIsNone(summarize(game, 256, False))
        self.assertIsNone(analyze_uniform(game))
        self.assertEqual(audit.check(game).decisions["B"], 3)
        self.reject(body.replace('"bid", (0, 1)', '"bid", upto(number)'), "different next events")
        self.reject(body.replace('if visible else A', 'if visible else "C"'), "player scope")

    def test_history_dependent_opponent_is_not_uniform(self):
        game = self.game("""
            old = choose(A, "initial", (0, 1), to=B)
            old = 0
            final = choose(B, "remember", (0, 1), to=A)
            return payoff(A=final, B=0)
        """)
        def copy(p, prompt, menu, view):
            return {view[0][2] if p == "B" else 0: 1}

        self.assertEqual(audit.analyze(game).replies["A"].gain, 0)
        self.assertEqual(audit.analyze(game, copy).replies["A"].gain, 1)

    def test_failures_fall_back_to_detailed_witnesses(self):
        body = """
            x = 0
            for i in range(2):
                x = choose(A, "bit", (0, 1), to=B)
            return payoff(A=x, B=0)
        """
        game = self.game(body)
        self.assertEqual(audit.check(game, max_steps=4).histories, 4)
        with self.assertRaisesRegex(Inconclusive, "step limit"):
            audit.check(game, max_steps=3)
        with self.assertRaisesRegex(InvalidGame, "nonnegative"):
            audit.check(game, max_steps=-1)
        self.reject(body.replace("return payoff", "assert x == 0\n            return payoff"),
                    r"(?s)assertion failed.*A.bit=0, A.bit=1")

    def test_no_sharing_for_draws_claims_or_transfers(self):
        for body in ['draw("n", (0, 1), to=A)',
                     'choose(A, "x", (0, 1), to=B, possible=(1, (1, 2)))',
                     'pay("C", A, B, 1)']:
            table = self.table(body + '\nreturn payoff(A=0, B=0)')
            self.assertNotIsInstance(table.game, api.ChoiceGame)
