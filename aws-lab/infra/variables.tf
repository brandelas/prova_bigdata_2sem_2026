variable "regiao" {
  description = "Regiao da AWS. O Learner Lab exige us-east-1."
  type        = string
  default     = "us-east-1"

  validation {
    condition     = var.regiao == "us-east-1"
    error_message = "O AWS Academy Learner Lab so permite us-east-1."
  }
}

variable "lab_role_arn" {
  description = "ARN da LabRole do Learner Lab (arn:aws:iam::<conta>:role/LabRole). Muda por aluno."
  type        = string

  validation {
    condition     = can(regex("^arn:aws:iam::[0-9]{12}:role/LabRole$", var.lab_role_arn))
    error_message = "Informe o ARN da LabRole no formato arn:aws:iam::<12 digitos>:role/LabRole."
  }
}

variable "nome_bucket" {
  description = "Nome globalmente unico do bucket S3 do data lake. Muda por aluno."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.nome_bucket))
    error_message = "Use de 3 a 63 caracteres: letras minusculas, numeros e hifens."
  }
}

variable "prefixo" {
  description = "Prefixo dos nomes dos recursos de Glue."
  type        = string
  default     = "mercadofacil"
}

variable "glue_worker_type" {
  description = "Tipo de worker do Glue Job (justificativa em aws-lab/nuvem.md)."
  type        = string
  default     = "G.1X"
}

variable "glue_numero_workers" {
  description = "Numero de workers do Glue Job (minimo 2)."
  type        = number
  default     = 2
}
