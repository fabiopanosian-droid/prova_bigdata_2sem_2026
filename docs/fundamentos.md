# Fundamentos

## 1. Características de Big Data na MercadoFacil

- **Volume:** na amostra (`data/amostra`), o `events.jsonl` tem 60 linhas e 7.730 bytes, o `reviews.jsonl` tem 15 linhas e 1.772 bytes, o `products.json` tem 72 linhas e 1.416 bytes e o `titles.txt` tem 10 linhas e 215 bytes (27.008 bytes no total somando os arquivos `.jsonl`, `.json`, `.csv` e `.parquet`). Em escala (`VOLUME_ESCALA = 5_000_000` eventos no `gerar_dados.py`), o `events.jsonl` sobe de 60 para 5.000.000 de linhas (~644 MB), o que roda tranquilo na amostra no meu pc pessoal, mas exige processamento particionado/em lotes em escala.
- **Velocidade:** o `events.jsonl` traz eventos sequenciais com `ts` em epoch subindo de 60 em 60 segundos nas primeiras linhas (`1704067200`, `1704067260`, `1704067320`), cobrindo `add_to_cart`, `purchase` e `view`, junto com avaliações em `reviews.jsonl` (15 linhas na amostra). Em escala, são 5 milhões de eventos chegando/sendo processados em sequência, o que faz sentido trabalhar em lotes ou micro-lotes em vez de jogar tudo de uma vez na memória do meu pc pessoal.
- **Variedade:** o dataset mistura formatos e estruturas diferentes na mesma amostra — JSON por linha (`events.jsonl` com 60 linhas/7.730 bytes e `reviews.jsonl` com 15 linhas/1.772 bytes), array/objetos JSON (`products.json` com 72 linhas/1.416 bytes), texto simples (`titles.txt` com 10 linhas/215 bytes) e formato colunar Parquet (`events.parquet` com 5.798 bytes, `features.parquet` com 6.009 bytes e `products.parquet` com 4.068 bytes). Cada formato pede leitura própria e padronização antes de cruzar dados.
- **Veracidade:** nos dados da amostra já aparecem diferenças claras de qualidade e estrutura entre fontes — por exemplo, `reviews.jsonl` mistura avaliações com `rating: 1` e texto negativo (`"decepcionado produto fraco perda de dinheiro"`), `rating: 3` (`"razoavel cumpre o basico sem surpresas"`) e `rating: 4` (`"otima qualidade entrega rapida satisfeito"`), enquanto `events.jsonl` tem valores de `price` em ponto flutuante (`277.29`, `126.41`, `492.03`) em eventos como `view`, `add_to_cart` e `purchase`. Validar campos e usar precisão decimal evita erro acumulado em contas e análises.

---

## 2. Estratégia de escalabilidade

- **Escolha:** escalabilidade horizontal para o processamento pesado e separação entre armazenamento e computação, mantendo scripts leves em Python puro/SQL nos estágios simples.
- **Justificativa:** no meu pc pessoal, rodar tudo pesado de uma vez ou subir motor distribuído sem necessidade deixa o sistema lento ou trava a máquina; separar armazenamento e processamento e escalar horizontalmente só onde o volume aperta mantém a execução leve no dia a dia e permite crescer em escala.
- **Trade-offs:** escalar horizontalmente e separar camadas traz mais complexidade de configuração, coordenação e movimentação de dados entre etapas, enquanto manter parte do pipeline em Python puro/local é simples e rápido para testar, mas esbarra em RAM e CPU em uma máquina única.

---

## 3. Riscos éticos e de privacidade

- **Dados sensíveis / pessoais:** identificadores de usuário (`user_id`), histórico de navegação e compras em `events.jsonl` (`view`, `add_to_cart`, `purchase` com `product_id`, `price` e `ts`) e textos livres em `reviews.jsonl`, que podem conter dados pessoais ou permitir identificar hábitos de uma pessoa.
- **Norma aplicável:** LGPD (Lei nº 13.709/2018), observando finalidade, necessidade/minimização, transparência, segurança da informação e base legal adequada.
- **Medidas adotadas:** minimizar e pseudonimizar/anonimizar identificadores como `user_id` antes de análises ou modelos, não manter dados pessoais além do necessário para cada estágio, restringir acesso aos dados brutos e revisar textos de `reviews.jsonl` para evitar exposição indevida de dados pessoais.

---

## HDFS

- **Parâmetros:** bloco de `128 MiB` (`128 * 1024 * 1024 = 134.217.728` bytes; caso o enunciado use `128 MB` decimal = `128.000.000` bytes, o cálculo equivalente também fica indicado abaixo) e fator de replicação `3`.
- **Tamanho estimado de `events.jsonl` em escala:** com base na amostra (`7.730 bytes / 60 linhas ≈ 128,8333 bytes/linha`) para `5.000.000` de linhas (`VOLUME_ESCALA`), o arquivo tem cerca de `644.166.667` bytes (`≈ 614,33 MiB` / `≈ 644,17 MB`).
- **Quantidade de blocos:**
  - Com bloco de `128 MiB` (`134.217.728` bytes): `ceil(644.166.667 / 134.217.728) = ceil(4,7994) = 5` blocos.
  - *(Se usar `128 MB` decimal = `128.000.000` bytes: `ceil(644.166.667 / 128.000.000) = ceil(5,0326) = 6` blocos.)*
- **Espaço bruto ocupado (replicação 3):**
  - Alocação por blocos de `128 MiB` com replicação 3: `5 * 134.217.728 * 3 = 2.013.265.920` bytes = `1.920 MiB` (`1,875 GiB`). *(Pelo tamanho bruto dos dados sem arredondar blocos: `644.166.667 * 3 = 1.932.500.001` bytes ≈ `1,80 GiB`.)*
  - *(Se usar `128 MB` decimal com replicação 3: `6 * 128.000.000 * 3 = 2.304.000.000` bytes = `2.304 MB` / `2,304 GB`.)*