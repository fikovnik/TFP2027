# `make` renders the figures and builds main.pdf.
# Each figure is an SVG file in figures/ that draw.io can edit. The draw.io command renders it to
# a PDF file. If `drawio` is not in PATH, give its path:
#   make DRAWIO=/Applications/draw.io.app/Contents/MacOS/draw.io
DRAWIO ?= drawio
FIGURES := $(patsubst %.drawio.svg,%.pdf,$(wildcard figures/*.drawio.svg))

.PHONY: all figures clean

all: figures
	latexmk -pdf -interaction=nonstopmode main.tex

figures: $(FIGURES)

figures/%.pdf: figures/%.drawio.svg
	$(DRAWIO) -x -f pdf --crop -o $@ $<

clean:
	latexmk -C main.tex
	