"""City pages: one per [locations] entry (Sundsvall, Tampere), same layout, no filters.

Top: a strip of monthly totals; clicking a month toggles it, the chips set common
selections. Below, the view adapts to the selection:
    1 month    -> month report: KPIs vs city average, flag toggles, categories vs
                  the city average, merchants, expense list
    2-4 months -> KPIs per month, grouped category bars, merchants
    5+ months  -> KPIs for the selection, heatmap categories x months, merchants
Clicking a category narrows the merchants (and the expense list) to that category.
Active flags (1 month only) narrow everything below the KPIs to items with those flags.
The filter card next to the months removes flagged items from the whole page; a removed
flag's button disappears.
At the bottom, a collapsible city overview (the whole stay), with the selection shaded.
"""
from functools import partial

import dash
import pandas as pd
from dash import Input, Output, State, callback, ctx, dcc, html

from expenses import charts
from expenses.components import (FLAG_LABELS, GRAPH_CONFIG, REFERENCE_LINE, card,
                                 expense_table, kpi, kpis, toggle)
from expenses.processing import FLAGS
from expenses.data import get_data, get_income, get_locations
from expenses.processing import (apply_filters, cash_flow, category_average,
                                  filter_income, monthly_average, monthly_totals,
                                  partial_months, top_categories)

MAX_GROUPED = 4  # above this many months, switch to the heatmap


# ── data helpers ─────────────────────────────────────────────

_city_cache = {}


def city_data(location, remove=()):
    """Everything a city page needs: expenses, monthly totals, partial months, cash flow.
    `remove` = flags whose items are left out. Cached until the data changes
    (get_data/get_income return new objects then)."""
    full, all_income = get_data(), get_income()
    remove = tuple(sorted(remove or ()))
    key = (location, remove, id(full), id(all_income))
    if key not in _city_cache:
        if len(_city_cache) > 16:
            _city_cache.clear()
        df = apply_filters(full, {"location": location, "remove": list(remove)})
        totals = monthly_totals(df)
        partial_ = [m for m in partial_months(full, location) if m in totals.index]
        income = filter_income(all_income, {"location": location})
        flow = cash_flow(df, income) if not income.empty else (None, [])
        _city_cache[key] = (full, df, totals, partial_, flow)
    return _city_cache[key]


def with_flags(df, flags):
    """Rows that have at least one of the given flags (all rows if none)."""
    return df[df[flags].any(axis=1)] if flags else df


def month_label(m, partial_):
    return pd.Timestamp(m).strftime("%b %Y") + (" ½" if m in partial_ else "")


def section(title, *children):
    return html.Section(className="card", children=[
        html.Div(className="card-header", children=[html.H3(title)]), *children])


# ── layout ───────────────────────────────────────────────────

def layout(location=None, **_):
    return html.Div(className="page", children=[
        dcc.Store(id="loc-location", data=location),
        dcc.Store(id="loc-selected", data=[]),
        dcc.Store(id="loc-category", data=None),
        dcc.Store(id="loc-flags", data=[]),
        html.Div(className="top-row", children=[
            html.Section(className="card", children=[
                html.Div(className="card-header", children=[
                    html.H3("Months"),
                    html.Div(className="chips", children=[
                        html.Button("Latest", id="loc-latest", className="chip"),
                        html.Button("Last 3", id="loc-last3", className="chip"),
                        html.Button("All", id="loc-all", className="chip"),
                        html.Button("Clear", id="loc-clear", className="chip"),
                    ]),
                ]),
                dcc.Graph(id="loc-strip", config=GRAPH_CONFIG),
            ]),
            html.Section(className="card filter-card", children=[
                html.Div(className="card-header", children=[html.H3("Filter out")]),
                dcc.Checklist(id="loc-remove", className="remove", value=[],
                              options=[{"label": FLAG_LABELS[f], "value": f} for f in FLAGS]),
            ]),
        ]),
        html.Div(id="loc-top", className="page"),
        html.Div(id="loc-pills", className="hidden", children=[
            html.Button(id=f"loc-flag-{flag}", className="pill") for flag in FLAGS
        ]),
        html.Div(id="loc-grid", className="grid-2", children=[
            html.Section(id="loc-cat-card", className="card"),
            html.Section(className="card", children=[
                html.Div(className="card-header", children=[
                    html.H3(id="loc-merchants-title"),
                    toggle("loc-merchant-mode", [("pie", "Pie"), ("bars", "Bars")], "pie"),
                ]),
                dcc.Graph(id="loc-merchants", config=GRAPH_CONFIG),
            ]),
        ]),
        html.Div(id="loc-bottom", className="page"),
        html.Details(id="loc-overview", className="card overview", children=[
            html.Summary(f"{location} overview", id="loc-overview-summary"),
            html.Div(className="page", children=[
                html.Div(id="loc-kpis", className="kpis"),
                card("Monthly spending", "loc-trend",
                     toggle("loc-trend-mode", [("total", "Total"),
                                               ("category", "By category")], "total")),
                card("By category", "loc-categories",
                     toggle("loc-category-mode", [("bars", "Bars"), ("pie", "Pie")], "bars")),
            ]),
        ]),
    ])


for i, name in enumerate(get_locations(), start=1):
    dash.register_page(f"{__name__}.{name.lower()}", path=f"/{name.lower()}", name=name,
                       order=i, layout=partial(layout, name))


# ── selection state ──────────────────────────────────────────

@callback(
    Output("loc-selected", "data"),
    Output("loc-category", "data", allow_duplicate=True),
    Output("loc-flags", "data", allow_duplicate=True),
    Output("loc-strip", "clickData"),
    Input("loc-strip", "clickData"),
    Input("loc-latest", "n_clicks"),
    Input("loc-last3", "n_clicks"),
    Input("loc-all", "n_clicks"),
    Input("loc-clear", "n_clicks"),
    State("loc-selected", "data"),
    State("loc-location", "data"),
    State("loc-remove", "value"),
    prevent_initial_call=True,
)
def select_months(click, _latest, _last3, _all, _clear, selected, location, remove):
    """Month selection; a new selection also clears the category and flags."""
    _, _, totals, partial_, _ = city_data(location, remove)
    months = [m.strftime("%Y-%m-%d") for m in totals.index]
    full_months = [m.strftime("%Y-%m-%d") for m in totals.index if m not in partial_]
    trigger = ctx.triggered_id
    if trigger == "loc-latest":
        selected = full_months[-1:]
    elif trigger == "loc-last3":
        selected = full_months[-3:]
    elif trigger == "loc-all":
        selected = months
    elif trigger == "loc-clear":
        selected = []
    elif click:
        month = pd.Timestamp(click["points"][0]["x"]).strftime("%Y-%m-%d")
        selected = list(selected or [])
        selected.remove(month) if month in selected else selected.append(month)
        selected = sorted(selected)
    else:
        return dash.no_update, dash.no_update, dash.no_update, None
    return selected, None, [], None  # reset clickData so the same bar can be clicked again


@callback(
    Output("loc-category", "data"),
    Input("loc-cat-graph", "clickData"),
    State("loc-category", "data"),
    prevent_initial_call=True,
)
def select_category(click, current):
    """Clicking a category selects it; clicking it again clears it."""
    if not click:
        return dash.no_update
    category = click["points"][0]["y"]
    return None if category == current else category


@callback(
    Output("loc-flags", "data"),
    *[Input(f"loc-flag-{flag}", "n_clicks") for flag in FLAGS],
    State("loc-flags", "data"),
    prevent_initial_call=True,
)
def toggle_flag(*args):
    flags = args[-1]
    flag = ctx.triggered_id.removeprefix("loc-flag-")
    flags = list(flags or [])
    flags.remove(flag) if flag in flags else flags.append(flag)
    return flags


@callback(
    Output("loc-flags", "data", allow_duplicate=True),
    Input("loc-remove", "value"),
    State("loc-flags", "data"),
    prevent_initial_call=True,
)
def drop_removed_flags(remove, flags):
    """A removed flag can't stay active."""
    return [f for f in (flags or []) if f not in (remove or [])]


# ── month views ──────────────────────────────────────────────

def single_month(month, df, totals, partial_, flow, category, flags):
    """One month: KPIs, flag toggles, categories vs the city average, expense list."""
    m = pd.Timestamp(month)
    mdf = df[df["month"] == m]
    spent = mdf["amount"].sum()
    avg = monthly_average(totals, partial_)
    flow_df, sources = flow
    has_flow = flow_df is not None and m in flow_df.index
    income = flow_df.loc[m, "income"] if has_flow else 0.0
    net = income - spent

    if m in partial_:
        spent_sub = "partial month"
    else:
        spent_sub = f"{(spent - avg) / avg:+.0%} vs city average" if avg else ""
    biggest = mdf.nlargest(1, "amount")
    biggest_sub = (f"largest € {biggest['amount'].iloc[0]:,.0f} · "
                   f"{biggest['merchant_group'].iloc[0]}" if not biggest.empty else "")
    income_sub = " · ".join(f"{s} € {flow_df.loc[m, s]:,.0f}" for s in sources
                            if has_flow and flow_df.loc[m, s])
    rate = ""
    if income:
        rate = (f"kept {net / income:.0%} of income" if net >= 0
                else f"spent {-net / income:.0%} more than income")

    top = [
        html.H2(month_label(m, partial_), className="view-title"),
        html.Div(className="kpis", children=[
            kpi("Spent", f"€ {spent:,.0f}", spent_sub),
            kpi("Income", f"€ {income:,.0f}", income_sub),
            kpi("Net", f"€ {net:+,.0f}", rate),
            kpi("Expenses", f"{len(mdf)}", biggest_sub),
        ]),
    ]

    # Below the KPIs: only items with the active flags (the average uses the same items)
    fdf = with_flags(mdf, flags)
    average = category_average(with_flags(df, flags), partial_)
    title = "Categories vs city average" + (
        " · " + ", ".join(FLAG_LABELS[f] for f in flags) if flags else "")
    cat_card = [
        html.Div(className="card-header", children=[html.H3(title)]),
        dcc.Graph(id="loc-cat-graph", config=GRAPH_CONFIG,
                  figure=charts.category_vs_average(fdf, average, category)),
    ]
    rows = fdf[fdf["category"] == category] if category else fdf
    table_title = "Expenses" + (f" · {category}" if category else "")
    bottom = [section(table_title, expense_table(rows))]
    return top, cat_card, bottom


def multi_month(months, df, totals, partial_, flow, category):
    """Several months: side by side (few) or as a heatmap (many)."""
    ms = [pd.Timestamp(m) for m in months]
    labels = [month_label(m, partial_) for m in ms]
    sdf = df[df["month"].isin(ms)]
    flow_df = flow[0]

    if len(ms) <= MAX_GROUPED:
        cards = []
        for m, label in zip(ms, labels):
            spent = sdf.loc[sdf["month"] == m, "amount"].sum()
            net = flow_df.loc[m, "net"] if flow_df is not None and m in flow_df.index else None
            cards.append(kpi(label, f"€ {spent:,.0f}",
                             f"net € {net:+,.0f}" if net is not None else ""))
        title = "Categories by month"
        figure = charts.category_grouped(sdf, ms, labels, category)
    else:
        sel_totals = totals.reindex(ms).fillna(0.0)
        sel_flow = flow_df.reindex(ms).dropna() if flow_df is not None else None
        cards = [
            kpi("Spent", f"€ {sel_totals.sum():,.0f}", f"{len(ms)} months"),
            kpi("Monthly average", f"€ {monthly_average(sel_totals, partial_):,.0f}",
                "full months only"),
            kpi("Income", f"€ {sel_flow['income'].sum():,.0f}" if sel_flow is not None else "–"),
            kpi("Net", f"€ {sel_flow['net'].sum():+,.0f}" if sel_flow is not None else "–"),
        ]
        title = "Categories × months"
        figure = charts.category_heatmap(sdf, ms, labels, category)

    top = [
        html.H2(f"{len(ms)} months: {labels[0]} – {labels[-1]}", className="view-title"),
        html.Div(className="kpis", children=cards),
    ]
    cat_card = [
        html.Div(className="card-header", children=[html.H3(title)]),
        dcc.Graph(id="loc-cat-graph", config=GRAPH_CONFIG, figure=figure),
    ]
    return top, cat_card, []


# Light callbacks first, so the strip and the flag buttons react right away;
# the report below is rebuilt by its own callback.

@callback(
    Output("loc-strip", "figure"),
    Input("loc-selected", "data"),
    Input("loc-location", "data"),
    Input("loc-remove", "value"),
)
def render_strip(selected, location, remove):
    _, _, totals, partial_, _ = city_data(location, remove)
    return charts.month_strip(totals, selected or [], partial_)


@callback(
    Output("loc-pills", "className"),
    *[Output(f"loc-flag-{flag}", "children") for flag in FLAGS],
    *[Output(f"loc-flag-{flag}", "className") for flag in FLAGS],
    Input("loc-selected", "data"),
    Input("loc-flags", "data"),
    Input("loc-location", "data"),
    Input("loc-remove", "value"),
)
def render_pills(selected, flags, location, remove):
    """Flag buttons with the month's total per flag; shown for a single month only.
    Removed flags have no button."""
    remove = remove or []
    flags = [f for f in (flags or []) if f not in remove]
    if not selected or len(selected) != 1 or len(remove) == len(FLAGS):
        return "hidden", *[dash.no_update] * (2 * len(FLAGS))
    _, df, _, _, _ = city_data(location, remove)
    mdf = df[df["month"] == pd.Timestamp(selected[0])]
    labels = [[html.B(FLAG_LABELS[f]), f" € {mdf.loc[mdf[f], 'amount'].sum():,.0f}"]
              for f in FLAGS]
    classes = ["hidden" if f in remove else "pill active" if f in flags else "pill"
               for f in FLAGS]
    return "flag-pills", *labels, *classes


@callback(
    Output("loc-top", "children"),
    Output("loc-cat-card", "children"),
    Output("loc-bottom", "children"),
    Output("loc-grid", "className"),
    Input("loc-selected", "data"),
    Input("loc-category", "data"),
    Input("loc-flags", "data"),
    Input("loc-location", "data"),
    Input("loc-remove", "value"),
)
def render(selected, category, flags, location, remove):
    _, df, totals, partial_, flow = city_data(location, remove)
    selected = selected or []
    flags = [f for f in (flags or []) if f not in (remove or [])]
    if not selected:
        return [html.P("Select a month to start", className="empty-hint")], [], [], "hidden"
    if len(selected) == 1:
        top, cat_card, bottom = single_month(selected[0], df, totals, partial_, flow,
                                             category, flags)
        return top, cat_card, bottom, "grid-2"
    top, cat_card, bottom = multi_month(selected, df, totals, partial_, flow, category)
    grid = "grid-2" if len(selected) <= MAX_GROUPED else "stack"
    return top, cat_card, bottom, grid


@callback(
    Output("loc-merchants-title", "children"),
    Output("loc-merchants", "figure"),
    Input("loc-selected", "data"),
    Input("loc-category", "data"),
    Input("loc-flags", "data"),
    Input("loc-merchant-mode", "value"),
    Input("loc-location", "data"),
    Input("loc-remove", "value"),
)
def render_merchants(selected, category, flags, mode, location, remove):
    """Merchants for the selected months, narrowed by category and flags."""
    _, df, _, _, _ = city_data(location, remove)
    sdf = df[df["month"].isin(pd.to_datetime(selected or []))]
    if selected and len(selected) == 1:
        sdf = with_flags(sdf, [f for f in (flags or []) if f not in (remove or [])])
    if category:
        sdf = sdf[sdf["category"] == category]
    title = "Merchants" + (f" · {category}" if category else "")
    figure = charts.merchant_bars(sdf) if mode == "bars" else charts.merchant_pie(sdf)
    return title, figure


# ── city overview (collapsible) ──────────────────────────────

@callback(
    Output("loc-kpis", "children"),
    Output("loc-trend", "figure"),
    Output("loc-categories", "figure"),
    Input("loc-location", "data"),
    Input("loc-selected", "data"),
    Input("loc-trend-mode", "value"),
    Input("loc-category-mode", "value"),
    Input("loc-overview-summary", "n_clicks"),
    Input("loc-remove", "value"),
)
def update_overview(location, selected, mode, category_mode, toggles, remove):
    # Starts collapsed and every click on the summary toggles it: odd = open.
    # (Dash doesn't report the <details> open state itself.)
    if not toggles or toggles % 2 == 0:  # collapsed: nothing to draw
        return dash.no_update, dash.no_update, dash.no_update
    full, df, _, partial_, (flow, _) = city_data(location, remove)
    selected = selected or []
    order = top_categories(full)
    trend = (charts.monthly_by_category(df, order, REFERENCE_LINE, highlight=selected)
             if mode == "category"
             else charts.monthly_trend(df, partial_, REFERENCE_LINE, highlight=selected))
    categories = (charts.category_pie(df, order) if category_mode == "pie"
                  else charts.category_bars(df))
    return kpis(df, partial_, flow), trend, categories
