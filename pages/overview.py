"""Overview: KPIs, monthly trend, category breakdown (click a bar to filter).

The same page is registered once for all data ("Overall") and once per location
(from config [locations]), each with its own tab. Only one is shown at a time,
so they share component ids and callbacks.
"""
from functools import partial

import dash
from dash import Input, Output, State, callback, dcc, html

from expenses import charts
from expenses.data import get_data, get_locations
from expenses.processing import apply_filters, monthly_totals, top_categories

GRAPH_CONFIG = {"displayModeBar": False}


def layout(location=None, **_):
    return html.Div(className="page", children=[
        dcc.Store(id="ov-location", data=location),
        html.Div(id="ov-kpis", className="kpis"),
        html.Section(className="card", children=[
            html.Div(className="card-header", children=[
                html.H3("Monthly spending"),
                dcc.RadioItems(id="ov-trend-mode", inline=True, value="total",
                               options=[{"label": "Total", "value": "total"},
                                        {"label": "By category", "value": "category"}]),
            ]),
            dcc.Graph(id="ov-trend", config=GRAPH_CONFIG),
        ]),
        html.Section(className="card", children=[
            html.Div(className="card-header", children=[
                html.H3("By category"),
                html.Span("Click a bar to filter by it", className="hint"),
            ]),
            dcc.Graph(id="ov-categories", config=GRAPH_CONFIG),
        ]),
    ])


dash.register_page(f"{__name__}.overall", path="/", name="Overall", order=0,
                   layout=partial(layout, None))
for i, name in enumerate(get_locations(), start=1):
    dash.register_page(f"{__name__}.{name.lower()}", path=f"/{name.lower()}", name=name,
                       order=i, layout=partial(layout, name))


def kpi(label, value, sub=""):
    return html.Div(className="kpi", children=[
        html.Span(label, className="kpi-label"),
        html.Strong(value, className="kpi-value"),
        html.Span(sub, className="kpi-sub"),
    ])


def kpis(df):
    totals = monthly_totals(df)
    if totals.empty:
        return [kpi("Total spent", "€ 0")]
    avg, last = totals.mean(), totals.iloc[-1]
    diff = (last - avg) / avg if avg else 0
    return [
        kpi("Total spent", f"€ {totals.sum():,.0f}", f"{len(df)} expenses"),
        kpi("Monthly average", f"€ {avg:,.0f}", f"over {len(totals)} months"),
        kpi(totals.index[-1].strftime("%B %Y"), f"€ {last:,.0f}",
            f"{diff:+.0%} vs average"),
    ]


@callback(
    Output("ov-kpis", "children"),
    Output("ov-trend", "figure"),
    Output("ov-categories", "figure"),
    Input("filter-state", "data"),
    Input("ov-trend-mode", "value"),
    Input("ov-location", "data"),
)
def update(state, mode, location):
    state = {**(state or {}), "location": location}
    full = get_data()
    df = apply_filters(full, state)
    trend = (charts.monthly_by_category(df, top_categories(full))
             if mode == "category" else charts.monthly_trend(df))
    # The category chart ignores the category filter, so you can see and add others
    others = apply_filters(full, {**state, "categories": []})
    bars = charts.category_bars(others, selected=state.get("categories", []))
    return kpis(df), trend, bars


@callback(
    Output("f-categories", "value"),
    Output("ov-categories", "clickData"),
    Input("ov-categories", "clickData"),
    State("f-categories", "value"),
    prevent_initial_call=True,
)
def toggle_category(click, selected):
    """Clicking a bar adds/removes that category in the sidebar filter."""
    if not click:
        return dash.no_update, None
    category = click["points"][0]["y"]
    selected = list(selected or [])
    if category in selected:
        selected.remove(category)
    else:
        selected.append(category)
    return selected, None  # reset clickData so the same bar can be clicked again
