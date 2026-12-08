import argparse
import csv
import json
import os
from decimal import Decimal, InvalidOperation
from operator import add

SHUFFLE_PARTITIONS = 4


def parse_event(line):
    try:
        event = json.loads(line, parse_float=Decimal)
    except ValueError:
        return None
    return event if isinstance(event, dict) else None


def to_decimal(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, Decimal)):
        result = Decimal(value)
    elif isinstance(value, str):
        try:
            result = Decimal(value.strip())
        except InvalidOperation:
            return None
    else:
        return None
    return result if result.is_finite() else None


def to_user_id(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, Decimal):
        if value.is_finite() and value == value.to_integral_value():
            return int(value)
        return None
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            return None
    return None


def is_purchase(event):
    return event.get("event_type") == "purchase"


def purchase_pair(event):
    user_id = to_user_id(event.get("user_id"))
    price = to_decimal(event.get("price"))
    if user_id is None or price is None:
        return None
    return (user_id, price)


def revenue_pipeline(lines):
    events = lines.map(parse_event).filter(lambda e: e is not None)
    purchases = events.filter(is_purchase)
    pairs = purchases.map(purchase_pair).filter(lambda p: p is not None)
    totals = pairs.reduceByKey(add, SHUFFLE_PARTITIONS)
    return totals.sortByKey()


def format_row(user_id, total):
    return [user_id, f"{total:.2f}"]


def write_csv(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["user_id", "revenue"])
        for user_id, total in rows:
            writer.writerow(format_row(user_id, total))


def run(input_path, output_path):
    from pyspark import SparkConf, SparkContext
    conf = (
    SparkConf()
    .setMaster("local[*]")
    .setAppName("rdd")
    .set("spark.ui.enabled", "false")
    .set("spark.driver.host", "127.0.0.1")
    .set("spark.driver.bindAddress", "127.0.0.1")
    .set("spark.default.parallelism", str(SHUFFLE_PARTITIONS))
)

    sc = SparkContext(conf=conf)
    try:
        sc.setLogLevel("ERROR")
        sc.addPyFile(os.path.abspath(__file__))
        lines = sc.textFile(os.path.abspath(input_path))
        rows = revenue_pipeline(lines).collect()
    finally:
        sc.stop()
    write_csv(output_path, rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    run(args.input, args.output)


if __name__ == "__main__":
    main()