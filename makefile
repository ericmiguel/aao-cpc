.PHONY: all fetch plot clean

TODAY := $(shell date +%Y-%m-%d)
REF   ?= $(TODAY)
START  = $(shell date -d "$(REF) -15 year" +%Y-%m-%d)

all: fetch plot

fetch:
	uv run aao fetch cdas
	uv run aao fetch gefs
	uv run aao fetch gfs

plot:
	uv run aao plot cdas --start $(START)
	uv run aao plot gefs --init $(REF)
	uv run aao plot gfs --init $(REF)

clean:
	rm -rf data/ plots/
