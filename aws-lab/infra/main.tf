locals {
  bucket       = aws_cloudformation_stack.data_lake.outputs["BucketName"]
  script_local = "${path.module}/../job/etl_mercadofacil.py"
  script_s3    = "scripts/etl_mercadofacil.py"
}

# ---------------------------------------------------------------------------
# Bucket S3 privado (data lake)
#
# O recurso nativo aws_s3_bucket e bloqueado por uma SCP do Learner Lab. O
# bucket e criado por uma stack do CloudFormation (recurso AWS::S3::Bucket),
# gerenciada pelo Terraform. Justificativa em aws-lab/nuvem.md.
# ---------------------------------------------------------------------------
resource "aws_cloudformation_stack" "data_lake" {
  name = "${var.prefixo}-data-lake"

  template_body = jsonencode({
    AWSTemplateFormatVersion = "2010-09-09"
    Description              = "Bucket privado do data lake da MercadoFacil"
    Resources = {
      DataLakeBucket = {
        Type           = "AWS::S3::Bucket"
        DeletionPolicy = "Delete"
        Properties = {
          BucketName = var.nome_bucket
          PublicAccessBlockConfiguration = {
            BlockPublicAcls       = true
            BlockPublicPolicy     = true
            IgnorePublicAcls      = true
            RestrictPublicBuckets = true
          }
          OwnershipControls = {
            Rules = [{ ObjectOwnership = "BucketOwnerEnforced" }]
          }
          BucketEncryption = {
            ServerSideEncryptionConfiguration = [{
              ServerSideEncryptionByDefault = { SSEAlgorithm = "AES256" }
            }]
          }
        }
      }
    }
    Outputs = {
      BucketName = { Value = { Ref = "DataLakeBucket" } }
      BucketArn  = { Value = { "Fn::GetAtt" = ["DataLakeBucket", "Arn"] } }
    }
  })
}

# O CloudFormation nao apaga bucket com objetos. Este recurso e destruido antes
# da stack (depende dela) e, no destroy, esvazia o bucket com a AWS CLI.
resource "terraform_data" "esvaziar_bucket" {
  input = local.bucket

  provisioner "local-exec" {
    when    = destroy
    command = "aws s3 rm s3://${self.output} --recursive"
  }
}

# Script do job, enviado do repositorio para o S3.
resource "aws_s3_object" "script_job" {
  bucket = local.bucket
  key    = local.script_s3
  source = local.script_local
  etag   = filemd5(local.script_local)
}

# ---------------------------------------------------------------------------
# Glue: banco no catalogo, job e crawler (todos com a LabRole por ARN)
# ---------------------------------------------------------------------------
resource "aws_glue_catalog_database" "mercadofacil" {
  name        = "${var.prefixo}_gold"
  description = "Tabelas gold da MercadoFacil, registradas pelo crawler"
}

# Banco para as tabelas criadas no Athena sobre raw e silver (comparação de
# organização física). Fica separado do banco da gold, que é do crawler.
resource "aws_glue_catalog_database" "lake" {
  name        = "${var.prefixo}_lake"
  description = "Tabelas de raw e silver criadas no Athena para comparacao"
}

resource "aws_glue_job" "etl" {
  name              = "${var.prefixo}-etl"
  role_arn          = var.lab_role_arn
  glue_version      = "4.0"
  worker_type       = var.glue_worker_type
  number_of_workers = var.glue_numero_workers
  timeout           = 60

  command {
    name            = "glueetl"
    python_version  = "3"
    script_location = "s3://${local.bucket}/${aws_s3_object.script_job.key}"
  }

  default_arguments = {
    "--raw"                              = "s3://${local.bucket}/raw/"
    "--events"                           = "s3://${local.bucket}/raw/events/"
    "--products"                         = "s3://${local.bucket}/raw/products/"
    "--destino"                          = "s3://${local.bucket}/"
    "--TempDir"                          = "s3://${local.bucket}/tmp/"
    "--job-language"                     = "python"
    "--enable-metrics"                   = "true"
    "--enable-continuous-cloudwatch-log" = "true"
  }
}

resource "aws_glue_crawler" "gold" {
  name          = "${var.prefixo}-gold-crawler"
  role          = var.lab_role_arn
  database_name = aws_glue_catalog_database.mercadofacil.name

  s3_target {
    path = "s3://${local.bucket}/gold/"
  }

  schema_change_policy {
    update_behavior = "UPDATE_IN_DATABASE"
    delete_behavior = "DELETE_FROM_DATABASE"
  }
}
