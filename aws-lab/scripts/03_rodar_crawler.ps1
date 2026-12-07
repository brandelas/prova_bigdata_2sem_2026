# Roda o crawler da camada gold e lista as tabelas criadas no catalogo.
. "$PSScriptRoot\comum.ps1"

$crawler = Saida-Terraform "crawler"
$banco   = Saida-Terraform "banco_catalogo"

Carimbo "Iniciando o crawler $crawler"
aws glue start-crawler --name $crawler

do {
    Start-Sleep -Seconds 20
    $estado = (aws glue get-crawler --name $crawler --query Crawler.State --output text).Trim()
    Write-Host ("{0}  {1}" -f (Get-Date -Format "HH:mm:ss"), $estado)
} while ($estado -ne "READY")

Carimbo "Resultado do crawler"
aws glue get-crawler --name $crawler --query "Crawler.LastCrawl.{Status:Status,Erro:ErrorMessage}" --output table
aws glue get-tables --database-name $banco --query "TableList[].Name" --output table
