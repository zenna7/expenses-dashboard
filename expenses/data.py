"""Load the expenses table into one canonical DataFrame, cached by file mtime."""
import tomllib
from pathlib import Path

import pandas as pd

from expenses import processing
from expenses.mappings import load_mapping

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.toml"
SAMPLE_PATH = ROOT / "sample" / "expenses_sample.csv"
DEFAULT_MERCHANTS = "mappings/merchants.toml"

# source column name -> canonical name (override in config.toml [columns])
DEFAULT_COLUMNS = {
    "Month": "date",
    "Place": "merchant",
    "Expense": "amount",
    "Category": "category",
    "Additional Notes": "notes",
    "Long": "long",
    "Experience": "experience",
    "Home trip": "home_trip",
    "Personal": "personal",
}

# location name -> start date; each lasts until the next one starts
# (override in config.toml [locations])
DEFAULT_LOCATIONS = {
    "Sundsvall": "2000-01-01",
    "Tampere": "2026-08-13",
}

_cache = {"key": None, "df": None}


def load_config():
    if not CONFIG_PATH.exists():
        return {}
    with open(CONFIG_PATH, "rb") as f:
        return tomllib.load(f)


# ── readers ──────────────────────────────────────────────────

def read_numbers(path, sheet="", table=""):
    from numbers_parser import Document  # only needed for .numbers files

    doc = Document(path)
    s = doc.sheets[sheet] if sheet else doc.sheets[0]
    t = s.tables[table] if table else s.tables[0]
    rows = t.rows(values_only=True)
    return pd.DataFrame(rows[1:], columns=rows[0])


def read_raw(path, sheet="", table=""):
    path = Path(path)
    if path.suffix == ".numbers":
        return read_numbers(path, sheet, table)
    if path.suffix == ".csv":
        return pd.read_csv(path, dtype=str, keep_default_na=False)
    raise ValueError(f"Unsupported file type: {path.suffix}")


# ── pipeline ─────────────────────────────────────────────────

def get_locations(config=None):
    config = load_config() if config is None else config
    return config.get("locations", DEFAULT_LOCATIONS)


def prepare(raw, columns, merchant_mapping, locations=None):
    """Rename to the canonical schema, then clean + enrich."""
    df = raw.rename(columns=columns)
    missing = [c for c in processing.SCHEMA if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns {missing}. Found: {list(raw.columns)}")
    df = processing.clean(df[processing.SCHEMA])
    return processing.enrich(df, merchant_mapping, locations)


def _mtime(path):
    return path.stat().st_mtime if path.exists() else None


def get_data():
    """Return the master DataFrame. Re-reads only when a source file changes.

    Uses config.toml if present, otherwise the fake sample data.
    """
    config = load_config()
    data_cfg = config.get("data", {})
    if data_cfg.get("path"):
        path = ROOT / data_cfg["path"]
        sheet, table = data_cfg.get("sheet", ""), data_cfg.get("table", "")
    else:
        path, sheet, table = SAMPLE_PATH, "", ""
    merchants_path = ROOT / config.get("mappings", {}).get("merchants", DEFAULT_MERCHANTS)

    key = (str(path), _mtime(path), _mtime(merchants_path), _mtime(CONFIG_PATH))
    if _cache["key"] != key:
        columns = {**DEFAULT_COLUMNS, **config.get("columns", {})}
        raw = read_raw(path, sheet, table)
        _cache["df"] = prepare(raw, columns, load_mapping(merchants_path), get_locations(config))
        _cache["key"] = key
    return _cache["df"]
