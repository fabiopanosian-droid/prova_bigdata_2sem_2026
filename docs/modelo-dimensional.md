# Modelo Dimensional — MercadoFacil

## 1. Grão

- **Grão definido:** uma linha na tabela fato representa **um evento individual registrado no log (`event_id`)**, ligando usuário (`user_id`), produto (`product_id`), tipo de evento (`view`, `add_to_cart`, `purchase`) e instante (`ts`).
- **Justificativa:** registrar o evento mínimo em vez de pré-agregar por dia, usuário ou categoria evita perda de granularidade. Com o evento no nível mais baixo, é possível calcular receita (`purchase`), funil (`view` -> `add_to_cart` -> `purchase`), volume por categoria e cortes temporais sem depender de agregações rígidas. Em uma máquina local como o meu pc pessoal, manter o grão claro também facilita validar cada estágio do pipeline antes de gerar visões resumidas.

---

## 2. Tabelas (Fato e Dimensões)

### Tabela Fato
- **`fato_eventos`:**
  - `sk_evento` (PK)
  - `event_id` (chave natural/negócio do evento)
  - `sk_usuario` (FK -> `dim_usuario`)
  - `sk_produto` (FK -> `dim_produto`)
  - `sk_tempo` (FK -> `dim_tempo`)
  - `tipo_evento` (`view`, `add_to_cart`, `purchase`)
  - `ts_epoch` (timestamp original em segundos)
  - `preco_unitario` (medida numérica exata em `DECIMAL(18,2)`)
  - `receita_evento` (medida aditiva em `DECIMAL(18,2)`; `preco_unitario` quando `tipo_evento = 'purchase'`, `0.00` caso contrário)
  - `quantidade_evento` (medida aditiva inteira `1` por evento registrado)

### Tabelas Dimensão
- **`dim_usuario`:**
  - `sk_usuario` (PK)
  - `user_id` (chave natural do usuário)
- **`dim_produto`:**
  - `sk_produto` (PK)
  - `product_id` (chave natural do produto)
  - `categoria`
  - `marca`
- **`dim_tempo`:**
  - `sk_tempo` (PK)
  - `data_completa` (`DATE`)
  - `ano` (`INT`)
  - `mes` (`INT`)
  - `dia` (`INT`)
  - `hora` (`INT`)
  - `dia_semana` (`INT`)

---

## 3. Chaves (Surrogate Keys e Natural Keys)

- **Surrogate keys (`sk_*`):** chaves substitutas inteiras/sequenciais geradas no Data Warehouse (`sk_evento`, `sk_usuario`, `sk_produto`, `sk_tempo`). Isolam o modelo dimensional de mudanças de formato ou origem dos sistemas transacionais/arquivos brutos e tornam os joins entre fato e dimensões mais simples e estáveis.
- **Natural keys guardadas:** `event_id` em `fato_eventos`, `user_id` em `dim_usuario` e `product_id` em `dim_produto` são mantidas nas tabelas para rastreabilidade, auditoria, deduplicação e cruzamento com os arquivos de origem (`events.jsonl`, `products.json`).

---

## 4. Medidas (Aditivas e Não Aditivas)

- **Medidas aditivas:** podem ser somadas livremente em qualquer dimensão (`usuario`, `produto`, `tempo`/`categoria`):
  - `receita_evento`: soma a receita quando há compra (`purchase`), permitindo calcular receita total por categoria, produto ou período.
  - `quantidade_evento`: conta eventos (`total de eventos`) e, filtrando `tipo_evento`, conta