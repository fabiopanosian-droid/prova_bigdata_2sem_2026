# Relatório de Uso de IA — MercadoFacil

## Visão geral

Este documento registra como a inteligência artificial foi utilizada durante o desenvolvimento, os testes e a documentação do projeto **MercadoFacil**, cobrindo o ambiente local em máquina de recursos limitados, os estágios do pipeline e as revisões técnicas. A IA apoiou na verificação de decisões, na leitura de contratos e na estruturação da documentação, enquanto a execução dos comandos no terminal, a inspeção dos arquivos reais e a validação final permaneceram sob controle do desenvolvimento do projeto.

---

## Uso de IA por etapa

### Ambiente
- **Tópicos / perguntas tratadas:**
  - *"estrutura padrão?"* (`Dockerfile`)
  - *"docker escrito, próximo passo"*
- **Como a IA ajudou:** auxiliou a revisar a estrutura de container leve (`python:3.10-slim-bookworm` + `openjdk-17-jre-headless`) para evitar peso excessivo no ambiente local e a definir a sequência prática após escrever o `Dockerfile` (construção da imagem, verificação de dependências e testes na amostra).
- **Validação / responsabilidade:** os comandos de build/execução e o comportamento real no ambiente foram verificados no terminal do projeto.

### wordcount
- **Tópico / pergunta tratada:**
  - *"O que o paradigma MapReduce exige?"* (implícito no planejamento apresentado)
- **Como a IA ajudou:** ajudou a explicitar os requisitos centrais do paradigma MapReduce (separação entre fases de mapeamento/particionamento e redução/agregação, chaves/valores determinísticos e tratamento adequado de entradas e contagens) e a alinhar essa lógica com a abordagem em Python puro para evitar overhead de JVM em tarefas simples.
- **Validação / responsabilidade:** conferência da lógica e das saídas geradas (`event_counts.csv` / contagens) sobre os dados do projeto.

### stream
- **Tópico / pergunta tratada:**
  - *"qual a versão do PySpark do requirements.txt"*
- **Como a IA ajudou:** apoiou na conferência da versão do PySpark declarada em `requirements.txt` e na compatibilidade do estágio de micro-lotes com os arquivos de entrada (`events.jsonl` em `data/amostra` e escala).
- **Validação / responsabilidade:** checagem direta no `requirements.txt` e execução do estágio nos testes.

### nosql
- **Tópico / pergunta tratada:**
  - *"O que o round-trip obrigatório exige?"*
- **Como a IA ajudou:** ajudou a esclarecer o que o round-trip exige para não perder informação ou alterar estrutura/tipos ao serializar e desserializar os dados entre etapas do estágio `nosql`.
- **Validação / responsabilidade:** validação do fluxo de leitura/escrita e consistência dos campos nos testes.

### rdd
- **Tópico / pergunta tratada:**
  - *"o Decimal é serializável pelo pickle do Spark?"*
- **Como a IA ajudou:** apoiou na discussão sobre a serialização de `Decimal` com o `pickle` do Spark e no cuidado para preservar precisão numérica exata no cálculo de receita por usuário (`revenue_by_user.csv`), evitando `float`.
- **Validação / responsabilidade:** teste prático no Spark e conferência dos valores monetários gerados.

### sql
- **Tópico / pergunta tratada:**
  - *"qual o esquema dos parquets?"*
- **Como a IA ajudou:** auxiliou na inspeção e no alinhamento dos esquemas dos arquivos Parquet (`events.parquet`, `products.parquet`, `features.parquet`) para as consultas e agregações de receita por categoria (`DECIMAL(38,10)`).
- **Validação / responsabilidade:** conferência do esquema real dos arquivos e dos resultados SQL (`revenue_by_category.csv`).

### ml
- **Tópico / pergunta tratada:**
  - *"qual a versão do PySpark"*
- **Como a IA ajudou:** ajudou a checar a versão do PySpark no ambiente e a separar o que podia ser testado localmente do que dependia de maior folga de recursos no Codespaces/nuvem.
- **Validação / responsabilidade:** verificação do ambiente e coleta de métricas nas execuções correspondentes.

### nlp
- **Tópico / pergunta tratada:**
  - *"o texto vem normalizado?"*
- **Como a IA ajudou:** apoiou na análise de como o texto de `reviews.jsonl` chega ao estágio `nlp` (sem pré-normalização pesada ou modelos externos, usando léxico fixo e contagem direta de ocorrências) e no entendimento de como isso afeta as classificações `neg`, `neu` e `pos` (`10`, `3` e `2` nas `15` reviews da amostra).
- **Validação / responsabilidade:** execução do estágio `nlp` em `data/amostra/reviews.jsonl` e contagem real das classes em `/tmp/sentiment.csv`.

### dw, viz, pipeline, api
- **Tópicos / perguntas tratadas:**
  - Discussões sobre **contrato** e **implementação** (`dw` para top categorias, `viz` para gráficos, `pipeline` para orquestração/resumo e `api` com `/health`, `/resumo`, `/receita-por-categoria`, `/receita-por-categoria/{categoria}`, `/top-categorias` e erros `{"erro": "<mensagem>"}`).
- **Como a IA ajudou:** ajudou a revisar aderência ao contrato exigido, corrigir divergências de nomes de rotas e formatos de erro no `api.md`, estruturar a orquestração em processo único e alinhar os artefatos consumidos pela API.
- **Validação / responsabilidade:** revisão final dos contratos, testes das rotas e verificação dos artefatos de saída.

---

## Limitações, cuidados e boas práticas

- **Limitações da IA:** a IA não acessa diretamente os arquivos locais sem que sejam lidos/colados no terminal, não executa sozinha.
- **Cuidados adotados:** sempre conferir os números reais no terminal (`wc -l`, `wc -c`, `head`, saídas de CSV/JSON), validar o contrato exato da API antes de fechar a documentação e registrar com clareza o que foi testado localmente versus o que ficou para o Codespaces/nuvem.