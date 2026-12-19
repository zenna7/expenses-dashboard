<p align="center">
  <img src="icons/erasmus-expenses.png" alt="Erasmus Expenses icon" width="128">
</p>

<h1 align="center">Erasmus Expenses</h1>

<p align="center">
  A personal, local dashboard to understand where my money goes during my two years of<br>
  Erasmus Mundus master: one year in <b>Sundsvall</b> 🇸🇪, one in <b>Tampere</b> 🇫🇮.
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white">
  <img alt="Dash" src="https://img.shields.io/badge/Dash-Plotly-119DFF?logo=plotly&logoColor=white">
  <img alt="Runs locally" src="https://img.shields.io/badge/data-stays%20on%20your%20machine-2e7d32">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-lightgrey">
</p>

![Overall page](docs/screenshots/overall.png)

> All screenshots use the fake data in [`sample/`](sample/), not my real expenses.

---

## Why I built it

Since the start of my master I have logged every expense in an Apple Numbers spreadsheet:
one row per expense, with a category and a few checkboxes (is it a long-lasting purchase?
an experience? part of a trip home?). Numbers is great for typing things in, but terrible
for answering the questions I actually had:

- *How much does a normal month cost me, and which months were unusual?*
- *Is Tampere really cheaper than Sundsvall, and in which categories?*
- *Where do I spend the most: which shops, which kinds of things?*
- *Am I saving anything, once the scholarship and my parents' help are counted in?*

So I built a dashboard on top of the same spreadsheet. I keep logging expenses in Numbers
as before, and the dashboard reads the file directly and updates whenever I save it.

### Built with Claude

I built this project together with [Claude](https://claude.ai), Anthropic's AI assistant,
as a pair-programming partner. I brought the need, the data and the decisions (what to
show, how my categories work, how the year is split between the two cities). Claude helped
plan the architecture, wrote most of the code, checked each change by running the tests
and looking at the pages in a browser, and adjusted things as I tried them out.
The design decisions, and every feature request, are mine.

---

## Contents

- [What it does](#what-it-does)
- [How it works](#how-it-works)
- [Getting started](#getting-started)
- [Using your own data](#using-your-own-data)
- [Configuration](#configuration)
- [Project structure](#project-structure)
- [Privacy](#privacy)
- [Tests](#tests)
- [License](#license)

---

## What it does

The app has four tabs: **Overall**, one tab per city (**Sundsvall**, **Tampere**) and
**Compare**. Every chart is interactive: hover for details, click a category to drill
into it.

### Overall: the whole picture

A filter sidebar (months, categories, merchants, flags to remove) drives everything on
the page:

- **KPIs**: total spent, monthly average, income and net savings.
- **Cash flow**: income stacked by source (scholarship, parents, other) against expenses,
  or as a cumulative balance.
- **Monthly spending**: total or stacked by category, with the average and a fixed
  €1,400 reference line.
- **By category**: bars or pie. Clicking a category filters the page and lists its
  expenses right below the chart.
- **Flagged expenses only**: one small chart per flag (Long, Experience, Home trip,
  Personal).

![Clicking a category on the Overall page](docs/screenshots/overall-categories.png)

### City pages: month by month

Pick months on the strip at the top (or use *Latest*, *Last 3*, *All*). The view adapts
to how many you pick:

| Selection | What you see |
|---|---|
| **1 month** | Month report: spending against the city average, income and net, flag toggles, each category against a usual month, merchants, the full expense list |
| **2–4 months** | One card per month and categories side by side (one shade per month) |
| **5+ months** | A heatmap of categories × months |

Clicking a category narrows the merchants and the expense list to that category.
A collapsible city overview shows the whole stay, with the selected months shaded.

![A single month in Tampere](docs/screenshots/city-month.png)

![Three months side by side in Sundsvall](docs/screenshots/city-months.png)

### Compare: Sundsvall vs Tampere

- Average month, income, net and savings rate per city, and the difference between them.
- A facts table: cheapest and priciest month, biggest expense, top 3 categories, most
  visited place, average expense.
- Monthly spending of both cities over an academic year (**Aug → Aug**), so the two
  years line up. A slider picks a month, and the cities' categories for that month appear
  below as bars or two pies. Click a category to see the expenses behind it.
- Share of spending per flag in each city.

![Compare page](docs/screenshots/compare.png)

![Comparing one month in both cities](docs/screenshots/compare-month.png)

### Details that matter

- **One colour per category, everywhere.** Rent is always blue, groceries always orange.
  Related categories share a colour family (housing in blues, food in oranges…), and
  merchants take the colour of their category.
- **Merchant grouping.** "Lidl", "LIDL" and "lidl" are merged automatically; other
  variants ("IKEA Cusine" → "IKEA") can be grouped in a small mapping file.
- **Half months are honest.** August 2026 is split between the two cities, so each half
  is marked "½" and left out of averages and "cheapest month" stats.
- **Long-lasting purchases can be spread.** Filtering out *Long* doesn't drop those
  expenses: it spreads each one as 1/12 over that city's year (September → August), which
  shows the real monthly cost of setting up an apartment.
- **A real desktop app.** It opens in its own window from a Dock icon, with no terminal
  and no browser tab.

---

## How it works

```mermaid
flowchart LR
    A[".numbers file<br/>(expenses + income)"] --> B["data.py<br/>find tables · load · cache"]
    B --> C["processing.py<br/>clean · enrich · filter"]
    M["merchants.toml"] --> C
    C --> D["charts.py<br/>DataFrame → figure"]
    C --> E["pages/<br/>overview · location · compare"]
    D --> E
    E --> F["Dash app<br/>browser or own window"]
```

1. **Load**: [`expenses/data.py`](expenses/data.py) opens the Numbers file with
   [`numbers-parser`](https://github.com/masaccio/numbers-parser) and finds the expense
   and income tables by their headers, on any page. The result is cached and re-read only
   when the file (or the config) changes, so saving in Numbers and refreshing is enough.
2. **Clean and enrich**: [`expenses/processing.py`](expenses/processing.py) turns the
   rows into one canonical table: real dates (`"November 2026"` → 2026-11-01), booleans
   for the checkboxes, a `month`, a `location` (Sundsvall before 13 Aug 2026, Tampere
   after) and a `merchant_group`. Income goes from one column per source to one row per
   month and source.
3. **Filter**: every page describes its filters as one small dictionary (months,
   categories, merchants, flags to remove, location), and a single `apply_filters()`
   applies it. That is also where *Long* gets spread over the year.
4. **Draw**: [`expenses/charts.py`](expenses/charts.py) holds plain functions that take a
   DataFrame and return a Plotly figure, with no Dash code, so any page can reuse them.
   Category colours live in [`expenses/settings.py`](expenses/settings.py).
5. **Pages**: each file in [`pages/`](pages/) is a Dash page. The city page is a single
   template registered once per location, so a new city in the config gets its own tab
   automatically.

**A few rules worth knowing**

| Rule | Why |
|---|---|
| Income belongs to the city where the month **ends** | The money arrives at the end of the month, so August 2026 income counts for Tampere |
| Partial months are left out of averages | Half a month would otherwise always be the "cheapest" |
| The academic year runs **August → August** | Lines up Sundsvall (Aug 2025 → Aug 2026) with Tampere (Aug 2026 → Aug 2027) |
| *Long* is spread over **September → August** | 1/12 per month; months not logged yet get nothing |
| Small categories in pies are grouped as **"Rest"** | Keeps pies readable, and doesn't clash with the real "Other" category |

---

## Getting started

Requires **Python 3.11+**. I use conda; a plain `venv` works too.

```bash
git clone https://github.com/zenna7/expenses-dashboard.git
cd expenses-dashboard

conda create -n expenses python=3.12 -y
conda activate expenses
conda install -c conda-forge python-snappy -y   # needed to read .numbers files
pip install -e ".[dev,desktop]"
```

### Run it in the browser

```bash
python app.py        # → http://127.0.0.1:8050
```

Without a `config.toml` the app runs on the fake data in `sample/`, so you can try it
straight away.

### Run it as a desktop app (macOS)

```bash
python desktop.py                 # opens the dashboard in its own window
bash scripts/make_mac_app.sh      # creates "Erasmus Expenses.app" with its icon
```

Drag **Erasmus Expenses.app** to Applications or the Dock. Clicking it starts the
dashboard in the background and opens it in a native window (via
[pywebview](https://pywebview.flowrl.com/)); closing the window quits it. Errors go to
`~/Library/Logs/Erasmus Expenses.log`. Run the script again if you move the project or
recreate the environment.

---

## Using your own data

**Expenses table**: one row per expense.

| Column | Content |
|---|---|
| `Month` | Text like `November 2026`, or a real date (used to split August between the cities) |
| `Place` | Merchant or venue, free text |
| `Expense` | Amount in EUR, positive |
| `Category` | One of the fixed categories (Rent, Groceries, Food, Transport…) |
| `Additional Notes` | Optional free text |
| `Long`, `Experience`, `Home trip`, `Personal` | Checkboxes |

**Income table**: one row per month.

| Column | Content |
|---|---|
| `Month` | Text like `September 2025` |
| `Scholarship`, `Parents`, `Other (sum)` | One column per source (any names work) |
| `TOTAL` | Not used, only checked against the sum of the sources |

Both tables can live in the same `.numbers` file, on any page. A `.csv` works for the
expenses as well.

---

## Configuration

Copy the templates; the copies are git-ignored:

```bash
cp config.example.toml config.toml
cp mappings/merchants.example.toml mappings/merchants.toml
```

**`config.toml`**

```toml
[data]
path = '/Users/me/Library/Mobile Documents/com~apple~CloudDocs/Expenses.numbers'
sheet = ""        # empty: search every page for the expense table
table = ""

[income]
sheet = "Income"  # page with the income table
table = ""

[mappings]
merchants = "mappings/merchants.toml"

# Optional: where you lived. Each location starts at its date and gets its own tab.
# [locations]
# "Sundsvall" = "2000-01-01"
# "Tampere" = "2026-08-13"
```

Use single quotes for paths: TOML treats backslashes inside double quotes as escapes.

**`mappings/merchants.toml`**: group spelling variants of the same place.

```toml
[groups]
"IKEA" = ["IKEA Cusine"]          # exact names, case-insensitive

[patterns]
"K-Market" = ["^k-?market"]       # regular expressions
```

**`expenses/settings.py`**: the colour of each category and the €1,400 reference line.

---

## Project structure

```
expenses-dashboard/
├── app.py                  # Dash app: tab bar + page container
├── desktop.py              # same app in its own window (pywebview)
├── config.example.toml     # configuration template (real config.toml is ignored)
├── expenses/
│   ├── data.py             # find tables, load, cache
│   ├── processing.py       # clean, enrich, filter, stats (pure pandas)
│   ├── charts.py           # DataFrame -> Plotly figure
│   ├── components.py       # shared UI: filter sidebar, cards, KPIs, expense table
│   ├── mappings.py         # merchant mapping files
│   └── settings.py         # category colours, reference line
├── pages/
│   ├── overview.py         # Overall
│   ├── location.py         # city template (one tab per location)
│   └── compare.py          # Compare
├── assets/style.css        # all static styling
├── mappings/               # merchant groups (real file ignored)
├── sample/                 # fake data used when there is no config
├── icons/                  # app icon (PNG + ICNS)
├── scripts/
│   ├── make_sample_data.py # regenerate the fake data
│   ├── make_mac_app.sh     # build "Erasmus Expenses.app"
│   └── make_icon.py        # redraw the icon
├── docs/screenshots/       # images in this README
└── tests/                  # pytest, sample data only
```

---

## Privacy

Everything runs locally and nothing is sent anywhere. The repository never contains real
data:

- `config.toml`, `mappings/*.toml` (except the templates) and everything in `data/` are
  git-ignored.
- `.numbers`, `.xlsx`, `.csv` and `.parquet` files are ignored everywhere except `sample/`.
- The sample data and every screenshot are generated from fake numbers
  ([`scripts/make_sample_data.py`](scripts/make_sample_data.py)).

---

## Tests

```bash
pytest
```

The tests run on the sample data only. They cover the date parsing, merchant grouping,
filters, the city split, partial months, income handling, the *Long* spreading and the
comparison stats.

---

## Built with

[Dash](https://dash.plotly.com/) and [Plotly](https://plotly.com/python/) for the app and
charts, [pandas](https://pandas.pydata.org/) for the data,
[numbers-parser](https://github.com/masaccio/numbers-parser) to read Apple Numbers files,
[pywebview](https://pywebview.flowrl.com/) for the desktop window, and
[Claude](https://claude.ai) as a coding partner.

---

## License

[MIT](LICENSE) © 2026 Marco Zennaro
