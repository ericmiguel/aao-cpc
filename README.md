# AAO

Fetches, processes, and plots the AAO (Antarctic Oscillation) meteorological index from CPC.

## Installation

```bash
uv sync
```

## Usage with Make

Run the full pipeline (fetch → plot) for today's date:

```bash
make
```

Use `REF` to specify a reference date:

```bash
make REF=2026-06-26
```

Individual steps:

```bash
make fetch    # Download data from CPC
make plot     # Generate PNG charts
make clean    # Remove data/ and plots/
```

`REF` defaults to the current system date.
The CDAS plot starts from 15 years before `REF`.

## CLI Usage

```bash
# Download data
uv run aao fetch cdas
uv run aao fetch gefs
uv run aao fetch gfs

# Generate plots
uv run aao plot cdas [--start YYYY-MM-DD] [--end YYYY-MM-DD]
uv run aao plot gefs [--init YYYY-MM-DD]
uv run aao plot gfs  [--init YYYY-MM-DD]
```
