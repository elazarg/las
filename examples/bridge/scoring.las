# Duplicate score for one board, from the declarer's side.
def penalty(down, factor, vulnerable):
    if factor == 1:
        return down * (100 if vulnerable else 50)
    if vulnerable:
        doubled = 200 + 300 * (down - 1)
    else:
        doubled = 100 + 200 * (down - 1) + 100 * max((0, down - 3))
    return doubled * (factor // 2)


def score(level, trump, factor, vulnerable, tricks):
    extra = tricks - (6 + level)
    if extra < 0:
        return -penalty(-extra, factor, vulnerable)

    rate = 20 if trump in ("C", "D") else 30
    points = factor * (level * rate + (10 if trump == "NT" else 0))
    bonus = 50 if points < 100 else 500 if vulnerable else 300
    if level == 6:
        bonus = bonus + (750 if vulnerable else 500)
    if level == 7:
        bonus = bonus + (1500 if vulnerable else 1000)
    if factor > 1:
        bonus = bonus + 50 * (factor // 2)
        rate = (200 if vulnerable else 100) * (factor // 2)
    return points + bonus + extra * rate


# Law 78B. A difference below 20 is a push, 4000 or more is 24 IMPs.
thresholds = (20, 50, 90, 130, 170, 220, 270, 320, 370, 430, 500, 600,
              750, 900, 1100, 1300, 1500, 1750, 2000, 2250, 2500, 3000, 3500, 4000)


def imps(difference):
    points = len([t for t in thresholds if t <= abs(difference)])
    return points if difference >= 0 else -points
