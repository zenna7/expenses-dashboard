"""App-wide settings that aren't private (private ones live in config.toml).

Category colours: every chart uses the same colour for a category. Related categories
share a hue family (base / light / dark step of the same colour):

    blue     housing         Rent, Furniture (dark), Staying (light)
    orange   food            Groceries, Food (light), Drink (dark)
    aqua     getting around  Transport, Travel (dark)
    yellow   for me          Clothes, Personal Care (dark)
    magenta  gifts           Gift (to me), Gift (to others) (dark)
    green    wellbeing       Sport, Psychologist (light)
    violet   free time       Entertainment, Service (light)
    red      other           Other
    greys                    None, Rounding Error
"""

REFERENCE_LINE = 1400  # fixed € line on the monthly spending charts

CATEGORY_COLORS = {
    "Rent": "#257de0",
    "Furniture": "#185192",
    "Staying": "#87b8ee",
    "Groceries": "#f47230",
    "Food": "#f9b18d",
    "Drink": "#9f4a1f",
    "Transport": "#00b894",
    "Travel": "#007860",
    "Clothes": "#f2a600",
    "Personal Care": "#9d6c00",
    "Gift (to me)": "#ee7fac",
    "Gift (to others)": "#9b5370",
    "Sport": "#008a17",
    "Psychologist": "#73bf7f",
    "Entertainment": "#6a4ce2",
    "Service": "#ad9def",
    "Other": "#ec4647",
    "None": "#8c8c8c",
    "Rounding Error": "#bdbdbd",
}
UNKNOWN_CATEGORY = "#8c8c8c"  # a category not listed above

REST = "Rest"          # label for small categories grouped together in pies/stacks
REST_COLOR = "#d9d9d9"


def category_color(category):
    if category == REST:
        return REST_COLOR
    return CATEGORY_COLORS.get(category, UNKNOWN_CATEGORY)


def shade(hex_color, t):
    """Lighter (t < 0, towards white) or darker (t > 0, towards black) version of a colour."""
    rgb = [int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]
    target = 0 if t > 0 else 255
    return "#" + "".join(f"{round(c + (target - c) * abs(t)):02x}" for c in rgb)


def month_shades(n):
    """Shade steps for n months side by side: earliest lightest, latest darkest."""
    return {1: [0.0], 2: [-0.35, 0.15], 3: [-0.45, 0.0, 0.3],
            4: [-0.5, -0.2, 0.1, 0.35]}.get(n, [0.0] * n)
