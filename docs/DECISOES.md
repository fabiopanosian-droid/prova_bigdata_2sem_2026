### Ambiente e container

### `ambiente`
- **Problema:** rodar Python puro, `pandas`/`scikit-learn` e Spark no mesmo container local, sem rede ou AWS, com inicialização rápida e sem depender do caminho específico de arquitetura do JDK.
- **Escolha:** imagem base `python:3.10-slim-bookworm` com `openjdk-17-jre-headless` e symlink `/opt/java` apontando para o diretório do Java instalado (`JAVA_HOME=/opt/java`).
- **Alternativas consideradas:** imagem `openjdk:17` com Python instalado por cima, ou `python:3.10` completo (`full`) com `default-jdk`.
- **Por que a escolha:** no Aspire 4736Z, cada pacote a mais pesa na instalação, no disco e na CPU; `slim` + `jre-headless` deixa o container mais leve para subir, e o symlink `/opt/java` evita ficar caçando caminho de Java quando o ambiente troca ou engasga.

---

## Estágios do pipeline

### `wordcount`
- **Problema:** contabilizar a frequência de palavras a partir de entradas textuais particionadas por bytes em execução local determinística.
- **Escolha:** implementação em Python puro com fluxo MapReduce explícito (`map`, `combine`, `shuffle`, `reduce`), fatiando por bytes (50 bytes na amostra) e usando `zlib.crc32` para particionamento.
- **Alternativas consideradas:** dividir a entrada por linhas em vez de bytes, ou usar `hash()` nativo do Python para distribuir chaves entre partições.
- **Por que a escolha:** rodar em Python puro sem subir JVM evita travar meu pc pessoal em tarefas simples; fatiar em 50 bytes dá para testar rápido em amostra pequena sem esperar muito, e `zlib.crc32` mantém o resultado igual toda vez que eu rodo de novo.

### `stream`
- **Problema:** processar eventos em JSON (`events.jsonl`) de forma incremental em micro-lotes e gerar a contagem por `event_type` em `event_counts.csv`.
- **Escolha:** Spark Structured Streaming com fonte de arquivos JSON, divisão em chunks de 100k linhas para simular micro-lotes, `trigger(availableNow=True)`, `outputMode("complete")` e sink `memory` consolidado no CSV de saída.
- **Alternativas consideradas:** leitura batch direta via `spark.read.json` ou execução contínua com `trigger(processingTime=...)` e sink em arquivo/socket.
- **Por que a escolha:** como o Aspire 4736Z sofre com muita carga de uma vez e não aguenta streaming infinito rodando solto, quebrar em chunks de 100k linhas e usar `trigger(availableNow=True)` faz o Spark processar o que tem e encerrar sem deixar processo pendurado consumindo máquina.

### `nosql`
- **Problema:** filtrar, agrupar e ordenar documentos de catálogo (`products.json`) para gerar `catalog_query.json` sem depender de um servidor externo.
- **Escolha:** modelo de documentos em memória simulando agregação MongoDB (`$match`, `$group`, `$sort`) com parser/printer round-trip e normalização de tipos.
- **Alternativas consideradas:** subir uma instância de MongoDB no container ou consultar o JSON com loops imperativos simples sem pipeline de estágios.
- **Por que a escolha:** subir um MongoDB de verdade no meu pc pessoal ia comer RAM e CPU à toa; fazer em memória com `$match`, `$group` e `$sort` roda leve e permite testar rápido sem depender de serviço externo.

### `rdd`
- **Problema:** calcular a receita por usuário a partir de `events.jsonl` e salvar `revenue_by_user.csv` com precisão numérica usando RDD do Spark.
- **Escolha:** Spark RDD puro (`textFile`, `map`, `filter`, `reduceByKey`, `sortByKey`) com `Decimal` para valores monetários e `sc.addPyFile` para disponibilizar código auxiliar nos workers.
- **Alternativas consideradas:** somar valores usando `float` nativo do Python ou implementar o estágio diretamente com DataFrames/SQL.
- **Por que a escolha:** em máquina lenta, refazer testes várias vezes é comum, então `Decimal` garante conta exata sem arredondamento estranho e `sc.addPyFile` evita erro bobo de importação nos executores depois de esperar o Spark subir.

### `sql`
- **Problema:** agregar receita por categoria a partir dos dados brutos e gravar `revenue_by_category.csv` como arquivo único com alta precisão decimal.
- **Escolha:** Spark SQL com `createOrReplaceTempView`, consulta via `spark.sql()` usando `CAST(price AS DECIMAL(38,10))` e escrita do resultado coletado em um único arquivo via módulo `csv`.
- **Alternativas consideradas:** gravar com `df.write.csv(...)` nativo do Spark ou realizar a agregação com `float` em memória.
- **Por que a escolha:** escrever um CSV único direto pelo módulo `csv` evita ficar abrindo pasta cheia de `part-*.csv` no explorador/terminal lento do Aspire 4736Z, e `DECIMAL(38,10)` mantém a precisão numérica sem precisar rodar várias etapas extras.

### `ml`
- **Problema:** treinar e avaliar um modelo sobre `features.parquet` para gerar `ml_metrics.json` de forma rápida e reprodutível localmente.
- **Escolha:** `DecisionTreeClassifier` do `scikit-learn` com configuração fixa, lendo `features.parquet` via `pandas.read_parquet` e utilizando as features `price`, `price_ratio` e `user_bucket`.
- **Alternativas consideradas:** modelos mais complexos (`RandomForest`, `GradientBoosting` ou redes neurais) ou MLlib do Spark.
- **Por que a escolha:** no meu pc pessoal, treinar ensemble pesado ou subir Spark MLlib demora bem mais e esquenta/trava a máquina; `DecisionTreeClassifier` com configuração fixa roda rápido em CPU simples e dá resultado consistente nos testes.

### `nlp`
- **Problema:** classificar sentimentos de avaliações (`reviews.jsonl`) e gerar `sentiment.csv` sem rede e sem baixar modelos externos.
- **Escolha:** implementação em Python puro com léxico fixo, contando ocorrências totais (não palavras distintas) e aplicando comparação exata sem normalização adicional.
- **Alternativas consideradas:** modelos pré-treinados de NLP/transformers ou normalização textual mais agressiva (remoção de pontuação/acentos, stemming ou lematização).
- **Por que a escolha:** baixar e rodar modelo pesado de NLP no meu pc pessoal sem muita folga é inviável; léxico fixo em Python puro roda quase na hora e conta cada ocorrência direto sem processamento pesado.

### `dw`
- **Problema:** ranquear as top 5 categorias por receita (`top_categories.csv`) com precisão numérica e critério de desempate definido.
- **Escolha:** processamento em Python puro com `Decimal` para comparação de valores, leitura via `csv.DictReader`, ordenação por receita decrescente e desempate por `category` crescente limitado às 5 primeiras.
- **Alternativas consideradas:** usar `float` para comparar receitas ou ordenar apenas por receita sem critério de desempate por `category`.
- **Por que a escolha:** rodar em Python puro com `csv.DictReader` e `Decimal` é leve no Aspire 4736Z e já entrega o top 5 certinho e ordenado sem depender de banco ou motor pesado.

### `viz`
- **Problema:** consolidar o dataset do dashboard (`dashboard_dataset.csv`) e gerar gráficos estáticos em ambiente headless sem display gráfico.
- **Escolha:** `pandas` e `matplotlib`, gerando dois gráficos (barras horizontais para receita e barras verticais para participação) e gravando CSV com `lineterminator="\n"`.
- **Alternativas consideradas:** bibliotecas de visualização interativa para web ou gravação de CSV com `lineterminator="\r\n"` padrão.
- **Por que a escolha:** dashboard interativo ou interface pesada deixaria meu pc pessoal arrastando; `matplotlib` gerando imagem estática em modo headless é bem mais leve e `lineterminator="\n"` evita dor de cabeça com quebra de linha nos arquivos.

---

## Orquestração e API

### `pipeline`
- **Problema:** executar os estágios em ordem, gravar os arquivos intermediários no diretório de `--output` e gerar `pipeline_summary.json` com estrutura consistente.
- **Escolha:** orquestrador em Python puro chamando os módulos diretamente (sem `subprocess`), salvando intermediários no diretório de `--output` e aplicando `normalize_sentiment` para garantir sempre as chaves `neg`, `neu` e `pos`.
- **Alternativas consideradas:** executar cada estágio como processo externo via `subprocess` ou escrever intermediários em um diretório fixo no código.
- **Por que a escolha:** abrir vários `subprocess` seguidos no Aspire 4736Z adiciona tempo morto e overhead à toa; chamar as funções direto economiza tempo em cada rodada de teste e `normalize_sentiment` evita quebrar o resumo quando falta alguma chave.

### `api`
- **Problema:** servir um endpoint HTTP local, concorrente e somente-leitura sobre os artefatos do pipeline (`revenue_by_category.csv`, `top_categories.csv`, `dashboard_dataset.csv` e `pipeline_summary.json`), respondendo em `/health` em até 30s sem rede ou AWS.
- **Escolha:** `http.server` com `ThreadingMixIn` em processo próprio, carregando os 4 arquivos na inicialização em memória, respondendo JSON em UTF-8 com `sort_keys=True` e `ensure_ascii=False`, e retornando `404`/`405` em JSON para rotas ou métodos inválidos.
- **Alternativas consideradas:** servidor single-thread com `BaseHTTPRequestHandler` puro ou frameworks web externos (FastAPI/Flask/uvicorn).
- **Por que a escolha:** `http.server` + `ThreadingMixIn` vem pronto na biblioteca padrão do Python, não exige instalar framework pesado nem subir servidor externo no meu pc pessoal, sobe rápido para responder em `/health` dentro do limite e lê direto da memória sem ficar acessando disco a toda requisição.

---

## Arquitetura em nuvem

### `nuvem`
- **Problema:** estruturar a ingestão, o processamento e a consulta dos dados da MercadoFacil na nuvem separando armazenamento, computação e entrega.
- **Escolha:** armazenamento de objetos para dados brutos e saídas, jobs de processamento para os estágios e serviço de consulta HTTP desacoplado consumindo os artefatos gerados.
- **Alternativas consideradas:** manter tudo acoplado em uma única máquina virtual com disco local e execução manual.
- **Por que a escolha:** deixar tudo preso numa máquina só — como acontece no meu pc pessoal — esbarra em limite de hardware e tempo de execução; separar armazenamento, jobs e consulta na nuvem tira o peso de uma máquina local e permite rodar cada parte no tempo certo.

### Nota para o professor

Problema: PyArrow 15.0.2 compilado com AVX2, CPU Pentium T4300 (2008) sem suporte a AVX
Sintoma: "Instrução ilegal (imagem do núcleo gravada)" ao importar pandas/pyarrow
Estágios afetados: ml, viz, pipeline (nos testes), sql (teste com Spark real)
Como diagnosticamos: grep -m1 "model name" /proc/cpuinfo revelou o processador
Contorno: testes sem pandas usando mocks/stubs, execução real no Codespac