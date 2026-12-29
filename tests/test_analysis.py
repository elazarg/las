from fractions import Fraction as F
from itertools import product
from random import Random

from las import api, audit
from las.kernel import InvalidGame, explore
from las.play import Finished, Turn, start
from las.protocols import QUIT, Submission
from .support import Case, OLD, LIB


class Profiles(Case):
    def test_best_response_against_pure_enumeration(self):
        for path, name, style in [
            (LIB / "market.las", "market", "trust"),
            (LIB / "market.las", "cheap_talk", "trust"),
            (LIB / "auction.las", "auction", "truthful"),
            (LIB / "three_cards.las", "three_cards", "bluff"),
            (LIB / "pledges.las", "pledges", None),
            (OLD / "take.las", "take", None),
            (OLD / "mail.las", "mail", None),
        ]:
            with self.subTest(name=name):
                symbols = api.load(path)
                game = symbols[name].game
                interface = audit.export(game)
                rng = Random(0)
                profile = symbols.get(style)
                if profile is None:
                    weights = {}
                    for d in interface.decisions:
                        ns = [rng.randint(1, 4) for _ in d.menu]
                        weights[d.player, d.view] = {a:F(n,sum(ns)) for a,n in zip(d.menu, ns)}
                    profile = lambda p,q,m,v: weights[p,v]
                report = interface.against(profile, at=None)
                for idx, player in enumerate(game.players):
                    response = report.replies[player]
                    mine = [d for d in interface.decisions if d.player == player]

                    def score(policy):
                        return sum(w * u[idx] for _, u, w in explore(game, policy))

                    def pure(actions):
                        choice = dict(zip((d.view for d in mine), actions))
                        def policy(p,q,m,v):
                            return {choice[v]:1} if p == player else profile(p,q,m,v)
                        return score(policy)

                    best = max(pure(a) for a in product(*(d.menu for d in mine)))
                    self.assertEqual(response.baseline, score(profile))
                    self.assertEqual(response.value, best)
                    self.assertEqual(score(response.against(profile)), best)

    def test_deviation_and_conditional_values(self):
        s = api.load(LIB / "market.las")
        for tag, gain in [("market",0), ("cheap_talk",F(1,2))]:
            report = audit.export(s[tag].game).against(s["trust"], at="order")
            self.assertEqual(report.replies["Seller"].gain, gain)
            self.assertEqual(report.replies["Buyer"].gain, 0)
            self.assertEqual(len(report.offers), 2)
            for offer in report.offers:
                self.assertEqual(offer.probability, F(1,2))
                self.assertEqual(offer.advantage("Buy","Pass"),
                                 1 if offer.view[0][-1] == "High" else -1)

    def test_off_path_alternatives_are_available_and_audited(self):
        code = '''
            @game(A)
            def test():
                first = choose(A, "play", (False, True))
                if first:
                    return choose_prize(A)
                return payoff(A=0)
        '''
        prefix = '''
            def choose_prize(p):
                x = choose(p, "prize", (3, 5))
                return payoff(A=x)

            @strategy
            def stay(player, prompt, menu, view):
                return menu[0]

            @strategy
            def partial(player, prompt, menu, view):
                return False
        '''
        symbols = api.load(self.file("test", prefix + code))
        interface = audit.export(symbols["test"].game)
        best = interface.against(symbols["stay"], at="prize")
        self.assertEqual(best.replies["A"].value, 5)
        self.assertIsNone(best.offers[0].values)
        self.assertEqual(best.offers[0].probability, 0)
        with self.assertRaisesRegex(InvalidGame,"illegal action"):
            interface.against(symbols["partial"], at=None)

    def test_mixed_strategy_and_weighted_chance(self):
        s = api.load(LIB / "channel.las")
        interface = audit.export(s["channel"].game)
        report = interface.against(s["patient"], at="send")
        self.assertEqual(interface.histories, 57)
        for result in report.replies.values():
            self.assertEqual(result.baseline, F(-1,2))
            self.assertEqual(result.value, F(5,36))
        self.assertEqual(s["patient"]("A", "send", (False,True), ()),
                         {False:F(2,3), True:F(1,3)})

    def test_three_cards_has_profitable_deviations_until_we_bluff(self):
        s = api.load(LIB / "three_cards.las")
        interface = audit.export(s["three_cards"].game)
        self.assertEqual(interface.histories, 30)
        self.assertEqual(len(interface.decisions), 12)
        mixed = interface.against(s["bluff"], at=None)
        uniform = interface.against(at=None)
        for p, value, gain in [("First", F(-1, 18), F(3, 8)), ("Second", F(1, 18), F(13, 24))]:
            self.assertEqual(mixed.replies[p].baseline, value)
            self.assertEqual(mixed.replies[p].gain, 0)
            self.assertEqual(uniform.replies[p].gain, gain)

    def test_unvalued_form(self):
        s = api.load(LIB / "two_bits.las")
        game = s["two_bits"].game
        outcomes = []
        audit.check(game, terminal=lambda o,u,w,r: outcomes.append((o.result,u)))
        self.assertEqual(outcomes, [(bits,None) for bits in product((False,True),repeat=2)])
        self.assertIsInstance(start(game, "Left").submit(False), Finished)
        with self.assertRaisesRegex(InvalidGame, 'valuation'):
            s["two_bits"].analyze()
        for name, gain in [("coordination",0), ("pennies",2)]:
            report = audit.export(s[name].game).against(s["heads"], at=None)
            self.assertEqual(report.replies["Right"].gain, gain)
        with self.assertRaisesRegex(InvalidGame, "pure valuation"):
            self.load("""
                @form(A)
                def data():
                    return 1
                def scorer(x):
                    return choose("A", "cost", (1,2))
                test=value(data,scorer)
            """)

    def test_truthful_auction_and_continuation(self):
        s = api.load(LIB / "auction.las")
        interface = audit.export(s["auction"].game)
        report = interface.against(s["truthful"], at="bid")
        self.assertEqual(interface.histories, 36)
        self.assertTrue(all(r.gain==0 for r in report.replies.values()))
        self.assertEqual(report.replies["Seller"].baseline, F(5,4))
        upgrade = audit.export(s["upgrade"].game)
        self.assertEqual(upgrade.histories, 88)
        continuation = upgrade.against(s["truthful"], at="bid")
        self.assertEqual(continuation.replies["B"].gain, F(1, 4))
        low = next(o for o in continuation.offers if o.player == "B" and o.view[0][2] == 1)
        self.assertEqual(low.advantage(2, 1), F(1, 2))


class Players(Case):
    def test_external_actions_obey_the_same_nested_type_checks(self):
        game = self.game("""
            action = choose(A, "pick", ((0,), (1,)))
            return payoff(A=action[0], B=0)
        """)
        table = audit.export(game)
        turn = start(game, "A")
        for wrong in [(False,), (1.0,), (True,), (0.0,)]:
            with self.subTest(wrong=wrong):
                with self.assertRaisesRegex(InvalidGame, "illegal answer"):
                    turn.submit(wrong)
                with self.assertRaisesRegex(InvalidGame, "invalid strategy"):
                    table.against(lambda *args: {wrong: 1})
                with self.assertRaisesRegex(InvalidGame, "invalid strategy"):
                    start(game, "B", opponents=lambda *args: {wrong: 1})
        with self.assertRaisesRegex(InvalidGame, "invalid strategy"):
            table.against(lambda *args: None)
        self.assertIsInstance(turn.submit((1,)), Finished)

    def test_interactive_round_has_no_other_reply(self):
        game = api.entry(OLD / "open_bids.las").game
        x = start(game, "B", seed=1)
        self.assertIsInstance(x, Turn)
        self.assertEqual(x.prompt, "bid")
        self.assertEqual([e[1] for e in x.view], ["value"])
        with self.assertRaisesRegex(InvalidGame, "illegal answer"):
            x.submit(False)
        y = x.submit(0)
        self.assertIsInstance(y, Finished)
        self.assertEqual(y.view[-1][:2], ("show","bid"))
        self.assertEqual(y.view[-1][2][0], "A")
        with self.assertRaisesRegex(InvalidGame, "already answered"):
            x.submit(0)
        self.assertNotIn("payoff", repr(y))
        self.assertEqual(start(game, "B", seed=1).submit(0), y)

    def test_blocked_handle_and_terminal_disclosure(self):
        g = self.game("""
            pending = commit((request(A, "vote", (1, 2)),), (A, B))
            x = open_in(pending, (A,), (A,))
            return payoff(A=0,B=0)
        """)
        turn = start(g, "A")
        self.assertEqual(turn.prompt, "commit vote")
        opening = turn.submit(Submission(1))
        self.assertEqual(opening.menu, (QUIT,))
        self.assertEqual(opening.submit(QUIT).view[-1], ("show","vote",("A",None)))
        self.assertEqual(start(g, "B").view[-1], ("show","vote",("A",None)))

    def test_hidden_strategy_inputs_and_illegal_menus(self):
        s = api.load(LIB / 'market.las')
        g = s["market"].game
        buyer = start(g, "Buyer", opponents=s["trust"], seed=8)
        self.assertEqual([e[1] for e in buyer.view], ["claim"])
        with self.assertRaisesRegex(InvalidGame, "choose a player"):
            start(g, "Nobody")
        broken = lambda *args: {"unknown": 1}
        turn = start(g, "Seller", opponents=broken)
        with self.assertRaisesRegex(InvalidGame, "invalid strategy"):
            turn.submit("Low")
        with self.assertRaisesRegex(InvalidGame, "invalid strategy"):
            start(g, "Seller", opponents=broken, verify=True)
        illegal = self.game("""
            n = draw("secret", (0,1))
            choose(A, "bid", upto(n))
            return payoff(A=0,B=0)
        """)
        with self.assertRaisesRegex(InvalidGame, "different next events"):
            start(illegal, "B", verify=True)
