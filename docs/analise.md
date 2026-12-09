# Análise de Resultados — MercadoFacil

## 1. Receita por categoria (`top_categories.csv` / `revenue_by_category.csv`)

Na amostra (`data/amostra`), o ranking de receita por categoria ficou:

| Posição (`rank`) | Categoria (`category`) | Receita (`revenue`) |
| :--- | :--- | :--- |
| `1` | `livros` | `885.52` |
| `2` | `eletronicos` | `679.58` |
| `3` | `moda` | `251.16` |

`livros` lidera a amostra com `885.52`, seguida por `eletronicos` (`679.58`) e `moda` (`251.16`). Como o recorte da amostra tem apenas 60 eventos em `events.jsonl` e poucas categorias ativas, esse ranking reflete o volume reduzido da amostra e pode mudar quando o pipeline rodar no dataset completo em escala.

---

## 2. Análise de sentimentos (`sentiment.csv` — 15 reviews)

Nos 15 registros de `reviews.jsonl` da amostra, a classificação pelo estágio `nlp` resultou em:

- **Negativos (`neg`):** `10` (`66,7%`)
- **Neutros (`neu`):** `3` (`20,0%`)
- **Positivos (`pos`):** `2` (`13,3%`)
- **Total:** `15` avaliações

A amostra tem predominância de avaliações negativas (`10` de `15`). Como o estágio usa léxico fixo com contagem de ocorrências diretas e comparação exata (sem modelos pesados ou normalização agressiva), termos fora do léxico, gírias, negações ou ironias podem classificar reviews como `neu` ou puxar para `neg`/`pos` conforme as palavras presentes.

---

## 3. Qualidade do modelo de ML (`ml_metrics.json`)

- **Acurácia (amostra):** `[PREENCHER_ACURACIA_AMOSTRA_CODESPACES]`
- **Acurácia (escala):** `[PREENCHER_ACURACIA_ESCALA_CODESPACES]`

Não foi possível executar o estágio de ML no ambiente local devido à incompatibilidade do PyArrow 15.0.2 com o processador (Pentium T4300, sem suporte a AVX2). Os valores reais de `ml_metrics.json` serão preenchidos após rodar no Codespaces.

Para avaliar criticamente a qualidade do modelo quando os números saírem, vale olhar além da acurácia global — verificando precisão, recall/F1 e possível desbalanceamento entre classes, além de checar se `DecisionTreeClassifier` está sobreajustando na amostra pequena ou generalizando bem com `price`, `price_ratio` e `user_bucket` em escala.

### Por que `event_type_idx` não pode ser usada como feature

`converteu` é definido como `1` quando o evento é `purchase`. O campo `event_type_idx` é a codificação numérica de `event_type`, ou seja, `purchase` tem um índice fixo. Usar `event_type_idx` como feature seria prever o rótulo com o próprio rótulo disfarçado — vazamento de rótulo (target leakage). O modelo acertaria quase tudo no treino e no teste, mas a acurácia seria artificial: em produção, o tipo do evento só é conhecido depois que a conversão acontece, então não existe como feature no momento da previsão.

### Linha de base de comparação

Uma linha de base simples é o classificador majoritário: prever sempre a classe mais frequente em `converteu`. Se `purchase` representa cerca de 10% dos eventos (como na amostra), o classificador majoritário acertaria ~90% prevendo sempre `0`. A acurácia do `DecisionTreeClassifier` precisa superar essa linha de base para ter valor preditivo real.

---

## 4. Limitações e próximos passos

- **Tamanho da amostra:** 60 eventos e 15 reviews dão uma visão inicial rápida, mas não representam o volume de escala (5.000.000 eventos).
- **Limitações de hardware local:** PyArrow incompatível com o processador local impede rodar estágios que dependem de pandas. Validação completa no Codespaces.
- **Próximos passos:**
  1. Rodar os estágios pendentes no Codespaces e coletar `ml_metrics.json`.
  2. Preencher os placeholders de acurácia neste documento.
  3. Revisar todos os documentos antes da entrega.
