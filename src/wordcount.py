import argparse
import csv
import sys
import zlib
from collections import defaultdict

SPLIT_SIZE_BYTES = 50
N_REDUCERS = 4


def split_input(path, split_size=SPLIT_SIZE_BYTES):
    splits = []
    current = []
    size = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            current.append(line)
            size += len(line.encode("utf-8"))
            if size > split_size:
                splits.append(current)
                current = []
                size = 0
    if current:
        splits.append(current)
    return splits


def map_phase(split):
    pairs = []
    for line in split:
        for word in line.split():
            pairs.append((word, 1))
    return pairs


def combine(pairs):
    local = defaultdict(int)
    for word, count in pairs:
        local[word] += count
    return list(local.items())


def partition(word, n_reducers=N_REDUCERS):
    return zlib.crc32(word.encode("utf-8")) % n_reducers


def shuffle_sort(mapped_outputs, n_reducers=N_REDUCERS):
    partitions = [defaultdict(list) for _ in range(n_reducers)]
    for output in mapped_outputs:
        for word, count in output:
            partitions[partition(word, n_reducers)][word].append(count)
    return [sorted(p.items()) for p in partitions]


def reduce_phase(word, counts):
    return word, sum(counts)


def write_csv(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["word", "count"])
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    splits = split_input(args.input)
    print(f"[split]   {len(splits)} splits", file=sys.stderr)

    mapped = [combine(map_phase(s)) for s in splits]
    print(f"[map]     {sum(len(m) for m in mapped)} pares após combine", file=sys.stderr)

    partitions = shuffle_sort(mapped)
    print(f"[shuffle] chaves por reducer: {[len(p) for p in partitions]}", file=sys.stderr)

    reduced = [reduce_phase(w, c) for part in partitions for w, c in part]
    reduced.sort(key=lambda kv: (-kv[1], kv[0]))
    print(f"[reduce]  {len(reduced)} palavras distintas", file=sys.stderr)

    write_csv(args.output, reduced)


if __name__ == "__main__":
    main()