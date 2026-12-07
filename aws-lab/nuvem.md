# Nuvem: processamento em escala na AWS

Tudo nesta pasta roda no **AWS Academy Learner Lab**, região `us-east-1`, com
as credenciais temporárias da sessão e a **LabRole**. As decisões (bucket,
camadas, regras, tabelas gold, workers, organização física) e as alternativas
consideradas estão em `docs/DECISOES.md`; as regras da silver, em
`aws-lab/REGRAS_SILVER.md`.

| Pasta | Conteúdo |
|---|---|
| `infra/` | Terraform: bucket (via CloudFormation), bancos do catálogo, Glue Job e crawler |
| `job/` | `etl_mercadofacil.py`: raw → silver (+ quarentena) → gold |
| `scripts/` | Scripts PowerShell de upload, execução do job, crawler e destroy; SQL do Athena |
| `evidencias/` | Os 6 prints da execução |

## 1. Reprodução

Comandos em ordem, a partir da raiz do repositório, no PowerShell. Os scripts
`.ps1` podem exigir `powershell -ExecutionPolicy Bypass -File <script>`.

### 1.1 Dados (local, sem AWS)

```powershell
docker build -t prova-bigdata .

# Volume pequeno, para validar a lógica antes de gastar tempo de sessão
docker run --rm -v "${PWD}:/app" -w /app prova-bigdata python gerar_dados.py --modo escala --seed 42 --volume 20000 --saida aws-lab/data/pequeno --formatos events.jsonl products.json

# Dataset em escala (5 milhões de eventos)
docker run --rm -v "${PWD}:/app" -w /app prova-bigdata python gerar_dados.py --modo escala --seed 42 --saida aws-lab/data/escala --formatos events.jsonl products.json
```

### 1.2 Job local (sem AWS)

```powershell
docker run --rm -v "${PWD}:/app" -w /app prova-bigdata python aws-lab/job/etl_mercadofacil.py --raw aws-lab/data/pequeno --destino output/lake
docker run --rm -v "${PWD}:/app" -w /app prova-bigdata python -m pytest tests/test_job_etl.py -q
```

### 1.3 Credenciais do Learner Lab

1. No Learner Lab: **Start Lab**, esperar o indicador ficar verde.
2. **AWS Details → AWS CLI → Show**: copiar o bloco `[default]` para
   `%USERPROFILE%\.aws\credentials` (as credenciais expiram a cada sessão e
   **nunca** vão para o Git).
3. Conferir a identidade (**evidência 1**):

```powershell
Get-Date; aws sts get-caller-identity
```

A resposta deve mostrar a sessão `voclabs` / `LabRole`. Mascarar o número da
conta no print.

### 1.4 Infraestrutura

```powershell
cd aws-lab\infra
Copy-Item terraform.tfvars.example terraform.tfvars
# Editar terraform.tfvars: ARN da LabRole (arn:aws:iam::<conta>:role/LabRole) e nome do bucket
terraform init
terraform fmt -check
terraform validate
terraform plan
terraform apply          # evidência 2: print do "Apply complete!" com data e hora
terraform output
cd ..\..
```

### 1.5 Execução

```powershell
.\aws-lab\scripts\01_upload_raw.ps1                         # evidência 3
.\aws-lab\scripts\02_rodar_job.ps1                          # evidência 4
.\aws-lab\scripts\03_rodar_crawler.ps1
```

Para a primeira execução, enviar o volume pequeno
(`.\aws-lab\scripts\01_upload_raw.ps1 -Dados aws-lab\data\pequeno`), rodar o
job e só depois enviar o volume completo e rodar de novo.

### 1.6 Athena

1. Console do Athena → **Configurações de consultas → Gerenciar**: local de resultados
   `s3://<bucket>/athena-resultados/` (valor do `terraform output athena_resultados`).
2. Banco `mercadofacil_lake`: rodar `aws-lab/scripts/athena/01_tabelas_comparacao.sql`
   (trocando `<BUCKET>`).
3. Rodar `aws-lab/scripts/athena/02_consultas.sql`. A consulta sobre a gold é a
   **evidência 5**; as duas últimas alimentam a seção 3 deste documento.

### 1.7 Destruição (ao fim de **cada** sessão)

```powershell
.\aws-lab\scripts\04_destroy.ps1                            # evidência 6
```

O `destroy` esvazia o bucket (AWS CLI) e depois remove a stack, os bancos do
catálogo, o job e o crawler.

### Restrições do Learner Lab e como foram contornadas

| Restrição | Contorno |
|---|---|
| SCP bloqueia o recurso `aws_s3_bucket` | Bucket criado por uma stack do CloudFormation (`AWS::S3::Bucket`) gerenciada pelo Terraform; justificativa em `docs/DECISOES.md` |
| CloudFormation não apaga bucket com objetos | `terraform_data` com provisioner de destroy que roda `aws s3 rm --recursive` antes da stack |
| Não é permitido criar roles nem políticas IAM | Job e crawler usam a LabRole por ARN (variável `lab_role_arn`) |
| Credenciais temporárias, que expiram a cada sessão | Lidas de `~/.aws/credentials`; nada no código nem no Git (`.gitignore` cobre `tfvars` e estado) |
| Sessão de cerca de 4 horas | Job validado localmente antes; primeira execução na AWS com volume pequeno; `destroy` ao fim de cada sessão |

| O Glue marca o job como `FAILED` em qualquer `SystemExit`, mesmo com código 0 (primeira execução: `SystemExit: 0`) | O script só chama `sys.exit` quando há erro |
| O grupo de trabalho `primary` do Athena vem sem local de resultados | Configurado no console (Configurações de consultas → Gerenciar) com `s3://<bucket>/athena-resultados/` |

## 2. Custo e dimensionamento

### 2.1 Dimensionamento do Glue Job

`G.1X` (1 DPU = 4 vCPU e 16 GB) com **2 workers**, o mínimo do Glue 4.0.
O dataset em escala tem cerca de 5 milhões de eventos e cabe na memória de um
único executor; mais workers aumentariam o custo por DPU-hora sem reduzir muito
o tempo, que nessa escala é dominado pela partida do job.

Medições no Learner Lab em 07/12/2026 (evidências 3 e 4):

| Medição | Volume pequeno (20 mil eventos) | Escala (5 milhões de eventos) |
|---|---:|---:|
| Tamanho na raw (`events.jsonl` + `products.json`) | ~2,6 MiB | 657,3 MiB (623,7 + 33,6) |
| Tempo de execução do job (`ExecutionTime`) | 96 s | 179 s |
| DPU-hora consumidas (2 DPU × tempo) | 0,053 | 0,099 |
| Registros na silver / em quarentena | 20.000 / 0 | 5.000.000 eventos e 250.000 produtos / 0 |

**Throughput medido:**

- **Total:** 0,642 GiB ÷ 0,099 DPU-hora = **6,5 GiB por DPU-hora**. Inclui a
  partida do Glue e serve como estimativa conservadora.
- **Marginal:** a rodada pequena (quase sem dados) levou 96 s, que é
  basicamente o custo fixo de partida. Os 657 MiB acrescentaram 83 s:
  0,642 GiB ÷ (2 × 83 s) = **13,9 GiB por DPU-hora**. Em volumes grandes, a
  partida pesa cada vez menos, então o custo real tende a esse valor.

Com 2 workers, o job em escala levou menos de 3 minutos, dos quais cerca de
metade foi partida: o dimensionamento mínimo foi suficiente para este volume.

### 2.2 Preços unitários (us-east-1, sob demanda)

Consultados em **07/12/2026**.

| Item | Preço | Fonte |
|---|---|---|
| Glue ETL (Spark) | US$ 0,44 por DPU-hora, cobrado por segundo, mínimo de 1 minuto (Glue 2.0+) | https://aws.amazon.com/glue/pricing/ |
| Glue Crawler | US$ 0,44 por DPU-hora | https://aws.amazon.com/glue/pricing/ |
| Glue Data Catalog | primeiro milhão de objetos armazenados e primeiro milhão de requisições por mês gratuitos | https://aws.amazon.com/glue/pricing/ |
| Athena (SQL) | US$ 5,00 por TB escaneado, mínimo de 10 MB por consulta; DDL e consultas com falha não são cobradas | https://aws.amazon.com/athena/pricing/ |
| S3 Standard (armazenamento) | US$ 0,023 por GB-mês (primeiros 50 TB) | https://aws.amazon.com/s3/pricing/ |
| S3 PUT/COPY/POST/LIST | US$ 0,005 por 1.000 requisições | https://aws.amazon.com/s3/pricing/ |
| S3 GET | US$ 0,0004 por 1.000 requisições | https://aws.amazon.com/s3/pricing/ |

### 2.3 Premissas do cenário de 1 TB por base

- **Volume:** 4 bases de 1 TB cada na raw (eventos, produtos, reviews e
  features) = **4 TB = 4.096 GB**.
- **Processamento:** o job lê eventos e produtos (2 TB); reviews e features
  ficam só armazenados na raw neste pipeline.
- **Frequência:** reprocessamento completo **1 vez por dia**, mês de 30 dias.
- **Compressão:** a silver em Parquet ocupa **25%** do JSON da raw
  *(premissa; substituir pela razão medida entre `raw/events/` e
  `silver/events/`)*.
- **Retenção:** raw e silver mantidas o mês inteiro em S3 Standard; gold e
  quarentena desprezíveis (uma linha por categoria; quarentena vazia nos dados
  gerados).
- **Consultas:** 20 consultas por dia sobre a gold (painéis) e 5 consultas
  exploratórias por dia sobre a silver de eventos, filtrando compras e lendo uma
  coluna (`price`).
- **Crawler:** 1 execução por dia, cerca de 2 DPU por 6 minutos (a gold é
  pequena).

### 2.4 Conta

| Componente | Conta | Custo mensal (US$) |
|---|---|---:|
| S3 raw | 4.096 GB × 0,023 | 94,21 |
| S3 silver | 2.048 GB × 25% = 512 GB × 0,023 | 11,78 |
| S3 requisições | ~4.000 arquivos gravados/dia (2 TB ÷ 512 MB) × 30 = 120 mil PUT × 0,005/1.000; leituras de mesma ordem | ~0,65 |
| **Glue Job** (conservador) | 2.048 GiB/dia ÷ 6,5 GiB/DPU-h = 317 DPU-h/dia × 0,44 × 30 | **4.188,14** |
| **Glue Job** (marginal) | 2.048 GiB/dia ÷ 13,9 GiB/DPU-h = 147 DPU-h/dia × 0,44 × 30 | **1.941,98** |
| Glue Crawler | 2 DPU × 0,1 h × 30 × 0,44 | 2,64 |
| Data Catalog | menos de 1 milhão de objetos e de requisições | 0,00 |
| Athena sobre a gold | 600 consultas × 10 MB (mínimo) = 6 GB ≈ 0,006 TB × 5 | 0,03 |
| Athena exploratório na silver | 512 GB × 50% (eventos) × 10% (partição `purchase`) ≈ 25,6 GB; lendo 1 de 6 colunas ≈ 4,3 GB/consulta × 150 ≈ 0,625 TB × 5 | ~3,13 |
| **Total sem o Glue Job** | 94,21 + 11,78 + 0,65 + 2,64 + 0,03 + 3,13 | 112,44 |
| **Total (Glue conservador)** | | **≈ 4.300,58** |
| **Total (Glue marginal)** | | **≈ 2.054,42** |

A extrapolação supõe que o tempo do Glue cresce de forma linear com o volume.
Na prática, a deduplicação por `event_id` exige um shuffle de todo o conjunto,
que tende a crescer um pouco mais que linearmente; por outro lado, para 2 TB
seriam usados muitos workers em paralelo (algo como 150 a 320 DPU para
terminar em cerca de 1 hora), o que não muda o custo em DPU-hora, só o tempo.

### 2.5 O que domina o custo e como reduzir

- **Glue Job:** é o item que **domina o custo**, de 94% a 97% do total.
  Reprocessar 2 TB por dia é o que o encarece. Processar
  só as partições novas (incremental, por data de chegada) reduziria o volume
  diário a uma fração; o modo Flex do Glue também barateia jobs sem prazo
  rígido.
- **Armazenamento da raw:** os 4 TB em JSON custam mais que todo o resto do S3.
  Mover a raw para S3 Standard-IA ou Glacier depois de processada (regra de
  ciclo de vida) ou guardá-la comprimida (gzip) reduz esse custo.
- **Athena:** a mesma consulta exploratória sobre a raw em JSON escanearia o
  arquivo de eventos inteiro (1 TB, US$ 5,00 por consulta, cerca de US$ 750 por
  mês nas 150 consultas). Sobre a silver em Parquet particionado o custo cai
  para cerca de US$ 3,13 por mês. Consultar sempre a silver ou a gold, nunca a
  raw, é a maior economia de consulta.

## 3. Organização física dos dados

A **mesma tabela de eventos** foi consultada em duas organizações:

| | `mercadofacil_lake.raw_events` | `mercadofacil_lake.silver_events` |
|---|---|---|
| Formato | JSON em linhas, texto | Parquet, colunar, compressão Snappy |
| Particionamento | nenhum | por `event_type` |
| Arquivos | 1 arquivo | 1 arquivo por partição |

Consulta executada nas duas (`aws-lab/scripts/athena/02_consultas.sql`):

```sql
SELECT COUNT(*) AS compras, ROUND(SUM(price), 2) AS receita
FROM <tabela>
WHERE event_type = 'purchase';
```

Medido no Athena em 07/12/2026, com os 5 milhões de eventos (prints
`athena_comparacao_raw.png` e `athena_comparacao_silver.png`):

| Organização | Dados escaneados | Tempo de execução | Compras | Receita |
|---|---:|---:|---:|---:|
| raw (JSON) | **623,67 MB** | 1,511 s | 500.338 | 127.579.287,65 |
| silver (Parquet particionado) | **2,29 MB** | 0,720 s | 500.338 | 127.579.287,65 |

A silver leu **272 vezes menos dados** e levou **menos da metade do tempo**,
com o mesmo resultado. Como o Athena cobra por volume escaneado, a consulta na
raw custa cerca de US$ 0,003 (623,67 MB × US$ 5/TB), e na silver cai para o
mínimo cobrado de 10 MB. A receita bate com a soma das 5 categorias da tabela
gold, e as compras com a soma do funil.

**Por que a diferença ocorre:**

1. **Formato colunar.** No JSON, cada linha guarda todos os campos juntos, então
   o Athena precisa ler o arquivo inteiro mesmo usando só `price` e
   `event_type`. No Parquet, cada coluna fica separada no arquivo, e o Athena
   lê só as colunas da consulta.
2. **Particionamento.** O filtro `event_type = 'purchase'` corresponde à pasta
   `event_type=purchase`. O Athena pula as pastas `view` e `add_to_cart`, que
   têm cerca de 90% dos eventos, sem abri-las.
3. **Compressão e tipos.** O Parquet guarda números em binário e comprimido; no
   JSON os mesmos valores e os nomes dos campos se repetem como texto em toda
   linha.

Os resultados são iguais nas duas tabelas porque a silver não rejeitou nenhum
evento. A diferença de tempo é menor que a de volume (2 vezes contra 272)
porque, com poucos MB, o tempo do Athena é dominado pelo planejamento da
consulta e pela partida dos workers, e não pela leitura.

## 4. IAM de menor privilégio

No Learner Lab tudo roda com a LabRole, que tem permissões amplas. Em produção,
o job teria uma role própria, com só o necessário. **Nada disto foi criado no
Lab**; é a descrição da política.

**Role do Glue Job** (`mercadofacil-etl-role`), com confiança apenas para
`glue.amazonaws.com`:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListarSoOsPrefixosUsados",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::<bucket>",
      "Condition": {
        "StringLike": {
          "s3:prefix": ["raw/*", "scripts/*", "silver/*", "quarentena/*", "gold/*", "tmp/*"]
        }
      }
    },
    {
      "Sid": "LerRawEScript",
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": ["arn:aws:s3:::<bucket>/raw/*", "arn:aws:s3:::<bucket>/scripts/*"]
    },
    {
      "Sid": "GravarSilverQuarentenaGold",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
      "Resource": [
        "arn:aws:s3:::<bucket>/silver/*",
        "arn:aws:s3:::<bucket>/quarentena/*",
        "arn:aws:s3:::<bucket>/gold/*",
        "arn:aws:s3:::<bucket>/tmp/*"
      ]
    },
    {
      "Sid": "LogsDoGlue",
      "Effect": "Allow",
      "Action": ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"],
      "Resource": "arn:aws:logs:us-east-1:<conta>:log-group:/aws-glue/*"
    },
    {
      "Sid": "MetricasDoJob",
      "Effect": "Allow",
      "Action": "cloudwatch:PutMetricData",
      "Resource": "*",
      "Condition": { "StringEquals": { "cloudwatch:namespace": "Glue" } }
    }
  ]
}
```

Por que cada parte:

- **`raw/` só leitura:** o job nunca altera a origem; um erro no código não
  consegue apagar os dados brutos.
- **`silver/`, `quarentena/`, `gold/` e `tmp/` com escrita e exclusão:** o job
  grava em modo `overwrite`, que apaga a versão anterior; por isso precisa de
  `DeleteObject`, mas só nesses prefixos.
- **`ListBucket` com condição de prefixo:** o Spark lista as pastas que lê e
  grava, mas não enxerga o restante do bucket.
- **Logs restritos a `/aws-glue/*`** e métricas restritas ao namespace `Glue`.
- **Sem permissão no Data Catalog:** o job só lê e grava arquivos; quem
  escreve no catálogo é o crawler.

**Role do crawler**: `s3:GetObject` e `s3:ListBucket` só em `gold/*`; no Glue,
`glue:GetDatabase`, `glue:GetTable`, `glue:CreateTable`, `glue:UpdateTable`,
`glue:DeleteTable`, `glue:GetPartitions` e `glue:BatchCreatePartition`
restritos ao banco `mercadofacil_gold` e às suas tabelas; e logs em
`/aws-glue/crawlers*`.

**Analista no Athena**: `athena:StartQueryExecution` e
`athena:GetQueryResults` no workgroup do projeto, leitura do catálogo
(`glue:GetDatabase`, `glue:GetTable`, `glue:GetPartitions`) e `s3:GetObject`
só em `gold/*` e `silver/*`, além de escrita em `athena-resultados/*`. Sem
acesso à raw, que contém `user_id` em texto, nem à quarentena.
