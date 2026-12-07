# Destroi toda a infraestrutura (o bucket e esvaziado antes de ser removido).
. "$PSScriptRoot\comum.ps1"

Carimbo "terraform destroy"
terraform "-chdir=$Infra" destroy -auto-approve

# Evidencia 6: confirma que nada ficou para tras (os comandos abaixo devem
# responder que a stack e o job nao existem mais).
$ErrorActionPreference = "Continue"
Carimbo "Evidencia 6 - verificacao apos o destroy"
aws cloudformation describe-stacks --stack-name mercadofacil-data-lake 2>&1 | Select-Object -First 1
aws glue get-job --job-name mercadofacil-etl 2>&1 | Select-Object -First 1
