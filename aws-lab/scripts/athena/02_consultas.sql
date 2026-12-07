-- ===== Evidencia 5: consulta sobre a gold (banco mercadofacil_gold) =====
SELECT category, revenue
FROM mercadofacil_gold.receita_por_categoria
ORDER BY category;

SELECT category, views, carrinhos, compras, pct_view_para_carrinho, pct_view_para_compra
FROM mercadofacil_gold.funil_por_categoria
ORDER BY category;

-- ===== Comparacao de organizacao fisica (banco mercadofacil_lake) =====
-- Mesma pergunta nas duas tabelas: receita total e numero de compras.
-- Anote, para cada uma, "Data scanned" e "Run time" mostrados pelo Athena.

-- Organizacao 1: JSON sem particao
SELECT COUNT(*) AS compras, ROUND(SUM(price), 2) AS receita
FROM mercadofacil_lake.raw_events
WHERE event_type = 'purchase';

-- Organizacao 2: Parquet particionado por event_type
SELECT COUNT(*) AS compras, ROUND(SUM(price), 2) AS receita
FROM mercadofacil_lake.silver_events
WHERE event_type = 'purchase';
