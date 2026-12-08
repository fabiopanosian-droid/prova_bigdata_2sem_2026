import argparse
import csv
import json
import os

POSITIVE = frozenset(
    "excelente adorei recomendo otima rapida satisfeito perfeito "
    "funcionou bem gostei muito bastante super qualidade".split()
)
NEGATIVE = frozenset(
    "pessimo quebrou nao ruim defeito horrivel decepcionado fraco perda".split()
)


def classify(tokens):
    positives = sum(1 for t in tokens if t in POSITIVE)
    negatives = sum(1 for t in tokens if t in NEGATIVE)
    if positives > negatives:
        return "pos"
    if negatives > positives:
        return "neg"
    return "neu"


def analyze(review):
    text = review.get("text")
    if text is None:
        text = ""
    elif not isinstance(text, str):
        text = str(text)
    tokens = text.split()
    return review["review_id"], len(tokens), classify(tokens)


def read_reviews(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                review = json.loads(line)
            except ValueError:
                continue
            if not isinstance(review, dict) or review.get("review_id") is None:
                continue
            rows.append(analyze(review))
    return rows


def numeric_id(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            return None
    return None


def sort_rows(rows):
    numeric = [numeric_id(r[0]) for r in rows]
    if all(n is not None for n in numeric):
        keyed = sorted(zip(numeric, range(len(rows))))
        return [rows[i] for _, i in keyed]
    return sorted(rows, key=lambda r: str(r[0]))


def write_csv(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["review_id", "tokens", "sentiment"])
        writer.writerows(rows)


def resolve_input(path):
    if os.path.isdir(path):
        return os.path.join(path, "reviews.jsonl")
    return path


def run(input_path, output_path):
    rows = sort_rows(read_reviews(resolve_input(input_path)))
    write_csv(output_path, rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    run(args.input, args.output)


if __name__ == "__main__":
    main()