# Planejamento do Projeto — MercadoFacil

## 1. Problema de negócio

A MercadoFacil gera eventos de navegação e compra (`view`, `add_to_cart`, `purchase`), dados de catálogo de produtos e avaliações de clientes em diferentes formatos, mas precisa consolidar esses dados em um pipeline reprodutível para medir receita por categoria e por usuário, ranquear as categorias líderes, analisar o sentimento das avaliações, treinar um modelo preditivo básico e expor os resultados via API local e processamento em escala na nuvem.

---

## 2. Objetivos

- **Processar 100% dos estágios do pipeline** (`wordcount`, `stream`, `nosql`, `rdd`, `sql`, `ml`, `nlp`, `dw`, `viz`, `pipeline` e `api`) de forma determinística e reprodutível na amostra (`60` eventos) e preparar a execução em escala (`5.000.000` eventos no `gerar_dados.py`).
- **Garantir precisão financeira exata** nos cálculos de receita (`revenue_by_user.csv`, `revenue_by_category.csv` e `top_categories.csv`) usando `Decimal` / `DECIMAL(38,10)`, sem erros de arredondamento de ponto flutuante.
- **Classificar 100% das avaliações** de `reviews.jsonl` (`15` reviews na amostra) em `neg`, `neu` e `pos` em `sentiment.csv` sem dependência de rede ou modelos externos.
- **Servir os resultados via API HTTP local** com resposta em `/health` em até `30s`, retornando JSON UTF-8 validado nos endpoints `/health`, `/resumo`, `/receita-por-categoria`, `/receita-por-categoria/{categoria}` e `/top-categorias`.
- **Entregar o pacote completo de documentação e evidências** (`DECISOES.md`, `fundamentos.md`, `api.md`, `modelo-dimensional.md`, `modelo-dimensional.sql`, `analise.md`, `planejamento.md` e `arquitetura.png`).

---

## 3. Dados e fontes

Os dados são gerados de forma determinística pelo `gerar_dados.py` (`VOLUME_AMOSTRA = 60` e `VOLUME_ESCALA = 5_000_000`):

- **`events.jsonl` / `events.parquet`:** log de eventos (`event_id`, `user_id`, `product_id`, `event_type` — `view`, `add_to_cart`, `purchase` — `price` e `ts`). Na amostra: `60` linhas (`7.730` bytes em `.jsonl`).
- **`products.json` / `products.parquet`:** catálogo de produtos (`product_id`, `category`, `brand` e atributos do item). Na amostra: `72` linhas (`1.416` bytes em `.json`).
- **`reviews.jsonl`:** avaliações textuais dos clientes (`review_id`, `product_id`, `rating`, `text`). Na amostra: `15` linhas (`1.772` bytes).
- **`features.parquet`:** conjunto de atributos preparados para treino/avaliação de ML (`price`, `price_ratio`, `user_bucket` e alvo). Na amostra: `17` linhas (`6.009` bytes).
- **`titles.txt`:** títulos textuais usados na contagem de palavras em MapReduce (`10` linhas, `215` bytes na amostra).

---

## 4. Ferramentas de Big Data

- **Docker (`python:3.10-slim-bookworm` + `openjdk-17-jre-headless`):** empacota Python e Java no mesmo ambiente local leve, sem depender de rede ou instalação pesada no meu pc pessoal.
- **Apache Spark (RDD, Spark SQL e Structured Streaming):** processa os estágios distribuídos (`stream`, `rdd` e `sql`) com micro-lotes (`availableNow=True` em chunks de 100k linhas), precisão `DECIMAL(38,10)` e compatibilidade com execução em escala.
- **Python 3.10 (biblioteca padrão + `Decimal`, `http.server` + `ThreadingMixIn`, `zlib.crc32`):** executa os estágios leves e determinísticos (`wordcount`, `nosql`, `nlp`, `dw`, `pipeline` e `api`) sem pagar o custo de subir JVM ou servidores pesados para tarefas simples.
- **`pandas`, `scikit-learn` e `matplotlib`:** leitura colunar de `.parquet`, treino rápido de `DecisionTreeClassifier` no estágio `ml` e geração de gráficos estáticos em modo headless no estágio `viz`.
- **Armazenamento de objetos e jobs em nuvem (`aws-lab`):** desacopla dados brutos (`raw`), processamento em escala (`5.000.000` eventos) e saídas analíticas fora da máquina local.

---

## 5. Arquitetura

![Arquitetura do pipeline MercadoFacil](arquitetura.png)

O fluxo segue quatro camadas:
1. **Ingestão e armazenamento bruto:** arquivos de entrada (`events.jsonl`, `products.json`, `reviews.jsonl`, `titles.txt` e `.parquet`) locais ou em bucket `raw` na nuvem.
2. **Processamento em estágios:**
   - Python puro para `wordcount` (MapReduce por bytes), `nosql` (pipeline `$match`/`$group`/`$sort` em memória), `nlp` (léxico fixo) e `dw` (ranking top 5 com `Decimal`).
   - Spark para `stream` (micro-lotes em `events.jsonl`), `rdd` (receita por usuário com `Decimal`) e `sql` (receita por categoria com `DECIMAL(38,10)`).
   - `pandas` + `scikit-learn` para `ml` (`DecisionTreeClassifier`) e `matplotlib` para `viz`.
3. **Orquestração:** `pipeline.py` executa os estágios em sequência dentro do mesmo processo e consolida `pipeline_summary.json`.
4. **Consumo e análise:** API HTTP local (`ThreadingMixIn`) servindo os artefatos em memória e modelagem dimensional (`fato_eventos` e dimensões) para consultas analíticas.

---

## 6. Riscos

- **Limitação de hardware local (RAM/CPU):** subir várias instâncias de Spark, processos paralelos ou modelos pesados no meu pc pessoal pode deixar a execução muito lenta ou travar o ambiente.
- **Divergência entre contrato e implementação:** diferenças pequenas em nomes de rotas (`/resumo`, `/receita-por-categoria`, etc.), formato de erro (`{"erro": "..."}`) ou chaves de JSON quebram validações automáticas.
- **Inconsistência numérica ou de formato:** uso de `float` em soma monetária ou falta de padronização de quebra de linha (`\n`) e encoding UTF-8 pode gerar diferenças de centavos ou falha de leitura entre estágios.
- **Dependência de ambiente externo para escala e ML completo:** rodar volumes grandes (`5.000.000` de eventos) ou etapas pesadas localmente compromete o tempo de entrega caso não haja fallback em nuvem/Codespaces.

---

## 7. Cronograma

| Etapa | Atividade principal | Entregáveis |
| :--- | :--- | :--- |
| **Etapa 1** | Setup do ambiente, container `slim` e geração/inspeção dos dados da amostra | `Dockerfile`, `requirements.txt`, `run.sh`, dados em `data/amostra` |
| **Etapa 2** | Implementação dos estágios em Python puro e Spark (`wordcount`, `stream`, `nosql`, `rdd`, `sql`) | Scripts em `src/` e CSVs/JSONs intermediários |
| **Etapa 3** | Implementação de `ml`, `nlp`, `dw`, `viz`, orquestrador `pipeline` e servidor `api` | `pipeline_summary.json`, gráficos estáticos e endpoints HTTP |
| **Etapa 4** | Configuração da arquitetura em escala na nuvem e testes de validação | Infra/scripts em `aws-lab` e validação dos outputs |
| **Etapa 5** | Redação da documentação técnica, modelagem dimensional e análise final | `DECISOES.md`, `fundamentos.md`, `api.md`, `modelo-dimensional.md/.sql`, `analise.md`, `planejamento.md` e `arquitetura.png` |

---

## O que mudou em relação ao planejado e por quê

- **Execução de etapas pesadas (ML e escala) movida para Codespaces / nuvem:** o plano inicial previa validar todos os estágios localmente antes de subir para a nuvem, mas no meu pc pessoal o overhead de memória e CPU tornou inviável rodar o treino de ML e o volume de escala (`5.000.000` de eventos) dentro de um tempo razoável. Por isso, a máquina local ficou focada na amostra (`60` eventos) e nos estágios leves, deixando ML completo e escala para o Codespaces/AWS.
- **Orquestração em processo único em vez de `subprocess`:** para evitar abrir múltiplos processos Python/JVM seguidos em hardware limitado, o orquestrador passou a chamar os módulos diretamente, reduzindo tempo morto entre estágios.
- **Ajuste fino do contrato da API durante a documentação:** na revisão do `api.md`, as rotas e o formato de erro foram alinhados exatamente ao contrato exigido (`/resumo`, `/receita-por-categoria`, `/receita-por-categoria/{categoria}`, `/top-categorias` e `{"erro": "<mensagem>"}`) para garantir compatibilidade total com os testes.