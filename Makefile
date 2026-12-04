# `make` renders the figures and builds main.pdf.
# Each figure is an SVG file in figures/ that draw.io can edit. The draw.io command renders it to
# a PDF file. If `drawio` is not in PATH, give its path:
#   make DRAWIO=/Applications/draw.io.app/Contents/MacOS/draw.io
DRAWIO ?= drawio

# figures/board-routed.svg is not a draw.io file. nextpnr-ice40 writes it in `make viz` of
# lean-solution (build/viz/board.routed.svg). Inkscape renders it to a PDF file.
INKSCAPE ?= inkscape

# `make analysis` writes the numbers of lean-snake to analysis.tex as LaTeX commands: the code lines, the
# gates, and the results of `make computer` in lean-solution. Run `make computer` there first.
# `make` does not run it, thus a change of the Lean code does not change the paper. If lean-snake
# is in a different directory, give its path:
#   make analysis LEAN_SNAKE=/path/to/lean-snake
LEAN_SNAKE ?= $(HOME)/Projects/lean-snake

FIGURES := $(patsubst %.drawio.svg,%.pdf,$(wildcard figures/*.drawio.svg)) figures/board-routed.pdf

.PHONY: all figures analysis clean

all: figures
	latexmk -pdf -interaction=nonstopmode main.tex

figures: $(FIGURES)

figures/%.pdf: figures/%.drawio.svg
	$(DRAWIO) -x -f pdf --crop -o $@ $<

figures/board-routed.pdf: figures/board-routed.svg
	$(INKSCAPE) --export-type=pdf --export-filename=$@ $<

analysis:
	out=$$(python3 -I analysis.py $(LEAN_SNAKE)) && printf '%s\n' "$$out" > analysis.tex

clean:
	latexmk -C main.tex
	