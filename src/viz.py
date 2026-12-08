#!/usr/bin/env python3
"""Estágio viz: gera dashboard_dataset.csv e os gráficos PNG.

Entrada : top_categories.csv (saída do estágio dw)
Saída   : dashboard_dataset.csv (category,revenue,rank,pct_share)
          docs/img/*.png (gráficos)

Uso:
    python viz.py
    python viz.py --input top_categories.csv --output dashboard_dataset.csv --img-dir docs/img
"""
import argparse
import os

import matplotlib

matplotlib.use("Agg")  # sem interface gráfica
import matplotlib.pyplot as plt
import pandas as pd


def build_dataset(input_path: str) -> pd.DataFrame:
    df = pd.read_csv(input_path)

    df["revenue"] = pd.to_numeric(df["revenue"])

    # Se o arquivo não trouxer rank, calcula pela revenue (maior = 1).
    if "rank" not in df.columns:
        df["rank"] = df["revenue"].rank(method="first", ascending=False).astype(int)

    total = df["revenue"].sum()
    df["pct_share"] = (df["revenue"] / total * 100).round(2)

    df = df.sort_values("rank", ascending=True).reset_index(drop=True)
    return df[["category", "revenue", "rank", "pct_share"]]


def save_dataset(df: pd.DataFrame, output_path: str) -> None:
    out = df.copy()
    # Texto com 2 casas evita saídas como 885.5200000000001.
    out["revenue"] = out["revenue"].map(lambda v: f"{v:.2f}")
    out["pct_share"] = out["pct_share"].map(lambda v: f"{v:.2f}")
    out.to_csv(output_path, index=False, lineterminator="\n")  # \n também no Windows


def chart_revenue_by_category(df: pd.DataFrame, path: str) -> None:
    """Pergunta: quais categorias mais faturam? (barras horizontais, ranking)"""
    d = df.sort_values("rank", ascending=False)  # rank 1 no topo
    fig, ax = plt.subplots(figsize=(9, 5))
    bars = ax.barh(d["category"], d["revenue"], color="#2f6fb0")
    ax.bar_label(bars, labels=[f"{v:,.0f}" for v in d["revenue"]], padding=3)
    ax.set_xlabel("Receita")
    ax.set_title("Receita por categoria (top categorias)")
    ax.margins(x=0.12)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def chart_share(df: pd.DataFrame, path: str) -> None:
    """Pergunta: quanto cada categoria pesa no total? (barras de % de participação)"""
    d = df.sort_values("rank", ascending=True)
    fig, ax = plt.subplots(figsize=(9, 5))
    bars = ax.bar(d["category"], d["pct_share"], color="#e08a2c")
    ax.bar_label(bars, labels=[f"{v:.2f}%" for v in d["pct_share"]], padding=3)
    ax.set_ylabel("Participação na receita (%)")
    ax.set_title("Participação de cada categoria na receita total")
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
    ax.margins(y=0.12)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Estágio viz")
    parser.add_argument("--input", default="top_categories.csv")
    parser.add_argument("--output", default="dashboard_dataset.csv")
    parser.add_argument("--img-dir", default=os.path.join("docs", "img"))
    args = parser.parse_args()

    df = build_dataset(args.input)
    save_dataset(df, args.output)

    os.makedirs(args.img_dir, exist_ok=True)
    chart_revenue_by_category(df, os.path.join(args.img_dir, "receita_por_categoria.png"))
    chart_share(df, os.path.join(args.img_dir, "participacao_por_categoria.png"))

    print(f"OK: {args.output} ({len(df)} linhas) e gráficos em {args.img_dir}/")


if __name__ == "__main__":
    main()