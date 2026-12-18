"""Compare: the cities side by side.

Headline (average month, income, net, savings rate, and the difference), a table of
facts, monthly spending over an academic year (Aug -> Aug, so the cities line up) with a
slider to pick a month, the categories of that month in each city, and the share of
each flag.
Partial months are left out of every average and of cheapest/priciest month.
"""
import dash
import pandas as pd
from dash import Input, Output, State, callback, dcc, html

from expenses import charts
from expenses.components import FLAG_LABELS, GRAPH_CONFIG, card, expense_table, toggle
from expenses.data import get_data, get_income, get_locations
from expenses.processing import (FLAGS, apply_filters, cash_flow, city_stats,
                                  filter_income, monthly_totals, partial_months, stay_slots)
from expenses.settings import category_color, month_shades

dash.register_page(__name__, path="/compare", name="Compare",
                   order=len(get_locations()) + 1)


def default_slot():
    """Latest month of the year that is a full month in every city (else September)."""
    names = list(get_locations())
    common = None
    for name in names:
        _, totals, partial, _ = city_data(name, [])
        full = {s for s, m in zip(stay_slots(totals.index), totals.index) if m not in partial}
        common = full if common is None else common & full
    return max(common) if common else 1


def layout(**_):
    return html.Div(className="page", children=[
        html.Div(className="top-row", children=[
            html.Div(id="cmp-headline", className="kpis"),
            html.Section(className="card filter-card", children=[
                html.Div(className="card-header", children=[html.H3("Filter out")]),
                dcc.Checklist(id="cmp-remove", className="remove", value=[],
                              options=[{"label": FLAG_LABELS[f], "value": f} for f in FLAGS]),
            ]),
        ]),
        html.Section(className="card", children=[
            html.Div(className="card-header", children=[html.H3("Facts")]),
            html.Div(id="cmp-facts"),
        ]),
        html.Section(className="card joined", children=[
            html.Div(className="panel", children=[
                html.Div(className="card-header", children=[html.H3("Monthly spending")]),
                dcc.Graph(id="cmp-monthly", config=GRAPH_CONFIG),
                dcc.Slider(id="cmp-slot", min=0, max=12, step=1, value=default_slot(),
                           marks={i: m for i, m in enumerate(charts.AUG_TO_AUG)},
                           included=False, allow_direct_input=False,
                           className="month-slider"),
            ]),
            html.Div(className="panel", children=[
                dcc.Store(id="cmp-category", data=None),
                html.Div(className="card-header", children=[
                    html.H3(id="cmp-month-title"),
                    toggle("cmp-cat-mode", [("bars", "Bars"), ("pies", "Pies")], "bars"),
                ]),
                dcc.Graph(id="cmp-categories", config=GRAPH_CONFIG),
                html.Div(id="cmp-expenses", className="grid-2"),
            ]),
        ]),
        card("Flags · share of spending", "cmp-flags"),
    ])


# ── helpers ──────────────────────────────────────────────────

def city_data(location, remove):
    full = get_data()
    df = apply_filters(full, {"location": location, "remove": remove})
    totals = monthly_totals(df)
    partial = [m for m in partial_months(full, location) if m in totals.index]
    income = filter_income(get_income(), {"location": location})
    flow = cash_flow(df, income)[0] if not income.empty else None
    return df, totals, partial, flow


def money(v, sign=False):
    return "–" if v is None else (f"€ {v:+,.0f}" if sign else f"€ {v:,.0f}")


def pct_change(new, old):
    return f"{(new - old) / old:+.0%}" if new is not None and old else "–"


def headline_card(name, s):
    rate = f"{s['savings_rate']:.0%}" if s["savings_rate"] is not None else "–"
    return html.Div(className="kpi", children=[
        html.Span(name, className="kpi-label"),
        html.Strong(f"{money(s['avg_spent'])} / month", className="kpi-value"),
        html.Span(f"{s['n_full']} full months", className="kpi-sub"),
        html.Div(className="kpi-lines", children=[
            html.Div([html.Span("Income"), html.Span(f"{money(s['income_avg'])} / month")]),
            html.Div([html.Span("Net"), html.Span(f"{money(s['net_avg'], True)} / month")]),
            html.Div([html.Span("Savings rate"), html.Span(rate)]),
        ]),
    ])


def difference_card(a_name, a, b_name, b):
    """How the second city compares with the first."""
    rate = ("–" if a["savings_rate"] is None or b["savings_rate"] is None
            else f"{(b['savings_rate'] - a['savings_rate']) * 100:+.0f} pts")
    net = (None if a["net_avg"] is None or b["net_avg"] is None
           else b["net_avg"] - a["net_avg"])
    return html.Div(className="kpi", children=[
        html.Span(f"{b_name} vs {a_name}", className="kpi-label"),
        html.Strong(f"{pct_change(b['avg_spent'], a['avg_spent'])} spending",
                    className="kpi-value"),
        html.Span(f"{money(b['avg_spent'] - a['avg_spent'], True)} / month",
                  className="kpi-sub"),
        html.Div(className="kpi-lines", children=[
            html.Div([html.Span("Income"), html.Span(pct_change(b["income_avg"], a["income_avg"]))]),
            html.Div([html.Span("Net"), html.Span(f"{money(net, True)} / month")]),
            html.Div([html.Span("Savings rate"), html.Span(rate)]),
        ]),
    ])


def month_fact(value):
    return "–" if value is None else f"{value[0].strftime('%b %Y')} · {money(value[1])}"


def facts_table(names, stats):
    def top3(s):
        parts = []
        for cat, share in s["top_categories"]:
            if parts:
                parts.append(" · ")
            parts += [html.Span(cat, style={"color": category_color(cat)}, className="cat"),
                      f" {share:.0%}"]
        return parts or "–"

    rows = [
        ("Cheapest month", lambda s: month_fact(s["cheapest"])),
        ("Priciest month", lambda s: month_fact(s["priciest"])),
        ("Biggest expense", lambda s: "–" if not s["biggest"] else
            f"{money(s['biggest'][0])} · {s['biggest'][1]} ({s['biggest'][2]})"),
        ("Top 3 categories", top3),
        ("Most visited", lambda s: "–" if not s["most_visited"] else
            f"{s['most_visited'][0]} · {s['most_visited'][1]} times"),
        ("Average expense", lambda s: f"€ {s['avg_expense']:,.2f}"),
    ]
    return html.Table(className="facts-table", children=[
        html.Thead(html.Tr([html.Th("")] + [html.Th(n) for n in names])),
        html.Tbody([html.Tr([html.Td(label, className="fact")] +
                            [html.Td(fn(stats[n])) for n in names])
                    for label, fn in rows]),
    ])


# ── callback ─────────────────────────────────────────────────

@callback(
    Output("cmp-headline", "children"),
    Output("cmp-facts", "children"),
    Output("cmp-flags", "figure"),
    Input("cmp-remove", "value"),
)
def update(remove):
    remove = remove or []
    names = list(get_locations())
    stats, shares, amounts = {}, {}, {}
    for name in names:
        df, totals, partial, flow = city_data(name, remove)
        stats[name] = city_stats(df, partial, flow)
        kept = [f for f in FLAGS if f not in remove]
        total = df["amount"].sum()
        amounts[name] = pd.Series({f: df.loc[df[f], "amount"].sum() for f in kept}, dtype=float)
        shares[name] = amounts[name] / total if total else amounts[name] * 0

    headline = [headline_card(n, stats[n]) for n in names]
    if len(names) == 2:
        headline.append(difference_card(names[0], stats[names[0]], names[1], stats[names[1]]))
    labels = {f: FLAG_LABELS[f] for f in FLAGS if f not in remove}
    return (headline, facts_table(names, stats),
            charts.flag_shares(shares, amounts, names, labels))


@callback(
    Output("cmp-monthly", "figure"),
    Output("cmp-month-title", "children"),
    Output("cmp-categories", "figure"),
    Input("cmp-remove", "value"),
    Input("cmp-slot", "value"),
    Input("cmp-cat-mode", "value"),
    Input("cmp-category", "data"),
)
def update_month(remove, slot, mode, category):
    """Monthly lines with the slider's month shaded, and that month's categories per city."""
    remove = remove or []
    names = list(get_locations())
    shades = month_shades(len(names))
    monthly, values, series, series_shades = [], {}, [], []
    for i, name in enumerate(names):
        df, totals, partial, _ = city_data(name, remove)
        slots = stay_slots(totals.index)
        labels = [m.strftime("%b %Y") + (" ½" if m in partial else "") for m in totals.index]
        monthly.append(dict(name=name, slots=slots, values=totals.values, labels=labels,
                            partial=[m in partial for m in totals.index]))
        if slot in slots:  # this city has the month: add it to the categories chart
            k = slots.index(slot)
            month_df = df[df["month"] == totals.index[k]]
            key = f"{name} · {labels[k]}"
            values[key] = month_df.groupby("category")["amount"].sum()
            series.append(key)
            series_shades.append(shades[i])

    title = "Categories · " + charts.AUG_TO_AUG[slot]
    if not series:
        figure = charts.empty("No data for this month", height=200)
    elif mode == "pies":
        figure = charts.category_pies(values, series, category)
    else:
        figure = charts.category_compare_bars(values, series, series_shades, category)
    return charts.compare_monthly(monthly, highlight=slot), title, figure



@callback(
    Output("cmp-category", "data"),
    Output("cmp-categories", "clickData"),
    Input("cmp-categories", "clickData"),
    State("cmp-category", "data"),
    prevent_initial_call=True,
)
def select_category(click, current):
    """Clicking a bar or slice selects that category; clicking it again clears it."""
    if not click:
        return dash.no_update, None
    point = click["points"][0]
    category = point.get("label", point.get("y"))  # pie slices have a label, bars a y
    return (None if category == current else category), None


@callback(
    Output("cmp-expenses", "children"),
    Input("cmp-category", "data"),
    Input("cmp-slot", "value"),
    Input("cmp-remove", "value"),
)
def update_expenses(category, slot, remove):
    """The selected category's expenses in the selected month, one table per city."""
    if not category:
        return []
    tables = []
    for name in get_locations():
        df, totals, partial, _ = city_data(name, remove or [])
        slots = stay_slots(totals.index)
        if slot not in slots:
            continue
        m = totals.index[slots.index(slot)]
        rows = df[(df["month"] == m) & (df["category"] == category)]
        label = f"{name} · {m:%b %Y}" + (" ½" if m in partial else "")
        tables.append(html.Div(children=[
            html.H4(label),
            expense_table(rows) if not rows.empty
            else html.P("No expenses", className="empty-hint"),
        ]))
    return tables
