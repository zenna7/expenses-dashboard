"""Dash entry point: shared sidebar filters + filter-state store + page container.

    python app.py   ->   http://127.0.0.1:8050
"""
import dash
from dash import Dash, Input, Output, callback, dcc, html

from expenses.data import get_data
from expenses.processing import FLAGS, apply_filters

app = Dash(__name__, use_pages=True, suppress_callback_exceptions=True)

FLAG_LABELS = {"long": "Long", "experience": "Experience",
               "home_trip": "Home trip", "personal": "Personal"}
FLAG_OPTIONS = [{"label": "All", "value": "all"},
                {"label": "Only", "value": "only"},
                {"label": "Exclude", "value": "exclude"}]


def sidebar(df):
    months = sorted(df["month"].drop_duplicates())
    month_options = [{"label": m.strftime("%b %Y"), "value": m.strftime("%Y-%m-%d")} for m in months]
    return html.Aside(className="sidebar", children=[
        html.H2("Filters"),
        html.Label("From"),
        dcc.Dropdown(id="f-start", options=month_options, placeholder="First month"),
        html.Label("To"),
        dcc.Dropdown(id="f-end", options=month_options, placeholder="Last month"),
        html.Label("Categories"),
        dcc.Dropdown(id="f-categories", options=sorted(df["category"].unique()), multi=True,
                     placeholder="All"),
        html.Label("Merchants"),
        dcc.Dropdown(id="f-merchants", options=sorted(df["merchant_group"].unique()), multi=True,
                     placeholder="All"),
        *[html.Div(className="flag", children=[
            html.Label(FLAG_LABELS[flag]),
            dcc.RadioItems(id=f"f-flag-{flag}", options=FLAG_OPTIONS, value="all", inline=True),
        ]) for flag in FLAGS],
        html.P(id="status", className="status"),
    ])


def layout():
    # A function, so the sidebar options refresh when the data file changes
    df = get_data()
    return html.Div(className="app", children=[
        dcc.Location(id="url"),
        dcc.Store(id="filter-state"),
        sidebar(df),
        html.Main(className="content", children=[html.Nav(id="nav"), dash.page_container]),
    ])


app.layout = layout


@callback(
    Output("filter-state", "data"),
    Input("f-start", "value"),
    Input("f-end", "value"),
    Input("f-categories", "value"),
    Input("f-merchants", "value"),
    *[Input(f"f-flag-{flag}", "value") for flag in FLAGS],
)
def update_filter_state(start, end, categories, merchants, *flags):
    return {"start": start, "end": end,
            "categories": categories or [], "merchants": merchants or [],
            "flags": dict(zip(FLAGS, flags))}


@callback(Output("nav", "children"), Input("url", "pathname"))
def update_nav(pathname):
    return [dcc.Link(page["name"], href=page["relative_path"],
                     className="active" if page["relative_path"] == pathname else "")
            for page in dash.page_registry.values()]


@callback(Output("status", "children"), Input("filter-state", "data"))
def update_status(state):
    df = apply_filters(get_data(), state)
    return f"{len(df)} expenses · € {df['amount'].sum():,.2f}"


if __name__ == "__main__":
    app.run(debug=True)
