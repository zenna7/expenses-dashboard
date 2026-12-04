import pandas as pd
import pytest

from expenses import processing
from expenses.data import DEFAULT_COLUMNS, SAMPLE_PATH, prepare, read_raw

MAPPING = {"groups": {"IKEA": ["IKEA Cusine"]}, "patterns": {"Supermarket K": ["^k-?market"]}}


@pytest.fixture(scope="module")
def df():
    return prepare(read_raw(SAMPLE_PATH), DEFAULT_COLUMNS, MAPPING)


def test_schema_and_types(df):
    assert set(processing.SCHEMA) <= set(df.columns)
    assert pd.api.types.is_datetime64_any_dtype(df["date"])
    assert pd.api.types.is_float_dtype(df["amount"])
    for flag in processing.FLAGS:
        assert df[flag].dtype == bool


def test_month_parsing(df):
    assert pd.Timestamp("2026-11-01") in set(df["date"])
    august = df[df["month"] == "2026-08-01"]
    assert set(august["date"]) == {pd.Timestamp("2026-08-01"), pd.Timestamp("2026-08-16")}


def test_case_variants_merged_automatically(df):
    lidl = df[df["merchant"].str.casefold() == "lidl"]
    assert lidl["merchant_group"].nunique() == 1


def test_mapping_groups_and_patterns(df):
    ikea = df[df["merchant"].str.casefold().isin(["ikea", "ikea cusine"])]
    assert set(ikea["merchant_group"]) == {"IKEA"}
    kmarket = df[df["merchant"].str.casefold() == "k-market"]
    assert set(kmarket["merchant_group"]) == {"Supermarket K"}


def test_filters(df):
    state = {"start": "2026-01-01", "end": "2026-03-01", "categories": ["Groceries"],
             "flags": {"personal": "exclude"}}
    out = processing.apply_filters(df, state)
    assert not out.empty
    assert out["month"].between("2026-01-01", "2026-03-01").all()
    assert (out["category"] == "Groceries").all()
    assert not out["personal"].any()
    assert processing.apply_filters(df, {"flags": {"personal": "only"}})["personal"].all()


def test_locations():
    raw = read_raw(SAMPLE_PATH)
    df = prepare(raw, DEFAULT_COLUMNS, MAPPING,
                 {"Sundsvall": "2000-01-01", "Tampere": "2026-08-13"})
    august = df[df["month"] == "2026-08-01"]
    assert set(august[august["date"].dt.day < 13]["location"]) == {"Sundsvall"}
    assert set(august[august["date"].dt.day >= 13]["location"]) == {"Tampere"}
    assert (df[df["date"] < "2026-08-01"]["location"] == "Sundsvall").all()
    assert (df[df["date"] >= "2026-09-01"]["location"] == "Tampere").all()
    tampere = processing.apply_filters(df, {"location": "Tampere"})
    assert tampere["month"].min() == pd.Timestamp("2026-08-01")
