"""Configuration loader for MP Spending in Context (MPCheckUK).

Reads fixed thresholds, peer-group rules, distance bands, and source URLs
from config.json so all rules are committed prior to running the pipeline.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "config.json"
DEFAULT_DB_PATH = BASE_DIR / "mp_tracker.db"
DEFAULT_JSON_PATH = BASE_DIR / "public" / "data" / "mps.json"
DEFAULT_METHODOLOGY_PATH = BASE_DIR / "public" / "data" / "methodology.json"
DEFAULT_SNAPSHOTS_DIR = BASE_DIR / "data" / "snapshots"
DEFAULT_SAMPLE_CSV_PATH = BASE_DIR / "data" / "sample_ipsa_expenses.csv"

USER_AGENT = "MP-Spending-In-Context/2.0 (+https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/)"
HTTP_TIMEOUT_SECONDS = 25

IPSA_CSV_HEADERS = [
    "MP's Name",
    "Constituency",
    "Category",
    "Expense Type",
    "Short Description",
    "Details",
    "Date",
    "Amount Claimed",
    "Amount Paid",
    "Source URL",
]


def load_config(config_path: Path = CONFIG_PATH) -> dict[str, Any]:
    """Load committed thresholds and peer-group rules from config.json."""
    with config_path.open("r", encoding="utf-8") as fh:
        return json.load(fh)
