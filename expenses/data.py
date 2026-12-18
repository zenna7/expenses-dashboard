"""Load the expenses table into one canonical DataFrame, cached by file mtime."""
import tomllib
from pathlib import Path

import pandas as pd

from expenses import processing
from expenses.mappings import load_mapping

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.toml"
SAMPLE_PATH = ROOT / "sample" / "expenses_sample.csv"
SAMPLE_INCOME_PATH = ROOT / "sample" / "income_sample.csv"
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
_income_cache = {"key": None, "df": None}
EMPTY_INCOME = pd.DataFrame({"month": pd.Series(dtype="datetime64[ns]"),
                             "source": pd.Series(dtype=str),
                             "amount": pd.Series(dtype=float),
                             "location": pd.Series(dtype=str)})


def load_config():
    if not CONFIG_PATH.exists():
        return {}
    with open(CONFIG_PATH, "rb") as f:
        return tomllib.load(f)


# ── readers ──────────────────────────────────────────────────

def _header(t):
    """First row of a table; header cells ignore stray spaces ("Month " == "Month")."""
    rows = t.rows(values_only=True)
    return [c.strip() if isinstance(c, str) else c for c in rows[0]] if rows else []


def read_numbers(path, sheet="", table="", required=()):
    """Read one table of a .numbers file (first row = header).

    sheet/table pick it by name. Left empty, every page (sheet) and table is searched
    for the first one whose header has all the `required` columns.
    """
    from numbers_parser import Document  # only needed for .numbers files

    doc = Document(path)
    sheets = [doc.sheets[sheet]] if sheet else list(doc.sheets)
    seen = []
    for s in sheets:
        tables = [s.tables[table]] if table else list(s.tables)
        for t in tables:
            header = _header(t)
            seen.append(f"{s.name} / {t.name}: {header}")
            if set(required) <= set(header):
                rows = t.rows(values_only=True)
                df = pd.DataFrame(rows[1:], columns=range(len(header)))
                # keep only columns that have a header (Numbers tables often have empty ones)
                keep = [i for i, h in enumerate(header) if isinstance(h, str) and h]
                return df[keep].set_axis([header[i] for i in keep], axis=1)
    raise ValueError(f"No table with the columns {list(required)} in {Path(path).name}. "
                     "Tables found (page / table: header):\n  " + "\n  ".join(seen))


def read_raw(path, sheet="", table="", required=()):
    path = Path(path)
    if path.suffix == ".numbers":
        return read_numbers(path, sheet, table, required)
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
        required = [src for src, name in columns.items() if name in processing.SCHEMA]
        raw = read_raw(path, sheet, table, required)
        _cache["df"] = prepare(raw, columns, load_mapping(merchants_path), get_locations(config))
        _cache["key"] = key
    return _cache["df"]


def get_income():
    """Return the income DataFrame (long format), or an empty one if not configured.

    Reads config [income] (same file as [data] unless it has its own path),
    otherwise the fake sample data. Only months covered by the expenses are kept.
    """
    config = load_config()
    if config.get("data", {}).get("path"):
        income_cfg = config.get("income")
        if not income_cfg:
            return EMPTY_INCOME
        path = ROOT / income_cfg.get("path", config["data"]["path"])
        sheet, table = income_cfg.get("sheet", ""), income_cfg.get("table", "")
    else:
        path, sheet, table = SAMPLE_INCOME_PATH, "", ""

    expenses = get_data()
    key = (str(path), _mtime(path), _mtime(CONFIG_PATH), _cache["key"])
    if _income_cache["key"] != key:
        raw = read_raw(path, sheet, table, required=["Month", "TOTAL"])
        _income_cache["df"] = processing.clean_income(
            raw, get_locations(config),
            since=expenses["month"].min(), until=expenses["month"].max())
        _income_cache["key"] = key
    return _income_cache["df"]
