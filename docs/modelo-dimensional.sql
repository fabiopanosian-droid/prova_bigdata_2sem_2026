-- ============================================================================
-- DDL: Modelo Dimensional - MercadoFacil
-- ============================================================================

CREATE TABLE dim_usuario (
    sk_usuario BIGINT PRIMARY KEY,
    user_id    BIGINT NOT NULL UNIQUE
);

CREATE TABLE dim_produto (
    sk_produto BIGINT PRIMARY KEY,
    product_id BIGINT NOT NULL UNIQUE,
    categoria  VARCHAR(120) NOT NULL,
    marca      VARCHAR(120) NOT NULL
);

CREATE TABLE dim_tempo (
    sk_tempo      BIGINT PRIMARY KEY,
    data_completa DATE NOT NULL,
    ano           INT NOT NULL,
    mes           INT NOT NULL,
    dia           INT NOT NULL,
    hora          INT NOT NULL,
    dia_semana    INT NOT NULL
);

CREATE TABLE fato_eventos (
    sk_evento         BIGINT PRIMARY KEY,
    event_id          VARCHAR(64) NOT NULL UNIQUE,
    sk_usuario        BIGINT NOT NULL REFERENCES dim_usuario (sk_usuario),
    sk_produto        BIGINT NOT NULL REFERENCES dim_produto (sk_produto),
    sk_tempo          BIGINT NOT NULL REFERENCES dim_tempo (sk_tempo),
    tipo_evento       VARCHAR(32) NOT NULL,
    ts_epoch          BIGINT NOT NULL,
    preco_unitario    DECIMAL(18, 2) NOT NULL,
    receita_evento    DECIMAL(18, 2) NOT NULL,
    quantidade_evento INT NOT NULL
);

-- ============================================================================
-- Pergunta de negócio:
-- Quais são as top 5 categorias de produto por receita total de compras
-- (purchase) e quantos eventos de compra cada uma gerou?
-- ============================================================================

SELECT
    p.categoria,
    SUM(f.receita_evento) AS receita_total,
    SUM(f.quantidade_evento) AS total_compras
FROM fato_eventos AS f
JOIN dim_produto AS p
    ON f.sk_produto = p.sk_produto
WHERE f.tipo_evento = 'purchase'
GROUP BY p.categoria
ORDER BY receita_total DESC, p.categoria ASC
LIMIT 5;