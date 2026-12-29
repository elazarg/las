from collections import Counter
from fractions import Fraction as F
from itertools import product

from las import api, audit
from las.contracts import Demand, contract, funding, receipt, relink
from las.kernel import InvalidGame, Transfer, explore
from .support import Case, OLD, LIB


class Information(Case):
    def test_required_information_must_arrive_in_time(self):
        original = '''
            bribe = choose(A, "bribe", (0, 1))
            show(B, "offered", bribe)
            choice = choose(B, "rule", (True, False), knows=bribe)
            return payoff(A=bribe, B=0)
        '''
        self.assertEqual(audit.check(self.game(original)).histories, 4)
        late = original.replace('show(B, "offered", bribe)', '').replace(
            'return payoff', 'show(B, "offered", bribe)\n            return payoff')
        self.reject(late, "B.rule.*possible values")
        # A label is unnecessary. Any history determining the fact will do.
        inferred = original.replace('show(B, "offered", bribe)', 'show(B, "none", bribe == 0)')
        self.assertEqual(audit.check(self.game(inferred)).decisions["B"], 2)

    def test_possibilities_are_exact_and_unweighted(self):
        body = '''
            secret = draw("truth", (0, 1), weights=(999, 1))
            show(B, "hint", 0)
            move = choose(B, "guess", (0, 1), possible=(secret, (0, 1)))
            return payoff(A=0, B=1 if move == secret else 0)
        '''
        table = self.table(body)
        self.assertEqual(table.analyze().replies["B"].value, F(999, 1000))
        self.reject(body.replace('"hint", 0', '"hint", secret'), "possible values")
        self.reject(body.replace('secret, (0, 1)', 'secret, (0,)'), "possible values")
        self.reject(body.replace('secret, (0, 1)', 'secret, (1, 1)'), "distinct possible")
        self.reject(body.replace('secret, (0, 1)', 'secret, (0, 1, 2)'), "possible values")

    def test_unobservable_branch_cannot_certify_itself(self):
        body = '''
            x = draw("x", (0, 1))
            if x == 0:
                choose(B, "bid", (0, 1), knows=x)
            else:
                choose(B, "bid", (0, 1), knows=x)
            return payoff(A=0, B=0)
        '''
        self.reject(body, "possible values")
        self.reject(body.replace(", knows=x", "", 1), "missing on some histories")
        self.reject(body.replace(", knows=x", "", 1).replace(
            'if x == 0:', 'if x == 1:'), "missing on some histories")

    def test_knowledge_at_joint_barrier_and_on_grants(self):
        prefix = '''
            def first(p, x):
                return choose(p, "go", (1,), knows=x)

            def second(p, q, x):
                show(q, "fact", x)
                return choose(p, "go", (1,))
        '''
        body = '''
            x = draw("x", (0, 1))
            a, b = simultaneous(first(A, x), second(B, A, x))
            return payoff(A=a, B=b)
        '''
        self.assertEqual(audit.check(self.game(body, prefix)).decisions["A"], 2)
        self.reject(body, 'possible values', prefix.replace('show(q, "fact", x)', 'show(p,"fact",x)'))
        for request in [
            'collect(request(B, "bid", (1,), knows=x))',
            'right = grant(request(A, "bid", (1,), knows=x))\n'
            'right = delegate(right, B)\nexercise(right)',
            'pending = commit((request(B, "bid", (1,), knows=x),), (A,B))\ncancel(pending)'
        ]:
            code = 'x = draw("x", (0, 1), to=A)\n' + request + '\nreturn payoff(A=0, B=0)'
            self.reject(code, 'possible values')

    def test_hidden_request_menu_disclosure_and_finish(self):
        for line in ['choose(B, "move", upto(secret))',
                     'choose(B, "move" if secret == 0 else "go", (0,))',
                     'show(B, "red" if secret == 0 else "blue", secret)',
                     'if secret == 1:\n    choose(B, "go", (0,))',
                     'if secret == 0:\n    show(B, "late", secret)']:
            self.reject('secret = draw("s", (0,1))\n' + line + '\nreturn payoff(A=0,B=0)',
                        "different next events")


class Contracts(Case):
    def test_distribution_from_visible_rows(self):
        for file, strategy in [("three_cards", "bluff"), ("market", "trust"),
                               ("channel", "patient"), ("auction", "truthful")]:
            with self.subTest(file=file):
                symbols = api.load(LIB / f"{file}.las")
                game, profile = symbols[file].game, symbols[strategy]
                table = contract(game)
                actual, expected = Counter(), Counter()
                for row, mass in table.distribution(profile).items():
                    actual[row.views, row.utilities] += mass
                for outcome, payoff, probability in explore(game, profile):
                    expected[outcome.views, payoff] += probability
                self.assertEqual(actual, expected)
                self.assertEqual(sum(actual.values()), 1)

    def test_swapped_valuations(self):
        client = OLD / 'open_bids.las'
        old = OLD / 'orders.las'
        wrong = LIB / 'orders_swapped.las'
        stable, refactor = relink(client, old, LIB / 'orders_split.las')
        self.assertEqual((stable.histories, refactor.histories), (64, 256))
        self.assertEqual(stable.distribution(), refactor.distribution())
        left = api.entry(client)
        right = api.entry(client, replacement=(old, wrong))
        other = contract(right.game)
        self.assertEqual(stable.menus, other.menus)
        self.assertEqual(stable.histories, other.histories)
        self.assertNotEqual(stable.distribution(), other.distribution())
        self.assertIn("chance weight", stable.difference(other))
        with self.assertRaisesRegex(InvalidGame, 'chance weight'):
            relink(client, old, wrong)

        def actions(game):
            out = Counter()
            def terminal(o, u, w, r):
                path = tuple(t for t in o.trace if t[0] == "draw" or len(t) == 4)
                out[path, o.balances, u, w, r] += 1
            audit.check(game, terminal=terminal)
            return out

        self.assertEqual(actions(left.game), actions(right.game))
        self.assertEqual((left.analyze().replies["A"].value, right.analyze().replies["A"].value),
                         (F(5,8), F(1,2)))

    def test_transitive_replacement_and_rejection(self):
        original = self.file('lib', '''
            def bid(p):
                return choose(p, "bid", (0, 1))
        ''')
        self.file("mid", "from lib import bid as offer")
        client = self.file("use", '''
            from mid import offer
            @game(A)
            def use():
                x = offer(A)
                return payoff(A=x)
        ''')
        same = self.file("same", '''
            def bid(p):
                x, = collect(request(p, "bid", (0, 1)))
                return x
        ''')
        relink(client, original, same)
        for name, source, reason in [
            ("other", "from lib import bid", "cyclic"),
            ("wrong", 'def bid(p):\n    return choose(p, "bid", (1, 0))', 'request changed'),
            ("missing", 'def f(p):\n    return 0', 'unknown import bid'),
            ("more", 'def bid(p,q):\n    return 0', "expects 2"),
            ("late", 'def bid(p):\n    x=choose(p,"bid",(0,1))\n    show(p,"data",x)\n    return x',
             'chance weight'),
            ("reward", 'def bid(p):\n    x=choose(p,"bid",(0,1))\n    return 1-x', 'chance weight'),
            ("broken", 'def bid(p):\n    x=choose(p,"bid",(0,1))\n    pay("C",p,p,x)\n    return x',
             "funded account scope"),
        ]:
            with self.subTest(name=name), self.assertRaisesRegex(InvalidGame, reason):
                relink(client, original, self.file(name, source))
        with self.assertRaisesRegex(InvalidGame, 'not imported'):
            relink(client, same, original)

    def test_joint_law_and_chance_weights(self):
        def channel(signal, odds):
            return contract(self.game(f'''
                x = draw("x", (False, True), weights={odds})
                show(A, "seen", x)
                show(B, "seen", {signal})
                return payoff(A=1, B=1)
            '''))
        same = channel("x", (1,1))
        opposite = channel("not x", (1,1))
        for i in range(2):
            self.assertEqual(Counter(r.views[i] for r in same.law),
                             Counter(r.views[i] for r in opposite.law))
        self.assertTrue(same.difference(opposite))
        self.assertTrue(same.difference(channel("x", (1,3))))

    def test_joint_order_is_internal_but_rounds_are_retained(self):
        def compute(line):
            return contract(self.game(line + '\nreturn payoff(A=x, B=y)'))
        a, b = 'choose(A,"x",(0,1))', 'choose(B,"y",(0,1))'
        together = compute(f"x,y=simultaneous({a},{b})")
        together.require(compute(f"y,x=simultaneous({b},{a})"))
        self.assertIn("rounds", together.difference(compute(f"x={a}\ny={b}")))

    def test_form_check_retains_result_and_prefix_need(self):
        def form(body):
            table = self.load('@form(A,B)\n@fund("C",A=2,B=0)\ndef test():\n    '
                              + body.replace("\n", "\n    "))
            return contract(table.game)
        plain = form("return True")
        self.assertIn("returns", plain.difference(form("return 1")))
        self.assertIn("chance weight", plain.difference(form(
            'pay("C",A,B,2)\npay("C",B,A,2)\nreturn True')))
        a = form('pay("C",A,B,2)\npay("C",B,A,2)\nreturn True')
        self.assertEqual(next(iter(a.law)).peaks, ((('C','A'),2),))


class Funding(Case):
    def test_peak_and_reserve_against_concrete_replay(self):
        for moves in product(range(-2,3), repeat=4):
            bill = Demand()
            for d in moves:
                bill = bill.then(Demand(max(0,d),d))
            for reserve in range(4):
                minimum = bill.required(reserve)
                for start in (minimum-1, minimum):
                    balance = start
                    funded = balance >= 0
                    for d in moves:
                        balance -= d
                        funded &= balance >= 0
                    self.assertEqual(funded and balance >= reserve, start == minimum)
            a, b, c, _ = (Demand(max(0,d),d) for d in moves)
            self.assertEqual(a.then(b).then(c), a.then(b.then(c)))
            self.assertEqual(a.join(b).required(2), max(a.required(2), b.required(2)))

    def test_self_payment_escrow_and_prefix_insolvency(self):
        self.assertEqual(receipt(((Transfer("C","A","A",2),),))[("C","A")], Demand(2,0))
        body = '''
            pay("C", A, B, 2)
            x = choose(B, "refund", (0, 1, 2))
            pay("C", B, A, x)
            return net("C")
        '''
        g = self.game(body, funds='@fund("C", A=2, B=0)')
        sums = funding(g, classify=lambda o: o.balance("C","A"))
        self.assertEqual(sums.demands[2]["C","A"], Demand(2,0))
        self.assertEqual(sums.demands[1]["C","B"], Demand(0,-1))
        self.assertEqual(funding(g).changes[None]["C","A"], {-2,-1,0})
        self.reject(body, 'unfunded', funds='@fund("C", A=1, B=1)')
