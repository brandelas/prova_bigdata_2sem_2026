output "bucket" {
  description = "Nome do bucket do data lake"
  value       = local.bucket
}

output "raw_uri" {
  description = "Destino do upload do dataset em escala"
  value       = "s3://${local.bucket}/raw/"
}

output "glue_job" {
  description = "Nome do Glue Job (use em aws glue start-job-run)"
  value       = aws_glue_job.etl.name
}

output "crawler" {
  description = "Nome do crawler da camada gold"
  value       = aws_glue_crawler.gold.name
}

output "banco_catalogo" {
  description = "Banco do Glue Data Catalog consultado no Athena"
  value       = aws_glue_catalog_database.mercadofacil.name
}

output "athena_resultados" {
  description = "Local sugerido para os resultados de consulta do Athena"
  value       = "s3://${local.bucket}/athena-resultados/"
}

output "banco_lake" {
  description = "Banco das tabelas raw/silver criadas no Athena"
  value       = aws_glue_catalog_database.lake.name
}
