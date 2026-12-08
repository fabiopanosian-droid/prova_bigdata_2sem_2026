import concurrent.futures
import json
import os
import sys
import threading
from urllib.error import HTTPError
from urllib.request import urlopen, Request

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import api


def _write_sample_data(input_dir):
    with open(os.path.join(input_dir, "revenue_by_category.csv"), "w", encoding="utf-8", newline="") as f:
        f.write(
            "category,revenue\n"
            "eletronicos,679.5\n"
            "livros,885.52\n"
            "casa e banho,120.4\n"
        )

    with open(os.path.join(input_dir, "top_categories.csv"), "w", encoding="utf-8", newline="") as f:
        f.write(
            "category,revenue,rank\n"
            "livros,885.52,1\n"
            "eletronicos,679.5,2\n"
            "casa e banho,120.4,3\n"
        )

    with open(os.path.join(input_dir, "dashboard_dataset.csv"), "w", encoding="utf-8", newline="") as f:
        f.write(
            "category,revenue,rank,pct_share\n"
            "casa e banho,120.4,3,7.143\n"
            "livros,885.52,1,52.541\n"
            "eletronicos,679.5,2,40.316\n"
        )

    summary = {
        "event_counts": {"view": 10, "purchase": 3},
        "products_por_categoria": {"livros": 4, "eletronicos": 2},
        "usuarios_com_receita": 3,
        "categorias_ranqueadas": ["livros", "eletronicos", "casa e banho"],
        "top_category": "livros",
        "ml_accuracy": 0.85,
        "sentiment_counts": {"neg": 1, "neu": 2, "pos": 7},
    }
    with open(os.path.join(input_dir, "pipeline_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)


@pytest.fixture
def server_url(tmp_path):
    data_dir = tmp_path / "artifacts"
    data_dir.mkdir()
    _write_sample_data(str(data_dir))

    server = api.create_server(str(data_dir), port=0, host="127.0.0.1")
    _, port = server.server_address
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        yield f"http://127.0.0.1:{port}", data_dir
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def _get_json(url):
    with urlopen(url, timeout=5) as resp:
        raw = resp.read().decode("utf-8")
        assert "application/json" in resp.headers.get("Content-Type", "")
        assert json.dumps(json.loads(raw), ensure_ascii=False, sort_keys=True) == raw
        return resp.status, json.loads(raw)


def test_health(server_url):
    base_url, _ = server_url
    status, payload = _get_json(f"{base_url}/health")
    assert status == 200
    assert payload == {"status": "ok"}


def test_receita_por_categoria_ordenada_e_formatada(server_url):
    base_url, _ = server_url
    status, payload = _get_json(f"{base_url}/receita-por-categoria")
    assert status == 200
    assert payload == [
        {"category": "casa e banho", "revenue": "120.40"},
        {"category": "eletronicos", "revenue": "679.50"},
        {"category": "livros", "revenue": "885.52"},
    ]


def test_receita_por_categoria_item_e_url_encoded(server_url):
    base_url, _ = server_url
    status, payload = _get_json(f"{base_url}/receita-por-categoria/casa%20e%20banho")
    assert status == 200
    assert payload == {"category": "casa e banho", "revenue": "120.40"}


def test_receita_por_categoria_inexistente_404(server_url):
    base_url, _ = server_url
    with pytest.raises(HTTPError) as exc:
        urlopen(f"{base_url}/receita-por-categoria/inexistente", timeout=5)
    assert exc.value.code == 404
    body = json.loads(exc.value.read().decode("utf-8"))
    assert "erro" in body


def test_top_categorias_ordenado_por_rank(server_url):
    base_url, _ = server_url
    status, payload = _get_json(f"{base_url}/top-categorias")
    assert status == 200
    assert payload == [
        {"category": "livros", "pct_share": "52.54", "rank": 1, "revenue": "885.52"},
        {"category": "eletronicos", "pct_share": "40.32", "rank": 2, "revenue": "679.50"},
        {"category": "casa e banho", "pct_share": "7.14", "rank": 3, "revenue": "120.40"},
    ]
    assert all(isinstance(item["rank"], int) for item in payload)


def test_resumo(server_url):
    base_url, _ = server_url
    status, payload = _get_json(f"{base_url}/resumo")
    assert status == 200
    assert payload["top_category"] == "livros"
    assert payload["ml_accuracy"] == 0.85


def test_caminho_inexistente_404_e_metodo_nao_permitido_405(server_url):
    base_url, _ = server_url

    with pytest.raises(HTTPError) as exc_404:
        urlopen(f"{base_url}/nao-existe", timeout=5)
    assert exc_404.value.code == 404
    assert "erro" in json.loads(exc_404.value.read().decode("utf-8"))

    req = Request(f"{base_url}/health", method="POST", data=b"")
    with pytest.raises(HTTPError) as exc_405:
        urlopen(req, timeout=5)
    assert exc_405.value.code == 405
    assert "erro" in json.loads(exc_405.value.read().decode("utf-8"))


def test_somente_leitura_sem_escrever_arquivos_extras(server_url):
    base_url, data_dir = server_url
    before = sorted(os.listdir(data_dir))
    _get_json(f"{base_url}/health")
    _get_json(f"{base_url}/receita-por-categoria")
    _get_json(f"{base_url}/top-categorias")
    _get_json(f"{base_url}/resumo")
    after = sorted(os.listdir(data_dir))
    assert before == after


def test_requisicoes_concorrentes(server_url):
    base_url, _ = server_url

    def call_endpoint(i):
        endpoint = "/health" if i % 2 == 0 else "/top-categorias"
        status, _ = _get_json(f"{base_url}{endpoint}")
        return status

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(call_endpoint, range(24)))

    assert all(code == 200 for code in results)