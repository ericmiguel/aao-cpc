"""CLI for the AAO CPC data pipeline."""

import logging
import warnings
from datetime import date
from datetime import datetime
from datetime import timedelta
from datetime import timezone
from pathlib import Path

import typer
from plotnine.exceptions import PlotnineWarning

from aao.fetch import download_source
from aao.plot import plot_cdas_daily
from aao.plot import plot_gefs_forecast
from aao.plot import plot_gfs_forecast
from aao.plot import plot_monthly_index
from aao.process import GEFS_FILE
from aao.process import GFS_FILE
from aao.process import compute_monthly_from_daily
from aao.process import filter_run
from aao.process import get_cdas_context
from aao.process import parse_cdas_csv
from aao.process import parse_gefs_csv
from aao.process import parse_gfs_csv


def today_in_timezone(tz: timezone) -> date:
    """Get today's date in a specific timezone."""
    return datetime.now(tz).date()


BRASILIA_TZ_OFFSET = timedelta(hours=-3)
BRASILIA_TZ = timezone(BRASILIA_TZ_OFFSET, "br/brasilia")
TODAY = today_in_timezone(BRASILIA_TZ)

app = typer.Typer(help="AAO meteorological index data fetcher, processor, and plotter.")

fetch_app = typer.Typer(help="Download AAO data files from CPC.")
plot_app = typer.Typer(help="Generate AAO index plots.")

app.add_typer(fetch_app, name="fetch")
app.add_typer(plot_app, name="plot")

DEFAULT_DATA_DIR = Path("data")
DEFAULT_PLOTS_DIR = Path("plots")

logger = logging.getLogger("cli")


VERBOSITY_DEBUG = 2


def _setup_logging(verbose: int = 0) -> None:
    """Configure root logging level and format based on verbosity count."""
    if verbose >= VERBOSITY_DEBUG:
        level = logging.DEBUG
    elif verbose >= 1:
        level = logging.INFO
    else:
        level = logging.WARNING

    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


@app.callback()
def main(
    _ctx: typer.Context,
    verbose: int = typer.Option(
        0,
        "--verbose",
        "-v",
        count=True,
        help="Increase logging verbosity (up to -vv).",
    ),
    quiet: bool = typer.Option(
        False, "--quiet", "-q", help="Suppress non-error log output."
    ),
) -> None:
    """AAO meteorological index data pipeline."""
    effective_verbosity = max(0, verbose - (1 if quiet else 0))
    _setup_logging(verbose=effective_verbosity)
    # Reduce noise from plotnine internal warnings (e.g. file-saving messages).
    warnings.filterwarnings("ignore", category=PlotnineWarning)


@fetch_app.command("cdas")
def fetch_cdas(
    data_dir: Path = typer.Option(
        DEFAULT_DATA_DIR, "--data-dir", "-d", help="Data directory."
    ),
) -> None:
    """Download CDAS reanalysis file."""
    logger.info("Fetching CDAS reanalysis data...")
    download_source("cdas", data_dir)


@fetch_app.command("gefs")
def fetch_gefs(
    data_dir: Path = typer.Option(
        DEFAULT_DATA_DIR, "--data-dir", "-d", help="Data directory."
    ),
) -> None:
    """Download GEFS forecast file."""
    logger.info("Fetching GEFS forecast data...")
    download_source("gefs", data_dir)


@fetch_app.command("gfs")
def fetch_gfs(
    data_dir: Path = typer.Option(
        DEFAULT_DATA_DIR, "--data-dir", "-d", help="Data directory."
    ),
) -> None:
    """Download GFS forecast file."""
    logger.info("Fetching GFS forecast data...")
    download_source("gfs", data_dir)


@plot_app.command("cdas")
def plot_cdas(
    data_dir: Path = typer.Option(
        DEFAULT_DATA_DIR, "--data-dir", "-d", help="Data directory."
    ),
    plots_dir: Path = typer.Option(
        DEFAULT_PLOTS_DIR, "--plots-dir", "-p", help="Plots output directory."
    ),
    start: str | None = typer.Option(None, "--start", help="Start date (YYYY-MM-DD)."),
    end: str | None = typer.Option(None, "--end", help="End date (YYYY-MM-DD)."),
) -> None:
    """Plot CDAS daily and monthly index."""

    cdas_daily = parse_cdas_csv(data_dir)
    cdas_monthly = compute_monthly_from_daily(cdas_daily)

    s = date.fromisoformat(start) if start else None
    e = date.fromisoformat(end) if end else None

    logger.info("Generating CDAS plots...")
    plot_monthly_index(cdas_monthly, plots_dir, start=s, end=e)
    plot_cdas_daily(cdas_daily, plots_dir, start=s, end=e)
    logger.info("Saved to %s", plots_dir.absolute())


@plot_app.command("gefs")
def plot_gefs(
    data_dir: Path = typer.Option(
        DEFAULT_DATA_DIR, "--data-dir", "-d", help="Data directory."
    ),
    plots_dir: Path = typer.Option(
        DEFAULT_PLOTS_DIR, "--plots-dir", "-p", help="Plots output directory."
    ),
    init: str = typer.Option(
        str(TODAY), "--init", "-i", help="Init date (YYYY-MM-DD)."
    ),
) -> None:
    """Plot GEFS ensemble forecast."""
    init_date = date.fromisoformat(init)
    cdas_context = get_cdas_context(data_dir, init=init_date)
    gefs = parse_gefs_csv(data_dir / GEFS_FILE)
    gefs = filter_run(gefs, init=init_date)

    logger.info("Generating GEFS forecast plot...")
    plot_gefs_forecast(gefs, plots_dir, cdas_context=cdas_context)
    logger.info("Saved to %s", plots_dir.absolute())


@plot_app.command("gfs")
def plot_gfs(
    data_dir: Path = typer.Option(
        DEFAULT_DATA_DIR, "--data-dir", "-d", help="Data directory."
    ),
    plots_dir: Path = typer.Option(
        DEFAULT_PLOTS_DIR, "--plots-dir", "-p", help="Plots output directory."
    ),
    init: str = typer.Option(
        str(TODAY), "--init", "-i", help="Init date (YYYY-MM-DD)."
    ),
) -> None:
    """Plot GFS deterministic forecast."""
    init_date = date.fromisoformat(init)
    cdas_context = get_cdas_context(data_dir, init=init_date)
    gfs = parse_gfs_csv(data_dir / GFS_FILE)
    gfs = filter_run(gfs, init=init_date)

    logger.info("Generating GFS forecast plot...")
    plot_gfs_forecast(gfs, plots_dir, cdas_context=cdas_context)
    logger.info("Saved to %s", plots_dir.absolute())


if __name__ == "__main__":
    app()
