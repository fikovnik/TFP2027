.PHONY: pdf

pdf:
	latexmk -pdf -interaction=nonstopmode main.tex
