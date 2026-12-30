from copy import deepcopy
from fractions import Fraction as F
import json
from random import Random
import subprocess

from las import api, description, interchange, runtime, values
from las.kernel import InvalidGame, equally_likely
from las.protocols import QUIT, Submission
from .support import Case, EXAMPLES, LIB, OLD

GAMES = EXAMPLES / "games"


class Interchange(Case):
    def test_exact_typed_values(self):
        seq = values.updated(range(10**25), 47, -3)
        for x in (QUIT, Submission(1), None, False, 10**100, F(1, 7), "hi",
                  (1, 2, F(5, 3)), values.record(x=0, y=True), range(10**25), seq):
            encoded = json.dumps(interchange.data(x))
            self.assertTrue(values.same(x, interchange.read(json.loads(encoded))))
        self.assertEqual(interchange.data(F(7, 19)), {"rational": "7/19"})
        self.assertEqual(interchange.data(10**50), {"integer": str(10**50)})
        with self.assertRaisesRegex(InvalidGame, "malformed"):
            interchange.read(0.5)

    def test_replay_closed_and_partial_plays(self):
        for path, strategy in [(OLD / "fair.las", None), (OLD / "reserve_sale.las", None),
                               (LIB / "two_bits.las", "heads"), (LIB / "market.las", "trust"),
                               (GAMES / "districts.las", "concentrate"),
                               (GAMES / "divide.las", "bargain"),
                               (GAMES / "rally.las", "straight"),
                               (GAMES / "auction.las", "truthful")]:
            with self.subTest(path=path):
                module = api.load(path)
                p = module[strategy] if strategy else equally_likely
                game = module[path.stem].game
                record = interchange.sample(game, p, rng=Random(7))
                self.assertTrue(record["finished"])
                copied = json.loads(json.dumps(record))
                full = interchange.replay(game, copied, p)
                self.assertEqual(full, runtime.run(game, p, rng=Random(7)))
                for i in range(len(record["events"])):
                    partial = interchange.sample(game, p, rng=Random(7), steps=i)
                    self.assertFalse(partial["finished"])
                    self.assertNotIn("utilities", partial)
                    end = interchange.replay(game, partial, p)
                    self.assertIsInstance(end, runtime.Referee)
                    other = interchange.replay(game, copied, through=i)
                    self.assertEqual(interchange.event(end), interchange.event(other))
                    self.assertEqual(end.state, other.state)

    def test_player_interface_omits_referee_only_data(self):
        game = self.game("""
            prize = draw("secret", (2, 3))
            x = choose(A, "x", (0, 1), possible=(prize, (2, 3)))
            return payoff(A=x, B=prize)
        """)
        position = runtime.begin(game).advance(3)
        offer = interchange.decision(position.decisions[0])
        self.assertEqual(offer.keys(), {"player", "prompt", "menu", "view"})
        self.assertEqual(offer["view"], [])
        spec, = interchange.event(position)["requests"]
        self.assertEqual(spec["claims"], [{"possible": [3, [2, 3]]}])
        self.assertIn("test.las", spec["source"])

    def test_replay_rejects_illegal_changes(self):
        m = api.load(GAMES / "divide.las")
        game = m["divide"].game
        run = interchange.sample(game, m["bargain"], rng=Random(1))
        for field, replacement in [("answer", True), ("answer", 2), ("answer", 0),
                                   ("prompt", "approve"), ("view", [True]), ("policy", {})]:
            copy = deepcopy(run)
            copy["events"][0]["requests"][0][field] = replacement
            with self.assertRaisesRegex(InvalidGame, "event 1"):
                interchange.replay(game, copy, m["bargain"])
        run["utilities"] = {"Proposer": False, "Responder": False}
        with self.assertRaisesRegex(InvalidGame, "recorded result"):
            interchange.replay(game, run)

    def test_describe_keeps_original_text_and_syntactic_arguments(self):
        table = api.entry(GAMES / "auction.las")
        spec = description.describe(table)
        code = spec["procedures"][0]
        self.assertIn("game auction(A, B, Seller):", code["definition"])
        self.assertIn("simultaneous:", code["definition"])
        self.assertEqual(code["constants"]["amounts"], {"interval": [0, 10**12]})
        bid = next(s for s in code["sites"] if s["kind"] == "choose")
        self.assertEqual(bid["arguments"]["player"], "A")
        self.assertEqual(bid["arguments"]["knows"], "a")

    def test_large_record_is_compact_and_can_be_branched(self):
        m = api.load(GAMES / "auction.las")
        game, p = m["auction"].game, m["truthful"]
        run = interchange.sample(game, p, rng=Random(7))
        self.assertLess(len(json.dumps(run)), 5000)
        position = interchange.replay(game, run, through=4)
        self.assertEqual([d.size for d in position.decisions], [10**12 + 1] * 2)
        changed = position.advance({"A": 0, "B": 0})
        while isinstance(changed, runtime.Referee):
            changed = changed.advance()
        self.assertEqual(changed.utilities[-1], 0)
        self.assertGreater(interchange.replay(game, run).utilities[-1], 0)

    def test_launcher_works_from_another_directory(self):
        root = EXAMPLES.parent
        process = subprocess.run([root / "bin/las", "simulate", GAMES / "odds.las",
                                  "--json", "--runs", "2", "--seed", "7"],
                                 cwd=self.root, capture_output=True, text=True, check=True)
        payload = json.loads(process.stdout)
        self.assertEqual(len(payload["runs"]), 2)
        game = api.entry(GAMES / "odds.las").game
        for run in payload["runs"]:
            self.assertIsInstance(interchange.replay(game, run, equally_likely), runtime.Result)
