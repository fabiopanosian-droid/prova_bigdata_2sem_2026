import argparse
import csv
import os
from decimal import Decimal, InvalidOperation

TOP_N = 5


def resolve_input(path):
    if os.path.isdir(path):
        return os.path.join(path, "revenue_by_category.csv")
    return path


def read_revenues(path):
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            return rows
        missing = [c for c in ("category", "revenue") if c not in reader.fieldnames]
        if missing:
            raise KeyError(f"colunas ausentes em revenue_by_category.csv: {missing}")
        for row in reader:
            category = row["category"]
            raw = row["revenue"]
            if category is None or raw is None:
                continue
            try:
                value = Decimal(raw.strip())
            except InvalidOperation:
                continue
            if not value.is_finite():
                continue
            rows.append((category, value))
    return rows


def top_categories(rows, n=TOP_N):
    ordered = sorted(rows, key=lambda r: (-r[1], r[0]))[:n]
    return [(category, revenue, rank) for rank, (category, revenue) in enumerate(ordered, start=1)]


def write_csv(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["category", "revenue", "rank"])
        for category, revenue, rank in rows:
            writer.writerow([category, f"{revenue:.2f}", rank])


def run(input_path, output_path):
    rows = read_revenues(resolve_input(input_path))
    write_csv(output_path, top_categories(rows))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    run(args.input, args.output)


if __name__ == "__main__":
    main()