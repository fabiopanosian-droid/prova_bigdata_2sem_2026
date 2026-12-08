import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _raw(raw_dir, name):
    return os.path.join(raw_dir, name)


def _out(work_dir, name):
    os.makedirs(work_dir, exist_ok=True)
    return os.path.join(work_dir, name)


def _read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def count_csv_rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return sum(1 for _ in csv.DictReader(f))


def normalize_sentiment(counts):
    base = base = {"neg": 0, "neu": 0, "pos": 0}

    if not counts:
        return base
    for k, v in counts.items():
        key = str(k).strip().lower()
        if key in base:
            base[key] += int(v)
        else:
            base[key] = int(v)
    return base


def ranked_categories(csv_path, limit=None):
    rows = []
    with open(csv_path, encoding="utf-8", newline="") as f:
        for idx, row in enumerate(csv.DictReader(f)):
            category = (
                row.get("category")
                or row.get("categoria")
                or row.get("name")
                or ""
            )
            raw_rank = row.get("rank") or row.get("posicao") or row.get("posição")
            if raw_rank is not None and str(raw_rank).strip() != "":
                try:
                    rank_val = float(raw_rank)
                    sort_key = (0, rank_val, idx)
                except (TypeError, ValueError):
                    sort_key = (1, float("inf"), idx)
            else:
                raw_val = (
                    row.get("revenue")
                    or row.get("total_revenue")
                    or row.get("receita")
                    or row.get("valor")
                    or 0
                )
                try:
                    rev_val = float(raw_val)
                except (TypeError, ValueError):
                    rev_val = 0.0
                sort_key = (1, -rev_val, idx)

            rows.append((sort_key, category))

    rows.sort(key=lambda item: item[0])
    ordered = [cat for _, cat in rows]
    if limit is not None:
        ordered = ordered[:limit]
    return ordered


def run_stream(raw_dir, work_dir):
    import stream

    output = _out(work_dir, "event_counts.csv")
    stream.run(_raw(raw_dir, "events.jsonl"), output)
    with open(output, encoding="utf-8", newline="") as f:
        return {row["event_type"]: int(row["count"]) for row in csv.DictReader(f)}


def run_nosql(raw_dir, work_dir):
    import nosql

    output = _out(work_dir, "catalog_query.json")
    nosql.run(_raw(raw_dir, "products.json"), output)
    return _read_json(output)


def run_rdd(raw_dir, work_dir):
    import rdd

    output = _out(work_dir, "revenue_by_user.csv")
    rdd.run(_raw(raw_dir, "events.jsonl"), output)
    return output


def run_sql(raw_dir, work_dir):
    import sql

    output = _out(work_dir, "revenue_by_category.csv")
    sql.run(raw_dir, output)
    return output


def run_dw(raw_dir, work_dir):
    import dw

    source = os.path.join(work_dir, "revenue_by_category.csv")
    if not os.path.exists(source):
        run_sql(raw_dir, work_dir)
    output = _out(work_dir, "top_categories.csv")
    dw.run(source, output)
    return output


def run_ml(raw_dir, work_dir):
    import ml

    output = _out(work_dir, "ml_metrics.json")
    ml.run(_raw(raw_dir, "features.parquet"), output)
    return _read_json(output)["accuracy"]


def run_nlp(raw_dir, work_dir):
    import nlp

    output = _out(work_dir, "sentiment.csv")
    nlp.run(_raw(raw_dir, "reviews.jsonl"), output)
    counts = {"pos": 0, "neg": 0, "neu": 0}
    with open(output, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            label = str(row["sentiment"]).strip().lower()
            counts[label] = counts.get(label, 0) + 1
    return normalize_sentiment(counts)


def run_viz(raw_dir, work_dir):
    import viz

    output = _out(work_dir, "dashboard_dataset.csv")
    dataset = viz.build_dataset(os.path.join(work_dir, "top_categories.csv"))
    viz.save_dataset(dataset, output)
    return output


def run_pipeline(raw_dir, work_dir):
    os.makedirs(work_dir, exist_ok=True)

    event_counts = run_stream(raw_dir, work_dir)
    products_por_categoria = run_nosql(raw_dir, work_dir)
    rdd_path = run_rdd(raw_dir, work_dir)
    sql_path = run_sql(raw_dir, work_dir)
    dw_path = run_dw(raw_dir, work_dir)
    ml_accuracy = run_ml(raw_dir, work_dir)
    sentiment_counts = normalize_sentiment(run_nlp(raw_dir, work_dir))
    run_viz(raw_dir, work_dir)

    categorias_lista = ranked_categories(dw_path)
    top_category = categorias_lista[0] if categorias_lista else None

    return {
        "event_counts": event_counts,
        "products_por_categoria": products_por_categoria,
        "usuarios_com_receita": count_csv_rows(rdd_path),
        "categorias_ranqueadas": categorias_lista,
        "top_category": top_category,
        "ml_accuracy": ml_accuracy,
        "sentiment_counts": sentiment_counts,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Executa o pipeline completo.")
    parser.add_argument("--input", required=True, help="Diretório de entrada")
    parser.add_argument(
        "--output",
        required=True,
        help="Caminho do arquivo JSON de saída (ex: pipeline_summary.json)",
    )
    args = parser.parse_args(argv)

    output_abs = os.path.abspath(args.output)
    work_dir = os.path.dirname(output_abs) or "."
    summary = run_pipeline(args.input, work_dir)

    with open(output_abs, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    return summary


if __name__ == "__main__":
    main()