from contextlib import redirect_stdout, redirect_stderr
from importlib import import_module
from io import StringIO
import json
from unittest.mock import patch

from las import api, cli
from .support import Case, EXAMPLES, LIB, OLD

GAMES = EXAMPLES / "games"


class Commands(Case):
    def run_cli(self, *args, bad=False, inconclusive=False, no_sampler=False):
        out, err = StringIO(), StringIO()
        expected = 4 if no_sampler else 3 if inconclusive else 2 if bad else 0
        with redirect_stdout(out), redirect_stderr(err):
            if expected:
                with self.assertRaises(SystemExit) as exc:
                    cli.main(list(map(str,args)))
                self.assertEqual(exc.exception.code, expected)
                self.assertFalse(out.getvalue())
            else:
                cli.main(list(map(str,args)))
                self.assertFalse(err.getvalue())
        return (err if expected else out).getvalue()

    def test_reachable_policies_and_explicit_deviation(self):
        args = ("evaluate", GAMES / "divide.las")
        self.assertIn("no uniform sampler", self.run_cli(*args, no_sampler=True))
        outcome = self.run_cli(*args, "--strategy", "bargain", "--deviation", "Proposer=halve",
                               "--outcomes")
        self.assertIn("gain from this change 1/4", outcome)
        self.assertNotIn("equilibrium", outcome)
        self.assertIn("Role=strategy", self.run_cli(*args, "--deviation", "halve", bad=True))
        self.assertIn("inconclusive", self.run_cli(*args, "--strategy", "bargain",
                                                 "--max-histories", 1, inconclusive=True))
        posted = self.run_cli("evaluate", GAMES / "odds.las", "--game", "posted",
                              "--deviation", "Odd=react")
        self.assertIn("gain from this change 26", posted)
        self.assertIn("1    (True, True)", self.run_cli("evaluate", LIB / "two_bits.las",
                                                      "--strategy", "heads"))

    def test_play_open_spaces(self):
        with patch("builtins.input", side_effect=["1/0", "too much", "5", "1/3"]):
            text = self.run_cli("play", GAMES / "divide.las", "--player", "Proposer",
                                "--strategy", "bargain")
        self.assertIn("Game complete", text)
        self.assertEqual(text.count("Enter a value in"), 3)
        with patch("builtins.input", side_effect=["1", "1", "1", "50", "50", "0"]):
            text = self.run_cli("play", GAMES / "districts.las", "--player", "Blue",
                                "--strategy", "concentrate")
        self.assertIn("fails spends_exactly", text)
        self.assertIn("Game complete", text)

    def test_describe_without_running(self):
        path = self.file("wait", """
            game wait(A):
                while True:
                    i = 1
                return payoff(A=0)
        """)
        report = json.loads(self.run_cli("describe", path, "--json"))
        self.assertEqual(report["players"], ["A"])
        self.assertEqual(report["procedures"][0]["sites"][0]["kind"], "while")
        self.assertIn("iteration limit 5", self.run_cli("check", path, "--max-iterations", 5,
                                                      inconclusive=True))
        self.assertIn("while True", self.run_cli("describe", path))
        inventory = json.loads(self.run_cli("describe", GAMES / "auction.las", "--json"))
        self.assertEqual(inventory["strategies"], ["truthful", "bid_zero"])
        self.assertEqual(inventory["funds"][-1], {"asset": "Lot", "owner": "Seller", "amount": 1})
        self.assertIn("call", self.run_cli("describe", GAMES / "odds.las", "--json"))

    def test_private_report_laws_and_samples(self):
        file = GAMES / "auction.las"
        flags = ("--report", "loss", "--strategy", "truthful")
        one = self.run_cli("evaluate", file, *flags, "--param", "cap=2", "--deviation", "A=bid_zero")
        self.assertIn("1    (0,)", one)
        self.assertIn("1/9    (1,)", one)
        self.assertIn("3    finished    (0,)", self.run_cli("simulate", file, *flags, "--runs", 3))
        self.assertIn("1    prefix    ()", self.run_cli("simulate", file, *flags, "--steps", 4))
        trace = self.run_cli("simulate", file, "--strategy", "truthful", "--trace")
        self.assertIn("report loss = 0", trace)
        self.assertIn("report", self.run_cli("describe", file))

    def test_parameter_overrides(self):
        file = GAMES / "auction.las"
        small = ("--param", "cap=2")
        output = self.run_cli("analyze", file, *small, "--strategy", "truthful")
        self.assertIn("81 legal histories", output)
        self.assertIn("Nash equilibrium", output)
        data = json.loads(self.run_cli("simulate", file, *small, "--json", "--seed", 0))
        self.assertEqual(data["parameters"], {"cap": 2})
        full = json.loads(self.run_cli("describe", file, *small, "--json"))
        self.assertEqual(full["parameters"]["cap"]["default"], 10**12)
        self.assertEqual(full["parameters"]["cap"]["value"], 2)
        for option in ("cap", "cap=0.5", "cap=1/0", "missing=5", "cap=True", "cap=3"):
            args = small if option == "cap=3" else ()
            self.assertIn("param", self.run_cli("describe", file, *args, "--param", option, bad=True))
        self.assertIn("Same game contract", self.run_cli("compare", file, file, *small,
                                                         "--other-param", "cap=2"))
        self.assertIn("opening funds changed", self.run_cli("compare", file, file, *small,
                                                          "--other-param", "cap=1", bad=True))
        work = self.run_cli("analyze", GAMES / "work.las", "--game", "impatient",
                            "--param", "patience=3/4", "--at", "job")
        self.assertIn("'Slow' 47/16", work)

    def test_search_limits_are_not_verdicts(self):
        for cmd, path, option in [
            ("check", "odds", "--max-steps"),
            ("law", "odds", "--max-histories"),
            ("analyze", "rally", "--max-steps"),
            ("resources", "auction", "--max-histories"),
            ("efg", "auction", "--max-histories"),
        ]:
            n = 0 if cmd == "check" else 2
            with self.subTest(cmd=cmd):
                err = self.run_cli(cmd, GAMES / (path + ".las"), option, n, inconclusive=True)
                self.assertIn("analysis inconclusive", err)
        self.assertIn("positive history limit", self.run_cli("check", GAMES / "odds.las",
                                                            "--max-histories", 0, bad=True))

    def test_simulate_and_stop(self):
        args = ("simulate", GAMES / "rally.las", "--seed", 2, "--runs", 3)
        output = self.run_cli(*args, "--steps", 6, "--trace")
        self.assertIn("2 finished, 1 unfinished", output)
        self.assertIn("Server.serve = 'Left' + Receiver.cover", output)
        self.assertIn("reward Receiver", output)
        self.assertEqual(output, self.run_cli(*args, "--steps", 6, "--trace"))
        empty = self.run_cli(*args, "--steps", 0)
        self.assertIn("0 finished, 3 unfinished", empty)
        self.assertNotIn("payoff", empty)
        self.assertIn("1    (True, True)", self.run_cli("simulate", LIB / "two_bits.las",
                                                      "--strategy", "heads"))

    def test_continuing_objective_and_role_policies(self):
        game = GAMES / "orchard.las"
        default = ("--strategy", "wait_for_six")
        average = ("--game", "yield_per_year")
        pick = ("--policy", "North=every_year")
        sample = ("simulate", game, *default, "--steps", 20)
        self.assertIn("average('fruit')", self.run_cli("describe", game, *average))
        self.assertIn("North 10/9", self.run_cli(*sample))
        self.assertIn("North 3/2", self.run_cli(*sample, *average))
        result = self.run_cli(*sample, *average, *pick)
        self.assertIn("North 2    South 0", result)
        self.assertIn("1 unfinished", result)
        payload = json.loads(self.run_cli(*sample, *average, *pick, "--json"))
        self.assertEqual(payload["runs"][0]["progress"]["values"], {"North": 2, "South": 0})
        self.assertNotIn("utilities", payload["runs"][0])
        for args, explanation in [(pick * 2, "duplicate"), (("--policy", "North"), "Role=strategy"),
                                  (("--policy", "West=every_year"), "player")]:
            self.assertIn(explanation, self.run_cli(*sample, *args, bad=True))
        self.assertIn("human", self.run_cli("play", game, "--player", "North", *pick, bad=True))
        posted = (GAMES / "odds.las", "--game", "posted", "--policy", "Odd=react")
        self.assertIn("Odd    baseline 126", self.run_cli("analyze", *posted))
        self.assertIn("Odd 126", self.run_cli("evaluate", *posted))
        self.assertIn("1    74  126", self.run_cli("law", *posted))

    def test_play_intervals_and_checked_play(self):
        args = ("play", GAMES / "auction.las", "--player", "A", "--seed", 7,
                "--strategy", "truthful")
        with patch("builtins.input", side_effect=["no", "-1", "0"]):
            text = self.run_cli(*args)
        self.assertIn("integer", text)
        self.assertIn("answer bid  0", text)
        self.assertEqual(text.count("show value"), 1)
        self.assertIn("Game complete", text)
        self.assertIn("inconclusive", self.run_cli(*args, "--checked", inconclusive=True))
        path = self.file("off", """
            game off(A):
                win = choose(A, "win", (True, False))
                assert win, "unplayed"
                return payoff(A=1)
        """)
        args = ("play", path, "--player", "A")
        with patch("builtins.input", return_value="1"):
            self.assertIn("Game complete", self.run_cli(*args))
        self.assertIn("unplayed", self.run_cli(*args, "--checked", bad=True))

    def test_commands(self):
        self.assertIn("8 legal histories", self.run_cli("check",LIB/"market.las"))
        self.assertIn("1    (True, True)",self.run_cli("check",LIB/"two_bits.las","--outcomes"))
        self.assertIn("A.bid + B.bid", self.run_cli("rounds",LIB/"auction.las"))
        self.assertIn("2 decision views", self.run_cli("views",LIB/"auction.las","--player","A"))
        self.assertIn("Coin B  needs 1", self.run_cli("resources",LIB/"auction.las"))
        self.assertIn("Coin B  needs 2", self.run_cli("resources",LIB/"auction.las","--game","upgrade"))
        self.assertIn("Nash equilibrium", self.run_cli("analyze",LIB/"market.las","--strategy","trust"))
        self.assertIn("gain 1/2", self.run_cli("analyze",LIB/"market.las","--game","cheap_talk",
                                           "--strategy","trust","--at","claim"))
        self.assertIn("288 legal histories", self.run_cli("analyze", OLD/"fair.las"))
        self.assertIn("Same game contract", self.run_cli("compare",LIB/"auction.las",OLD/"auction.las"))
        self.assertIn("64 and 256", self.run_cli("relink",OLD/"open_bids.las",OLD/"orders.las",
                                             LIB/"orders_split.las"))
        with patch("builtins.input",side_effect=["0", "1"]):
            text=self.run_cli("play",LIB/"market.las","--player","Buyer","--strategy","trust","--seed","2")
            self.assertIn("claim",text)
            self.assertNotIn("quality",text)
            self.assertIn("Game complete",text)

    def test_failures_print_no_valid_output(self):
        for args, reason in [
            (("relink",OLD/"open_bids.las",OLD/"orders.las",LIB/"orders_swapped.las"),"chance weight"),
            (("check",OLD/"committee.las"),"non-player accounts"),
            (("efg",OLD/"committee.las"),"non-player accounts"),
            (("efg",LIB/"two_bits.las"),"valuation"),
            (("analyze",LIB/"two_bits.las"),"valuation"),
            (("analyze",LIB/"market.las","--strategy","quality"),"expected a strategy named 'quality'"),
            (("check",LIB/"sale.las"),"game named"),
            (("play",LIB/"market.las","--player","P"),"choose a player"),
            (("views",LIB/"market.las","--player","P"),"choose a player"),
            (("law",LIB/"market.las","--player","P"),"choose a player"),
        ]:
            with self.subTest(args=args):
                self.assertIn(reason,self.run_cli(*args,bad=True))

    def test_frequencies_and_private_views(self):
        buyer = self.run_cli("law", LIB/"market.las", "--player", "Buyer", "--strategy", "trust")
        self.assertIn("1/2    (('show', 'claim', 'High'), ('answer', 'order', 'Buy'))", buyer)
        self.assertNotIn("quality", buyer)
        form = self.run_cli("law", LIB/"two_bits.las", "--strategy", "heads")
        self.assertIn("1    (True, True)", form)
        cards = self.run_cli("law", LIB/"three_cards.las", "--strategy", "bluff")
        self.assertIn("23/54    1  -1", cards)

    def test_errors_identify_the_source_and_failing_path(self):
        path = self.file("wrong", '''@game(A, B)
def wrong():
    x = draw("secret", (0, 1))
    a, b = simultaneous(choose(A, "prepare", (0, 1)),
                        choose(B, "guess", (True, False), knows=x))
    return payoff(A=a, B=0)
''')
        error = self.run_cli("check", path, bad=True)
        self.assertEqual(error.count("wrong.las:"), 1)
        self.assertIn("wrong.las:5: B.guess", error)
        self.assertIn("possible values (0, 1)", error)
        self.assertIn("path: secret=1", error)
        self.assertIn("wei Pot opened with 0, closed with 20",
                      self.run_cli("check", OLD/"committee.las", bad=True))

    def test_game_tree_roundtrip(self):
        trees=import_module("trials.12.trees")
        for path, game in [(LIB/"channel.las",None),(OLD/"reserve_sale.las",None),
                           (OLD/"two_bits.las","agreement"), (OLD/"fair.las",None)]:
            with self.subTest(path=path):
                n,_=trees.compare(api.entry(path,game).game)
                self.assertGreater(n,0)
        fractional=self.file("half",'''
            @game(Left,Right)
            def half():
                x = draw("weather", (0,1), weights=(1,2))
                return payoff(Left=x/3, Right=-x/3)
        ''')
        self.assertEqual(trees.compare(api.entry(fractional).game), (2,0))
        text=self.run_cli("efg",fractional)
        self.assertIn('1/3',text)
        self.assertIn('-1/3',text)
