from contextlib import redirect_stdout
from fractions import Fraction as F
from io import StringIO
from itertools import combinations
import json
from math import comb
from random import Random
from unittest.mock import patch

from las import api, audit, description, interchange, limits, play, render, runtime, spaces, values
from las.kernel import InvalidGame
from .support import Case


class Subsets(Case):
    def test_every_ticket_and_its_inverse(self):
        for n in range(9):
            source = tuple(reversed(range(n)))
            for k in range(n + 1):
                menu = values.subsets(k, source)
                self.assertEqual(menu.size, comb(n, k))
                self.assertEqual(list(menu), list(combinations(source, k)))
                for i, hand in enumerate(menu):
                    self.assertIn(hand, menu)
                    self.assertEqual(menu.index(hand), i)
        self.assertEqual(values.subsets(0, ())[0], ())
        self.assertNotIn((), values.subsets(1, (1,)))
        with self.assertRaises(IndexError):
            values.subsets(2, (1, 2))[1]

    def test_candidates_are_distinct_typed_and_in_source_order(self):
        game = self.game("""
            hand = choose(A, "keep", subsets(2, (3, 1, 2)))
            return payoff(A=hand[0], B=hand[1])
        """)
        root = runtime.begin(game)
        turn, = root.decisions
        self.assertEqual(turn.size, 3)
        self.assertEqual(root.advance({"A": (F(3), 1)}).utilities, (3, 1))
        for hand in [(1, 3), (3, 3), (2,), (3, 1, 2), (3, True), (3, 1.0), (0, 2), [3, 1]]:
            self.assertFalse(turn.accepts(hand))
            with self.assertRaises(spaces.IllegalAction):
                root.advance({"A": hand})
        self.assertEqual(audit.check(game).histories, 3)
        self.assertEqual(audit.analyze(game).histories, 3)
        self.reject('x = subsets(-1, (1, 2))', 'subset size')
        self.reject('x = subsets(3, (1, 2))', 'subset size')
        self.reject('x = subsets(1, (1, 1))', 'duplicate')
        self.reject('x = subsets(True, (1, 2))', 'integer')
        self.reject('x = subsets(1, integers())', 'data sequence')
        self.reject('show(A, "menu", subsets(1, (1, 2)))', 'public data')

    def test_first_position_uses_las_equality_and_sparse_edits(self):
        self.assertEqual(values.index_of((0, False, 0), False), 1)
        self.assertEqual(values.index_of((0, False, 0), F(0)), 0)
        self.assertEqual(values.index_of((("c", 1), ("c", True)), ("c", True)), 1)
        n = 10**30
        self.assertEqual(values.index_of(range(-n, n), F(0)), n)
        seq = values.updated(range(n), 2, n - 1)
        self.assertEqual(values.index_of(seq, n - 1), 2)
        self.assertEqual(values.index_of(seq, n - 2), n - 2)
        for invalid in [True, 2, F(1, 2), 3.0]:
            with self.assertRaisesRegex(InvalidGame, "absent"):
                values.index_of(seq, invalid)
        self.reject('x = index_of(("red", "green"), "blue")', 'absent')

    def test_compact_drawing_strategy_and_replay(self):
        n = 10**30
        m = api.load(self.file("test", f"""
            hands = subsets(2, range({n}))

            game test(A):
                h = draw("deal", hands, to=A)
                kept = choose(A, "keep", hands, knows=h)
                return payoff(A=kept[0])

            strategy weighted(p, label, menu, view):
                return mix(menu, integers(1, len(menu)))
        """))
        game, policy = m["test"].game, m["weighted"]
        root = runtime.begin(game)
        count = comb(n, 2)
        self.assertEqual(root.event.law[-1], ((n - 2, n - 1), F(1, count)))
        self.assertEqual(root.event.law[n - 1][0], (1, 2))
        self.assertEqual(m["hands"].index((1, 2)), n - 1)
        self.assertEqual(policy("A", "keep", m["hands"], ())[(n - 2, n - 1)], F(2, count + 1))
        moves = description.describe(m["test"])["procedures"][0]["constants"]["hands"]["moves"]
        self.assertEqual(moves["kind"], "subsets")
        self.assertEqual(interchange.read(moves["size"]), count)
        self.assertEqual(render.menu(m["hands"]), f"subsets(2, upto({n - 1}))")
        run = json.dumps(interchange.sample(game, policy, rng=Random(7)))
        self.assertLess(len(run), 3000)
        self.assertEqual(interchange.replay(game, json.loads(run), policy),
                         runtime.run(game, policy, rng=Random(7)))
        with self.assertRaises(limits.Inconclusive):
            audit.check(game)

    def test_compact_answers_and_forced_hands(self):
        all_cards = values.subsets(10**30, range(10**30))
        self.assertEqual(all_cards.size, 1)
        self.assertEqual(all_cards.index(all_cards[0]), 0)
        self.assertEqual(play._read_action(all_cards), range(10**30))
        self.assertNotIn(range(1, 10**30 + 1), all_cards)
        partial = values.subsets(1025, range(1026))
        self.assertIn(range(1025), partial)
        self.assertIn(values.updated(range(1025), 1024, 1025), partial)
        self.assertNotIn(range(0, 1025, 2), partial)
        self.assertNotIn(values.updated(range(1025), 1024, 0), partial)

    def test_small_draws_and_private_menu_identity(self):
        game = self.game("""
            pair = draw("pair", subsets(2, ("r", "g", "b")))
            return payoff(A=index_of(("r", "g", "b"), pair[0]), B=0)
        """)
        self.assertEqual(audit.check(game).histories, 3)
        self.assertEqual(runtime.begin(game).event.law[0], (("r", "g"), F(1, 3)))
        self.reject("""
            bit = draw("bit", (True, False))
            cards = subsets(1, (True,)) if bit else subsets(1, (1,))
            choose(A, "pick", cards)
            return payoff(A=0, B=0)
        """, 'different next events')

    def test_play_selects_by_number_or_label_and_normalizes_order(self):
        with patch("builtins.input", side_effect=["QH", "QH", "1"]), redirect_stdout(StringIO()):
            menu = values.subsets(2, ("KC", "QH", "AS"))
            self.assertEqual(play._read_action(menu), ("KC", "QH"))
        with patch("builtins.input", return_value="2"), redirect_stdout(StringIO()):
            self.assertEqual(play._read_action(("2", "1")), "1")
        with patch("builtins.input", return_value="7NT"), redirect_stdout(StringIO()):
            self.assertEqual(play._read_action(tuple(map(str, range(30))) + ("7NT",)), "7NT")
