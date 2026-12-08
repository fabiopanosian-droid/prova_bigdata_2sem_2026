# Documentação da API (`api.md`)

## Visão geral

Serviço HTTP local, concorrente e somente-leitura construído com `http.server` e `ThreadingMixIn` em Python puro, sem rede ou AWS. Na inicialização, carrega em memória os artefatos do pipeline (`revenue_by_category.csv`, `top_categories.csv`, `dashboard_dataset.csv` e `pipeline_summary.json`) para responder rápido no meu pc pessoal sem ler o disco a cada requisição.

---

## Contrato

### Formato geral de resposta
- **Content-Type:** `application/json; charset=utf-8`
- **Codificação:** UTF-8 com `ensure_ascii=False` e chaves ordenadas (`sort_keys=True`).
- **Modo de acesso:** somente-leitura (`GET`); os dados ficam carregados em memória durante a execução do processo.

### Endpoints

| Método | Rota | Descrição | Resposta esperada |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Verifica se o serviço está ativo e pronto (responde em até 30s) | `200 OK` em JSON com o estado de saúde |
| `GET` | `/resumo` | Retorna o resumo consolidado do pipeline (`pipeline_summary.json`) | `200 OK` em JSON com o resumo da execução |
| `GET` | `/receita-por-categoria` | Retorna a receita agregada por categoria (`revenue_by_category.csv`) | `200 OK` em JSON com as categorias e receitas |
| `GET` | `/receita-por-categoria/{categoria}` | Retorna os dados de receita de uma `{categoria}` específica | `200 OK` em JSON da categoria ou `404` se não encontrada |
| `GET` | `/top-categorias` | Retorna o ranking das top 5 categorias (`top_categories.csv`) | `200 OK` em JSON com o ranking de categorias |

### Erros (`404` e `405`)
Respostas de erro seguem o formato `{"erro": "<mensagem>"}` em JSON (`application/json; charset=utf-8`), com `sort_keys=True` e `ensure_ascii=False`:

- **`404 Not Found`:** rota inexistente ou categoria não encontrada em `/receita-por-categoria/{categoria}`.
  ```json
  {
    "erro": "Recurso não encontrado"
  }

  ## Como subir

```bash
./run.sh api --input <diretório-com-artefatos> --port 8000

curl http://localhost:8000/receita-por-categoria


curl http://localhost:8000/receita-por-categoria/livros
curl "http://localhost:8000/receita-por-categoria/casa%20e%20jardim"


curl http://localhost:8000/top-categorias


curl http://localhost:8000/resumo
