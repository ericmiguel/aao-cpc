"""Plotting module for AAO meteorological index time series.

Generates four publication-ready PNG plots in the plots/ directory:
  1. Monthly historical index (1979-present) with positive/negative shading
  2. Daily CDAS reanalysis with 30-day rolling mean
  3. GEFS forecast ensemble
  4. GFS forecast
"""

import logging
from datetime import date
from pathlib import Path
from typing import Literal

import polars as pl
from plotnine import aes
from plotnine import element_line
from plotnine import element_text
from plotnine import geom_hline
from plotnine import geom_line
from plotnine import geom_point
from plotnine import geom_ribbon
from plotnine import ggplot
from plotnine import ggtitle
from plotnine import labs
from plotnine import scale_color_manual
from plotnine import scale_fill_manual
from plotnine import scale_x_date
from plotnine import scale_y_continuous
from plotnine import theme
from plotnine import theme_minimal

logger = logging.getLogger("plot")


def _common_theme() -> theme:
    """Return a clean, publication-ready theme with subdued grid lines."""
    return theme_minimal() + theme(
        plot_title=element_text(size=10, ha="left", margin={"b": 1}),
        plot_subtitle=element_text(size=8, ha="left", color="#616161"),
        axis_title=element_text(size=8),
        axis_text=element_text(size=8),
        legend_position="bottom",
        legend_direction="horizontal",
        legend_box_just="left",
        legend_justification="left",
        panel_grid_major=element_line(color="#e5e5e5", size=0.3),
        panel_grid_minor=element_line(color="#f0f0f0", size=0.15),
    )


def _filter_date_range(
    df: pl.DataFrame, start: date | None, end: date | None
) -> pl.DataFrame:
    if start is not None:
        df = df.filter(pl.col("date") >= start)
    if end is not None:
        df = df.filter(pl.col("date") <= end)
    return df


def _save_plot(plot, plots_dir: Path, filename: str) -> Path:
    outpath = plots_dir / filename
    plots_dir.mkdir(parents=True, exist_ok=True)
    plot.save(outpath, width=12, height=5, dpi=150)
    logger.info("Saved %s", outpath.name)
    return outpath


def plot_monthly_index(
    monthly_df: pl.DataFrame,
    plots_dir: Path,
    start: date | None = None,
    end: date | None = None,
) -> Path:
    """Plot monthly AAO index with positive/negative shading.

    Args:
        monthly_df: DataFrame with 'date' and 'aao_index' columns.
        plots_dir: Output directory.
        start: Optional start date to filter data (inclusive).
        end: Optional end date to filter data (inclusive).

    Returns:
        Path to the saved PNG file.
    """

    plot_df = _filter_date_range(monthly_df, start, end)

    # Date range for subtitle and filename
    min_date = plot_df["date"].min()
    max_date = plot_df["date"].max()
    date_range = f"{min_date} to {max_date}"
    filename = f"aao_monthly_index_{min_date}_{max_date}.png"

    # Create shaded ribbon data: positive and negative regions
    plot_df = plot_df.with_columns(
        pl.when(pl.col("aao_index") >= 0)
        .then(pl.col("aao_index"))
        .otherwise(0.0)
        .alias("positive"),
        pl.when(pl.col("aao_index") < 0)
        .then(pl.col("aao_index"))
        .otherwise(0.0)
        .alias("negative"),
        pl.lit(0.0).alias("zero"),
    ).to_pandas()

    plot_df["_pos_fill"] = "Positive"
    plot_df["_neg_fill"] = "Negative"
    plot_df["_legend"] = "AAO Index"

    fill_colors = {"Positive": "#2166ac", "Negative": "#b2182b"}
    line_colors = {"AAO Index": "#333333"}

    plot = (
        ggplot(plot_df)
        + geom_ribbon(
            aes(x="date", ymin=0, ymax="positive", fill="_pos_fill"),
            alpha=0.3,
        )
        + geom_ribbon(
            aes(x="date", ymin="negative", ymax=0, fill="_neg_fill"),
            alpha=0.3,
        )
        + geom_line(aes(x="date", y="aao_index", color="_legend"), size=0.5)
        + geom_hline(yintercept=0, linetype="dashed", color="#666666", size=0.4)
        + scale_fill_manual(values=fill_colors, name="")
        + scale_color_manual(values=line_colors, name="")
        + ggtitle("AAO CDAS Monthly Index", subtitle=f"NCEP/CPC | {date_range}")
        + labs(x="", y="", fill="", color="")
        + scale_y_continuous()
        + scale_x_date(
            date_breaks="1 year",
            date_minor_breaks="6 months",
            date_labels="%Y",
        )
        + _common_theme()
    )

    return _save_plot(plot, plots_dir, filename)


def plot_cdas_daily(
    cdas_df: pl.DataFrame,
    plots_dir: Path,
    start: date | None = None,
    end: date | None = None,
) -> Path:
    """Plot daily CDAS AAO index with 30-day rolling mean.

    Args:
        cdas_df: DataFrame with 'date' and 'aao_index' columns.
        plots_dir: Output directory.
        start: Optional start date to filter data (inclusive).
        end: Optional end date to filter data (inclusive).

    Returns:
        Path to the saved PNG file.
    """

    plot_df = _filter_date_range(cdas_df, start, end)

    # Date range for subtitle and filename
    min_date = plot_df["date"].min()
    max_date = plot_df["date"].max()
    date_range = f"{min_date} to {max_date}"
    filename = f"aao_cdas_daily_{min_date}_{max_date}.png"

    # Compute 30-day rolling mean
    plot_df = plot_df.with_columns(
        pl.col("aao_index").rolling_mean(window_size=30).alias("rolling_30d")
    ).to_pandas()

    daily_df = plot_df[["date", "aao_index"]].copy()
    daily_df["_legend"] = "Daily"
    rolling_df = (
        plot_df[["date", "rolling_30d"]]
        .rename(columns={"rolling_30d": "aao_index"})
        .copy()
    )
    rolling_df["_legend"] = "30-day Mean"

    legend_colors = {"Daily": "#b0b0b0", "30-day Mean": "#d73027"}

    plot = (
        ggplot()
        + geom_hline(yintercept=0, linetype="dashed", color="#666666", size=0.4)
        + geom_line(
            aes(x="date", y="aao_index", color="_legend"),
            data=daily_df,
            size=0.2,
            alpha=0.7,
        )
        + geom_line(
            aes(x="date", y="aao_index", color="_legend"),
            data=rolling_df,
            size=0.8,
        )
        + scale_color_manual(values=legend_colors, name="")
        + ggtitle("AAO CDAS Daily Index", subtitle=f"NCEP/CPC | {date_range}")
        + labs(x="", y="", color="")
        + scale_y_continuous()
        + scale_x_date(
            date_breaks="1 year",
            date_minor_breaks="6 months",
            date_labels="%Y",
        )
        + _common_theme()
    )

    return _save_plot(plot, plots_dir, filename)


def _prepare_forecast_context(
    cdas_context: pl.DataFrame,
    group_ids: pl.DataFrame,
    label_col: Literal["member_label", "lead_label"],
    init: date | None = None,
) -> list[pl.DataFrame]:
    """Build context observation parts and bridge rows for forecast plots.

    Extracts the most recent observation date and value from *cdas_context*,
    creates observation rows labelled ``"Obs"`` under *label_col*, and
    prepends a bridge row (at the last observation date) for each unique
    group ID so that every forecast line visually connects to the last real
    data point.

    The bridge is always created, even when *init* already has a CDAS
    observation (``last_date == init``).  In that case the bridge and the
    model's lead-0 row share the same x-coordinate, producing a short
    vertical segment that reflects initialization bias.  This is preferable
    to a visually disconnected line.

    Args:
        cdas_context: CDAS daily DataFrame with ``date`` and ``aao_index`` columns.
        group_ids: Single-column DataFrame containing the unique group
            labels (member numbers, lead times, or ``"Mean"``) to create
            bridge rows for.
        label_col: Column name for the group label in output rows
            (``"member_label"`` or ``"lead_label"``).
        init: Initialization date for the forecast (unused; kept for
            interface compatibility).

    Returns:
        List of DataFrames to concatenate: bridge rows (one per group ID),
        then observation rows.  Empty list when *cdas_context* is empty.
    """
    parts: list[pl.DataFrame] = []
    if len(cdas_context) > 0:
        sorted_ctx = cdas_context.sort("date")
        last_date = sorted_ctx.select("date").row(-1)[0]
        last_val = sorted_ctx.select("aao_index").row(-1)[0]
        obs_part = (
            cdas_context.with_columns(pl.lit("Obs").alias(label_col))
            .rename({"date": "valid_time"})
            .select(["valid_time", "aao_index", label_col])
        )
        if last_val is not None and last_date is not None:
            # Always create the bridge at the last observed date/value so
            # every forecast line visually anchors to the last real data
            # point — even when init already has a CDAS observation.  When
            # init_observed is True, last_date == init and the bridge row
            # sits at the same x as lead-0; plotnine will draw a short
            # vertical segment from CDAS to the model's lead-0 value,
            # which accurately reflects initialization bias and is far
            # preferable to a disconnected line.
            bridge = group_ids.with_columns(
                pl.lit(last_date).alias("valid_time"),
                pl.lit(last_val).alias("aao_index"),
            ).select(["valid_time", "aao_index", label_col])
            parts.append(bridge)
        parts.append(obs_part)
    return parts


def _prepare_gefs_plot_data(
    gefs_df: pl.DataFrame,
    cdas_context: pl.DataFrame,
    init: date,
) -> pl.DataFrame:
    """Merge CDAS context, bridge point, and GEFS members + mean into one DataFrame.

    Each member, the ensemble mean, and the observations share the same
    (valid_time, aao_index, member_label) schema.  A bridge point (at the
    last observation date) is prepended to every forecast member and the
    mean so the lines fan out from the last real data point.
    """
    ens_mean = (
        gefs_df.group_by("valid_time")
        .agg(pl.col("aao_index").mean().alias("aao_index"))
        .with_columns(pl.lit("Mean").alias("member_label"))
    )

    members_labeled = gefs_df.with_columns(
        pl.col("member").cast(pl.Utf8).alias("member_label")
    ).select(["valid_time", "aao_index", "member_label"])

    all_labels = pl.concat(
        [members_labeled.select("member_label"), ens_mean.select("member_label")]
    ).unique()

    parts = _prepare_forecast_context(cdas_context, all_labels, "member_label", init)
    parts.append(members_labeled)
    parts.append(ens_mean)

    return (
        pl.concat(parts)
        .unique(subset=["valid_time", "member_label"], keep="first")
        .sort("valid_time", "member_label")
    )


def _prepare_gfs_plot_data(
    gfs_df: pl.DataFrame,
    cdas_context: pl.DataFrame,
    init: date,
) -> pl.DataFrame:
    """Merge CDAS context, bridge point, and GFS leads into one DataFrame.

    Schema: (valid_time, aao_index, lead_label).  A bridge point is
    prepended to each lead so the forecast lines emerge from the last
    observation.
    """
    leads_labeled = gfs_df.with_columns(
        pl.col("lead").cast(pl.Utf8).alias("lead_label")
    ).select(["valid_time", "aao_index", "lead_label"])

    parts = _prepare_forecast_context(
        cdas_context, leads_labeled.select("lead_label").unique(), "lead_label", init
    )

    parts.append(leads_labeled)

    return (
        pl.concat(parts)
        .unique(subset=["valid_time", "lead_label"], keep="first")
        .sort("valid_time", "lead_label")
    )


def plot_gefs_forecast(
    gefs_df: pl.DataFrame,
    plots_dir: Path,
    cdas_context: pl.DataFrame,
) -> Path:
    """Plot GEFS forecast ensemble with individual members and mean.

    Args:
        gefs_df: DataFrame with 'valid_time', 'aao_index', 'member', 'lead' columns.
        plots_dir: Output directory.
        cdas_context: CDAS daily data for days before init for context.

    Returns:
        Path to the saved PNG file.
    """

    init_date = gefs_df.select(pl.col("time").first()).item()
    filename = f"aao_gefs_forecast_{init_date}.png"
    plot_df = _prepare_gefs_plot_data(gefs_df, cdas_context, init_date).to_pandas()

    obs_df = plot_df[plot_df["member_label"] == "Obs"].copy()
    members_df = plot_df[
        (plot_df["member_label"] != "Mean") & (plot_df["member_label"] != "Obs")
    ].copy()
    mean_df = plot_df[plot_df["member_label"] == "Mean"].copy()

    obs_range = f"{obs_df['valid_time'].min().date()} to {obs_df['valid_time'].max().date()}"

    obs_df["_legend"] = "CDAS"
    members_df["_legend"] = "Members"
    mean_df["_legend"] = "Mean"

    legend_colors = {"CDAS": "#333333", "Mean": "#1a3a5c", "Members": "#a6c8e8"}

    plot = (
        ggplot()
        + geom_hline(yintercept=0, linetype="dashed", color="#666666", size=0.4)
        + geom_line(
            aes(x="valid_time", y="aao_index", color="_legend"),
            data=obs_df,
            size=1.0,
        )
        + geom_line(
            aes(x="valid_time", y="aao_index", group="member_label", color="_legend"),
            data=members_df,
            size=0.2,
            alpha=0.5,
        )
        + geom_line(
            aes(x="valid_time", y="aao_index", color="_legend"),
            data=mean_df,
            size=1.0,
        )
        + geom_point(
            aes(x="valid_time", y="aao_index", color="_legend"),
            data=mean_df,
            size=2,
            show_legend=False,
        )
        + scale_color_manual(values=legend_colors, name="")
        + ggtitle(
            "AAO GEFS Forecast",
            subtitle=f"NCEP/CPC | CDAS {obs_range} | GEFS (00Z) init {init_date}",
        )
        + labs(x="", y="", color="")
        + scale_y_continuous()
        + scale_x_date(date_breaks="3 day", date_labels="%b %d")
        + _common_theme()
    )

    return _save_plot(plot, plots_dir, filename)


def plot_gfs_forecast(
    gfs_df: pl.DataFrame,
    plots_dir: Path,
    cdas_context: pl.DataFrame,
) -> Path:
    """Plot GFS forecast for different lead times.

    Args:
        gfs_df: DataFrame with 'valid_time', 'aao_index', 'lead' columns.
        plots_dir: Output directory.
        cdas_context: CDAS daily data for days before init for context.

    Returns:
        Path to the saved PNG file.
    """

    init_date = gfs_df.select(pl.col("time").first()).item()
    filename = f"aao_gfs_forecast_{init_date}.png"
    plot_df = _prepare_gfs_plot_data(gfs_df, cdas_context, init_date).to_pandas()

    obs_df = plot_df[plot_df["lead_label"] == "Obs"].copy()
    forecast_df = plot_df[plot_df["lead_label"] != "Obs"].copy()

    obs_range = f"{obs_df['valid_time'].min().date()} to {obs_df['valid_time'].max().date()}"

    obs_df["_legend"] = "CDAS"
    forecast_df["_legend"] = "GFS"

    legend_colors = {"CDAS": "#333333", "GFS": "#4575b4"}

    plot = (
        ggplot()
        + geom_hline(yintercept=0, linetype="dashed", color="#666666", size=0.4)
        + geom_line(
            aes(x="valid_time", y="aao_index", color="_legend"),
            data=obs_df,
            size=1,
        )
        + geom_line(
            aes(x="valid_time", y="aao_index", color="_legend"),
            data=forecast_df,
            size=1,
        )
        + geom_point(
            aes(x="valid_time", y="aao_index", color="_legend"),
            data=forecast_df,
            size=2,
            show_legend=False,
        )
        + scale_color_manual(values=legend_colors, name="")
        + ggtitle(
            "AAO GFS Forecast",
            subtitle=f"NCEP/CPC | CDAS {obs_range} | GFS (OOZ) init {init_date}",
        )
        + labs(x="", y="", color="")
        + scale_y_continuous()
        + scale_x_date(date_breaks="3 day", date_labels="%b %d")
        + _common_theme()
    )

    return _save_plot(plot, plots_dir, filename)
