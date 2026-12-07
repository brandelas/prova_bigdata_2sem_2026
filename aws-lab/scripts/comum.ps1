# Funcoes comuns aos scripts da AWS. Carregado com: . "$PSScriptRoot\comum.ps1"
$ErrorActionPreference = "Stop"
$Raiz  = Resolve-Path "$PSScriptRoot\..\.."
$Infra = Join-Path $Raiz "aws-lab\infra"

function Saida-Terraform([string]$nome) {
    (terraform "-chdir=$Infra" output -raw $nome).Trim()
}

function Carimbo([string]$etapa) {
    # Data e hora visiveis em cada print de evidencia.
    Write-Host ""
    Write-Host ("==== {0} | {1} ====" -f $etapa, (Get-Date -Format "yyyy-MM-dd HH:mm:ss zzz")) -ForegroundColor Cyan
}
