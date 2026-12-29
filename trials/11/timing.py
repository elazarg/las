"""Follow-up: explicit schedules, rejection checks, and comparison with the old front end."""
from fractions import Fraction as F
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory

from las import blocks, schedule
from las.kernel import InvalidGame, explore
from las.language import schedules
from las.participation import export

signature = import_module("trials.10.development").signature
ROOT = Path("examples/las")


def control(tmp):
    # Replace both robot threads by six explicit rounds. Neither branch ever
    # sees the other's secret, so the two versions should agree exactly.
    src = (ROOT / "corridor.las").read_text()
    body = src[src.index("def points"):src.index("# Scores")]
    baseline = '''
from choices import optional

def begin(p, audience, name, menu, active):
    if active:
        return commit((request(p, name, menu),), audience)
    optional(p, "commit t", ())
    show(audience, "committed", ((p, False),))
    return None

def finish(p, audience, token):
    if token == None:
        optional(p, "open t", ())
        show(audience, "t", (p, None))
        return None
    opened = open_in(token, (p,))
    return opened[p]

def both(a, b, name, menu, enabled_a, enabled_b):
    audience = (a, b)
    x, y = simultaneous(begin(a, audience, name, menu, enabled_a),
                        begin(b, audience, name, menu, enabled_b))
    left = finish(a, audience, x)
    right = finish(b, audience, y)
    return left, right
''' + body + '''
@game(R1, R2)
def manual():
    a, b = both(R1, R2, "courteous", (True, False), True, True)
    x, y = both(R1, R2, "t", (0, 1, 2), a != None, b != None)
    first = score((a, x), (b, y))
    second = score((b, y), (a, x))
    return payoff(R1=first, R2=second)
'''
    (tmp / "choices.las").write_text((ROOT / "choices.las").read_text())
    path = tmp / "manual.las"
    path.write_text(baseline)
    manual = blocks.entry(path).game
    programs = schedule.load(ROOT / "corridor.las")
    ordered = programs["corridor"].game
    assert signature(manual) == signature(ordered)
    assert schedules(manual) == schedules(ordered)
    print("Six explicit phases matched the scheduled procedures on all 289 paths.")
    for name in ("corridor", "simultaneous_opening"):
        replies = export(programs[name].game).against(at=None).replies
        assert all(r.value == F(1195, 12) and r.baseline == F(-27445, 576)
                   for r in replies.values())
    print("Both schedules and both players: best utility 1195/12 against uniform play.")


def mistakes(tmp):
    program = '''
def decisions(p):
    return choose(p, "bit", (0, 1))

@game(A, B)
def mistakes():
    x, y = schedule(STEPS, left=decisions(A), right=decisions(WHO))
    return payoff(A=x, B=y)
'''
    path = tmp / "mistakes.las"
    for steps, player, expected in [
        ("(left, other)", "B", "existing branches"),
        ("((left, left), right)", "B", "repeated branch"),
        ("(left,)", "B", "schedule ends before right"),
        ("(left, right, right)", "B", "right already returned"),
        ("((left, right),)", "A", "multiple decisions for A"),
    ]:
        path.write_text(program.replace("STEPS", steps).replace("WHO", player))
        try:
            explore(schedule.entry(path).game)
        except InvalidGame as exc:
            assert expected in str(exc), exc
        else:
            raise AssertionError(steps)
    path.write_text(program.replace("STEPS", "(right, left)").replace("WHO", "A"))
    assert len(explore(schedule.entry(path).game)) == 4
    print("Five invalid schedules rejected. The same actor can move in different rounds.")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        mistakes(Path(folder))
        control(Path(folder))
