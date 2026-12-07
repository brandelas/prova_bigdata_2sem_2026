terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "5.31.0"
    }
  }
}

# Credenciais NAO ficam no codigo: o provider le as credenciais temporarias
# do Learner Lab de ~/.aws/credentials ou das variaveis de ambiente AWS_*.
provider "aws" {
  region = var.regiao

  default_tags {
    tags = {
      Projeto = "MercadoFacil"
      Origem  = "terraform"
    }
  }
}
