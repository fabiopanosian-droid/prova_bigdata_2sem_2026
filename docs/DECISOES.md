# Decisões técnicas



Registro das escolhas feitas no projeto MercadoFacil, cobrindo o ambiente, os estágios do pipeline, a orquestração, a API local e a arquitetura em nuvem.

## Como preencher uma entrada

| Campo | O que escrever |
|---|---|
| **Problema** | O que o estágio precisa resolver, em uma frase, com o contexto dos dados. |
| **Escolha** | O que você usou (ferramenta, API, técnica ou modelo) e como ficou o desenho. |
| **Alternativas consideradas** | Ao menos uma outra opção real, e o que ela faria diferente. |
| **Por que a escolha** | Argumentos ligados ao problema e aos dados, com números ou testes seus quando possível. |
| **Limitações e riscos** | Onde a sua escolha falha, fica cara ou não escala. |
| **O que mudaria em outro cenário** | Que mudança nos dados ou nos requisitos faria você trocar de escolha. |

---

## Ambiente e container

- **Problema:** executar estágios em Python puro, `pandas`/`scikit-learn` e Spark no mesmo container local, sem rede ou AWS, subindo rápido e sem depender do caminho de arquitetura do JDK.
- **Escolha:** imagem base `python:3.10-slim-bookworm` com `openjdk-17-jre-headless` e symlink `/opt/java` apontando para o diretório do Java instalado (`JAVA_HOME=/opt/java`).
- **Alternativas consideradas:** imagem `openjdk:17` com Python instalado por cima, ou `python:3.10` completo (`full`) com `default-jdk`.
- **Por que a escolha:** o `jre-headless` atende ao runtime do Spark sem pacotes gráficos ou compiladores (`jdk` completo), e o symlink `/opt/java` evita quebra de `JAVA_HOME` entre arquiteturas (`amd64` e `arm64`) na inicialização do container.
- **Limitações e riscos:** `slim` omite bibliotecas nativas de sistema caso alguma dependência nova exija compilação; rodar Spark em container local consome mais RAM e tempo de JVM do que scripts em Python puro.
- **O que mudaria em outro cenário:** se o volume crescesse a ponto de exigir cluster Spark distribuído ou se surgissem dependências nativas pesadas, eu separaria a imagem base ou usaria cluster gerenciado.

---

## Estágios do pipeline

### `wordcount`

- **Problema:** contabilizar frequências de termos a partir de entradas textuais divididas em blocos de bytes em execução local determinística.
- **Escolha:** implementação em Python puro seguindo o fluxo explícito de `map`, `combine`, `shuffle` e `reduce`, fatiando por bytes (50 bytes na amostra) e particionando chaves com `zlib.crc32`.
- **Alternativas consideradas:** particionar por linhas (`splitlines`) em vez de bytes, ou usar `hash()` nativo do Python para distribuir chaves.
- **Por que a escolha:** fatiar por 50 bytes testa limites arbitrários de bloco independentemente de `\n`, e `zlib.crc32` produz partições constantes entre execuções, ao contrário de `hash()` que varia por conta do `PYTHONHASHSEED`.
- **Limitações e riscos:** cortar em 50 bytes pode partir tokens no meio se não houver tratamento de fronteira de palavra/linha; tudo roda em um único processo sem paralelismo distribuído real.
- **O que mudaria em outro cenário:** se os textos chegassem em dezenas de gigabytes com alta cardinalidade de tokens, eu moveria a agregação para um motor distribuído ou processamento paralelo em blocos maiores.

### `stream`

- **Problema:** processar eventos em JSON (`events.jsonl`) em micro-lotes de forma incremental e determinística, gerando contagens por `event_type` em `event_counts.csv`.
- **Escolha:** Spark Structured Streaming lendo fonte de arquivos JSON, dividindo a entrada em chunks de 100k linhas para simular micro-lotes, com `trigger(availableNow=True)`, `outputMode("complete")` e sink `memory` consolidado no CSV de saída.
- **Alternativas consideradas:** leitura batch simples com `spark.read.json` ou `trigger(processingTime=...)` contínuo.
- **Por que a escolha:** chunks de 100k linhas exercitam o processamento em micro-lotes sem estourar memória local, e `trigger(availableNow=True)` com `outputMode("complete")` encerra o processamento assim que os lotes atuais terminam, adequado para execução em container sem loop infinito.
- **Limitações e riscos:** `outputMode("complete")` mantém estado completo da agregação em memória, o que pesa se houver explosão de cardinalidade em `event_type`; o sink `memory` fica restrito ao driver/sessão atual.
- **O que mudaria em outro cenário:** em fluxo contínuo de produção com baixa latência e alta cardinalidade de chaves, eu usaria `update` ou `append` com checkpoint durável e sink externo (ex.: Parquet particionado ou broker de streaming).

### `nosql`

- **Problema:** filtrar, agrupar e ordenar documentos de catálogo (`products.json`) no formato esperado (`catalog_query.json`) sem depender de um servidor externo.
- **Escolha:** modelo de documentos em memória simulando agregação estilo MongoDB (`$match`, `$group`, `$sort`) com parser/printer round-trip e normalização de tipos.
- **Alternativas consideradas:** subir um serviço MongoDB no container ou consultar o JSON direto com loops simples em Python sem pipeline declarativo.
- **Por que a escolha:** evita subir banco externo sem rede e sem AWS, mantém os estágios de consulta/agregação explícitos (`$match`, `$group`, `$sort`) e a normalização no round-trip evita bugs de tipos (`int`/`float`/`str`) ao serializar.
- **Limitações e riscos:** carrega os documentos em memória; em catálogos muito grandes (milhões de documentos aninhados), o consumo de RAM e o tempo de execução crescem linearmente.
- **O que mudaria em outro cenário:** se o catálogo passasse de centenas de milhares de documentos com consultas ad-hoc frequentes ou atualizações concorrentes, eu usaria um banco documental ou índice dedicado.

### `rdd`

- **Problema:** calcular receita por usuário a partir de `events.jsonl` (`revenue_by_user.csv`) com precisão numérica usando a API RDD do Spark.
- **Escolha:** Spark RDD puro (`textFile`, `map`, `filter`, `reduceByKey`, `sortByKey`) convertendo valores monetários para `Decimal` e registrando módulos auxiliares via `sc.addPyFile`.
- **Alternativas consideradas:** usar `float` para somar receitas, ou resolver a agregação apenas via DataFrame/SQL.
- **Por que a escolha:** `Decimal` evita erros de representação binária de `float` em somas de valores financeiros, o pipeline RDD exercita explicitamente transformações e ordenação por chave, e `sc.addPyFile` previne falhas de importação/serialização nos executores.
- **Limitações e riscos:** RDDs sem schema estruturado exigem parsing e validação manual de campos malformados; `sortByKey` dispara shuffle global, custoso em alta cardinalidade de `user_id`.
- **O que mudaria em outro cenário:** com centenas de milhões de eventos e necessidade de otimização de plano/pushdown, eu migraria para DataFrames/SQL com partição por chave ou formato colunar.

### `sql`

- **Problema:** consolidar receita por categoria a partir dos dados brutos em `revenue_by_category.csv` com alta precisão decimal e arquivo único.
- **Escolha:** Spark SQL registrando view temporária (`createOrReplaceTempView`), executando agregação via `spark.sql()` com `CAST(price AS DECIMAL(38,10))` e gravando um único CSV via módulo `csv`.
- **Alternativas consideradas:** usar `df.write.csv(...)` nativo do Spark ou somar em memória com `float`.
- **Por que a escolha:** `DECIMAL(38,10)` preserva precisão durante cálculos intermediários em SQL, e escrever o resultado coletado via `csv` evita múltiplos arquivos `part-*.csv` e diretórios de saída, entregando exatamente `revenue_by_category.csv` para consumo direto pelos estágios seguintes e pela API.
- **Limitações e riscos:** coletar (`collect()`) para o driver só é seguro enquanto o volume agregado de categorias couber na memória do processo driver; `CAST` pode falhar se houver strings não numéricas sem pré-filtro.
- **O que mudaria em outro cenário:** se o resultado agregado tivesse milhões de linhas ou precisasse ir direto para um data lake particionado, eu gravaria em Parquet/CSV particionado direto pelo Spark sem `collect()`.

### `ml`

- **Problema:** gerar métricas de modelo (`ml_metrics.json`, incluindo `accuracy`) a partir de `features.parquet` de forma rápida e reprodutível em ambiente local.
- **Escolha:** `DecisionTreeClassifier` do `scikit-learn` com configuração fixa, lendo `features.parquet` via `pandas.read_parquet` e usando as features `price`, `price_ratio` e `user_bucket`.
- **Alternativas consideradas:** modelos mais pesados (`RandomForest`, `GradientBoosting` ou redes neurais) ou MLlib do Spark.
- **Por que a escolha:** `DecisionTreeClassifier` com parâmetros fixos treina e avalia rapidamente em CPU local sem depender de cluster Spark ou GPU, mantendo comportamento determinístico e simples de inspecionar sobre `price`, `price_ratio` e `user_bucket`.
- **Limitações e riscos:** árvores de decisão com configuração fixa podem sofrer overfitting ou limitar capacidade preditiva se a relação entre as features e o alvo for suave ou não linear por patamares; `pandas.read_parquet` carrega o dataset na RAM.
- **O que mudaria em outro cenário:** com datasets maiores que a memória local ou necessidade de maior generalização/calibração, eu testaria validação cruzada, ensembles e treino distribuído ou em batches.

### `nlp`

- **Problema:** classificar sentimentos de avaliações (`reviews.jsonl`) e gerar `sentiment.csv` sem rede e sem baixar modelos externos.
- **Escolha:** classificador em Python puro baseado em léxico fixo, contando ocorrências totais de termos (não palavras distintas) com comparação exata sem normalização adicional.
- **Alternativas consideradas:** modelos pré-treinados de transformers/embeddings ou normalização agressiva (`stemming`/`lemmatization`/remoção de acentos e pontuação).
- **Por que a escolha:** léxico fixo em Python puro roda instantaneamente em container sem acesso à internet, conta o peso repetido de termos relevantes por ocorrência e segue de forma literal a regra de comparação exata definida para o estágio.
- **Limitações e riscos:** comparação exata não captura variações morfológicas, gírias, typos ou ironia/negação (ex.: "não é bom"); léxico fixo exige manutenção manual para novos termos.
- **O que mudaria em outro cenário:** se houvesse necessidade de capturar contexto, negação ou idiomas/domínios variados com GPU/rede disponível, eu avaliaria um modelo estatístico ou neural treinado no domínio.

### `dw`

- **Problema:** selecionar as top 5 categorias por receita (`top_categories.csv`) com precisão numérica e critério de desempate claro.
- **Escolha:** script em Python puro usando `Decimal` para comparar receitas, lendo com `csv.DictReader`, ordenando por receita decrescente e desempatando por `category` crescente, limitado às 5 primeiras.
- **Alternativas consideradas:** comparar com `float` ou ordenar apenas pela receita sem critério secundário em `category`.
- **Por que a escolha:** `Decimal` evita erros de ponto flutuante em empates próximos, `csv.DictReader` lê pelo nome da coluna sem depender da posição fixa das colunas, e o desempate por `category` crescente torna o ranking determinístico.
- **Limitações e riscos:** leitura em memória via `csv.DictReader` assume que o CSV cabe na RAM; truncar em 5 descarta as demais categorias do ranking nesse artefato.
- **O que mudaria em outro cenário:** se o ranking precisasse de mais posições (`top N`), janelas temporais ou cruzamento com dimensões extras do warehouse, eu parametrizaria o limite e usaria SQL/engine analítico.

### `viz`

- **Problema:** gerar o dataset consolidado (`dashboard_dataset.csv`) e visualizações estáticas a partir dos resultados do pipeline em ambiente headless.
- **Escolha:** `pandas` + `matplotlib`, gerando dois gráficos (barras horizontais para receita e barras verticais para participação) e gravando CSV com `lineterminator="\n"`.
- **Alternativas consideradas:** bibliotecas interativas baseadas em navegador/JS ou gravar CSV com o padrão `lineterminator="\r\n"` do módulo `csv` no Windows/padrão.
- **Por que a escolha:** `pandas` e `matplotlib` funcionam em container sem display gráfico, barras horizontais facilitam ler nomes de categorias e barras verticais comparam proporções (`pct_share`), enquanto `lineterminator="\n"` garante quebras Unix consistentes nos testes e parsers.
- **Limitações e riscos:** gráficos estáticos em PNG/imagem não permitem filtragem dinâmica; rótulos longos em eixos podem sobrepor se não houver ajuste de margem/tamanho de figura.
- **O que mudaria em outro cenário:** se o consumo exigisse exploração interativa por múltiplos usuários ou atualização contínua, eu exportaria os dados para uma ferramenta de BI ou camada analítica dedicada.

---

## Orquestração e API

### `pipeline`

- **Problema:** orquestrar os estágios em sequência, gerar os arquivos intermediários no diretório de saída e produzir o resumo JSON (`pipeline_summary.json`) com schema e tipos consistentes.
- **Escolha:** orquestrador em Python puro importando e chamando as funções dos estágios diretamente (sem `subprocess`), salvando intermediários no mesmo diretório de `--output` e normalizando contagens de sentimento com `normalize_sentiment` para sempre manter as chaves `neg`, `neu` e `pos`.
- **Alternativas consideradas:** invocar cada estágio via `subprocess.run` ou gravar intermediários em um diretório fixo hardcoded.
- **Por que a escolha:** chamar os módulos diretamente evita custo extra de spawn de processos, simplifica o `monkeypatch` nos testes unitários e mantém todos os artefatos de uma execução isolados no diretório de `--output`; `normalize_sentiment` evita `KeyError` ou chaves ausentes quando um sentimento não aparece nos dados.
- **Limitações e riscos:** execução sequencial em um único processo significa que uma falha em um estágio interrompe o fluxo completo e o tempo total soma os estágios; importação direta compartilha o espaço de processos e variáveis de ambiente.
- **O que mudaria em outro cenário:** se estágios independentes pudessem rodar em paralelo ou precisassem de isolamento de memória/retry por tarefa, eu usaria um orquestrador de tarefas ou execução isolada por etapa.

### `api`

- **Problema:** expor um serviço HTTP local, concorrente e somente-leitura sobre os artefatos do pipeline (`revenue_by_category.csv`, `top_categories.csv`, `dashboard_dataset.csv` e `pipeline_summary.json`), respondendo em `/health` em até 30s sem rede ou AWS.
- **Escolha:** servidor HTTP em processo próprio usando `http.server` + `ThreadingMixIn`, carregando os 4 arquivos na inicialização em memória, respondendo JSON em UTF-8 com `sort_keys=True` e `ensure_ascii=False`, e tratando rotas inválidas/métodos não permitidos com `404` e `405`.
- **Alternativas consideradas:** `BaseHTTPRequestHandler` simples sem `ThreadingMixIn` (single-thread), ou frameworks web externos como FastAPI/Flask/uvicorn.
- **Por que a escolha:** `ThreadingMixIn` atende múltiplas requisições concorrentes sem depender de pacotes externos nem exigir servidor ASGI/WSGI extra, subindo rápido no container; carregar tudo na startup torna as leituras em memória rápidas e garante que a API não escreva nada no disco durante a operação; `sort_keys=True` e `ensure_ascii=False` tornam as respostas previsíveis e legíveis em português.
- **Limitações e riscos:** o dataset completo fica na memória do processo da API e não reflete alterações nos arquivos no disco sem reiniciar o serviço; o servidor embutido da biblioteca padrão é voltado a uso local/avaliação, não a tráfego público pesado.
- **O que mudaria em outro cenário:** com alto volume de dados que não coubesse na RAM, necessidade de reload sem downtime ou tráfego de produção elevado, eu usaria um banco/cache externo e um servidor de aplicação dedicado atrás de proxy reverso.

---

## Arquitetura em nuvem

- **Problema:** levar a ingestão, o processamento distribuído/analítico e a consulta dos dados da MercadoFacil para a nuvem com separação entre armazenamento, processamento e serving.
- **Escolha:** armazenamento de objetos na nuvem para dados brutos e artefatos processados, jobs de processamento para os estágios batch/streaming e serviço de consulta HTTP desacoplado consumindo os artefatos prontos.
- **Alternativas consideradas:** manter tudo acoplado em uma única VM monolítica com disco local e scripts manuais.
- **Por que a escolha:** separar storage durável, processamento sob demanda e camada de leitura reduz custo ocioso (computação só roda quando há dados/requisições), facilita reprocessamento de estágios a partir dos dados brutos e permite escalar leitura e processamento de forma independente.
- **Limitações e riscos:** transferência entre storage e compute, serialização de formatos e provisionamento de cluster/containers podem aumentar latência e custo se houver excesso de jobs pequenos ou leituras repetidas sem cache.
- **O que mudaria em outro cenário:** se o volume de eventos crescesse continuamente com exigência de SLA de segundos e consultas analíticas complexas concorrentes, eu adotaria ingestão em stream gerenciado, armazenamento colunar particionado e motor/serviço de consulta dimensionado para a carga.