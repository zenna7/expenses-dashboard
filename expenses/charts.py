"""Figure builders: DataFrame -> plotly Figure. No Dash code here."""
import pandas as pd
import plotly.graph_objects as go

from expenses.processing import monthly_totals

# Categorical palette, assigned in this fixed order (validated for colour-blind safety)
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600",
          "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
OTHER = "#b3b3b3"
MUTED = "#cce3fd"     # unselected bars when a selection is active
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#ececec"
SURFACE = "#ffffff"
FONT = '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif'


def _style(fig, height):
    fig.update_layout(
        template="simple_white",
        height=height,
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(family=FONT, color=TEXT_2, size=12),
        margin=dict(l=8, r=8, t=8, b=8),
        hoverlabel=dict(bgcolor=SURFACE, font=dict(family=FONT, color=TEXT)),
        barcornerradius=4,
    )
    fig.update_xaxes(showline=True, linecolor=GRID, ticks="", showgrid=False)
    fig.update_yaxes(showline=False, ticks="", gridcolor=GRID, tickformat=",.0f")
    return fig


def _month_ticks(fig, n_months):
    """One tick per month for short ranges (avoids repeated labels); auto otherwise."""
    fig.update_xaxes(tickformat="%b %Y", hoverformat="%B %Y",
                     dtick="M1" if n_months <= 12 else None)


def empty(message="No expenses match the filters", height=320):
    fig = go.Figure()
    fig.add_annotation(text=message, showarrow=False, font=dict(color=TEXT_2, size=14))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _style(fig, height)


def monthly_trend(df):
    """Single line: total per month, with the average as a dotted reference."""
    totals = monthly_totals(df)
    if totals.empty:
        return empty()
    fig = go.Figure(go.Scatter(
        x=totals.index, y=totals.values, mode="lines+markers",
        line=dict(color=SERIES[0], width=2), marker=dict(size=8, color=SERIES[0]),
        hovertemplate="€ %{y:,.2f}<extra></extra>",
    ))
    avg = totals.mean()
    fig.add_hline(y=avg, line=dict(color=TEXT_2, width=1, dash="dot"),
                  annotation_text=f"avg € {avg:,.0f}", annotation_position="top left",
                  annotation_font_color=TEXT_2)
    fig.update_layout(hovermode="x unified", showlegend=False)
    _month_ticks(fig, len(totals))
    fig.update_yaxes(tickprefix="€ ", rangemode="tozero")
    return _style(fig, 320)


def monthly_by_category(df, order):
    """Stacked bars per month. `order` = categories that get their own colour
    (max 8, decided on the full dataset so filters never repaint them); the rest is 'Other'."""
    totals = monthly_totals(df)
    if totals.empty:
        return empty()
    order = order[:len(SERIES)]
    group = df["category"].where(df["category"].isin(order), "Other")
    pivot = (df.assign(group=group)
               .pivot_table(index="month", columns="group", values="amount", aggfunc="sum")
               .reindex(totals.index).fillna(0.0))

    fig = go.Figure()
    for i, name in enumerate([*order, "Other"]):
        if name not in pivot:
            continue
        fig.add_trace(go.Bar(
            x=pivot.index, y=pivot[name], name=name,
            marker=dict(color=SERIES[i] if name != "Other" else OTHER,
                        line=dict(color=SURFACE, width=2)),
            hovertemplate="€ %{y:,.2f}<extra>" + name + "</extra>",
        ))
    fig.update_layout(barmode="stack", bargap=0.3, hovermode="x unified",
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, traceorder="normal",
                                  font=dict(color=TEXT)))
    _month_ticks(fig, len(totals))
    fig.update_yaxes(tickprefix="€ ")
    return _style(fig, 360).update_layout(margin=dict(t=40))


def category_bars(df, selected=()):
    """Horizontal bars, largest on top. Selected categories stay coloured, others mute."""
    if df.empty:
        return empty(height=200)
    totals = df.groupby("category")["amount"].sum().sort_values()
    share = totals / totals.sum()
    colors = [SERIES[0] if not selected or c in selected else MUTED for c in totals.index]
    fig = go.Figure(go.Bar(
        x=totals.values, y=totals.index, orientation="h",
        marker=dict(color=colors),
        text=[f"€ {v:,.0f} · {s:.0%}" for v, s in zip(totals.values, share.values)],
        textposition="outside", textfont=dict(color=TEXT_2), cliponaxis=False,
        hovertemplate="%{y}<br>€ %{x:,.2f}<extra></extra>",
    ))
    fig.update_layout(bargap=0.35, showlegend=False)
    fig.update_xaxes(showticklabels=False, showline=False, showgrid=False)
    fig.update_yaxes(showgrid=False, tickfont=dict(color=TEXT), ticklabelstandoff=8)
    return _style(fig, 40 + 28 * len(totals)).update_layout(margin=dict(r=110))
