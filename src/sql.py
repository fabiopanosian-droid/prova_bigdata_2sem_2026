import argparse
import csv
import os

SHUFFLE_PARTITIONS = 4


def build_query(price_type="DECIMAL(38,10)"):
    return f"""
SELECT p.category AS category,
       ROUND(SUM(CAST(e.price AS {price_type})), 2) AS revenue
FROM events e
JOIN products p ON e.product_id = p.product_id
WHERE e.event_type = 'purchase'
  AND p.category IS NOT NULL
GROUP BY p.category
ORDER BY p.category
"""


def format_row(category, revenue):
    return [category, f"{revenue:.2f}"]


def write_csv(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["category", "revenue"])
        for category, revenue in rows:
            writer.writerow(format_row(category, revenue))


def table_path(input_dir, name):
    path = os.path.join(input_dir, f"{name}.parquet")
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    return path


def run(input_dir, output_path):
    events_path = table_path(input_dir, "events")
    products_path = table_path(input_dir, "products")

    from pyspark.sql import SparkSession

    spark = (
        SparkSession.builder.master("local[*]")
        .appName("sql")
        .config("spark.sql.shuffle.partitions", SHUFFLE_PARTITIONS)
        .config("spark.ui.enabled", "false")
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .getOrCreate()
    )
    try:
        spark.sparkContext.setLogLevel("ERROR")
        spark.read.parquet(events_path).createOrReplaceTempView("events")
        spark.read.parquet(products_path).createOrReplaceTempView("products")
        result = spark.sql(build_query()).collect()
        rows = [(r["category"], r["revenue"]) for r in result]
    finally:
        spark.stop()
    write_csv(output_path, rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    run(args.input, args.output)


if __name__ == "__main__":
    main()