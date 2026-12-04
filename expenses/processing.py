"""Pure DataFrame transformations: clean -> enrich -> filter."""
import re
from datetime import datetime

import pandas as pd

# Canonical columns every loader must produce
SCHEMA = ["date", "merchant", "amount", "category", "notes",
          "long", "experience", "home_trip", "personal"]
FLAGS = ["long", "experience", "home_trip", "personal"]


# ── clean ────────────────────────────────────────────────────

def _parse_date(value):
    """Accept real dates (from .numbers) or text like 'November 2026' / '2026-08-16'."""
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return pd.NaT
    if isinstance(value, datetime):
        return pd.Timestamp(value).tz_localize(None) if value.tzinfo else pd.Timestamp(value)
    text = str(value).strip()
    try:
        return pd.to_datetime(text, format="%B %Y")
    except ValueError:
        return pd.to_datetime(text, errors="coerce")


def _to_bool(value):
    if isinstance(value, str):
        return value.strip().lower() in ("true", "yes", "1", "x")
    return bool(value) if pd.notna(value) else False


def clean(df):
    df = df.copy()
    df["date"] = df["date"].map(_parse_date).astype("datetime64[ns]")
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    df["merchant"] = df["merchant"].fillna("").astype(str).str.strip()
    df["category"] = df["category"].fillna("None").astype(str).str.strip().replace("", "None")
    df["notes"] = df["notes"].fillna("").astype(str).str.strip()
    for flag in FLAGS:
        df[flag] = df[flag].map(_to_bool).astype(bool)

    invalid = df["date"].isna() | df["amount"].isna()
    if invalid.any():
        print(f"[expenses] dropped {invalid.sum()} rows with missing/invalid date or amount")
    return df[~invalid].reset_index(drop=True)


# ── enrich ───────────────────────────────────────────────────

def merchant_groups(merchants, mapping):
    """Map raw merchant names to group names.

    1. names that differ only by case/spaces are merged automatically
       (displayed with their most common spelling)
    2. exact matches from mapping["groups"] (the group name itself counts too)
    3. regex matches from mapping["patterns"]
    """
    key = merchants.str.strip().str.replace(r"\s+", " ", regex=True).str.casefold()
    display = merchants.groupby(key).agg(lambda s: s.value_counts().index[0])

    groups = mapping.get("groups", {})
    exact = {raw.strip().casefold(): group for group, raws in groups.items() for raw in raws}
    exact.update({group.casefold(): group for group in groups})  # a group name matches itself
    patterns = [(re.compile(p, re.IGNORECASE), group)
                for group, ps in mapping.get("patterns", {}).items() for p in ps]

    def resolve(k):
        if k in exact:
            return exact[k]
        for rx, group in patterns:
            if rx.search(k):
                return group
        return display[k]

    return key.map({k: resolve(k) for k in key.unique()})


def assign_locations(dates, locations):
    """locations = {name: start date}. Each location lasts until the next one starts;
    anything before the first start belongs to the first location."""
    if not locations:
        return pd.Series("", index=dates.index)
    items = sorted(locations.items(), key=lambda kv: pd.Timestamp(kv[1]))
    result = pd.Series(items[0][0], index=dates.index)
    for name, start in items[1:]:
        result[dates >= pd.Timestamp(start)] = name
    return result


def enrich(df, merchant_mapping, locations=None):
    df = df.copy()
    df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()
    df["year"] = df["date"].dt.year
    df["merchant_group"] = merchant_groups(df["merchant"], merchant_mapping)
    df["location"] = assign_locations(df["date"], locations)
    return df


# ── filter ───────────────────────────────────────────────────

def apply_filters(df, state):
    """Filter by the shared filter state.

    state = {
        "start": "2026-01-01" | None,      # month range, inclusive
        "end": "2026-11-01" | None,
        "categories": [...],               # empty = all
        "merchants": [...],                # merchant groups, empty = all
        "flags": {"personal": "only" | "exclude" | "all", ...},
        "location": "Tampere" | None,      # set by the page, not the sidebar
    }
    """
    if not state:
        return df
    mask = pd.Series(True, index=df.index)
    if state.get("start"):
        mask &= df["month"] >= pd.Timestamp(state["start"])
    if state.get("end"):
        mask &= df["month"] <= pd.Timestamp(state["end"])
    if state.get("categories"):
        mask &= df["category"].isin(state["categories"])
    if state.get("location"):
        mask &= df["location"] == state["location"]
    if state.get("merchants"):
        mask &= df["merchant_group"].isin(state["merchants"])
    for flag, mode in (state.get("flags") or {}).items():
        if mode == "only":
            mask &= df[flag]
        elif mode == "exclude":
            mask &= ~df[flag]
    return df[mask]


# ── aggregations ─────────────────────────────────────────────

def monthly_totals(df):
    """Total per month, with months that have no expenses filled as 0."""
    if df.empty:
        return pd.Series(dtype=float)
    months = pd.date_range(df["month"].min(), df["month"].max(), freq="MS")
    return df.groupby("month")["amount"].sum().reindex(months, fill_value=0.0)


def top_categories(df, n=7):
    """The n biggest categories by total amount (largest first)."""
    return df.groupby("category")["amount"].sum().nlargest(n).index.tolist()
