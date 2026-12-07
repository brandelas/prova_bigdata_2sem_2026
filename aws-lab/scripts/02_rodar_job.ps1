# Inicia o Glue Job e acompanha ate terminar.
. "$PSScriptRoot\comum.ps1"

$job = Saida-Terraform "glue_job"

Carimbo "Iniciando o Glue Job $job"
$runId = (aws glue start-job-run --job-name $job --query JobRunId --output text).Trim()
Write-Host "JobRunId: $runId"

do {
    Start-Sleep -Seconds 30
    $estado = (aws glue get-job-run --job-name $job --run-id $runId --query JobRun.JobRunState --output text).Trim()
    Write-Host ("{0}  {1}" -f (Get-Date -Format "HH:mm:ss"), $estado)
} while ($estado -in @("STARTING", "RUNNING", "STOPPING", "WAITING"))

# Evidencia 4: Glue Job em SUCCEEDED (tempo de execucao em segundos).
Carimbo "Evidencia 4 - resultado do Glue Job"
aws glue get-job-run --job-name $job --run-id $runId `
    --query "JobRun.{Estado:JobRunState,Inicio:StartedOn,Fim:CompletedOn,Segundos:ExecutionTime,Workers:NumberOfWorkers,Tipo:WorkerType,Erro:ErrorMessage}" `
    --output table
