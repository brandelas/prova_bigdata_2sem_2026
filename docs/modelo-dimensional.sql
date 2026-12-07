-- Modelo dimensional da MercadoFacil (dialeto PostgreSQL)
-- Esquema estrela com duas tabelas fato que compartilham dim_produto.

-- =========================================================================
-- Dimensões
-- =========================================================================

CREATE TABLE dim_data (
    data_sk        INTEGER      PRIMARY KEY,          -- AAAAMMDD
    data           DATE         NOT NULL UNIQUE,
    ano            SMALLINT     NOT NULL,
    trimestre      SMALLINT     NOT NULL CHECK (trimestre BETWEEN 1 AND 4),
    mes            SMALLINT     NOT NULL CHECK (mes BETWEEN 1 AND 12),
    nome_mes       VARCHAR(10)  NOT NULL,
    dia            SMALLINT     NOT NULL CHECK (dia BETWEEN 1 AND 31),
    dia_semana     SMALLINT     NOT NULL CHECK (dia_semana BETWEEN 1 AND 7),
    fim_de_semana  BOOLEAN      NOT NULL
);

CREATE TABLE dim_produto (
    produto_sk      SERIAL         PRIMARY KEY,
    product_id      INTEGER        NOT NULL,          -- chave natural
    titulo          VARCHAR(200),
    marca           VARCHAR(50),
    categoria       VARCHAR(50)    NOT NULL,
    preco_catalogo  NUMERIC(10, 2) NOT NULL CHECK (preco_catalogo > 0),
    valido_de       DATE           NOT NULL,          -- SCD tipo 2
    valido_ate      DATE           NOT NULL DEFAULT DATE '9999-12-31',
    atual           BOOLEAN        NOT NULL DEFAULT TRUE,
    UNIQUE (product_id, valido_de)
);

-- No máximo uma versão atual por produto.
CREATE UNIQUE INDEX ux_dim_produto_atual
    ON dim_produto (product_id) WHERE atual;

CREATE TABLE dim_usuario (
    usuario_sk   SERIAL    PRIMARY KEY,
    user_id      INTEGER   NOT NULL UNIQUE,           -- chave natural (pseudonimizada)
    user_bucket  SMALLINT  NOT NULL CHECK (user_bucket BETWEEN 0 AND 9)
);

CREATE TABLE dim_tipo_evento (
    tipo_evento_sk  SMALLINT     PRIMARY KEY,
    event_type      VARCHAR(20)  NOT NULL UNIQUE
                    CHECK (event_type IN ('view', 'add_to_cart', 'purchase')),
    etapa_funil     SMALLINT     NOT NULL UNIQUE CHECK (etapa_funil BETWEEN 1 AND 3),
    descricao       VARCHAR(50)  NOT NULL
);

INSERT INTO dim_tipo_evento (tipo_evento_sk, event_type, etapa_funil, descricao) VALUES
    (1, 'view',        1, 'Visualização do produto'),
    (2, 'add_to_cart', 2, 'Produto adicionado ao carrinho'),
    (3, 'purchase',    3, 'Compra concluída');

-- =========================================================================
-- Fatos
-- =========================================================================

-- Grão: 1 evento.
CREATE TABLE fato_evento (
    event_id        VARCHAR(20)     PRIMARY KEY,       -- dimensão degenerada
    data_sk         INTEGER         NOT NULL REFERENCES dim_data (data_sk),
    produto_sk      INTEGER         NOT NULL REFERENCES dim_produto (produto_sk),
    usuario_sk      INTEGER         NOT NULL REFERENCES dim_usuario (usuario_sk),
    tipo_evento_sk  SMALLINT        NOT NULL REFERENCES dim_tipo_evento (tipo_evento_sk),
    hora            SMALLINT        NOT NULL CHECK (hora BETWEEN 0 AND 23),
    ts_evento       TIMESTAMP       NOT NULL,
    qtd_evento      SMALLINT        NOT NULL DEFAULT 1 CHECK (qtd_evento = 1),  -- aditiva
    preco           NUMERIC(10, 2)  NOT NULL CHECK (preco > 0),                -- não aditiva
    receita         NUMERIC(12, 2)  NOT NULL CHECK (receita >= 0)              -- aditiva
);

CREATE INDEX ix_fato_evento_data    ON fato_evento (data_sk);
CREATE INDEX ix_fato_evento_produto ON fato_evento (produto_sk);
CREATE INDEX ix_fato_evento_usuario ON fato_evento (usuario_sk);
CREATE INDEX ix_fato_evento_tipo    ON fato_evento (tipo_evento_sk);

-- Grão: 1 avaliação.
CREATE TABLE fato_avaliacao (
    review_id   VARCHAR(20)  PRIMARY KEY,
    produto_sk  INTEGER      NOT NULL REFERENCES dim_produto (produto_sk),
    rating      SMALLINT     NOT NULL CHECK (rating BETWEEN 1 AND 5),         -- não aditiva
    qtd_tokens  INTEGER      NOT NULL CHECK (qtd_tokens >= 0),                -- aditiva
    sentimento  CHAR(3)      NOT NULL CHECK (sentimento IN ('pos', 'neu', 'neg'))
);

CREATE INDEX ix_fato_avaliacao_produto ON fato_avaliacao (produto_sk);

-- =========================================================================
-- Consulta analítica
-- Pergunta: em cada mês, qual categoria mais fatura, quanto cada uma converte
-- de visualização em compra e qual é o ticket médio?
-- =========================================================================

WITH por_mes_categoria AS (
    SELECT
        d.ano,
        d.mes,
        p.categoria,
        SUM(f.receita)                                                    AS receita,
        SUM(CASE WHEN t.event_type = 'view'     THEN f.qtd_evento ELSE 0 END) AS visualizacoes,
        SUM(CASE WHEN t.event_type = 'purchase' THEN f.qtd_evento ELSE 0 END) AS compras
    FROM fato_evento f
    JOIN dim_data        d ON d.data_sk        = f.data_sk
    JOIN dim_produto     p ON p.produto_sk     = f.produto_sk
    JOIN dim_tipo_evento t ON t.tipo_evento_sk = f.tipo_evento_sk
    GROUP BY d.ano, d.mes, p.categoria
)
SELECT
    ano,
    mes,
    categoria,
    receita,
    compras,
    ROUND(100.0 * compras / NULLIF(visualizacoes, 0), 2)  AS taxa_conversao_pct,
    ROUND(receita / NULLIF(compras, 0), 2)                AS ticket_medio,
    RANK() OVER (PARTITION BY ano, mes ORDER BY receita DESC, categoria) AS posicao_no_mes
FROM por_mes_categoria
ORDER BY ano, mes, posicao_no_mes;
