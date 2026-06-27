"""Data processing module for AAO meteorological index files.

Parses the four AAO data files from CPC and returns clean Polars DataFrames
with consistent date columns and index values.
"""

from datetime import date
from datetime import timedelta
from pathlib import Path

import polars as pl

CDAS_FILE = Path("norm.daily.aao.cdas.z700.19790101_current.csv")
GEFS_FILE = Path("norm.daily.aao.gefs.z700.120days.csv")
GFS_FILE = Path("norm.daily.aao.gfs.z700.120days.csv")

AAO_SENTINEL_THRESHOLD = -900.0
FORECAST_CONTEXT_DAYS = 7
BRIDGE_BUFFER_DAYS = 1


def compute_monthly_from_daily(daily_df: pl.DataFrame) -> pl.DataFrame:
    """Compute monthly means from a daily AAO index DataFrame.

    Args:
        daily_df: DataFrame with 'date' and 'aao_index' columns.

    Returns:
        DataFrame with columns: date (first-of-month), aao_index (monthly mean).
    """
    return (
        daily_df.with_columns(pl.col("date").dt.truncate("1mo").alias("date"))
        .group_by("date")
        .agg(pl.col("aao_index").mean())
        .sort("date")
    )


def parse_cdas_csv(data_dir: Path) -> pl.DataFrame:
    """Parse the CDAS reanalysis daily CSV file.

    Format: year,month,day,aao_index_cdas

    Args:
        data_dir: Directory containing the CSV file.

    Returns:
        Polars DataFrame with columns: date (pl.Date), aao_index (pl.Float64).
    """
    filepath = data_dir / CDAS_FILE

    df = pl.read_csv(filepath)

    df = df.select(
        pl.col("year").cast(pl.Int32),
        pl.col("month").cast(pl.Int32),
        pl.col("day").cast(pl.Int32),
        pl.col("aao_index_cdas").alias("aao_index"),
    ).drop_nulls()

    df = df.with_columns(pl.date("year", "month", "day").alias("date")).select(
        ["date", "aao_index"]
    )

    df = df.filter(pl.col("aao_index") > AAO_SENTINEL_THRESHOLD)

    return df.sort("date")


def parse_gefs_csv(filepath: Path) -> pl.DataFrame:
    """Parse GEFS ensemble forecast CSV into a clean DataFrame.

    The CSV contains columns for lead time, ensemble member, initialization
    time, AAO index, and valid time.  String date columns are converted to
    Polars Date type and the AAO index sentinel values (≤ -900) are removed.

    Args:
        filepath: Path to the downloaded ``norm.daily.aao.gefs.z700.120days.csv`` file.

    Returns:
        DataFrame with columns: valid_time (pl.Date), time (pl.Date),
        aao_index (pl.Float64), member (pl.Int32), lead (pl.Int32).
    """
    df = pl.read_csv(filepath)

    df = df.with_columns(
        pl.col("valid_time").str.strptime(pl.Date, "%Y-%m-%d"),
        pl.col("time").str.strptime(pl.Date, "%Y-%m-%d"),
        pl.col("aao_index").cast(pl.Float64),
        pl.col("member").cast(pl.Int32),
        pl.col("lead").cast(pl.Int32),
    )

    df = df.filter(pl.col("aao_index") > AAO_SENTINEL_THRESHOLD)

    return df


def filter_run(df: pl.DataFrame, *, init: date) -> pl.DataFrame:
    """Filter a forecast DataFrame to rows matching an initialization date.

    Keeps only rows whose ``time`` column equals *init*.  Raises if the
    result is empty — callers should ensure the forecast file contains
    data for the requested date before relying on the output.

    Args:
        df: Forecast DataFrame with a ``time`` column of type pl.Date.
        init: The initialization date to keep (typically ``TODAY``).

    Returns:
        Filtered DataFrame containing only rows where ``time == init``.

    Raises:
        ValueError: If no rows match the given *init* date.
    """
    df = df.filter(pl.col("time") == init)

    if df.is_empty():
        raise ValueError(f"No forecast data for init date {init}")

    return df


def parse_gfs_csv(filepath: Path) -> pl.DataFrame:
    """Parse GFS deterministic forecast CSV into a clean DataFrame.

    The CSV contains columns for lead time, initialization time, AAO index,
    and valid time.  String date columns are converted to Polars Date type
    and the AAO index sentinel values (≤ -900) are removed.

    Args:
        filepath: Path to the downloaded ``norm.daily.aao.gfs.z700.120days.csv`` file.

    Returns:
        DataFrame with columns: valid_time (pl.Date), time (pl.Date),
        aao_index (pl.Float64), lead (pl.Int32).
    """
    df = pl.read_csv(filepath)

    df = df.with_columns(
        pl.col("valid_time").str.strptime(pl.Date, "%Y-%m-%d"),
        pl.col("time").str.strptime(pl.Date, "%Y-%m-%d"),
        pl.col("aao_index").cast(pl.Float64),
        pl.col("lead").cast(pl.Int32),
    )

    df = df.filter(pl.col("aao_index") > AAO_SENTINEL_THRESHOLD)

    return df


def get_cdas_context(data_dir: Path, *, init: date) -> pl.DataFrame:
    """Build a CDAS observation window for the days leading up to *init*.

    Returns the last ``FORECAST_CONTEXT_DAYS + BRIDGE_BUFFER_DAYS`` days of
    CDAS daily data plus the observation on *init*.  This window is used by
    forecast plots to show recent observations as context and to bridge
    the forecast lines from the last real data point.

    Args:
        data_dir: Directory containing the CDAS CSV file.
        init: Reference date.

    Returns:
        DataFrame with columns ``date`` (pl.Date) and ``aao_index`` (pl.Float64)
        covering the context window.
    """
    cdas = parse_cdas_csv(data_dir)
    obs_before = timedelta(days=FORECAST_CONTEXT_DAYS + BRIDGE_BUFFER_DAYS)
    context = cdas.filter(
        (pl.col("date") >= init - obs_before) & (pl.col("date") <= init)
    )
    on_init = cdas.filter(pl.col("date") == init)
    return pl.concat(
        [context, on_init]
    ).unique()  # avoid duplicates if init already in context
