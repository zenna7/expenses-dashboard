"""Figure builders: DataFrame -> plotly Figure. No Dash code here."""
import pandas as pd
import plotly.graph_objects as go

from expenses.processing import monthly_average, monthly_totals
from expenses.settings import REST, category_color, month_shades, shade

# Categorical palette for everything that isn't a category (income sources, merchants,
# single-series lines), assigned in this fixed order (validated for colour-blind safety).
# Categories have fixed colours of their own: see expenses/settings.py
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600",
          "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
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
        dragmode=False,  # no zooming or panning anywhere
    )
    fig.update_xaxes(showline=True, linecolor=GRID, ticks="", showgrid=False, fixedrange=True)
    fig.update_yaxes(showline=False, ticks="", gridcolor=GRID, tickformat=",.0f",
                     fixedrange=True)
    return fig


def _month_ticks(fig, n_months):
    """One tick per month for short ranges (avoids repeated labels); auto otherwise."""
    fig.update_xaxes(tickformat="%b %Y", hoverformat="%B %Y",
                     dtick="M1" if n_months <= 12 else None)


def _hline(fig, y, label, dash):
    """Horizontal reference line with its label on the right."""
    fig.add_hline(y=y, line=dict(color=TEXT_2, width=1, dash=dash),
                  annotation_text=label, annotation_position="top right",
                  annotation_font_color=TEXT_2)


def _highlight(fig, months):
    """Shade the given months (e.g. the ones selected on a city page)."""
    for m in months:
        m = pd.Timestamp(m)
        prev, nxt = m - pd.DateOffset(months=1), m + pd.DateOffset(months=1)
        # from halfway to the previous month to halfway to the next: adjacent bands touch
        fig.add_vrect(x0=m - (m - prev) / 2, x1=m + (nxt - m) / 2,
                      fillcolor=SERIES[0], opacity=0.08, line_width=0, layer="below")


def _reference_line(fig, y):
    """Fixed reference line (e.g. € 1,400), labelled in the legend instead of on the line."""
    fig.add_hline(y=y, line=dict(color=TEXT_2, width=1, dash="dash"))
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="lines", name=f"€ {y:,.0f}",
                             line=dict(color=TEXT_2, width=1, dash="dash"),
                             hoverinfo="skip"))


def empty(message="No expenses match the filters", height=320):
    fig = go.Figure()
    fig.add_annotation(text=message, showarrow=False, font=dict(color=TEXT_2, size=14))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _style(fig, height)


def monthly_trend(df, partial=(), reference=None, months=None, height=320, highlight=()):
    """Single line: total per month, with the average as a dotted reference and an
    optional fixed reference line. Partial months get a hollow marker and are left
    out of the average."""
    totals = monthly_totals(df, months)
    if totals.empty:
        return empty(height=height)
    is_partial = totals.index.isin(partial)
    fig = go.Figure(go.Scatter(
        x=totals.index, y=totals.values, mode="lines+markers",
        line=dict(color=SERIES[0], width=2),
        marker=dict(size=8, color=[SURFACE if p else SERIES[0] for p in is_partial],
                    line=dict(color=SERIES[0], width=2)),
        customdata=["partial month · not in average" if p else "" for p in is_partial],
        hovertemplate="€ %{y:,.2f}<br><i>%{customdata}</i><extra></extra>",
        showlegend=False,
    ))
    avg = monthly_average(totals, partial)
    _hline(fig, avg, f"avg € {avg:,.0f}", "dot")
    if reference:
        _reference_line(fig, reference)
    _highlight(fig, highlight)
    fig.update_layout(hovermode="x unified", showlegend=bool(reference),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0,
                                  font=dict(color=TEXT)))
    _month_ticks(fig, len(totals))
    fig.update_yaxes(tickprefix="€ ", rangemode="tozero")
    fig = _style(fig, height)
    return fig.update_layout(margin=dict(t=40)) if reference else fig


def monthly_by_category(df, order, reference=None, highlight=()):
    """Stacked bars per month. `order` = categories shown on their own (the biggest ones,
    decided on the full dataset); the others are grouped as 'Rest'."""
    totals = monthly_totals(df)
    if totals.empty:
        return empty()
    group = df["category"].where(df["category"].isin(order), REST)
    pivot = (df.assign(group=group)
               .pivot_table(index="month", columns="group", values="amount", aggfunc="sum")
               .reindex(totals.index).fillna(0.0))

    fig = go.Figure()
    for name in [*order, REST]:
        if name not in pivot:
            continue
        fig.add_trace(go.Bar(
            x=pivot.index, y=pivot[name], name=name,
            marker=dict(color=category_color(name), line=dict(color=SURFACE, width=2)),
            hovertemplate="€ %{y:,.2f}<extra>" + name + "</extra>",
        ))
    fig.update_layout(barmode="stack", bargap=0.3, hovermode="x unified",
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, traceorder="normal",
                                  font=dict(color=TEXT)))
    if reference:
        _reference_line(fig, reference)
    _highlight(fig, highlight)
    _month_ticks(fig, len(totals))
    fig.update_yaxes(tickprefix="€ ")
    return _style(fig, 360).update_layout(margin=dict(t=40))


def category_bars(df, selected=()):
    """Horizontal bars, largest on top, in each category's colour.
    Selected categories stay solid, the others fade."""
    if df.empty:
        return empty(height=200)
    totals = df.groupby("category")["amount"].sum().sort_values()
    share = totals / totals.sum()
    fig = go.Figure(go.Bar(
        x=totals.values, y=totals.index, orientation="h",
        marker=dict(color=[category_color(c) for c in totals.index],
                    opacity=[1 if not selected or c in selected else 0.25
                             for c in totals.index]),
        text=[f"€ {v:,.0f} · {s:.0%}" for v, s in zip(totals.values, share.values)],
        textposition="outside", textfont=dict(color=TEXT_2), cliponaxis=False,
        hovertemplate="%{y}<br>€ %{x:,.2f}<extra></extra>",
    ))
    fig.update_layout(bargap=0.35, showlegend=False)
    fig.update_xaxes(showticklabels=False, showline=False, showgrid=False)
    fig.update_yaxes(showgrid=False, tickfont=dict(color=TEXT), ticklabelstandoff=8)
    return _style(fig, 40 + 28 * len(totals)).update_layout(margin=dict(r=110))


def category_pie(df, order, selected=()):
    """Pie of categories (`order` + 'Rest'), in each category's colour.
    Selected categories are pulled out of the pie."""
    if df.empty:
        return empty(height=360)
    group = df["category"].where(df["category"].isin(order), REST)
    totals = df.groupby(group)["amount"].sum()
    names = [n for n in [*order, REST] if n in totals.index]
    colors = [category_color(n) for n in names]
    fig = go.Figure(go.Pie(
        labels=names, values=[totals[n] for n in names], sort=False, direction="clockwise",
        marker=dict(colors=colors, line=dict(color=SURFACE, width=2)),
        pull=[0.08 if n in selected else 0 for n in names],
        texttemplate="%{label}<br>%{percent:.0%}", textposition="outside",
        textfont=dict(color=TEXT), insidetextorientation="horizontal",
        hovertemplate="%{label}<br>€ %{value:,.2f} · %{percent}<extra></extra>",
    ))
    fig.update_layout(showlegend=False)
    return _style(fig, 420).update_layout(margin=dict(t=30, b=30, l=30, r=30))


def cash_flow_monthly(flow, sources, highlight=()):
    """Income as bars stacked by source (negatives go below zero), expenses as a line."""
    if flow is None or flow.empty:
        return empty("No income data")
    fig = go.Figure()
    for i, source in enumerate(sources):
        fig.add_trace(go.Bar(
            x=flow.index, y=flow[source], name=source,
            marker=dict(color=SERIES[i % len(SERIES)], line=dict(color=SURFACE, width=2)),
            hovertemplate="€ %{y:,.2f}<extra>" + source + "</extra>",
        ))
    fig.add_trace(go.Scatter(
        x=flow.index, y=flow["expenses"], name="Expenses", mode="lines+markers",
        line=dict(color=TEXT, width=2), marker=dict(size=8, color=TEXT),
        customdata=flow["net"],
        hovertemplate="€ %{y:,.2f}<br>net € %{customdata:+,.2f}<extra>Expenses</extra>",
    ))
    _highlight(fig, highlight)
    fig.update_layout(barmode="relative", bargap=0.3, hovermode="x unified",
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0,
                                  traceorder="normal", font=dict(color=TEXT)))
    _month_ticks(fig, len(flow))
    fig.update_yaxes(tickprefix="€ ")
    return _style(fig, 360).update_layout(margin=dict(t=40))


def cash_flow_cumulative(flow, highlight=()):
    """Running balance: total income minus total expenses so far."""
    if flow is None or flow.empty:
        return empty("No income data")
    balance = flow["net"].cumsum()
    fig = go.Figure(go.Scatter(
        x=flow.index, y=balance, mode="lines+markers",
        line=dict(color=SERIES[0], width=2), marker=dict(size=8, color=SERIES[0]),
        customdata=flow["net"],
        hovertemplate="balance € %{y:,.2f}<br>this month € %{customdata:+,.2f}<extra></extra>",
    ))
    fig.add_hline(y=0, line=dict(color=TEXT_2, width=1))
    _highlight(fig, highlight)
    fig.update_layout(hovermode="x unified", showlegend=False)
    _month_ticks(fig, len(flow))
    fig.update_yaxes(tickprefix="€ ")
    return _style(fig, 320)


# ── city pages: month selection and month views ──────────────

SEQUENTIAL = [[0, "#f3f8fe"], [0.25, "#9dc8f7"], [0.5, "#519ced"],
              [0.75, "#1b64be"], [1, "#0e3d7e"]]


def month_strip(totals, selected=(), partial=()):
    """Bar per month. Selected months coloured, others muted, partial months hatched
    and marked ½."""
    if totals.empty:
        return empty(height=170)
    selected = {pd.Timestamp(m) for m in selected}
    is_partial = [m in partial for m in totals.index]
    fig = go.Figure(go.Bar(
        x=totals.index, y=totals.values,
        marker=dict(color=[SERIES[0] if m in selected else MUTED for m in totals.index],
                    pattern=dict(shape=["/" if p else "" for p in is_partial],
                                 fgcolor=SURFACE, size=6)),
        text=["½" if p else "" for p in is_partial], textposition="outside",
        textfont=dict(color=TEXT_2), cliponaxis=False,
        hovertemplate="%{x|%B %Y}<br>€ %{y:,.2f}<extra></extra>",
    ))
    fig.update_layout(bargap=0.25, showlegend=False, dragmode=False)
    fig.update_xaxes(tickformat="%b %y", dtick="M1")
    fig.update_yaxes(tickprefix="€ ", nticks=4)
    return _style(fig, 170).update_layout(margin=dict(t=16))


def category_vs_average(df, average, selected=None):
    """This month's spending per category (bars) against the city's usual month (ticks).
    Bars in each category's colour; a selected category stays solid, the others fade."""
    if df.empty:
        return empty("No expenses this month", height=200)
    month = df.groupby("category")["amount"].sum()
    cats = month.index.union(average.index)
    table = pd.DataFrame({"month": month.reindex(cats, fill_value=0.0),
                          "avg": average.reindex(cats, fill_value=0.0)})
    table = table.sort_values(["month", "avg"])
    diff = table["month"] - table["avg"]
    fig = go.Figure([
        go.Bar(x=table["month"], y=table.index, orientation="h", name="This month",
               showlegend=False,
               marker=dict(color=[category_color(c) for c in table.index],
                           opacity=[1 if not selected or c == selected else 0.25
                                    for c in table.index]),
               customdata=diff,
               hovertemplate="%{y}<br>€ %{x:,.2f} · %{customdata:+,.0f} vs avg<extra></extra>"),
        # legend-only entry: bars have one colour per category, so a neutral swatch
        go.Bar(x=[None], y=[None], name="This month", marker=dict(color=TEXT_2)),
        go.Scatter(x=table["avg"], y=table.index, mode="markers", name="City average",
                   marker=dict(symbol="line-ns", size=18, line=dict(width=3, color=TEXT)),
                   hovertemplate="average € %{x:,.2f}<extra></extra>"),
    ])
    fig.update_layout(bargap=0.35, hovermode="closest", dragmode=False,
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0,
                                  font=dict(color=TEXT)))
    fig.update_xaxes(tickprefix="€ ", showgrid=True, gridcolor=GRID)
    fig.update_yaxes(showgrid=False, tickfont=dict(color=TEXT), ticklabelstandoff=8)
    return _style(fig, 70 + 26 * len(table)).update_layout(margin=dict(t=40))


def _merchant_totals(df):
    """Per merchant group: total, number of expenses and main category
    (the category with most of its spending, which gives the merchant its colour)."""
    by_cat = df.groupby(["merchant_group", "category"])["amount"].sum()
    main = by_cat.groupby(level=0).idxmax().map(lambda key: key[1])
    out = df.groupby("merchant_group")["amount"].agg(["sum", "count"])
    out["category"] = main
    out["color"] = [category_color(c) for c in out["category"]]
    return out


def merchant_bars(df):
    """Every merchant group, largest on top, in the colour of its category."""
    if df.empty:
        return empty("No expenses", height=200)
    m = _merchant_totals(df).sort_values("sum")
    fig = go.Figure(go.Bar(
        x=m["sum"], y=m.index, orientation="h", marker=dict(color=m["color"]),
        text=[f"€ {v:,.0f}" for v in m["sum"]], textposition="outside",
        textfont=dict(color=TEXT_2), cliponaxis=False,
        customdata=list(zip(m["count"], m["category"])),
        hovertemplate="%{y} · %{customdata[1]}<br>€ %{x:,.2f} · %{customdata[0]} expenses"
                      "<extra></extra>",
    ))
    fig.update_layout(bargap=0.35, showlegend=False)
    fig.update_xaxes(showticklabels=False, showline=False, showgrid=False)
    fig.update_yaxes(showgrid=False, tickfont=dict(color=TEXT), ticklabelstandoff=8)
    return _style(fig, 40 + 26 * len(m)).update_layout(margin=dict(r=70))


def merchant_pie(df):
    """Every merchant group as a slice, in the colour of its category. Slices are grouped
    by category (biggest category first), so same-coloured slices sit together.
    Only slices of 3% or more get a label."""
    if df.empty:
        return empty("No expenses", height=380)
    m = _merchant_totals(df)
    m["category_total"] = m.groupby("category")["sum"].transform("sum")
    m = m.sort_values(["category_total", "category", "sum"], ascending=[False, True, False])
    share = m["sum"] / m["sum"].sum()
    fig = go.Figure(go.Pie(
        labels=m.index, values=m["sum"], sort=False, direction="clockwise",
        marker=dict(colors=m["color"], line=dict(color=SURFACE, width=2)),
        texttemplate=["%{label}<br>%{percent:.0%}" if s >= 0.03 else "" for s in share],
        textposition="outside", textfont=dict(color=TEXT),
        customdata=m["category"],
        hovertemplate="%{label} · %{customdata}<br>€ %{value:,.2f} · %{percent}<extra></extra>",
    ))
    fig.update_layout(showlegend=False)
    return _style(fig, 400).update_layout(margin=dict(t=30, b=30, l=30, r=30))


def category_grouped(df, months, labels, selected=None):
    """2-4 months side by side: one bar per month inside each category, in the category's
    colour with one shade per month (earliest lightest). Legend shows the shades in grey."""
    if df.empty:
        return empty(height=200)
    pivot = (df.pivot_table(index="category", columns="month", values="amount", aggfunc="sum")
               .reindex(columns=months).fillna(0.0))
    pivot = pivot.loc[pivot.sum(axis=1).sort_values().index]
    shades = month_shades(len(months))
    fig = go.Figure()
    # Horizontal groups stack the first trace at the bottom, so add them in reverse
    # to read top-down in month order (legend reversed to match)
    for i, (m, label) in reversed(list(enumerate(zip(months, labels)))):
        colors = [shade(category_color(c), shades[i]) for c in pivot.index]
        fig.add_trace(go.Bar(
            x=pivot[m], y=pivot.index, orientation="h", name=label, showlegend=False,
            marker=dict(color=colors, line=dict(color=SURFACE, width=1),
                        opacity=[1 if not selected or c == selected else 0.25
                                 for c in pivot.index]),
            # hover text in the bar's colour instead of the month name aside
            hoverlabel=dict(font=dict(color=colors), bordercolor=colors),
            hovertemplate="%{y}<br>€ %{x:,.2f}<extra></extra>",
        ))
        # legend-only entry: the month's shade, in grey
        fig.add_trace(go.Bar(x=[None], y=[None], name=label,
                             marker=dict(color=shade("#8c8c8c", shades[i]))))
    fig.update_layout(barmode="group", bargap=0.25, bargroupgap=0.05, hovermode="closest",
                      dragmode=False,
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0,
                                  traceorder="reversed", font=dict(color=TEXT)))
    fig.update_xaxes(tickprefix="€ ", showgrid=True, gridcolor=GRID)
    fig.update_yaxes(showgrid=False, tickfont=dict(color=TEXT), ticklabelstandoff=8)
    return _style(fig, 70 + len(pivot) * (10 + 9 * len(months))).update_layout(margin=dict(t=40))


def category_heatmap(df, months, labels, selected=None):
    """5+ months: categories x months, darker = more spending."""
    if df.empty:
        return empty(height=200)
    pivot = (df.pivot_table(index="category", columns="month", values="amount", aggfunc="sum")
               .reindex(columns=months).fillna(0.0))
    pivot = pivot.loc[pivot.sum(axis=1).sort_values().index]
    fig = go.Figure(go.Heatmap(
        z=pivot.values, x=labels, y=pivot.index, colorscale=SEQUENTIAL, xgap=2, ygap=2,
        text=[[f"{v:,.0f}" if v else "" for v in row] for row in pivot.values],
        texttemplate="%{text}", textfont=dict(size=11),
        hovertemplate="%{y} · %{x}<br>€ %{z:,.2f}<extra></extra>",
        colorbar=dict(tickprefix="€ ", thickness=10, outlinewidth=0),
    ))
    if selected in pivot.index:
        row = list(pivot.index).index(selected)
        fig.add_shape(type="rect", x0=-0.5, x1=len(labels) - 0.5, y0=row - 0.5, y1=row + 0.5,
                      line=dict(color=TEXT, width=2))
    fig.update_layout(dragmode=False)
    fig.update_xaxes(showline=False, side="top")
    fig.update_yaxes(showgrid=False, tickfont=dict(color=TEXT), ticklabelstandoff=8)
    return _style(fig, 60 + 28 * len(pivot)).update_layout(margin=dict(t=30))


# ── city comparison ──────────────────────────────────────────

AUG_TO_AUG = ["Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb",
              "Mar", "Apr", "May", "Jun", "Jul", "Aug"]


def city_colors(n):
    """One shade of blue per city, earliest city lightest."""
    return [shade(SERIES[0], t) for t in month_shades(n)]


def compare_monthly(cities, highlight=None):
    """One line per city over an academic year (Aug → Aug), so the cities line up.
    cities = [dict(name, slots, values, labels, partial), ...]; partial months hollow.
    `highlight` = slot (0-12) to shade."""
    if not any(len(c["values"]) for c in cities):
        return empty()
    colors = city_colors(len(cities))
    fig = go.Figure()
    for c, color in zip(cities, colors):
        fig.add_trace(go.Scatter(
            x=c["slots"], y=c["values"], name=c["name"], mode="lines+markers",
            showlegend=False, line=dict(color=color, width=2),
            marker=dict(size=8, color=[SURFACE if p else color for p in c["partial"]],
                        line=dict(color=color, width=2)),
            customdata=c["labels"],
            hovertemplate="%{customdata}<br>€ %{y:,.2f}<extra>" + c["name"] + "</extra>",
        ))
        # legend-only entry with a solid marker
        fig.add_trace(go.Scatter(x=[None], y=[None], name=c["name"], mode="lines+markers",
                                 line=dict(color=color, width=2),
                                 marker=dict(size=8, color=color)))
    if highlight is not None:
        fig.add_vrect(x0=highlight - 0.5, x1=highlight + 0.5, fillcolor=SERIES[0],
                      opacity=0.1, line_width=0, layer="below")
    fig.update_layout(hovermode="x unified",
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0,
                                  font=dict(color=TEXT)))
    # No month labels: the slider under the chart names the months
    fig.update_xaxes(tickvals=list(range(13)), showticklabels=False, range=[-0.5, 12.5])
    fig.update_yaxes(tickprefix="€ ", rangemode="tozero", automargin=False)
    # Fixed side margins, so the month slider under the chart can line up (see CSS)
    return _style(fig, 340).update_layout(margin=dict(t=40, l=64, r=16))


def category_compare_bars(values, names, shades=None, selected=None):
    """Spending per category, one bar per series (e.g. city) side by side.
    values = {name: Series(category -> €)}. Bars in the category colour, one shade per
    series (`shades`, default: earliest lightest); biggest difference (or value) on top.
    Legend shows the shades in grey."""
    table = pd.DataFrame({n: values[n] for n in names}).fillna(0.0)
    if table.empty:
        return empty(height=200)
    spread = table.max(axis=1) - table.min(axis=1)
    order = spread if len(names) > 1 else table.iloc[:, 0]
    table = table.loc[order.sort_values().index]
    shades = shades or month_shades(len(names))
    fig = go.Figure()
    # Horizontal groups put the first trace at the bottom: add in reverse so each group
    # reads top-down in series order (legend reversed to match)
    for name, t in reversed(list(zip(names, shades))):
        colors = [shade(category_color(c), t) for c in table.index]
        fig.add_trace(go.Bar(
            x=table[name], y=table.index, orientation="h", name=name, showlegend=False,
            marker=dict(color=colors, line=dict(color=SURFACE, width=1),
                        opacity=[1 if not selected or c == selected else 0.25
                                 for c in table.index]),
            hoverlabel=dict(font=dict(color=colors), bordercolor=colors),
            hovertemplate=name + "<br>€ %{x:,.2f}<extra></extra>",
        ))
        # legend-only entry: the series' shade, in grey
        fig.add_trace(go.Bar(x=[None], y=[None], name=name,
                             marker=dict(color=shade("#8c8c8c", t))))
    fig.update_layout(barmode="group", bargap=0.25, bargroupgap=0.05, hovermode="closest",
                      dragmode=False,
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0,
                                  traceorder="reversed", font=dict(color=TEXT)))
    fig.update_xaxes(tickprefix="€ ", showgrid=True, gridcolor=GRID)
    fig.update_yaxes(showgrid=False, tickfont=dict(color=TEXT), ticklabelstandoff=8)
    return _style(fig, 70 + len(table) * (10 + 9 * len(names))).update_layout(margin=dict(t=40))


def flag_shares(shares, amounts, names, labels):
    """Share of spending per flag, one bar per city (city shades of blue).
    shares/amounts = {city: Series(flag -> share / €)}; labels = {flag: display name}."""
    flags = [f for f in labels if any(f in shares[n].index for n in names)]
    if not flags:
        return empty("No flags left", height=160)
    colors = city_colors(len(names))
    fig = go.Figure()
    for name, color in reversed(list(zip(names, colors))):
        s = shares[name].reindex(flags, fill_value=0.0)
        a = amounts[name].reindex(flags, fill_value=0.0)
        fig.add_trace(go.Bar(
            x=s.values, y=[labels[f] for f in flags], orientation="h", name=name,
            marker=dict(color=color), customdata=a.values,
            text=[f"{v:.0%}" for v in s.values], textposition="outside",
            textfont=dict(color=TEXT_2), cliponaxis=False,
            hovertemplate="%{x:.1%} · € %{customdata:,.0f}<extra>" + name + "</extra>",
        ))
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.05, dragmode=False,
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0,
                                  traceorder="reversed", font=dict(color=TEXT)))
    fig.update_xaxes(showticklabels=False, showline=False, showgrid=False)
    fig.update_yaxes(showgrid=False, tickfont=dict(color=TEXT), ticklabelstandoff=8,
                     categoryorder="array", categoryarray=[labels[f] for f in flags][::-1])
    return _style(fig, 60 + len(flags) * (20 + 18 * len(names))).update_layout(
        margin=dict(t=40, r=50))


def category_pies(values, names, selected=None):
    """One pie per series (e.g. city), side by side, in the category colours.
    values = {name: Series(category -> €)}. A selected category is pulled out.
    Only slices of 4% or more get a label."""
    names = [n for n in names if values[n].sum() > 0]
    if not names:
        return empty(height=360)
    fig = go.Figure()
    width = 1 / len(names)
    for i, name in enumerate(names):
        s = values[name].sort_values(ascending=False)
        share = s / s.sum()
        fig.add_trace(go.Pie(
            labels=s.index, values=s.values, sort=False, direction="clockwise",
            domain=dict(x=[i * width + 0.04, (i + 1) * width - 0.04], y=[0, 0.86]),
            marker=dict(colors=[category_color(c) for c in s.index],
                        line=dict(color=SURFACE, width=2)),
            pull=[0.08 if c == selected else 0 for c in s.index],
            texttemplate=["%{label}<br>%{percent:.0%}" if v >= 0.04 else "" for v in share],
            textposition="outside", textfont=dict(color=TEXT),
            hovertemplate="%{label}<br>€ %{value:,.2f} · %{percent}<extra>" + name + "</extra>",
        ))
        # title above the pie, clear of the outside labels
        fig.add_annotation(text=name, x=(i + 0.5) * width, y=1.0, xref="paper", yref="paper",
                           showarrow=False, font=dict(color=TEXT, size=13))
    fig.update_layout(showlegend=False)
    return _style(fig, 440).update_layout(margin=dict(t=30, b=30, l=30, r=30))
