"""Bridge through the public referee, player and analyzer interfaces."""

from collections import Counter
from fractions import Fraction as F
from itertools import product
import json
from math import comb
from random import Random
from unittest import TestCase

from las import api, audit, interchange, limits, play, runtime, spaces
from las.kernel import Draw, InvalidGame
from las.values import last, record
from .support import EXAMPLES

BRIDGE = EXAMPLES / "bridge"
SEATS = ("North", "East", "South", "West")
DECK = tuple(r + s for s in "CDHS" for r in "23456789TJQKA")
BIDS = tuple(str(i) + s for i in range(1, 8) for s in ("C", "D", "H", "S", "NT"))
VUL = ("Neither", "NS", "EW", "Both", "NS", "EW", "Both", "Neither",
       "EW", "Both", "Neither", "NS", "Both", "Neither", "NS", "EW")


def next_turn(pos):
    while isinstance(pos, runtime.Referee) and not pos.decisions:
        pos = pos.advance()
    return pos


def answer(pos, action):
    turn, = pos.decisions
    return next_turn(pos.advance({turn.player: action}))


def auction(pos, calls):
    for move in calls:
        pos = answer(pos, move)
    return pos


def observed(view, label):
    return [data for kind, name, data in view if kind == "show" and name == label]


class Bridge(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = api.load(BRIDGE / "bridge.las")
        cls.game = cls.rules["bridge"].game
        cls.hands = tuple(DECK[i::4] for i in range(4))
        pos = runtime.begin(cls.game)
        for hand in cls.hands:
            pos = pos.advance(hand)
        cls.start = next_turn(pos)

    def test_four_private_hands_and_one_uniform_deal(self):
        pos = runtime.begin(self.game)
        count = 1
        for seat, hand in enumerate(self.hands):
            self.assertIsInstance(pos.event, Draw)
            n = comb(52 - 13 * seat, 13)
            count *= n
            self.assertEqual(pos.event.law.size, n)
            self.assertEqual(pos.event.law[0][1], F(1, n))
            with self.assertRaises(spaces.IllegalAction):
                pos.advance(hand[::-1])
            if seat > 0:
                with self.assertRaises(spaces.IllegalAction):
                    pos.advance(self.hands[0])
            pos = pos.advance(hand)
        self.assertEqual(pos.event.name, "board")
        pos = pos.advance()
        for seat, hand in enumerate(self.hands):
            self.assertEqual(pos.event.audience, (SEATS[seat],))
            self.assertEqual(pos.event.value, hand)
            pos = pos.advance()
        self.assertEqual(count, 53644737765488792839237440000)
        for player, hand in zip(SEATS, self.hands):
            view = pos.state.views[player]
            self.assertEqual([label for _, label, _ in view], ["board", "hand"])
            self.assertEqual(last(view, "hand"), hand)
        with self.assertRaises(limits.Inconclusive):
            audit.check(self.game)

    def test_dealer_vulnerability_and_four_opening_passes(self):
        for number in range(1, 18):
            game = api.entry(BRIDGE / "bridge.las", parameters={"board": number}).game
            dealer = (number - 1) % 4
            pos = runtime.run(game, rng=Random(number), steps=9)
            self.assertEqual(last(pos.decisions[0].view, "board"),
                             record(number=number, dealer=SEATS[dealer], vulnerable=VUL[(number-1) % 16]))
            for i in range(4):
                turn, = pos.decisions
                self.assertEqual((turn.player, turn.menu), (SEATS[(dealer + i) % 4], ("Pass",) + BIDS))
                pos = answer(pos, "Pass")
            self.assertEqual(pos.utilities, (0, 0, 0, 0))
            self.assertEqual(pos.outcome.rounds, 4)
            for _, view in pos.outcome.views:
                self.assertEqual(observed(view, "passed out"), [True])
                self.assertFalse(observed(view, "dummy") or observed(view, "played"))
        with self.assertRaisesRegex(InvalidGame, "board >= 1"):
            api.entry(BRIDGE / "bridge.las", parameters={"board": 0}).game

    def test_doubling_rights_higher_bids_and_passes(self):
        pos = answer(self.start, "1NT")
        self.assertEqual(pos.decisions[0].menu, ("Pass", "Double") + BIDS[5:])
        self.assertFalse(pos.decisions[0].accepts("1NT"))
        partner = answer(pos, "Pass")
        self.assertFalse(partner.decisions[0].accepts("Double"))
        doubled = auction(partner, ["Pass", "Double"])
        self.assertEqual(doubled.decisions[0].menu, ("Pass", "Redouble") + BIDS[5:])
        self.assertFalse(answer(doubled, "Pass").decisions[0].accepts("Redouble"))
        redoubled = auction(doubled, ["Pass", "Pass", "Redouble"])
        self.assertEqual(redoubled.decisions[0].menu, ("Pass",) + BIDS[5:])
        raised = answer(redoubled, "7NT")
        self.assertEqual(raised.decisions[0].menu, ("Pass", "Double"))
        opening = auction(raised, ["Pass"] * 3)
        self.assertEqual(last(opening.decisions[0].view, "contract"),
                         record(bid="7NT", factor=1, declarer="West", dummy="East"))

    def test_first_bidder_of_final_strain_controls_dummy_after_the_lead(self):
        # North bids hearts first. South wins the auction. North declares.
        calls = ["1H", "1S", "2H", "Double", "Redouble", "Pass", "Pass", "Pass"]
        pos = auction(self.start, calls)
        lead, = pos.decisions
        self.assertEqual((lead.player, lead.prompt, lead.menu), ("East", "opening lead", self.hands[1]))
        self.assertEqual(last(lead.view, "contract"),
                         record(bid="2H", factor=4, declarer="North", dummy="South"))
        self.assertNotIn("dummy", [name for _, name, _ in lead.view])
        lead_played = pos.advance({"East": "3C"})
        self.assertEqual((lead_played.event.name, lead_played.event.value), ("played", ("East", "3C")))
        exposed = lead_played.advance()
        self.assertEqual((exposed.event.name, exposed.event.audience, exposed.event.value),
                         ("dummy", SEATS, self.hands[2]))
        pos = exposed.advance()
        dummy, = pos.decisions
        self.assertEqual((dummy.player, dummy.prompt), ("North", "play dummy"))
        self.assertEqual(dummy.menu, tuple(card for card in self.hands[2] if card.endswith("C")))
        with self.assertRaises(spaces.IllegalAction):
            pos.advance({"North": "3D"})
        with self.assertRaises(InvalidGame):
            pos.advance({"South": "4C"})
        pos = auction(pos, ["4C", "5C", "2C"])
        self.assertEqual(pos.decisions[0].player, "West")
        self.assertEqual(last(pos.decisions[0].view, "trick"), (1, "West"))
        self.assertNotIn("5C", pos.decisions[0].menu)
        self.assertEqual(last(pos.state.views["South"], "dummy"), self.hands[2])
        self.assertFalse(any(kind == "answer" and label != "call"
                             for kind, label, _ in pos.state.views["South"]))

    def test_maximum_auction_is_playable_without_analysis_limits(self):
        calls = (["Pass"] * 3 + [x for bid in BIDS for call in (bid, "Double", "Redouble")
                                for x in (call, "Pass", "Pass")] + ["Pass"])
        self.assertEqual(len(calls), 319)
        pos = auction(self.start, calls)
        contract = last(pos.decisions[0].view, "contract")
        self.assertEqual(contract, record(bid="7NT", factor=4, declarer="West", dummy="East"))
        rng = Random(1)
        while isinstance(pos, runtime.Referee):
            pos = pos.sample(rng)
        self.assertEqual(pos.outcome.rounds, 371)

    def test_every_card_is_played_once_and_winner_leads(self):
        trump_wins = dummy_leads = voids = 0
        for seed, trump in enumerate(("C", "D", "H", "S", "NT")):
            pos = auction(self.start, ["3" + trump] + ["Pass"] * 3)
            rng = Random(seed)
            hands = [list(hand) for hand in self.hands]
            leader, tricks = 1, 0
            for i in range(13):
                trick = []
                dummy_leads += leader == 2
                for offset in range(4):
                    seat = (leader + offset) % 4
                    turn, = pos.decisions
                    self.assertEqual(turn.player, SEATS[0 if seat == 2 else seat])
                    hand = hands[seat]
                    following = [c for c in hand if trick and c[1] == trick[0][1]]
                    voids += bool(offset and not following)
                    self.assertEqual(list(turn.menu), following or hand)
                    card = rng.choice(turn.menu)
                    trick.append(card)
                    hand.remove(card)
                    pos = answer(pos, card)
                # Order all four cards by eligibility and then rank.
                def order(j):
                    r, s = trick[j]
                    return s == trump, s == trick[0][1], "23456789TJQKA".index(r)
                win = max(range(4), key=order)
                trump_wins += trick[win][1] != trick[0][1]
                leader = (leader + win) % 4
                tricks += leader % 2 == 0
                state = pos.state if isinstance(pos, runtime.Referee) else pos.outcome
                self.assertEqual(last(dict(state.views)["East"], "trick"), (i + 1, SEATS[leader]))
            self.assertEqual(hands, [[], [], [], []])
            self.assertEqual(pos.utilities, (pos.utilities[0], -pos.utilities[0]) * 2)
            for name, view in pos.outcome.views:
                self.assertEqual(observed(view, "hand"), [self.hands[SEATS.index(name)]])
                self.assertEqual(observed(view, "dummy"), [self.hands[2]])
                self.assertEqual(last(view, "declarer tricks"), tricks)
                self.assertCountEqual([c for seat, c in observed(view, "played")], DECK)
        self.assertTrue(trump_wins and dummy_leads and voids)

    def test_raw_scores_against_law_77_tables(self):
        score = api.load(BRIDGE / "scoring.las")["score"].value
        base = {"C": (20, 40, 60, 80, 100, 120, 140), "H": (30, 60, 90, 120, 150, 180, 210),
                "NT": (40, 70, 100, 130, 160, 190, 220)}
        base.update(D=base["C"], S=base["H"])
        for level, trump, factor, vul in product(range(1, 8), base, (1, 2, 4), (False, True)):
            # Make a row of 14 expected scores, ordered by number of tricks.
            down = ((200,) + (300,) * 12 if vul else (100, 200, 200) + (300,) * 10)
            if factor == 1:
                down = ((100 if vul else 50),) * 13
            if factor == 4:
                down = tuple(2 * x for x in down)
            points = base[trump][level - 1] * factor
            over = {1: base[trump][1] - base[trump][0], 2: (100, 200)[vul],
                    4: (200, 400)[vul]}[factor]
            made = (points + ((300, 500)[vul] if points >= 100 else 50)
                    + {1: 0, 2: 50, 4: 100}[factor]
                    + {6: (500, 750)[vul], 7: (1000, 1500)[vul]}.get(level, 0))
            row = ([-sum(down[:n]) for n in range(level + 6, 0, -1)]
                   + [made + n * over for n in range(8 - level)])
            with self.subTest(level=level, trump=trump, factor=factor, vulnerable=vul):
                self.assertEqual([score(level, trump, factor, vul, i) for i in range(14)], row)

    def test_play_one_seat_and_replay_full_board(self):
        practice = self.rules["practice"]
        turn = play.start(self.game, "North", opponents=practice, seed=7)
        self.assertEqual(turn.prompt, "call")
        self.assertEqual(observed(turn.view, "dummy"), [])
        turn = turn.submit("1NT")
        prompts = Counter()
        while isinstance(turn, play.Turn):
            prompts[turn.prompt] += 1
            self.assertEqual(len(observed(turn.view, "dummy")), 1)
            turn = turn.submit(turn.menu[0])
        self.assertEqual(prompts, {"play": 13, "play dummy": 13})
        self.assertEqual(last(turn.view, "NS score"), 90)

        run = interchange.sample(self.game, practice, rng=Random(7))
        result = interchange.replay(self.game, json.loads(json.dumps(run)), practice)
        self.assertEqual(result.utilities, (70, -70, 70, -70))
        self.assertEqual(runtime.reports(result.outcome, "score"), (70,))
        self.assertEqual(result, runtime.run(self.game, practice, rng=Random(7)))

    def test_opening_information_changes_one_decision(self):
        m = api.load(BRIDGE / "lead.las")
        histories = []
        for game, best in (("lead", 1), ("exposed", 2)):
            table = m[game].game
            worlds = Counter()

            def terminal(outcome, scores, mass, rounds):
                view = dict(outcome.views)["East"]
                dummy = last(view, "dummy")
                card = last(view, "opening lead")
                self.assertEqual(("show", "peek", dummy) in view, game == "exposed")
                self.assertEqual(scores[1], 2 if card[1] != dummy[0][1] else 0)
                self.assertEqual((mass, len(rounds)), (F(1, 2), 8))
                worlds[dummy, tuple(observed(view, "played")), scores] += 1

            checked = audit.check(table, terminal=terminal, timing=True)
            self.assertEqual(checked.histories, 16)
            histories.append(worlds)
            result = audit.export(table).against(at="opening lead")
            self.assertEqual((result.replies["East"].baseline, result.replies["East"].value),
                             (1, best))
            self.assertEqual(len(result.offers), best)
            for offer in result.offers:
                self.assertEqual(offer.player, "East")
                self.assertEqual(offer.probability, F(1, best))
                if game == "lead":
                    self.assertEqual(offer.values, {"2C": 1, "2D": 1})
                else:
                    s = last(tuple(offer.view), "peek")[0][1]
                    self.assertEqual(offer.values, {"2C": 2 * (s == "D"), "2D": 2 * (s == "C")})
        self.assertEqual(*histories)


class TeamDuplicate(TestCase):
    def test_rooms_share_the_deal_and_keep_separate_transcripts(self):
        m = api.load(BRIDGE / "teams.las")
        room_a, room_b = m["open_room"], m["closed_room"]
        hands = tuple(DECK[i:i + 13] for i in range(0, 52, 13))
        root = runtime.begin(m["teams"].game)
        for hand in hands:
            root = root.advance(hand)
        root = next_turn(root)
        for room in (room_a, room_b):
            self.assertEqual([last(root.state.views[p], "hand") for p in room], list(hands))

        def compare(bid, other, swing):
            pos = root
            transcript = []
            batches = Counter()
            while isinstance(pos, runtime.Referee):
                answers = {}
                batches[len(pos.decisions)] += 1
                for turn in pos.decisions:
                    self.assertFalse(observed(turn.view, "comparison"))
                    if turn.player in room_a:
                        transcript.append(turn)
                    if turn.prompt == "call":
                        first = {"RedN": "1NT", "BlueN": bid}
                        answers[turn.player] = first.get(turn.player, "Pass")
                    else:
                        answers[turn.player] = turn.menu[0]
                pos = next_turn(pos.advance(answers))
            expected = (record(board=1, open_ns=-350, closed_ns=other, red=swing),)
            for p, view in pos.outcome.views:
                self.assertEqual(last(view, "comparison"), expected)
                self.assertEqual(last(view, "Red IMPs"), swing)
                if p in room_b and bid == "Pass":
                    self.assertFalse(observed(view, "dummy") or observed(view, "played"))
            self.assertEqual(pos.utilities, tuple(swing if p in m["red"] else -swing
                                                  for p in m["players"]))
            return transcript, batches

        # East takes every trick at NT, South takes every trick with hearts as trumps.
        shared, both = compare("4H", 510, -13)
        alone, one = compare("Pass", 0, -8)
        self.assertEqual(both, {2: 56})
        self.assertEqual(one, {2: 4, 1: 52})
        self.assertEqual(shared, alone)

    def test_imp_scale_at_every_boundary(self):
        imps = api.load(BRIDGE / "scoring.las")["imps"].value
        upper = (10, 40, 80, 120, 160, 210, 260, 310, 360, 420, 490, 590,
                 740, 890, 1090, 1290, 1490, 1740, 1990, 2240, 2490, 2990, 3490, 3990)
        self.assertEqual(imps(0), 0)
        for sign in (1, -1):
            for points, ceiling in enumerate(upper):
                self.assertEqual(imps(sign * ceiling), sign * points)
                self.assertEqual(imps(sign * (ceiling + 10)), sign * (points + 1))
            self.assertEqual(imps(sign * 15200), sign * 24)

    def test_three_boards_redeal_and_only_compare_at_the_end(self):
        m = api.load(BRIDGE / "teams.las", parameters={"boards": 3})
        game = m["teams"].game
        compared = []
        def check(before, after):
            if before.decisions:
                self.assertFalse(compared)
            if getattr(before.event, "name", "") == "comparison":
                compared.append(before.event.value)
        match = runtime.run(game, m["practice"], rng=Random(7), observe=check)
        self.assertEqual(len(compared), 1)
        self.assertEqual(runtime.reports(match.outcome, "swing"), (-1, 0, 6))
        self.assertEqual(match.utilities, (5, -5, 5, -5, -5, 5, -5, 5))
        views = dict(match.outcome.views)
        for a, b in zip(m["open_room"], m["closed_room"]):
            hands = observed(views[a], "hand")
            self.assertEqual(len(set(hands)), 3)
            self.assertEqual(hands, observed(views[b], "hand"))
            self.assertEqual(observed(views[a], "comparison"), compared)
        with self.assertRaisesRegex(InvalidGame, "boards >= 1"):
            api.entry(BRIDGE / "teams.las", parameters={"boards": 0}).game
