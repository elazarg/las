# Nine distinct squares. Stop immediately when a line is completed.
squares = range(9)
lines = ((0, 1, 2), (3, 4, 5), (6, 7, 8),
         (0, 3, 6), (1, 4, 7), (2, 5, 8),
         (0, 4, 8), (2, 4, 6))


def wins(cells, mark):
    return any([cells[a] == mark and cells[b] == mark and cells[c] == mark
                for a, b, c in lines])


def vacancies(cells):
    return [i for i in squares if cells[i] == None]


@game(X, O)
def board():
    players = (X, O)
    cells = [None for i in squares]
    for turn in squares:
        mark = players[turn % 2]
        square = choose(mark, "place", vacancies(cells), to=players)
        cells = updated(cells, square, mark)
        if turn >= 4 and wins(cells, mark):
            score = 1 if mark == X else -1
            return payoff(X=score, O=-score)
    return payoff(X=0, O=0)
