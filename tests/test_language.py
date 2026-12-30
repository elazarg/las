from fractions import Fraction as F

from las import api, audit, limits
from las.kernel import InvalidGame
from las.values import record
from .support import Case, LIB


class Source(Case):
    def test_ordered_products_and_dependent_generators(self):
        game = self.game("""
            suits = ("C", "D")
            cards = [r + s for s in suits for r in ("K", "A")]
            assert cards == ("KC", "AC", "KD", "AD")
            assert len(cards[0]) == 2 and cards[1][1] == "C"
            pairs = [(i, j) for i in range(5) if i > 1 for j in range(i) if i + j == 4]
            assert pairs == ((3, 1), (4, 0))
            nested = [x for x in (1, 2) for x in (x, x + 1)]
            assert nested == (1, 2, 2, 3)
            assert [a + b for a in (0, 1) for b, c in ((1, 2), (3, 4)) if c == 2] == (1, 2)
            assert [x for a in () for x in range(1 / 0)] == ()
            assert cards + () == cards and ("2C",) + cards == ("2C", "KC", "AC", "KD", "AD")
            assert range(2000) + integers(2000, 3999) == range(4000)
            return payoff(A=0, B=0)
        """)
        self.assertEqual(audit.check(game).histories, 1)
        self.reject('x = [b for a in (1,) for b in (a,)]\ny = b', 'unbound')
        self.reject('x = [b for a in (b,) for b in (1,)]', 'unbound')
        self.reject('x = [b for a in (A,) for b in choose(a, "x", (1,))]', 'own statement')
        self.reject('x = "AS"[-1]', 'out of range')
        self.reject('x = "A" + 1', 'exact number')
        self.reject('x = (1,) + True', 'exact number')

    def test_search_budget_covers_all_generators_and_linear_inputs(self):
        game = self.game("""
            bound = draw("bound", (3,))
            xs = [x for x in range(bound) for y in range(3) if False]
            return payoff(A=len(xs), B=0)
        """)
        with limits.search(iterations=10), self.assertRaises(limits.Inconclusive):
            audit.check(game)
        self.reject("""
            t = commit((request(A, "x", (1, 2)),), (A, B))
            xs = [x for i in range(2) for x in (t,)]
            cancel(t)
            return payoff(A=0, B=0)
        """, "ordinary data")

    def test_pure_calls_records_comprehensions_and_weights(self):
        game = self.game("""
            x = draw("state", (False, True), weights=(1 / 4, 3 / 4), to=A)
            info = record(count=twice(2), value=x)
            xs = [twice(n) for n in range(info.count) if n != 1]
            assert xs == (0, 4, 6)
            assert info == record(value=x, count=4)
            y = choose(A, "move", xs, knows=info.value)
            return payoff(A=y / 2 if x else -1, B=0)
        """, """
            def twice(n):
                return n * 2
        """)
        xs = []
        report = audit.check(game, terminal=lambda o, u, w, r: xs.append((u[0], w)))
        self.assertEqual(report.histories, 6)
        self.assertCountEqual(xs, [(-1, F(1, 4))]*3 + [(i, F(3, 4)) for i in (0, 2, 3)])
        self.assertEqual(audit.analyze(game).replies["A"].value, 2)

    def test_nested_type_identity(self):
        game = self.game("""
            x = draw("s", ("on", "off"))
            pair = (True,) if x == "on" else (1,)
            show(B, "signal", pair)
            y = choose(B, "move", (0, 1), knows=x)
            return payoff(A=0, B=1 if is_bool(pair) == (y == 1) else 0)
        """, """
            def is_bool(pair):
                return pair == (True,)
        """)
        report = audit.analyze(game)
        self.assertEqual(report.replies["B"].value, 1)
        self.assertEqual(audit.check(game).decisions["B"], 2)
        self.assertNotEqual(record(bits=(True,)), record(bits=(1,)))
        for value, move in [(True, 1), (1, 0)]:
            strategy = report.replies["B"].policy
            self.assertEqual(strategy("B", "move", (0, 1), (("show", "signal", (value,)),)),
                             {move: 1})

    def test_exact_arithmetic_has_one_numeric_equality(self):
        game = self.game("""
            assert 1 / 2 + 1 / 2 == 1
            assert 2 / 2 in (0, 1)
            assert (1, 0) == (3 / 3, 0 / 2)
            assert 1 / 1 != True and 0 / 1 != False
            assert range(4 / 2) == (0, 1)
            assert updated(upto(4 / 2), 2 / 2, 4)[1 / 1] == 4
            prize = choose(A, "prize", (0, 1 / 2, 1))
            return payoff(A=prize, B=0)
        """)
        table = audit.export(game)
        self.assertEqual(table.against().replies["A"].baseline, F(1, 2))
        self.assertEqual(table.against(lambda *args: {1: 1}).replies["A"].gain, 0)
        self.reject('x = choose(A, "dup", (0, 1, 2/2))', "duplicate")
        self.reject('x = range(1 / 2)', "integer")

    def test_different_numeric_expressions_have_identical_wire_values(self):
        game = self.game("""
            secret = draw("s", (0, 1))
            one = 1 if secret == 0 else sum((1 / 3, 2 / 3))
            show(B, "message", (one, 1 / 2 * 2))
            x = choose(B, "move", (0, 1 / 2, one), possible=(secret, (0, 1)))
            return payoff(A=x, B=0)
        """)
        views = set()
        summary = audit.check(game, terminal=lambda o, *_: views.add(repr(dict(o.views)["B"])))
        self.assertEqual(summary.decisions["B"], 1)
        self.assertEqual(len(views), 3)
        self.assertTrue(all("('show', 'message', (1, 1))" in view for view in views))

    def test_returning_branches_do_not_owe_later_bindings(self):
        program = """
            go = choose(A, "go", (True, False))
            if go:
                prize = 2
            else:
                return payoff(A=0, B=0)
            return payoff(A=prize, B=0)
        """
        self.assertEqual(self.table(program).analyze().replies["A"].value, 2)
        self.reject(program.replace("return payoff(A=0, B=0)", "other = 0"), "unbound name")

    def test_invalid_forms(self):
        for body, error in [
            ('if choose(A, "test", (False, True)):\n    return payoff(A=0, B=1)', 'own statement'),
            ('return payoff(A=1/0, B=1)', 'division by zero|Fraction'),
            ('return payoff(A=True, B=0)', 'exact number'),
            ('return payoff(A=1.5, B=0)', 'exact division'),
            ('return payoff(A=0)', 'every role'),
            ('x = choose(A, "x", (True, 1))', 'well-typed'),
            ('x = choose(A, "x", ())', 'nonempty'),
            ('x = choose(A, "x", (0, 0))', 'duplicate'),
            ('x = choose(A, "", (0,))', 'nonempty'),
            ('x = draw("x", (0, 1), weights=(1, 0))', 'positive weight'),
            ('x = draw("x", (0, 1), weights=(True, 1))', 'exact number'),
            ('x = draw("x", (0, 1), weights=(1,))', 'positive weight'),
            ('x = draw("x", (0, 1), to="C")', 'player scope'),
            ('x = choose(A, "x", (1,), bad=True)', 'named argument'),
            ('if 3:\n    return payoff(A=3, B=0)', 'Boolean'),
            ('return (1, 2)', 'return payoff'),
            ('x = updated((0,), 1, 0)', 'index out'),
            ('x = record(a=0).b', 'no field'),
            ('x = (1, 2).__class__', 'only records'),
            ('x = __import__("sys")', 'unknown procedure'),
            ('x = (lambda x: x)(1)', 'named call'),
            ('x = [n for n in range(2) if choose(A, "p", (True,))]', 'own statement'),
            ('x = [p async for p in (A, B)]', 'finite generator'),
            ('x = []', 'unsupported expression'),
            ('x = [i for i in range(3)]\nreturn payoff(A=i,B=0)', 'unbound'),
            ('while True:\n    break', 'unsupported statement'),
            ('a, b = (1, 2, 3)', 'unpack'),
            ('assert False, "contract failed"', 'contract failed'),
        ]:
            with self.subTest(body=body):
                self.reject(body, error)

    def test_imports_and_scopes(self):
        self.file("a", "from b import price")
        self.file("b", "from a import price")
        with self.assertRaisesRegex(InvalidGame, 'cyclic'):
            self.load('from a import price')
        self.file("b", "price = 2")
        t = self.load("""
            from a import price as cost
            @game(A)
            def test():
                return payoff(A=cost)
        """)
        self.assertEqual(t.analyze().replies["A"].baseline, 2)
        for program, reason in [
            ("from os import path", "cannot read"),
            ("from ..other import price", "sibling"),
            ("import sys", "sibling"),
            ("from a import other", "unknown import"),
            ("from a import price\nprice = 0", "duplicate"),
            ("foo = choose('A', 'p', (1,2))", "own statement"),
            ("def f():\n    return f()", "unknown procedure"),
            ("@strategy\ndef f(p, q, m, v):\n    return draw(q, m)", "pure"),
            ("@game(A,A)\ndef test():\n    return payoff(A=0)", "duplicate role"),
            ("@game(A)\n@fund('C', A=True)\ndef test():\n    return net('C')", "int"),
            ("@game(A)\n@fund('C', A=1)\n@fund('C', A=1)\ndef test():\n    return net('C')",
             "repeated funding"),
        ]:
            with self.subTest(program=program), self.assertRaisesRegex(InvalidGame, reason):
                self.load(program)

    def test_assertion_cannot_remove_a_deviation(self):
        self.reject('''
            bid = choose(A, "bid", (0, 1))
            assert bid == 0, "illegal shortcut"
            return payoff(A=0, B=0)
        ''', r"(?s)test.las:\d+: assertion failed.*illegal shortcut.*A.bid=1")

    def test_branching_and_loop_environment(self):
        g = self.game("""
            total = 0
            for i in range(3):
                x = choose(A, "add", (0, 1))
                if x == 0:
                    return payoff(A=total, B=i)
                total = total + x
            return payoff(A=total, B=3)
        """)
        for _ in range(2):
            results = []
            audit.check(g, terminal=lambda o, u, w, r: results.append((u, len(r))))
            self.assertEqual(results, [((0,0),1), ((1,1),2), ((2,2),3), ((3,3),3)])

    def test_protocol_phases(self):
        source = """
            def side(p):
                x = choose(p, "first", (0, 1))
                y = choose(p, "second", (0, 1))
                return x + y
        """
        body = """
            a, b = schedule(((l.first, r["first"]), l.second, r.second), l=side(A), r=side(B))
            return payoff(A=a, B=b)
        """
        report = audit.check(self.game(body, source))
        self.assertEqual(report.histories, 16)
        self.assertEqual(list(report.schedules),
                         [((("A", "first"), ("B", "first")), (("A", "second"),), (("B", "second"),))])
        self.reject(body, "expected .*first.*got .*other", source.replace('"first"', '"other"'))
        self.reject(body.replace("l.second", "l.first"), "round 2", source)
        self.reject(body.replace(", r.second", ""), "ends before r", source)
        self.reject(body.replace("l.second", "u.first"), "existing branches", source)
        self.reject(body.replace('r["first"]', 'l["first"]'), "repeated branch", source)
        self.reject(body.replace('side(B)', 'side(A)'), "multiple decisions", source)
        self.assertEqual(audit.check(api.entry(LIB / 'pledges.las').game).histories, 16)

    def test_nested_scheduling(self):
        game = self.game("""
            left, z = lockstep(simultaneous(choose(A, "x", (0, 1)), choose(B, "y", (0, 1))),
                               choose(C, "z", (0, 1)))
            a, b = left
            return payoff(A=a, B=b, C=z)
        """, roles="A, B, C")
        self.assertEqual(audit.check(game).histories, 8)
        self.reject('x = simultaneous(show(A,"x",1),choose(B,"y",(0,)))',
                    "before asking")
        self.reject('x = simultaneous(choose(A,"x",(0,)), choose(A,"y",(0,)))',
                    "multiple decisions")
        self.reject('x = simultaneous(twice(A), choose(B, "a", (1,)))', "second round",
                    'def twice(p):\n    choose(p,"a",(1,))\n    return choose(p,"b",(2,))')

    def test_hidden_timing_is_only_available_to_a_clock_free_client(self):
        symbols = api.load(self.file("hidden", """
            @game(A, B)
            def hidden():
                wait = draw("wait", (False, True), to=A)
                if wait:
                    choose(A, "pause", (0,))
                guess = choose(B, "guess", (False, True), possible=(wait, (True, False)))
                return payoff(A=0, B=1 if guess == wait else 0)

            pair = together(one=hidden, two=hidden)
        """))
        table = symbols["hidden"]
        self.assertEqual(table.analyze().replies["B"].value, F(1, 2))
        with self.assertRaisesRegex(InvalidGame, "hidden timing"):
            audit.check(table.game, timing=True)
        with self.assertRaisesRegex(InvalidGame, "hidden timing"):
            symbols["pair"].analyze()
        with self.assertRaisesRegex(InvalidGame, "hidden timing"):
            audit.check(symbols["pair"].game)


class Ownership(Case):
    def test_moved_handle_is_checked_before_any_draw(self):
        before = """
            def give(p):
                return grant(request(p, "move", (1, 2)))

            def use(t):
                return exercise(t)
        """
        for body, reason in [
            ("right = give(A)\nreturn payoff(A=1, B=1)", "unresolved owner"),
            ("right = give(A)\nright = give(B)", "overwriting live"),
            ("right = give(A)\nif False:\n    use(right)\nuse(right)", "disagree on live"),
            ("right = give(A)\nif False:\n    use(right)\n    use(right)\nuse(right)", "already moved"),
            ("right = give(A)\nnew = delegate(right, B)\nuse(right)", "already moved"),
            ("right = give(A)\nx = (right, right)", "already moved"),
            ("right = give(A)\nshow(A, 'leak', right)", "ordinary data"),
            ("right = give(A)\nreturn right", "cannot return an owner"),
            ("right = give(A)\nopen_in(right, (A,))", "requires a pending"),
            ("right = give(A)\nfor i in range(0):\n    use(right)", "disagree on live"),
            ("right = give(A)\na,b = simultaneous(use(right),use(right))", "already moved"),
        ]:
            with self.subTest(body=body), self.assertRaisesRegex(InvalidGame, reason):
                self.table(body, before)

    def test_tuple_ownership_and_early_exits(self):
        game = self.game("""
            first, second = issue(A, B)
            x = choose(A, "go", (False, True), to=B)
            if not x:
                a = exercise(first)
                b = exercise(second)
                return payoff(A=a, B=b)
            a, b = simultaneous(exercise(first), exercise(second))
            return payoff(A=a, B=b)
        """, """
            def issue(p, q):
                t = grant(request(p, "move", (1, 2)))
                s = grant(request(q, "move", (1, 2)))
                return t, s
        """)
        self.assertEqual(audit.check(game).histories, 8)
