# Envia o dataset em escala, sem alteracao, para a camada raw.
# Uso: .\aws-lab\scripts\01_upload_raw.ps1 [-Dados aws-lab\data\escala]
param([string]$Dados = "aws-lab\data\escala")
. "$PSScriptRoot\comum.ps1"

$bucket = Saida-Terraform "bucket"

Carimbo "Upload para s3://$bucket/raw/"
aws s3 cp (Join-Path $Raiz "$Dados\events.jsonl")  "s3://$bucket/raw/events/events.jsonl"
aws s3 cp (Join-Path $Raiz "$Dados\products.json") "s3://$bucket/raw/products/products.json"

# Evidencia 3: dataset em escala no S3, com o volume total.
Carimbo "Evidencia 3 - dataset em escala no S3"
aws s3 ls "s3://$bucket/raw/" --recursive --human-readable --summarize
