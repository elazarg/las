from fractions import Fraction as F
from importlib import import_module
from random import Random

from las import api, audit, interchange, limits, runtime
from .support import Case, EXAMPLES

chase = import_module("trials.13.chase")


class Pursuit(Case):
    def test_direct_calculation_of_information_and_responses(self):
        self.assertEqual(chase.one_turn(2), 27)
        self.assertEqual(chase.one_turn(3), 90)
        self.assertEqual(chase.repeated(2, 2), (195, F(32, 81)))
        self.assertEqual(chase.disclosure(2), (1, F(5, 9)))
        self.assertEqual(chase.disclosure(3), (1, 1))

    def test_runner_can_only_condition_on_disclosed_positions(self):
        for visible in (True, False):
            game = chase.instance(2, 2, visible).game
            count = audit.check(game).decisions
            self.assertEqual(count, {"Tracker": 14, "Runner": 24 if visible else 12})
            start = runtime.begin(game).advance(1).advance().advance().advance()

            def after(track):
                reply = {"Tracker": track, "Runner": (1, 1)}
                return start.advance(reply).advance().advance().decisions[1]

            self.assertEqual(after((1, 0)) != after((0, 1)), visible)
            if not visible:
                self.assertEqual(after((1, 0)).view[-1], ("show", "caught", False))

    def test_locations_stay_hidden_until_joint_action_closes(self):
        pos = runtime.begin(chase.instance(3, 2).game)
        left = pos.advance(1).advance().advance().advance()
        right = pos.advance(3).advance().advance().advance()
        t1, r1 = left.decisions
        t2, r2 = right.decisions
        self.assertEqual(t1, t2)
        self.assertNotEqual(r1, r2)
        self.assertEqual(t1.view, (("show", "distance", 1),))
        self.assertEqual(r1.view, (("show", "start", (1, 0)), ("show", "track", (0, 0))))
        self.assertFalse(t1.accepts((1, 1)))
        follow = left.advance({"Tracker": (1, 0), "Runner": (0, 0)}).advance().advance()
        tracker, runner = follow.decisions
        self.assertEqual(tracker.view[-1], ("show", "distance", 1))
        self.assertEqual(runner.view[-1], ("show", "track", (1, 0)))
        end = left.advance({"Tracker": (1, 0), "Runner": (1, 0)}).advance().advance().advance()
        self.assertEqual(end.utilities, (1, -1))
        self.assertEqual(end.outcome.rounds, 1)

    def test_large_board_and_independent_search(self):
        m = api.load(EXAMPLES / "games/chase.las", parameters={"side": 10**12})
        game, profile = m["chase"].game, m["dodge"]
        with self.assertRaises(limits.Inconclusive):
            audit.analyze(game)
        run = interchange.sample(game, profile, rng=Random(4))
        self.assertTrue(run["finished"])
        self.assertLessEqual(run["rounds"], 12)
        end = interchange.replay(game, run, profile)
        self.assertEqual(end.outcome.rounds, run["rounds"])
        for _, history in end.outcome.views:
            self.assertEqual(history[-1], ("show", "winner", "Runner"))
