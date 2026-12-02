# `make` renders the figures and builds main.pdf.
# Each figure is an SVG file in figures/ that draw.io can edit. The draw.io command renders it to
# a PDF file. If `drawio` is not in PATH, give its path:
#   make DRAWIO=/Applications/draw.io.app/Contents/MacOS/draw.io
DRAWIO ?= drawio

# `make sloc` writes the numbers of lean-snake to sloc.tex as LaTeX commands: the code lines, the
# gates, and the results of `make computer` in lean-solution. Run `make computer` there first.
# `make` does not run it, thus a change of the Lean code does not change the paper. If lean-snake
# is in a different directory, give its path:
#   make sloc LEAN_SNAKE=/path/to/lean-snake
LEAN_SNAKE ?= $(HOME)/Projects/lean-snake

FIGURES := $(patsubst %.drawio.svg,%.pdf,$(wildcard figures/*.drawio.svg))

.PHONY: all figures sloc clean

all: figures
	latexmk -pdf -interaction=nonstopmode main.tex

figures: $(FIGURES)

figures/%.pdf: figures/%.drawio.svg
	$(DRAWIO) -x -f pdf --crop -o $@ $<

sloc:
	out=$$(python3 -I sloc.py $(LEAN_SNAKE)) && printf '%s\n' "$$out" > sloc.tex

clean:
	latexmk -C main.tex
	