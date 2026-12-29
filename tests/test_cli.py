from contextlib import redirect_stdout, redirect_stderr
from importlib import import_module
from io import StringIO
from unittest.mock import patch

from las import api, cli
from .support import Case, LIB, OLD


class Commands(Case):
    def run_cli(self, *args, bad=False):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            if bad:
                with self.assertRaises(SystemExit) as exc:
                    cli.main(list(map(str,args)))
                self.assertEqual(exc.exception.code,2)
                self.assertFalse(out.getvalue())
            else:
                cli.main(list(map(str,args)))
                self.assertFalse(err.getvalue())
        return (err if bad else out).getvalue()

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
            (("analyze",LIB/"market.las","--strategy","quality"),"@strategy"),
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
