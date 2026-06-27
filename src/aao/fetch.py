"""Data download module for AAO meteorological index files from CPC.

Fetches the four Antarctic Oscillation (AAO) index files from
https://ftp.cpc.ncep.noaa.gov/cwlinks/ and saves them to the data/ directory.
"""

import logging
from pathlib import Path
from typing import Literal

import httpx
from httpx import URL
from httpx import Client

from aao.process import CDAS_FILE
from aao.process import GEFS_FILE
from aao.process import GFS_FILE

# Base URL for CPC climate indices
CPC_BASE_URL = URL("https://ftp.cpc.ncep.noaa.gov/cwlinks/")

# AAO data files to download
AAO_FILES = [
    "norm.daily.aao.cdas.z700.19790101_current.csv",
    "norm.daily.aao.gefs.z700.120days.csv",
    "norm.daily.aao.gfs.z700.120days.csv",
]

DOWNLOAD_CHUNK_SIZE: int = 1024 * 1024

logger = logging.getLogger(__name__)

AAO_FILENAMES: dict[Literal["cdas", "gefs", "gfs"], Path] = {
    "cdas": CDAS_FILE,
    "gefs": GEFS_FILE,
    "gfs": GFS_FILE,
}


def download_file(
    client: Client,
    url: URL | str,
    dest_path: Path,
    *,
    chunk_size: int = DOWNLOAD_CHUNK_SIZE,
) -> None:
    """Download a single file with streaming support.

    Args:
        client: An httpx Client instance.
        url: Full URL of the file to download.
        dest_path: Local path where the file should be saved.
        chunk_size: Size of chunks for streaming download (default 1 MiB).

    Raises:
        httpx.HTTPStatusError: If the HTTP request fails.
    """
    logger.info("Downloading %s...", dest_path.name)
    with client.stream("GET", url) as response:
        response.raise_for_status()
        with dest_path.open("wb") as f:
            for chunk in response.iter_bytes(chunk_size=chunk_size):
                f.write(chunk)
    size_mb = dest_path.stat().st_size / (1024 * 1024)
    logger.info("Saved %s (%.1f MiB)", dest_path, size_mb)


def download_source(source: Literal["cdas", "gefs", "gfs"], data_dir: Path) -> None:
    """Download one AAO CSV file from CPC to the data directory.

    Looks up the filename for *source* (``"cdas"``, ``"gefs"``, or
    ``"gfs"``), builds the full URL from ``CPC_BASE_URL``, creates the
    data directory if needed, and streams the file to disk via
    ``download_file``.  Side-effect only — raises on HTTP error.

    Args:
        source: One of ``"cdas"``, ``"gefs"``, ``"gfs"`` — selects which
            AAO file to download.
        data_dir: Local directory to save the file into.
    """
    filename = AAO_FILENAMES[source]
    url = f"{CPC_BASE_URL}{filename}"
    dest_path = data_dir / filename
    data_dir.mkdir(parents=True, exist_ok=True)
    with httpx.Client(
        base_url=CPC_BASE_URL,
        timeout=httpx.Timeout(120.0),
        follow_redirects=True,
    ) as client:
        download_file(client, url, dest_path)
