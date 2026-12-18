"""Overall: all data, with the filter sidebar.

KPIs, monthly trend, cash flow, category breakdown (click to filter) and,
at the bottom, the monthly spending of each flag on its own.
"""
import dash
from dash import Input, Output, State, callback, dcc, html

from expenses import charts
from expenses.components import (FLAG_LABELS, GRAPH_CONFIG, REFERENCE_LINE, card,
                                 expense_table, filter_sidebar, joined_card, kpis, panel,
                                 toggle)
from expenses.data import get_data, get_income
from expenses.settings import REST
from expenses.processing import (FLAGS, apply_filters, cash_flow, filter_income,
                                  monthly_totals, top_categories)

dash.register_page(__name__, path="/", name="Overall", order=0)


def layout(**_):
    # A function, so the sidebar options refresh when the data file changes
    return html.Div(className="with-sidebar", children=[
        filter_sidebar(get_data()),
        html.Div(className="page", children=[
            html.Div(id="ov-kpis", className="kpis"),
            card("Cash flow", "ov-cashflow",
                 toggle("ov-cashflow-mode", [("monthly", "Monthly"),
                                             ("cumulative", "Cumulative")], "monthly")),
            joined_card(
                panel("Monthly spending", "ov-trend",
                      toggle("ov-trend-mode", [("total", "Total"),
                                               ("category", "By category")], "total")),
                panel("By category", "ov-categories",
                      toggle("ov-category-mode", [("bars", "Bars"), ("pie", "Pie")], "bars")),
                html.Div(id="ov-expenses"),
            ),
            html.Section(className="card", children=[
                html.Div(className="card-header", children=[
                    html.H3("Flagged expenses only"),
                ]),
                html.Div(className="flag-grid", children=[
                    html.Div(className="flag-chart", children=[
                        html.H4(id=f"ov-flag-title-{flag}"),
                        dcc.Graph(id=f"ov-flag-{flag}", config=GRAPH_CONFIG),
                    ]) for flag in FLAGS
                ]),
            ]),
        ]),
    ])


@callback(
    Output("ov-kpis", "children"),
    Output("ov-trend", "figure"),
    Output("ov-cashflow", "figure"),
    Output("ov-categories", "figure"),
    Input("filter-state", "data"),
    Input("ov-trend-mode", "value"),
    Input("ov-category-mode", "value"),
    Input("ov-cashflow-mode", "value"),
)
def update(state, mode, category_mode, cashflow_mode):
    state = state or {}
    full = get_data()
    df = apply_filters(full, state)
    order = top_categories(full)
    trend = (charts.monthly_by_category(df, order, REFERENCE_LINE)
             if mode == "category" else charts.monthly_trend(df, reference=REFERENCE_LINE))

    income = filter_income(get_income(), state)
    flow, sources = cash_flow(df, income) if not income.empty else (None, [])
    cashflow = (charts.cash_flow_cumulative(flow) if cashflow_mode == "cumulative"
                else charts.cash_flow_monthly(flow, sources))

    # The category chart ignores the category filter, so you can see and add others
    others = apply_filters(full, {**state, "categories": []})
    selected = state.get("categories", [])
    categories = (charts.category_pie(others, order, selected)
                  if category_mode == "pie" else charts.category_bars(others, selected))
    return kpis(df, flow=flow), trend, cashflow, categories


@callback(
    *[Output(f"ov-flag-title-{flag}", "children") for flag in FLAGS],
    *[Output(f"ov-flag-{flag}", "figure") for flag in FLAGS],
    Input("filter-state", "data"),
)
def update_flags(state):
    """One small monthly chart per flag, aligned on the same months. A flag's own
    'Remove' toggle is ignored here (otherwise its chart would always be empty)."""
    state = state or {}
    full = get_data()
    months = monthly_totals(apply_filters(full, state)).index
    titles, figures = [], []
    for flag in FLAGS:
        remove = [f for f in state.get("remove", []) if f != flag]
        only = apply_filters(full, {**state, "remove": remove, "flags": {flag: "only"}})
        titles.append(f"{FLAG_LABELS[flag]} · € {only['amount'].sum():,.0f}")
        figures.append(charts.monthly_trend(only, months=months if len(months) else None,
                                            height=220))
    return *titles, *figures


@callback(
    Output("f-categories", "value"),
    Output("ov-categories", "clickData"),
    Input("ov-categories", "clickData"),
    State("f-categories", "value"),
    prevent_initial_call=True,
)
def toggle_category(click, selected):
    """Clicking a bar or slice adds/removes that category in the sidebar filter."""
    if not click:
        return dash.no_update, None
    point = click["points"][0]
    category = point.get("label", point.get("y"))  # pie slices have a label, bars a y
    if category == REST:  # the grouped small categories, not a real one
        return dash.no_update, None
    selected = list(selected or [])
    if category in selected:
        selected.remove(category)
    else:
        selected.append(category)
    return selected, None  # reset clickData so the same bar can be clicked again



@callback(Output("ov-expenses", "children"), Input("filter-state", "data"))
def update_expenses(state):
    """Expenses of the selected categories (chart clicks or the sidebar), all filters applied."""
    state = state or {}
    if not state.get("categories"):
        return []
    df = apply_filters(get_data(), state)
    return expense_table(df, show_month=True)
