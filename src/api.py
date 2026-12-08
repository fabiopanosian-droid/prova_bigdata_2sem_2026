import argparse
import csv
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn
from urllib.parse import unquote, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _format_two_decimals(value):
    try:
        return f"{float(value):.2f}"
    except (TypeError, ValueError):
        return "0.00"


def load_revenue_by_category(input_dir):
    path = os.path.join(input_dir, "revenue_by_category.csv")
    items = []
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            category = (row.get("category") or row.get("categoria") or "").strip()
            raw_rev = (
                row.get("revenue")
                or row.get("total_revenue")
                or row.get("receita")
                or "0"
            )
            items.append(
                {
                    "category": category,
                    "revenue": _format_two_decimals(raw_rev),
                }
            )
    items.sort(key=lambda item: item["category"])
    return items


def load_top_categories(input_dir):
    path = os.path.join(input_dir, "dashboard_dataset.csv")
    if not os.path.exists(path):
        path = os.path.join(input_dir, "top_categories.csv")

    items = []
    with open(path, encoding="utf-8", newline="") as f:
        for idx, row in enumerate(csv.DictReader(f), start=1):
            category = (row.get("category") or row.get("categoria") or "").strip()
            raw_rev = row.get("revenue") or row.get("receita") or "0"
            raw_rank = row.get("rank")
            try:
                rank_val = int(float(raw_rank)) if raw_rank not in (None, "") else idx
            except (TypeError, ValueError):
                rank_val = idx
            raw_pct = row.get("pct_share") or row.get("share") or "0"
            items.append(
                {
                    "category": category,
                    "revenue": _format_two_decimals(raw_rev),
                    "rank": rank_val,
                    "pct_share": _format_two_decimals(raw_pct),
                }
            )
    items.sort(key=lambda item: item["rank"])
    return items


def load_summary(input_dir):
    path = os.path.join(input_dir, "pipeline_summary.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_state(input_dir):
    # Garante leitura de todos os arquivos esperados na inicialização (somente leitura)
    top_csv_path = os.path.join(input_dir, "top_categories.csv")
    if os.path.exists(top_csv_path):
        with open(top_csv_path, encoding="utf-8", newline="") as f:
            list(csv.DictReader(f))

    revenue_list = load_revenue_by_category(input_dir)
    revenue_by_cat = {item["category"]: item for item in revenue_list}
    top_categories = load_top_categories(input_dir)
    summary = load_summary(input_dir)

    return {
        "revenue_list": revenue_list,
        "revenue_by_cat": revenue_by_cat,
        "top_categories": top_categories,
        "summary": summary,
    }


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address, RequestHandlerClass, state):
        self.state = state
        super().__init__(server_address, RequestHandlerClass)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):
        # Evita ruído desnecessário no stdout/stderr durante testes ou execução
        return

    def _send_json(self, payload, status_code=200):
        body = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _is_known_path(self, path):
        clean = path.rstrip("/") or "/"
        if clean in ("/health", "/receita-por-categoria", "/top-categorias", "/resumo"):
            return True
        if clean.startswith("/receita-por-categoria/"):
            rest = clean[len("/receita-por-categoria/") :]
            return len(rest) > 0 and "/" not in rest
        return False

    def _handle_unsupported_method(self):
        parsed = urlparse(self.path)
        if self._is_known_path(parsed.path):
            self._send_json({"erro": "Método não permitido"}, status_code=405)
        else:
            self._send_json({"erro": "Caminho não encontrado"}, status_code=404)

    def do_GET(self):
        parsed = urlparse(self.path)
        clean = parsed.path.rstrip("/") or "/"
        state = self.server.state

        if clean == "/health":
            self._send_json({"status": "ok"}, status_code=200)
            return

        if clean == "/receita-por-categoria":
            self._send_json(state["revenue_list"], status_code=200)
            return

        prefix = "/receita-por-categoria/"
        if clean.startswith(prefix):
            raw_cat = clean[len(prefix) :]
            if "/" in raw_cat or not raw_cat:
                self._send_json({"erro": "Caminho não encontrado"}, status_code=404)
                return
            category = unquote(raw_cat)
            item = state["revenue_by_cat"].get(category)
            if item is None:
                self._send_json(
                    {"erro": f"Categoria não encontrada: {category}"},
                    status_code=404,
                )
                return
            self._send_json(item, status_code=200)
            return

        if clean == "/top-categorias":
            self._send_json(state["top_categories"], status_code=200)
            return

        if clean == "/resumo":
            self._send_json(state["summary"], status_code=200)
            return

        self._send_json({"erro": "Caminho não encontrado"}, status_code=404)

    def do_POST(self):
        self._handle_unsupported_method()

    def do_PUT(self):
        self._handle_unsupported_method()

    def do_DELETE(self):
        self._handle_unsupported_method()

    def do_PATCH(self):
        self._handle_unsupported_method()

    def do_HEAD(self):
        self._handle_unsupported_method()

    def do_OPTIONS(self):
        self._handle_unsupported_method()


def create_server(input_dir, port=8000, host="0.0.0.0"):
    state = load_state(input_dir)
    return ThreadedHTTPServer((host, port), Handler, state)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Servidor HTTP somente-leitura para consulta dos dados do pipeline.")
    parser.add_argument("--input", required=True, help="Diretório com as saídas dos estágios anteriores")
    parser.add_argument("--port", type=int, default=8000, help="Porta HTTP (padrão: 8000)")
    args = parser.parse_args(argv)

    server = create_server(args.input, port=args.port, host="0.0.0.0")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()