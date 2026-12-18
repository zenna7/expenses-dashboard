"""Reusable UI pieces shared by pages: filter sidebar, cards, KPI cards.

The filter sidebar holds its own filter-state store, so a page that includes it gets
filters, and a page that doesn't simply has none.
"""
from dash import Input, Output, callback, dcc, html

from expenses.processing import FLAGS, monthly_average, monthly_totals
from expenses.settings import REFERENCE_LINE  # noqa: F401  (re-exported for the pages)
from expenses.settings import category_color

# No toolbar, no scroll/double-click zoom (axes are also fixed in charts._style)
GRAPH_CONFIG = {"displayModeBar": False, "scrollZoom": False, "doubleClick": False}
FLAG_LABELS = {"long": "Long", "experience": "Experience",
               "home_trip": "Home trip", "personal": "Personal"}


# ── filter sidebar ───────────────────────────────────────────

def filter_sidebar(df):
    months = sorted(df["month"].drop_duplicates())
    month_options = [{"label": m.strftime("%b %Y"), "value": m.strftime("%Y-%m-%d")}
                     for m in months]
    return html.Aside(className="sidebar", children=[
        dcc.Store(id="filter-state"),
        html.H2("Filters"),
        html.Label("From"),
        dcc.Dropdown(id="f-start", options=month_options, placeholder="First month"),
        html.Label("To"),
        dcc.Dropdown(id="f-end", options=month_options, placeholder="Last month"),
        html.Label("Categories"),
        dcc.Dropdown(id="f-categories", options=sorted(df["category"].unique()), multi=True,
                     placeholder="All"),
        html.Label("Merchants"),
        dcc.Dropdown(id="f-merchants", options=sorted(df["merchant_group"].unique()),
                     multi=True, placeholder="All"),
        html.Label("Remove"),
        dcc.Checklist(id="f-remove", className="remove", value=[],
                      options=[{"label": FLAG_LABELS[f], "value": f} for f in FLAGS]),
    ])


@callback(
    Output("filter-state", "data"),
    Input("f-start", "value"),
    Input("f-end", "value"),
    Input("f-categories", "value"),
    Input("f-merchants", "value"),
    Input("f-remove", "value"),
)
def update_filter_state(start, end, categories, merchants, remove):
    return {"start": start, "end": end,
            "categories": categories or [], "merchants": merchants or [],
            "remove": remove or []}


# ── cards ────────────────────────────────────────────────────

def toggle(id, options, value):
    """Inline radio switch, options = [(value, label), ...]."""
    return dcc.RadioItems(id=id, inline=True, value=value,
                          options=[{"label": label, "value": v} for v, label in options])


def panel(title, graph_id, controls=None):
    """Title + optional switch + graph, without the card frame."""
    header = [html.H3(title)]
    if controls is not None:
        header.append(controls)
    return html.Div(className="panel", children=[
        html.Div(className="card-header", children=header),
        dcc.Graph(id=graph_id, config=GRAPH_CONFIG),
    ])


def card(title, graph_id, controls=None):
    return html.Section(className="card", children=[panel(title, graph_id, controls)])


def joined_card(*panels):
    """Several panels in one card, separated by a line."""
    return html.Section(className="card joined", children=list(panels))


# ── KPIs ─────────────────────────────────────────────────────

def kpi(label, value, sub=""):
    return html.Div(className="kpi", children=[
        html.Span(label, className="kpi-label"),
        html.Strong(value, className="kpi-value"),
        html.Span(sub, className="kpi-sub"),
    ])


def income_kpis(flow):
    if flow is None or flow.empty:
        return [kpi("Income", "–", "no income table"), kpi("Net", "–")]
    income, net = flow["income"].sum(), flow["net"].sum()
    if income > 0:
        rate = (f"kept {net / income:.0%} of income" if net >= 0
                else f"spent {-net / income:.0%} more than income")
    else:
        rate = ""
    return [
        kpi("Income", f"€ {income:,.0f}", f"over {len(flow)} months"),
        kpi("Net", f"€ {net:+,.0f}", rate),
    ]


def kpis(df, partial=(), flow=None):
    totals = monthly_totals(df)
    if totals.empty:
        return [kpi("Total spent", "€ 0"), *income_kpis(flow)]
    avg = monthly_average(totals, partial)
    n_full = sum(m not in partial for m in totals.index)
    return [
        kpi("Total spent", f"€ {totals.sum():,.0f}", f"{len(df)} expenses"),
        kpi("Monthly average", f"€ {avg:,.0f}", f"over {n_full} full months"),
        *income_kpis(flow),
    ]


# ── month report pieces ──────────────────────────────────────

def expense_table(df, show_month=False):
    """Expenses grouped by category (biggest category first), each group headed by the
    category name in its colour and its subtotal; inside a group, largest first.
    show_month adds a Month column (for tables that span several months)."""
    header = (["Month"] if show_month else []) + ["Merchant", "Amount", "Flags", "Notes"]
    lead = [html.Td()] if show_month else []  # keeps group rows aligned with the columns
    body = []
    totals = df.groupby("category")["amount"].sum().sort_values(ascending=False)
    for category, total in totals.items():
        rows = df[df["category"] == category].sort_values("amount", ascending=False)
        body.append(html.Tr(className="group-row", children=lead + [
            html.Td(category, style={"color": category_color(category)}),
            html.Td(f"€ {total:,.2f}", className="num"),
            html.Td(f"{len(rows)} expenses" if len(rows) > 1 else "1 expense", colSpan=2),
        ]))
        body += [
            html.Tr(([html.Td(f"{r.month:%b %Y}")] if show_month else []) + [
                html.Td(r.merchant),
                html.Td(f"€ {r.amount:,.2f}", className="num"),
                html.Td(", ".join(FLAG_LABELS[f] for f in FLAGS if getattr(r, f))),
                html.Td(r.notes),
            ]) for r in rows.itertuples()
        ]
    return html.Div(className="table-wrap", children=html.Table(className="expense-table", children=[
        html.Thead(html.Tr([html.Th(h) for h in header])),
        html.Tbody(body),
    ]))
