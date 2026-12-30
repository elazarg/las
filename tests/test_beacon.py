from importlib import import_module

from las.kernel import InvalidGame
from .support import Case

beacon = import_module("trials.14.check")


class Beacon(Case):
    def test_answer_key_and_independently_spelled_edit(self):
        edited = self.file("edited", """
            routes = ("East", "West")
            game beacon(Scout, Pilot):
                safe = draw("safe", routes, to=Scout)
                flag = choose(Scout, "flag", routes)
                show(Pilot, "flag", flag)
                guess = choose(Pilot, "guess", routes, knows=flag)
                report("accurate", flag == safe)
                sail = choose(Pilot, "sail", routes, knows=flag, possible=(safe, routes))
                points = 1 if sail == safe else 0
                return payoff(Scout=points, Pilot=points + (1 if guess == safe else 0))
        """)
        beacon.check(edited)

    def test_unchanged_game_fails_the_edit_task(self):
        with self.assertRaisesRegex(InvalidGame, "request changed"):
            beacon.check(beacon.SOURCE)
