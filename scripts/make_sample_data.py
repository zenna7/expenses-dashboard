"""Generate FAKE expenses and income datasets in sample/ (same columns as the real tables).

    python scripts/make_sample_data.py
"""
import csv
import random
from datetime import date
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "sample" / "expenses_sample.csv"
INCOME_OUT = OUT.parent / "income_sample.csv"
INCOME_COLUMNS = ["Month", "Scholarship", "Parents", "Other (sum)", "TOTAL"]
COLUMNS = ["Month", "Place", "Expense", "Category", "Additional Notes",
           "Long", "Experience", "Home trip", "Personal"]

# category -> (merchants incl. spelling variants, rows per month, amount range)
SPEC = {
    "Groceries":        (["Lidl", "LIDL", "K-Market", "k-market", "Prisma"], (6, 10), (8, 60)),
    "Food":             (["Uni Canteen", "Pizzeria Roma", "Sushi Bar", "Cafe Central"], (3, 8), (4, 30)),
    "Drink":            (["Pub Corner", "Wine Shop"], (0, 2), (6, 30)),
    "Clothes":          (["Fashion Store", "Outdoor Shop"], (0, 1), (20, 90)),
    "Rent":             (["Landlord"], (1, 1), (450, 450)),
    "Staying":          (["Hostel Nord", "Hotel Centrale"], (0, 1), (40, 150)),
    "Transport":        (["Train Co", "Bus Card", "Budget Airline"], (1, 3), (3, 120)),
    "Psychologist":     (["Therapy Studio"], (0, 1), (60, 60)),
    "Personal Care":    (["Pharmacy", "Barber"], (0, 2), (5, 35)),
    "Sport":            (["Gym", "Sport Shop"], (0, 1), (15, 50)),
    "Gift (to me)":     (["Bookshop", "Game Store"], (0, 1), (10, 60)),
    "Gift (to others)": (["Flower Shop", "Bookshop"], (0, 1), (10, 50)),
    "Entertainment":    (["Cinema", "Concert Hall"], (0, 2), (8, 45)),
    "Service":          (["Phone Plan", "Laundry"], (1, 2), (5, 20)),
    "Furniture":        (["IKEA", "IKEA Cusine", "Ikea"], (0, 1), (15, 150)),
    "Travel":           (["Ferry Line", "Museum Pass"], (0, 1), (15, 80)),
    "Other":            (["Post Office"], (0, 1), (2, 15)),
    "None":             (["Misc"], (0, 1), (1, 10)),
}
NOTES = ["Symposium", "Deposit new apt", "Birthday", "Conference trip"]


def months():
    y, m = 2025, 9
    while (y, m) <= (2026, 11):
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def period(y, m):
    """Month label as text; August 2026 is split into two halves with real dates."""
    if (y, m) == (2026, 8):
        return random.choice(["2026-08-01", "2026-08-16"])
    return date(y, m, 1).strftime("%B %Y")


def flags(category):
    return {
        "Long": category in ("Furniture", "Clothes") and random.random() < 0.6,
        "Experience": category in ("Entertainment", "Travel", "Food") and random.random() < 0.3,
        "Home trip": category in ("Transport", "Travel", "Food") and random.random() < 0.1,
        "Personal": category == "Gift (to me)" or random.random() < 0.05,
    }


def main():
    random.seed(42)
    rows = []
    for y, m in months():
        for category, (merchants, (lo, hi), (amin, amax)) in SPEC.items():
            for _ in range(random.randint(lo, hi)):
                f = flags(category)
                rows.append({
                    "Month": period(y, m),
                    "Place": random.choice(merchants),
                    "Expense": round(random.uniform(amin, amax), 2),
                    "Category": category,
                    "Additional Notes": random.choice(NOTES) if random.random() < 0.03 else "",
                    **{k: "TRUE" if v else "FALSE" for k, v in f.items()},
                })
    rows.append({"Month": "March 2026", "Place": "", "Expense": 3.27, "Category": "Rounding Error",
                 "Additional Notes": "", "Long": "FALSE", "Experience": "FALSE",
                 "Home trip": "FALSE", "Personal": "FALSE"})

    OUT.parent.mkdir(exist_ok=True)
    with open(OUT, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} fake rows to {OUT}")
    make_income()


def make_income():
    """Aug 2025 - Aug 2027, pre-filled into the future like the real table:
    scholarship known in advance, parents/other only for past months."""
    rows = []
    y, m = 2025, 8
    while (y, m) <= (2027, 8):
        past = (y, m) <= (2026, 11)
        scholarship = 0 if (y, m) == (2025, 8) else 1400
        parents = random.choice([0, 0, 50, 100, 200, 300]) if past else 0
        other = round(random.choice([0, 0, 0, random.uniform(-15, 60)]), 2) if past else 0
        rows.append({"Month": date(y, m, 1).strftime("%B %Y"),
                     "Scholarship": scholarship,
                     "Parents": parents if past else "",
                     "Other (sum)": other if past else "",
                     "TOTAL": round(scholarship + parents + other, 2)})
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    with open(INCOME_OUT, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=INCOME_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} fake rows to {INCOME_OUT}")


if __name__ == "__main__":
    main()
