from fractions import Fraction as F
from io import StringIO
from random import Random
from unittest.mock import patch

from las import api, audit, description, efg, limits, runtime
from las.contracts import contract
from las.kernel import Draw, InvalidGame, Reward, Show
from las.play import Finished, start
from .support import Case, EXAMPLES, LIB, OLD


class Sessions(Case):
    def test_independent_replies_and_continuations(self):
        game = api.entry(EXAMPLES / "games/odds.las").game
        position = runtime.begin(game)
        self.assertEqual([d.player for d in position.decisions], ["Even", "Odd"])
        self.assertEqual([d.view for d in position.decisions], [(), ()])
        for reply in [0, {"Odd": 0}, {"Odd": 0, "Even": False}, {"Odd": 0, "Even": 1, "X": 2}]:
            with self.assertRaises(InvalidGame):
                position.advance(reply)
        equal = position.advance({"Even": 1, "Odd": 1})
        opposite = position.advance({"Odd": 1, "Even": 0})
        self.assertEqual(equal.utilities, (126, 74))
        self.assertEqual(opposite.utilities, (74, 126))
        self.assertEqual(position.state.rounds, 0)
        self.assertEqual(equal.outcome.rounds, 1)

    def test_analyst_can_supply_a_chance_event(self):
        game = api.entry(LIB / "market.las").game
        root = runtime.begin(game)
        self.assertIsInstance(root.event, Draw)
        with self.assertRaises(InvalidGame):
            root.advance("Average")
        delivery = root.advance("Low")
        self.assertIsInstance(delivery.event, Show)
        with self.assertRaises(InvalidGame):
            delivery.advance(None)
        claim = delivery.advance()
        self.assertEqual(claim.decisions[0].view, (("show", "quality", "Low"),))
        buyer = claim.advance({"Seller": "High"}).advance()
        self.assertEqual(buyer.decisions[0].view, (("show", "claim", "High"),))
        finish = buyer.advance({"Buyer": "Buy"}).advance().advance()
        self.assertEqual(finish.utilities, (0, -1))
        self.assertEqual(finish.outcome.balance("Book", "Buyer"), 1)

    def test_no_implicit_analysis_even_in_shared_tables(self):
        with patch("las.audit.check", side_effect=AssertionError("searched")):
            table = api.entry(OLD / "fair.las")
            detail = description.describe(table)
            self.assertEqual(detail["kind"], "together")
            self.assertEqual(set(detail["tables"]), {"sale", "trade"})
            self.assertIsInstance(runtime.run(table.game, rng=Random(0)), runtime.Result)
            turn = start(table.game, "A", seed=2)
            while not isinstance(turn, Finished):
                turn = turn.submit(turn.menu[0])

    def test_prepared_round_cannot_react_to_human(self):
        game = api.entry(EXAMPLES / "games/odds.las").game
        calls = []

        def other(player, prompt, menu, view):
            calls.append((player, view))
            return {1: 1}

        turn = start(game, "Even", opponents=other)
        self.assertEqual(calls, [("Odd", ())])
        self.assertEqual(turn.submit(0).view, (("answer", "bit", 0),))
        self.assertEqual(calls, [("Odd", ())])

    def test_failure_on_an_unplayed_alternative(self):
        game = self.game("""
            safe = choose(A, "stop", (True, False))
            assert safe, "bad continuation"
            return payoff(A=0, B=0)
        """)
        self.assertIsInstance(start(game, "A").submit(True), Finished)
        with self.assertRaisesRegex(InvalidGame, "bad continuation"):
            start(game, "A").submit(False)
        with self.assertRaisesRegex(InvalidGame, "bad continuation"):
            start(game, "A", verify=True)

    def test_scoring_is_checked_on_the_played_path(self):
        table = api.entry(OLD / "committee.las")
        state = runtime.begin(table.game)
        for answer in (True, (False, True), False, True):
            while not state.decisions:
                state = state.advance()
            items = (answer,) if len(state.decisions) == 1 else answer
            replies = {d.player: next(x for x in d.menu if x.value == a)
                       for d, a in zip(state.decisions, items, strict=True)}
            state = state.advance(replies)
        with self.assertRaisesRegex(InvalidGame, "closed with 20"):
            while isinstance(state, runtime.Referee):
                state = state.advance()


class Duration(Case):
    def test_policy_does_not_retain_the_complete_history_of_each_turn(self):
        rules = api.load(self.file("repeat", """
            def count(history):
                return len(history)
            game repeat(A):
                while True:
                    x = choose(A, "bit", (0, 1))
            strategy alternate(player, prompt, menu, view):
                return count(view) % 2
        """))
        policy = rules["alternate"]
        prefix = runtime.run(rules["repeat"].game, policy, steps=2000)
        view = prefix.decisions[0].view
        self.assertEqual(len(view), 2000)
        self.assertEqual(view[-1], ("answer", "bit", 1))
        self.assertFalse(policy.function._memo)
        self.assertLess(len(rules["count"]._memo), 100)

    def test_search_budget_is_independent_of_python_recursion_depth(self):
        game = self.game("""
            for n in range(1200):
                reward(A, "time", 1)
            return scores("time")
        """)
        with limits.search(steps=1200):
            self.assertEqual(audit.check(game).histories, 1)
            self.assertEqual(audit.analyze(game).replies["A"].baseline, 1200)
            output = StringIO()
            efg.write(game, output)
            self.assertIn("1200 0", output.getvalue())

    def test_quiet_computation_has_a_search_budget_only(self):
        for body in ["for n in range(20):\n    i = i + 1",
                     "while i < 20:\n    i = i + 1",
                     "i = len([x for x in range(20)])"]:
            game = self.game('i = choose(A, "n", (0,))\n' + body + '\nreturn payoff(A=i,B=0)')
            with limits.search(iterations=5), self.assertRaisesRegex(limits.Inconclusive,
                                                                    "iteration limit 5"):
                audit.check(game)
            self.assertEqual(runtime.run(game).utilities, (20, 0))

    def test_300_round_game(self):
        game = self.game("""
            n = 0
            while n < 300:
                chosen = choose(A, "play", (1,))
                n = n + chosen
            return payoff(A=n, B=-n)
        """)
        self.assertEqual(runtime.run(game).utilities, (300, -300))
        with self.assertRaises(limits.Inconclusive):
            audit.check(game)
        with limits.search(steps=300):
            self.assertEqual(audit.check(game).histories, 1)
            self.assertEqual(audit.analyze(game).replies["A"].baseline, 300)
        with self.assertRaises(limits.Inconclusive):
            audit.check(game)

    def test_a_game_need_not_have_a_last_turn(self):
        game = self.game("""
            while True:
                x = choose(A, "bit", (0, 1))
                reward(A, "points", x)
        """)
        seen = []
        prefix = runtime.run(game, rng=Random(2), steps=600,
                             observe=lambda before, after: seen.append(before.event))
        self.assertIsInstance(prefix, runtime.Referee)
        self.assertEqual((prefix.state.rounds, len(prefix.state.rewards)), (300, 300))
        self.assertEqual(len(seen), 600)
        self.assertIsInstance(prefix.advance({"A": 1}).event, Reward)
        with self.assertRaises(limits.Inconclusive):
            audit.check(game, max_steps=32)

    def test_winning_margin_and_playable_prefix(self):
        m = api.load(EXAMPLES / "games/rally.las")
        game = m["rally"].game
        prefix = runtime.run(game, m["straight"], steps=3)
        self.assertIsInstance(prefix, runtime.Referee)
        self.assertEqual(prefix.state.rewards, (Reward("Receiver", "points", 1),))
        self.assertEqual(prefix.state.rounds, 1)
        for _ in range(3):
            prefix = prefix.sample(Random(0), m["straight"])
        self.assertEqual(prefix.utilities, (-2, 2))
        self.assertEqual(prefix, runtime.run(game, m["straight"]))
        with self.assertRaises(limits.Inconclusive):
            audit.analyze(game)

    def test_rewards_have_timing_and_no_implicit_disclosure(self):
        pick = 'choose(B, "act", (0, 1))'
        credit = 'reward(A, "points", 3 / 2)'
        result = 'return scores("points")'
        early = self.game("\n".join((credit, pick, result)))
        late = self.game("\n".join((pick, credit, result)))
        self.assertEqual(start(early, "A").view, ())
        self.assertEqual(runtime.run(early).utilities, (F(3, 2), 0))
        self.assertIn("rewards", contract(early).difference(contract(late)))
        self.reject('reward("Nobody", "points", 1)', "player scope")

    def test_a_loop_must_preserve_ownership(self):
        with self.assertRaisesRegex(InvalidGame, "disagree on live"):
            self.table("""
                t = grant(request(A, "number", (1, 2)))
                while False:
                    exercise(t)
                x = exercise(t)
                return payoff(A=x, B=0)
            """)

    def test_history_limit_and_deterministic_sampling(self):
        game = api.entry(LIB / "three_cards.las").game
        with self.assertRaisesRegex(limits.Inconclusive, "history limit"):
            audit.check(game, max_histories=29)
        self.assertEqual(audit.check(game, max_histories=30).histories, 30)
        self.assertEqual(runtime.run(game, rng=Random(35)), runtime.run(game, rng=Random(35)))
