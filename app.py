"""Dash entry point: tab bar + page container. Each page brings its own filters.

    python app.py   ->   http://127.0.0.1:8050
"""
import dash
from dash import Dash, Input, Output, callback, dcc, html

app = Dash(__name__, use_pages=True, suppress_callback_exceptions=True)

app.layout = html.Div(className="app", children=[
    dcc.Location(id="url"),
    html.Nav(id="nav"),
    dash.page_container,
])


@callback(Output("nav", "children"), Input("url", "pathname"))
def update_nav(pathname):
    return [dcc.Link(page["name"], href=page["relative_path"],
                     className="active" if page["relative_path"] == pathname else "")
            for page in dash.page_registry.values()]


if __name__ == "__main__":
    app.run(debug=True)
