# LAS examples in LaTeX

Each figure pairs runnable rules with a table computed from the same
file. Use the [style](laslistings.sty) on its own or regenerate one or
all of the [figures](figures.py). The generator reads the example up to
the first local strategy or the end of the file, and reduces consecutive
blank lines to one.

| Figure | Question | Calculation |
|---|---|---|
| [Odds and Evens](../../examples/games/odds.las) | Which deviation does a disclosure enable? | Decision views and exact best replies to uniform play |
| [Auction](../../examples/games/auction.las) | Can identical price distributions hide different losses? | Exact revenue and loss probabilities at `cap=2` |
| [Orchard](../../examples/games/orchard.las) | How does patience affect the comparison? | Four years of harvests under three policy pairs |
| [Teams](../../examples/bridge/teams.las) | How can two tables play the same deal privately? | Three boards and a comparison in international matchpoints |
| [Lead](../../examples/bridge/lead.las) | How much is an early look at dummy worth? | Two policies on the same two layouts, with two or thirteen tricks |

## Include one figure

Run from the repository root. The Python generator uses only the standard
library. Choose `odds`, `auction`, `orchard`, `teams` or `lead`. Omit the name for all five.

~~~sh
python3 -m research.paper.figures odds > odds-figure.tex
~~~

Copy the generated file and `research/paper/laslistings.sty` into the
document directory. Use `\usepackage{laslistings}` in the preamble. In
the document body write `\input{odds-figure}`. The fragment provides its
own figure environment. Reference it with `\ref{fig:las-odds}`. The other
labels follow the same pattern, such as `fig:las-lead`.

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
generated source and run it. The two bridge listings import sibling
modules from [examples/bridge](../../examples/bridge). Keep them with
the listing when running it as a LAS file. Rebuild after editing the
games. Table entries come from LAS. Captions and choices of which
policies to compare are editorial decisions, so check those again when
changing a rule. The orchard table gives partial values. See the
[separate argument](../../docs/orchard.md) for all horizons.
For the bridge layouts, the [opening-lead argument](../../docs/bridge.md#what-is-an-early-look-worth)
also proves optimality beyond the two policies in the figure.
