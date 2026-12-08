import argparse
import csv
import os
import sys
import tempfile

CHUNK_LINES = 100_000
SHUFFLE_PARTITIONS = 4
QUERY_NAME = "event_counts"


def write_chunks(input_path, chunk_dir, chunk_lines=CHUNK_LINES):
    n_chunks = 0
    in_chunk = 0
    out = None
    with open(input_path, encoding="utf-8") as src:
        for line in src:
            if not line.strip():
                continue
            if out is None:
                name = os.path.join(chunk_dir, f"chunk_{n_chunks:06d}.jsonl")
                out = open(name, "w", encoding="utf-8", newline="\n")
            out.write(line if line.endswith("\n") else line + "\n")
            in_chunk += 1
            if in_chunk == chunk_lines:
                out.close()
                out = None
                n_chunks += 1
                in_chunk = 0
    if out is not None:
        out.close()
        n_chunks += 1
    return n_chunks


def consume_stream(input_dir):
    from pyspark.sql import SparkSession
    from pyspark.sql.functions import col
    from pyspark.sql.types import StringType, StructField, StructType

    schema = StructType([StructField("event_type", StringType(), True)])

    spark = (
        SparkSession.builder.master("local[*]")
        .appName("stream")
        .config("spark.sql.shuffle.partitions", SHUFFLE_PARTITIONS)
        .config("spark.ui.enabled", "false")
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")

    try:
        events = (
            spark.readStream.format("json")
            .schema(schema)
            .option("maxFilesPerTrigger", 1)
            .load(input_dir)
        )
        counts = (
            events.where(col("event_type").isNotNull())
            .groupBy("event_type")
            .count()
        )
        query = (
            counts.writeStream.outputMode("complete")
            .format("memory")
            .queryName(QUERY_NAME)
            .trigger(availableNow=True)
            .start()
        )
        query.awaitTermination()
        progress = query.lastProgress
        batches = progress["batchId"] + 1 if progress else 0
        print(f"[stream]  {batches} micro-lotes", file=sys.stderr)
        rows = spark.table(QUERY_NAME).collect()
    finally:
        spark.stop()

    return sorted((r["event_type"], int(r["count"])) for r in rows)


def write_csv(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["event_type", "count"])
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        input_dir = os.path.join(tmp, "input")
        os.makedirs(input_dir)
        n_chunks = write_chunks(args.input, input_dir)
        print(f"[chunks]  {n_chunks} arquivos de até {CHUNK_LINES} linhas", file=sys.stderr)
        rows = consume_stream(input_dir) if n_chunks else []

    print(f"[result]  {len(rows)} tipos de evento", file=sys.stderr)
    write_csv(args.output, rows)


if __name__ == "__main__":
    main()