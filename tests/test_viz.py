"""Testes do estágio viz. Rodar com: pytest test_viz.py"""
import csv
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import viz  # noqa: E402


def write_csv(path, text):
    with open(path, "w", newline="") as f:
        f.write(text)


def read_rows(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def run_main(monkeypatch, tmp_path, input_text):
    inp = tmp_path / "top_categories.csv"
    out = tmp_path / "dashboard_dataset.csv"
    img = tmp_path / "docs" / "img"
    write_csv(inp, input_text)
    monkeypatch.setattr(
        sys, "argv",
        ["viz.py", "--input", str(inp), "--output", str(out), "--img-dir", str(img)],
    )
    viz.main()
    return out, img


BASIC = "category,revenue,rank\nbeleza,1000,1\nesporte,500.5,2\ncama,250,3\n"


def test_header_exato(monkeypatch, tmp_path):
    out, _ = run_main(monkeypatch, tmp_path, BASIC)
    with open(out, newline="") as f:
        assert f.readline().rstrip("\n") == "category,revenue,rank,pct_share"


def test_pct_share_calculo_e_duas_casas(monkeypatch, tmp_path):
    out, _ = run_main(monkeypatch, tmp_path, BASIC)
    rows = read_rows(out)
    # total = 1750.5
    assert [r["pct_share"] for r in rows] == ["57.13", "28.59", "14.28"]


def test_revenue_com_duas_casas(monkeypatch, tmp_path):
    out, _ = run_main(monkeypatch, tmp_path, BASIC)
    assert [r["revenue"] for r in read_rows(out)] == ["1000.00", "500.50", "250.00"]


def test_revenue_sem_ruido_de_ponto_flutuante(monkeypatch, tmp_path):
    out, _ = run_main(
        monkeypatch, tmp_path,
        "category,revenue,rank\na,885.5200000000001,1\nb,100.1,2\n",
    )
    assert read_rows(out)[0]["revenue"] == "885.52"


def test_ordenacao_por_rank_crescente(monkeypatch, tmp_path):
    out, _ = run_main(
        monkeypatch, tmp_path,
        "category,revenue,rank\nc,10,3\na,100,1\nb,50,2\n",
    )
    rows = read_rows(out)
    assert [r["rank"] for r in rows] == ["1", "2", "3"]
    assert [r["category"] for r in rows] == ["a", "b", "c"]


def test_rank_calculado_quando_ausente(monkeypatch, tmp_path):
    out, _ = run_main(
        monkeypatch, tmp_path,
        "category,revenue\nc,10\na,100\nb,50\n",
    )
    rows = read_rows(out)
    assert [(r["category"], r["rank"]) for r in rows] == [("a", "1"), ("b", "2"), ("c", "3")]


def test_soma_dos_percentuais_proxima_de_100(monkeypatch, tmp_path):
    out, _ = run_main(monkeypatch, tmp_path, BASIC)
    total = sum(float(r["pct_share"]) for r in read_rows(out))
    assert total == pytest.approx(100, abs=0.05)


def test_fim_de_linha_e_apenas_lf(monkeypatch, tmp_path):
    out, _ = run_main(monkeypatch, tmp_path, BASIC)
    assert b"\r" not in out.read_bytes()


def test_gera_pngs_validos(monkeypatch, tmp_path):
    _, img = run_main(monkeypatch, tmp_path, BASIC)
    pngs = sorted(img.glob("*.png"))
    assert len(pngs) >= 2
    for p in pngs:
        assert p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_build_dataset_colunas_e_tipos(tmp_path):
    inp = tmp_path / "in.csv"
    write_csv(inp, BASIC)
    df = viz.build_dataset(str(inp))
    assert list(df.columns) == ["category", "revenue", "rank", "pct_share"]
    assert len(df) == 3