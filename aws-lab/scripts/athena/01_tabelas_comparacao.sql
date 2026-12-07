-- Tabelas sobre a MESMA base de eventos em duas organizacoes fisicas.
-- Rodar no Athena, com o banco mercadofacil_lake selecionado.
-- Troque <BUCKET> pelo nome do bucket (terraform output bucket).

-- Organizacao 1: raw, JSON em linhas, um unico arquivo, sem particao.
CREATE EXTERNAL TABLE IF NOT EXISTS raw_events (
    event_id   string,
    user_id    bigint,
    product_id bigint,
    event_type string,
    price      double,
    ts         bigint
)
ROW FORMAT SERDE 'org.openx.data.jsonserde.JsonSerDe'
LOCATION 's3://<BUCKET>/raw/events/';

-- Organizacao 2: silver, Parquet (colunar, Snappy) particionado por event_type.
CREATE EXTERNAL TABLE IF NOT EXISTS silver_events (
    event_id   string,
    user_id    bigint,
    product_id bigint,
    price      double,
    ts         bigint,
    event_time timestamp
)
PARTITIONED BY (event_type string)
STORED AS PARQUET
LOCATION 's3://<BUCKET>/silver/events/';

-- Registra as particoes (event_type=view, add_to_cart, purchase).
MSCK REPAIR TABLE silver_events;
