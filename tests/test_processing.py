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


def test_partial_months_excluded_from_average():
    df = prepare(read_raw(SAMPLE_PATH), DEFAULT_COLUMNS, MAPPING,
                 {"Sundsvall": "2000-01-01", "Tampere": "2026-08-13"})
    assert processing.partial_months(df, None) == []
    partial = processing.partial_months(df, "Tampere")
    assert partial == [pd.Timestamp("2026-08-01")]
    totals = processing.monthly_totals(processing.apply_filters(df, {"location": "Tampere"}))
    assert processing.monthly_average(totals, partial) == totals.drop(partial).mean()


LOCATIONS = {"Sundsvall": "2000-01-01", "Tampere": "2026-08-13"}


@pytest.fixture(scope="module")
def income():
    from expenses.data import SAMPLE_INCOME_PATH
    return processing.clean_income(read_raw(SAMPLE_INCOME_PATH), LOCATIONS,
                                   since="2025-09-01", until="2026-11-01")


def test_income_long_format(income):
    assert set(income["source"]) == {"Scholarship", "Parents", "Other (sum)"}
    assert income["month"].min() == pd.Timestamp("2025-09-01")   # before tracking: dropped
    assert income["month"].max() == pd.Timestamp("2026-11-01")   # future months dropped
    scholarship = income[income["source"] == "Scholarship"].set_index("month")["amount"]
    assert (scholarship == 1400).all()


def test_income_august_goes_to_tampere(income):
    august = income[income["month"] == "2026-08-01"]
    assert set(august["location"]) == {"Tampere"}
    assert set(income[income["month"] == "2026-07-01"]["location"]) == {"Sundsvall"}


def test_cash_flow(df, income):
    flow, sources = processing.cash_flow(df, income)
    assert sources == ["Scholarship", "Parents", "Other (sum)"]
    assert (flow["income"] == flow[sources].sum(axis=1)).all()
    assert (flow["net"] == flow["income"] - flow["expenses"]).all()
    assert flow["expenses"].sum() == pytest.approx(df["amount"].sum())


def test_remove_flags(df):
    out = processing.apply_filters(df, {"remove": ["personal", "experience"]})
    assert not out["personal"].any() and not out["experience"].any()
    assert len(out) == len(df[~df["personal"] & ~df["experience"]])


def test_monthly_totals_forced_range(df):
    months = pd.date_range("2025-09-01", "2026-11-01", freq="MS")
    only_long = processing.apply_filters(df, {"flags": {"long": "only"}})
    totals = processing.monthly_totals(only_long, months)
    assert list(totals.index) == list(months)
    assert totals.sum() == pytest.approx(only_long["amount"].sum())


def test_category_average_uses_full_months_only(df):
    sundsvall = processing.apply_filters(prepare(read_raw(SAMPLE_PATH), DEFAULT_COLUMNS, MAPPING,
                                                 LOCATIONS), {"location": "Sundsvall"})
    partial = [pd.Timestamp("2026-08-01")]
    avg = processing.category_average(sundsvall, partial)
    assert avg["Rent"] == pytest.approx(450)   # rent every full month, August half ignored
    full = sundsvall[~sundsvall["month"].isin(partial)]
    assert avg.sum() == pytest.approx(full["amount"].sum() / full["month"].nunique())


def test_every_category_has_a_fixed_colour(df):
    from expenses.settings import CATEGORY_COLORS, REST
    assert set(df["category"]) <= set(CATEGORY_COLORS)
    assert REST not in CATEGORY_COLORS          # the grouping label never clashes with a category
    assert len(set(CATEGORY_COLORS.values())) == len(CATEGORY_COLORS)  # no two share a colour


def test_stay_slots_start_in_august():
    sundsvall = pd.date_range("2025-09-01", "2026-08-01", freq="MS")
    assert processing.stay_slots(sundsvall) == list(range(1, 13))     # Sep=1 … Aug=12
    tampere = pd.date_range("2026-08-01", "2026-11-01", freq="MS")
    assert processing.stay_slots(tampere) == [0, 1, 2, 3]             # Aug=0 … Nov=3
    assert processing.stay_slots([pd.Timestamp("2026-03-01")]) == [7]  # base Aug 2025


def test_city_stats(df, income):
    sundsvall = processing.apply_filters(
        prepare(read_raw(SAMPLE_PATH), DEFAULT_COLUMNS, MAPPING, LOCATIONS),
        {"location": "Sundsvall"})
    partial = [pd.Timestamp("2026-08-01")]
    flow, _ = processing.cash_flow(sundsvall,
                                   processing.filter_income(income, {"location": "Sundsvall"}))
    s = processing.city_stats(sundsvall, partial, flow)
    totals = processing.monthly_totals(sundsvall).drop(partial)
    assert s["n_full"] == len(totals)
    assert s["cheapest"] == (totals.idxmin(), totals.min())       # August half never wins
    assert s["priciest"] == (totals.idxmax(), totals.max())
    assert len(s["top_categories"]) == 3 and s["top_categories"][0][0] == "Rent"
    assert s["biggest"][0] == sundsvall["amount"].max()
    assert s["income_avg"] == pytest.approx(flow.drop(partial, errors="ignore")["income"].mean())


def test_long_is_spread_not_removed():
    df = prepare(read_raw(SAMPLE_PATH), DEFAULT_COLUMNS, MAPPING, LOCATIONS)
    spread = processing.apply_filters(df, {"remove": ["long"]})
    long_before = df[df["long"]]
    long_after = spread[spread["long"]]

    # Sundsvall: Sep 2025 - Aug 2026 all exist -> the full amount is kept, 1/12 per month
    s_before = long_before[long_before["location"] == "Sundsvall"]["amount"].sum()
    s_after = long_after[long_after["location"] == "Sundsvall"]
    assert s_after["amount"].sum() == pytest.approx(s_before)
    assert set(s_after["month"]) == set(pd.date_range("2025-09-01", "2026-08-01", freq="MS"))

    # Tampere: window Sep 2026 - Aug 2027, only Sep-Nov exist -> 3/12 kept, nothing later
    t_before = long_before[long_before["location"] == "Tampere"]["amount"].sum()
    t_after = long_after[long_after["location"] == "Tampere"]
    assert t_after["amount"].sum() == pytest.approx(t_before * 3 / 12)
    assert set(t_after["month"]) <= set(pd.date_range("2026-09-01", "2026-11-01", freq="MS"))

    # everything that isn't Long is untouched, and other removals still drop rows
    assert spread[~spread["long"]]["amount"].sum() == pytest.approx(df[~df["long"]]["amount"].sum())
    both = processing.apply_filters(df, {"remove": ["long", "personal"]})
    assert not both["personal"].any()
