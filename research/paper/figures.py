"""Emit portable LaTeX figures from the example sources and their actual results."""

import argparse
from fractions import Fraction
from pathlib import Path
from random import Random
import re

from las import api, audit, evaluation, runtime

GAMES = Path(__file__).resolve().parents[2] / "examples/games"


def source(name):
    text = (GAMES / f"{name}.las").read_text(encoding="utf-8")
    rules, marker, _ = text.partition("\nstrategy ")
    if not marker or r"\end{lstlisting}" in rules:
        raise ValueError(f"check the listing boundary for {name}")
    return re.sub(r"\n{3,}", "\n\n", rules.rstrip())


def number(x):
    if type(x) not in (int, Fraction):
        raise TypeError("expected an exact number")
    return f"${x}$"


def figure(name, header, rows, caption):
    cols = "l" + "r" * (len(header) - 1)

    def line(values):
        assert len(values) == len(header)
        return " & ".join(values) + r" \\"

    return "\n".join([
        r"\begin{figure}[tbp]", r"\centering",
        r"\begin{minipage}{\linewidth}",
        r"\begin{lstlisting}[style=LAS]", source(name), r"\end{lstlisting}",
        r"\bigskip\small",
        r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}" + cols + r"@{}}",
        r"\toprule", line(header), r"\midrule", *map(line, rows), r"\bottomrule",
        r"\end{tabular*}", r"\end{minipage}",
        r"\caption{" + caption + "}", r"\label{fig:las-" + name + "}", r"\end{figure}",
    ])


def odds():
    module = api.load(GAMES / "odds.las")
    rows = []
    for name, label in [("odds", "Joint"), ("hidden", "Hidden"), ("posted", "Posted")]:
        table = module[name]
        summary = audit.check(table.game)
        rounds, = {len(schedule) for schedule in summary.schedules}
        response = table.analyze().replies["Odd"]
        rows.append([label, *map(number, (rounds, summary.decisions["Odd"], response.baseline,
                                          response.value, response.gain))])
    return figure("odds", ["Rules", "Rounds", "Odd's views", "Baseline", "Best reply", "Gain"], rows,
                  "What can Odd gain by moving second? The baseline uses independent "
                  "fair bits. Even stays fair when Odd changes strategy. Only the posted "
                  r"bit lets Odd choose the opposite answer. The \texttt{to} argument "
                  r"delivers it and \texttt{knows} checks that it is known.")


def auction():
    m = api.load(GAMES / "auction.las", parameters={"cap": 2})
    game = m["auction"].game
    uniform = evaluation.evaluate(game, report="loss")
    switch = evaluation.deviate(game, m["truthful"], "A", m["bid_zero"], report="loss")
    rows = []
    for name, law in [("Uniform", uniform), ("Truthful", switch.baseline),
                      ("A bids zero, B truthful", switch.changed)]:
        losses = [law.reports[(i,)] for i in range(3)]
        assert sum(losses) == 1
        rows.append([name, number(law.expected[game.players.index("Seller")]), *map(number, losses)])
    return figure("auction", ["Bids", "Mean price", *(rf"$\Pr(L={i})$" for i in range(3))], rows,
                  r"Does equal revenue imply equal efficiency? Set \texttt{cap} to 2 "
                  r"for the table. Uniform and truthful bids give the same price distribution. "
                  r"The private report $L$ measures the loss from allocating the lot "
                  r"to a bidder who values it less.")


def orchard():
    m = api.load(GAMES / "orchard.las")
    policies = {"Pick": m["every_year"], "Wait": m["wait_for_six"]}
    game, annual = m["orchard"].game, m["yield_per_year"].game
    rows = []
    for north, south in [("Pick", "Pick"), ("Wait", "Wait"), ("Pick", "Wait")]:
        profile = api.profile(game, {"North": policies[north], "South": policies[south]})
        a, b = [runtime.run(g, profile, steps=20, rng=Random(1)) for g in (game, annual)]
        assert a.state == b.state and a.progress.periods == b.progress.periods == 4
        crops = [r.amount for r in a.state.rewards if r.player == "North" and r.stream == "fruit"]
        assert len(crops) == 4
        rows.append([north, south, ", ".join(map(number, crops)),
                     number(a.progress.values[0]), number(b.progress.values[0])])
    return figure("orchard", ["North", "South", "North's harvests", "Subtotal", "Average"], rows,
                  r"Four years in a game with no last year. Pick always harvests. "
                  r"Wait picks only ripe fruit. North's subtotal discounts each later "
                  r"year by a factor of " + number(game.objective.discount) +
                  r". The average counts all four years. Both numbers describe a prefix.")


FIGURES = {"odds": odds, "auction": auction, "orchard": orchard}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", nargs="?", choices=FIGURES, help="default is all three figures")
    parser.add_argument("--document", action="store_true", help="include the LaTeX article wrapper")
    args = parser.parse_args()
    names = [args.name] if args.name else FIGURES
    body = "\n\n".join(FIGURES[name]() for name in names)
    if args.document:
        print(r"\documentclass[11pt]{article}")
        print(r"\usepackage[paperwidth=6.4in,paperheight=7.5in,margin=0.45in]{geometry}")
        print(r"\usepackage[T1]{fontenc}")
        print(r"\IfFileExists{lmodern.sty}{\usepackage{lmodern}}{}")
        print(r"\IfFileExists{inconsolata.sty}{\usepackage{inconsolata}}{}")
        print(r"\usepackage{laslistings}")
        print(r"\pagestyle{empty}")
        print(r"\begin{document}")
    print(body)
    if args.document:
        print(r"\end{document}")


if __name__ == "__main__":
    main()
