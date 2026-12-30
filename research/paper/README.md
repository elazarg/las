# LAS examples in LaTeX

Each figure pairs runnable rules with a table computed from the same
file. Use the [style](laslistings.sty) on its own or regenerate one or
all of the [figures](figures.py). The generator reads the example up to
the first strategy and reduces consecutive blank lines to one.

| Figure | Question | Calculation |
|---|---|---|
| [Odds and Evens](../../examples/games/odds.las) | Which deviation does a disclosure enable? | Decision views and exact best replies to uniform play |
| [Auction](../../examples/games/auction.las) | Can identical price distributions hide different losses? | Exact revenue and loss probabilities at `cap=2` |
| [Orchard](../../examples/games/orchard.las) | How does patience affect the comparison? | Four years of harvests under three policy pairs |

## Include one figure

Run from the repository root. The Python generator uses only the standard
library. Choose `odds`, `auction` or `orchard`. Omit the name for all three.

~~~sh
python3 -m research.paper.figures odds > odds-figure.tex
~~~

Copy the generated file and `research/paper/laslistings.sty` into the
document directory. Use `\usepackage{laslistings}` in the preamble. In
the document body write `\input{odds-figure}`. The fragment provides its
own figure environment. Reference it with `\ref{fig:las-odds}`. The other
labels are `fig:las-auction` and `fig:las-orchard`.

To include only a program from an existing file, use the same package
and write `\lstinputlisting[style=LAS]{odds.las}`. The package defines a
local listing style and leaves the default style alone. It uses
`listings`, `xcolor` and `booktabs`. No shell escape is needed.

## Build a standalone preview

Use a fresh output directory. The preview also uses `geometry`.
Latin Modern and Inconsolata are optional.

~~~sh
mkdir -p out
python3 -m research.paper.figures --document > out/examples.tex
cp research/paper/laslistings.sty out/
(cd out && pdflatex -no-shell-escape -halt-on-error examples.tex)
~~~

The [tests](../../tests/test_paper.py) extract each listing from the
generated source and run it independently. Rebuild after editing the
games. Table entries come from LAS. Captions and choices of which
policies to compare are editorial decisions, so check those again when
changing a rule. The orchard table gives partial values. See the
[separate argument](../../docs/orchard.md) for all horizons.
