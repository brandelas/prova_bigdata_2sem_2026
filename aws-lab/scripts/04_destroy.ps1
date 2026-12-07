# Destroi toda a infraestrutura (o bucket e esvaziado antes de ser removido).
. "$PSScriptRoot\comum.ps1"

Carimbo "terraform destroy"
terraform "-chdir=$Infra" destroy -auto-approve

# Evidencia 6: confirma que nada ficou para tras. Consultas que respondem em
# tabela, sem erro: a stack aparece como DELETE_COMPLETE e as listas de jobs,
# crawlers e buckets nao trazem mais os recursos do projeto.
Carimbo "Evidencia 6 - verificacao apos o destroy"
aws cloudformation list-stacks --stack-status-filter DELETE_COMPLETE `
    --query "StackSummaries[?StackName=='mercadofacil-data-lake'].[StackName,StackStatus,DeletionTime]" --output table
aws glue list-jobs --output table
aws glue list-crawlers --output table
aws s3 ls
