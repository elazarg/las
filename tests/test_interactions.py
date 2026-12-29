"""Run the seven earlier hand calculations in research/interaction_checks.py in LAS."""

from fractions import Fraction as F

from las import api, audit
from las.contracts import contract
from .support import Case, LIB


class Interactions(Case):
    def test_lying_cost(self):
        for k in (0, F(1, 3), F(1, 2), 1, 2):
            source = (LIB / "market.las").read_text()
            path = self.file("market", source.replace("sale(Seller, Buyer, 1)",
                                                      f"sale(Seller, Buyer, {k})"))
            tables = api.load(path)
            report = audit.export(tables["market"].game).against(tables["trust"])
            self.assertEqual(report.replies["Seller"].gain, max(1 - k, 0) * F(1, 2))
            self.assertEqual(report.replies["Buyer"].gain, 0)

    def test_hidden_reserve(self):
        program = """
            limit = draw("reserve", (1, 2), to=B)
            bid = choose(A, "bid", upto(limit))
            return payoff(A=bid, B=0)
        """
        self.reject(program, "different next events")
        checked = audit.check(self.game(program.replace("to=B", "to=A")))
        self.assertEqual(checked.histories, 5)

    def test_joint_signal_can_reveal_a_secret(self):
        program = """
            secret = draw("s", (0, 1))
            pad = draw("p", (0, 1), to=B)
            show(B, "hint", (pad + secret) % 2)
            guess = choose(B, "guess", (0, 1), possible=(secret, (0, 1)))
            return payoff(A=0, B=1 if guess == secret else 0)
        """
        self.reject(program, "possible values")
        learn = program.replace("possible=(secret, (0, 1))", "knows=secret")
        self.assertEqual(self.table(learn).analyze().replies["B"].value, 1)
        for only_one in (program.replace(", to=B", ""), program.replace("(pad + secret) % 2", "0")):
            self.assertEqual(self.table(only_one).analyze().replies["B"].value, F(1, 2))

    def test_correlated_fields_are_one_action(self):
        symbols = api.load(LIB / "pairs.las")
        table = audit.export(symbols["pairs"].game)
        self.assertEqual(len(table.decisions), 2)
        independent = table.against()
        joint = table.against(symbols["paired"])
        self.assertEqual(1 - independent.replies["Bob"].value, F(1, 4))
        self.assertEqual(1 - joint.replies["Bob"].value, F(1, 2))
        self.assertEqual(joint.replies["Ana"].gain, 0)

    def test_chance_versus_a_strategic_host(self):
        symbols = api.load(LIB / "doors.las")
        agent = audit.export(symbols["doors"].game)
        automatic = audit.export(symbols["automatic"].game)
        self.assertEqual(len(agent.decisions), 5)
        self.assertEqual(len(automatic.decisions), 2)
        for profile, t in [("first_door", 0), ("switch", F(1, 2)), ("last_door", 1)]:
            for game, chance in [(agent, t), (automatic, F(1, 2))]:
                result = game.against(symbols[profile], at="decision")
                self.assertEqual(result.replies["Guest"].baseline, F(2, 3))
                offer = next(o for o in result.offers if o.view[0][2] == 2)
                self.assertEqual(offer.values["Switch"], F(1, 1 + chance))
                self.assertEqual(offer.probability, F(1 + chance, 3))

    def test_surcharge(self):
        self.reject("""
            a, b = collect(request(A, "bid", upto(2)), request(B, "bid", upto(2)))
            pay("C", A if a >= b else B, "Bank", min((a, b)) + 1)
            return payoff(A=0, B=0)
        """, r"(?s)unfunded.*C A has 2, short by 1.*A.bid=2, B.bid=2",
                    funds='@fund("C", A=2, B=2, Bank=0)')

    def test_prize_and_duration_need_a_joint_result(self):
        results = []
        for condition in ("==", "!="):
            module = api.load(self.file("prize", f"""
                @form(A)
                def wait():
                    duration = draw("length", (1, 2))
                    return record(periods=duration, prize=2 if duration {condition} 1 else 0)

                def score(result):
                    worth = result.prize
                    for i in range(result.periods):
                        worth = worth / 2
                    return payoff(A=worth)

                prize = value(wait, score)
            """))
            results.append((contract(module["wait"].game),
                            module["prize"].analyze().replies["A"].baseline))
        early, late = results
        self.assertIsNotNone(early[0].difference(late[0]))
        self.assertEqual((early[1], late[1]), (F(1, 2), F(1, 4)))
