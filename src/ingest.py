"""
Raw data ingestion script for TripFlow.

This script downloads NYC TLC monthly taxi trip Parquet files
into the local raw data lake.

Example:
    python -m src.ingest
"""

from pathlib import Path
import sys
import requests
import yaml


CONFIG_PATH = Path("config/config.yaml")


def load_config(config_path: Path = CONFIG_PATH) -> dict:
    """Load project configuration from YAML file."""
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(config_path, "r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def build_file_url(base_url: str, taxi_type: str, year: int, month: int) -> str:
    """
    Build NYC TLC Parquet file URL.

    Example:
        yellow_tripdata_2024-01.parquet
    """
    file_name = f"{taxi_type}_tripdata_{year}-{month:02d}.parquet"
    return f"{base_url}/{file_name}"


def build_output_path(raw_data_path: str, taxi_type: str, year: int, month: int) -> Path:
    """
    Build partitioned local raw data path.

    Example:
        data/raw/yellow/year=2024/month=01/yellow_tripdata_2024-01.parquet
    """
    file_name = f"{taxi_type}_tripdata_{year}-{month:02d}.parquet"
    return (
        Path(raw_data_path)
        / taxi_type
        / f"year={year}"
        / f"month={month:02d}"
        / file_name
    )


def download_file(url: str, output_path: Path, chunk_size: int = 1024 * 1024) -> None:
    """
    Download a file using streaming and save it atomically.

    A temporary .part file is used to avoid keeping corrupted partial files
    if the download fails midway.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if output_path.exists() and output_path.stat().st_size > 0:
        print(f"[SKIP] Already exists: {output_path}")
        return

    temp_path = output_path.with_suffix(output_path.suffix + ".part")

    print(f"[DOWNLOAD] {url}")
    print(f"[TARGET]   {output_path}")

    try:
        with requests.get(url, stream=True, timeout=60) as response:
            response.raise_for_status()

            total_bytes = int(response.headers.get("content-length", 0))
            downloaded_bytes = 0

            with open(temp_path, "wb") as file:
                for chunk in response.iter_content(chunk_size=chunk_size):
                    if chunk:
                        file.write(chunk)
                        downloaded_bytes += len(chunk)

                        if total_bytes:
                            percent = downloaded_bytes / total_bytes * 100
                            print(
                                f"\rProgress: {downloaded_bytes / (1024 * 1024):.2f} MB "
                                f"of {total_bytes / (1024 * 1024):.2f} MB "
                                f"({percent:.1f}%)",
                                end="",
                            )

        temp_path.rename(output_path)
        print(f"\n[SUCCESS] Saved: {output_path}")

    except requests.exceptions.RequestException as error:
        if temp_path.exists():
            temp_path.unlink()
        raise RuntimeError(f"Failed to download {url}. Error: {error}") from error


def ingest_raw_data() -> None:
    """Main ingestion function."""
    config = load_config()

    taxi_type = config["data"]["taxi_type"]
    years = config["data"]["years"]
    months = config["data"]["months"]

    raw_data_path = config["paths"]["raw_data"]
    base_url = config["source"]["base_url"]

    print("=" * 80)
    print("TripFlow Raw Data Ingestion")
    print("=" * 80)
    print(f"Taxi type: {taxi_type}")
    print(f"Years: {years}")
    print(f"Months: {months}")
    print("-" * 80)

    for year in years:
        for month in months:
            url = build_file_url(base_url, taxi_type, year, month)
            output_path = build_output_path(raw_data_path, taxi_type, year, month)
            download_file(url, output_path)

    print("-" * 80)
    print("[DONE] Raw ingestion completed successfully.")


if __name__ == "__main__":
    try:
        ingest_raw_data()
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)