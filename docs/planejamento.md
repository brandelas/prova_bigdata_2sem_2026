# Planejamento do projeto: plataforma de dados da MercadoFacil

## 1. Problema de negócio

A MercadoFacil é um marketplace de e-commerce. Os dados que ela gera ficam
espalhados em formatos diferentes: eventos de navegação e compra, catálogo
de produtos, avaliações em texto livre e títulos de produtos. Hoje não existe
um caminho único que leve esses dados da origem até uma resposta de negócio.

Perguntas que a plataforma precisa responder:

- **Receita:** quanto cada categoria e cada usuário geram de receita, e quais
  são as categorias mais importantes?
- **Funil:** como os eventos se distribuem entre `view`, `add_to_cart` e
  `purchase`?
- **Conversão:** é possível prever se um evento vira compra a partir do preço
  e do perfil do usuário?
- **Percepção do cliente:** o que as avaliações dizem sobre os produtos
  (sentimento positivo, negativo ou neutro)?
- **Consumo:** como disponibilizar esses resultados para outros sistemas
  (API) e para analistas (SQL), sem que cada um reprocesse os dados brutos?

O volume em produção (milhões de eventos por período) não cabe num
processamento feito à mão ou numa planilha. A solução precisa ser
distribuída, reprodutível e funcionar tanto localmente (desenvolvimento e
validação) quanto na nuvem (processamento em escala).

## 2. Objetivos (mensuráveis)

| # | Objetivo | Como medir | Meta |
|---|---|---|---|
| O1 | Implementar os 11 estágios com a interface `./run.sh <estágio> --input --output` | Estágios executados no container, com código de saída 0 | 11 de 11 |
| O2 | Saídas idênticas ao contrato do enunciado (schema, ordenação, 2 casas decimais, JSON com chaves ordenadas) | Testes automatizados próprios (`pytest`) sobre a amostra | 100% dos testes passando |
| O3 | Ambiente reprodutível e sem rede | `docker build` a partir do `Dockerfile` do repositório e execução sem internet, com versões fixadas do `requirements.txt` | Build e execução sem nenhum ajuste manual |
| O4 | API de consulta pronta e confiável | Tempo até `/health` responder; testes de rotas, 404 e 405 | Pronta em ≤ 30 s; todos os testes passando |
| O5 | Processar o dataset em escala na AWS | Glue Job em `SUCCEEDED` sobre ~5 milhões de eventos; gold consultada no Athena | 1 execução completa com evidências |
| O6 | Qualidade de dados rastreável | Todo registro rejeitado na silver vai para `quarentena/` com o motivo | 0 registros descartados sem motivo |
| O7 | Infra recriável e sem custo esquecido | `terraform fmt -check`, `validate` e `plan` sem erros; `destroy` ao fim de cada sessão | 100% das sessões encerradas com `destroy` |
| O8 | Custo conhecido antes de escalar | Estimativa de ponta a ponta para 1 TB por base em `aws-lab/nuvem.md` | Conta com preço unitário, fonte e data |

## 3. Dados e fontes

Todos os dados vêm do gerador determinístico `gerar_dados.py`. Com a mesma
seed (42), ele gera sempre os mesmos bytes, o que permite comparar resultados
valor a valor.

| Conjunto | Formato | Campos principais | Uso no projeto |
|---|---|---|---|
| Eventos | `events.jsonl` e `events.parquet` | `event_id`, `user_id`, `product_id`, `event_type`, `price`, `ts` | stream, rdd, sql, pipeline, nuvem |
| Produtos | `products.json` e `products.parquet` | `product_id`, `category`, `brand`, `price`, `title` | nosql, sql |
| Avaliações | `reviews.jsonl` | `review_id`, `product_id`, `rating`, `text` | nlp |
| Títulos | `titles.txt` | texto livre, 1 por linha | wordcount |
| Features | `features.parquet` | `price`, `price_ratio`, `event_type_idx`, `user_bucket`, `converteu` | ml |

Dois volumes:

- **Amostra** (`data/amostra/`, seed 42): usada no desenvolvimento, nos testes
  e na correção automática. Tem 60 eventos (40 `view`, 14 `add_to_cart`,
  6 `purchase`), 10 produtos em 3 categorias e 15 avaliações.
- **Escala** (`aws-lab/data/escala/`): cerca de 5 milhões de eventos, gerada
  com `--modo escala`. Usada no processamento na AWS. Fica fora do Git e da
  imagem Docker (`.gitignore` e `.dockerignore`).

Cuidados com os dados: `user_id` identifica um cliente (mesmo pseudonimizado)
e o texto das avaliações pode conter dados pessoais. Esses dados se
enquadram na LGPD; as medidas estão em `docs/fundamentos.md`.

## 4. Ferramentas de Big Data (e por que cada uma)

| Ferramenta | Onde entra | Por que |
|---|---|---|
| **Docker** (`python:3.10-slim` + JDK 17) | Todo o processamento local | A correção roda no container, sem rede. Fixar a imagem e as versões elimina o "funciona na minha máquina". |
| **Apache Spark 3.5.1 (PySpark)** | wordcount, stream, rdd, sql, pipeline e job da nuvem | Um único motor cobre os temas da disciplina (RDD, SQL/DataFrames, streaming) e o mesmo código roda em `local[*]` e no Glue, que também é Spark. |
| **Spark RDD** | rdd, wordcount | O enunciado exige a API de baixo nível, com transformações e ações explícitas; o wordcount mostra o paradigma map → shuffle → reduce. |
| **Spark SQL / DataFrames** | sql | Join e agregação expressos em SQL, com o otimizador do Spark (Catalyst) lendo Parquet colunar. |
| **Spark Structured Streaming** (gatilho `availableNow`, saída em memória) | stream | Num marketplace os eventos chegam continuamente, então o estágio os consome como fluxo e acumula a contagem por `event_type`. O gatilho `availableNow` processa tudo o que está disponível e encerra, o que deixa o resultado reproduzível sem manter um serviço ligado. Em produção, a fonte seria um tópico Kafka. |
| **Modelo NoSQL de documentos** (coleção em memória, em Python) | nosql | Cada produto é um documento autocontido; a coleção fica indexada por `product_id` e a contagem por categoria é uma agregação (`Counter`) sobre ela. Roda sem servidor externo, o que importa num container sem rede; em produção, o catálogo iria para um banco documental como MongoDB ou Amazon DocumentDB. |
| **scikit-learn 1.4.2** | ml | O enunciado fixa `train_test_split` e `DecisionTreeClassifier`, que garantem resultado reproduzível. |
| **Léxico de sentimento (Python)** | nlp | Regra simples, explicável e determinística, adequada ao contrato pedido. |
| **Servidor HTTP da biblioteca padrão** (`ThreadingHTTPServer`) | api | Atende requisições concorrentes sem dependências extras, o que importa num container sem rede. |
| **pytest + hypothesis** | testes | Testes de contrato e teste de propriedade do round-trip do catálogo. |
| **Terraform** (provider `aws` 5.31.0) | `aws-lab/infra/` | Infra como código: o ambiente do Learner Lab é temporário, então tudo precisa ser recriável por comando. |
| **Amazon S3** | raw, silver, quarentena, gold | Armazenamento barato e durável, separado do processamento (data lake). |
| **AWS Glue** (job `glueetl` 4.0, crawler, Data Catalog) | ETL em escala e catálogo | Spark gerenciado, sem cluster para administrar; o crawler registra o schema da gold automaticamente. |
| **Amazon Athena** | consulta da gold | SQL sobre arquivos no S3, cobrado pelo volume escaneado, sem servidor ligado. |
| **Git + GitHub** | todo o projeto | Histórico de evolução e entrega pelo fork. |

As alternativas consideradas para cada escolha e as limitações estão em
`docs/DECISOES.md`.

## 5. Arquitetura

![Desenho de arquitetura](img/arquitetura.png)

Arquivo-fonte editável: [`img/arquitetura.dot`](img/arquitetura.dot)
(Graphviz).

### Decisões de desenho

- **Quatro camadas, da origem ao consumo.** Origem (gerador e arquivos),
  processamento local, processamento em escala na nuvem e consumo. A cor de
  cada quadro mostra onde o componente roda: cinza e azul são locais, laranja
  é AWS, verde é quem consome.
- **Dois ambientes com a mesma tecnologia.** O processamento local usa
  PySpark em `local[*]` dentro do Docker; a nuvem usa o Glue, que também
  executa PySpark. Assim, a lógica é validada localmente na amostra antes de
  gastar tempo de sessão do Learner Lab.
- **Interface única de execução.** Todos os estágios passam pelo `run.sh`,
  que chama `src/main.py`. Cada estágio lê um arquivo ou diretório e grava um
  único arquivo de saída, o que permite testá-los isoladamente, como faz a
  correção.
- **Estágios encadeados por arquivos.** `sql` → `dw` → `viz` trocam CSVs, e
  não objetos em memória. Isso mantém cada estágio independente e permite
  reexecutar só a parte que falhou.
- **Pipeline com uma única SparkSession.** O estágio `pipeline` executa todos
  os outros sobre o diretório bruto e compartilha uma única sessão Spark, para
  não pagar o custo de inicializar a JVM a cada estágio.
- **API separada do processamento.** A API só lê as saídas prontas na
  inicialização e não escreve nada. Ela responde rápido (dados já agregados)
  e não depende do Spark estar rodando.
- **Data lake em camadas na nuvem.** `raw` guarda os arquivos sem alteração
  (permite reprocessar); `silver` guarda dados tipados e validados em Parquet;
  `quarentena` guarda o que foi rejeitado, com o motivo (nada some sem
  rastro); `gold` guarda as tabelas de negócio prontas para consulta.
- **Catálogo e consulta sem servidor.** O crawler registra a gold no Data
  Catalog e o Athena consulta direto no S3. Nada fica ligado entre consultas.
- **Infra descartável.** Toda a parte da AWS é criada e destruída pelo
  Terraform, com a LabRole por ARN (o Learner Lab não permite criar roles).

## 6. Riscos

| Risco | Probabilidade | Impacto | Mitigação |
|---|:---:|:---:|---|
| Saída diferente do esperado em detalhe de formato (ordem, casas decimais, ordem das chaves do JSON) | Alta | Alto | Testes próprios por estágio sobre a amostra, comparando o formato exato. |
| Ambiente local diferente do container de correção (Windows: CRLF, BOM, caminhos) | Alta | Alto | Rodar e testar sempre dentro do container; `.gitattributes` forçando LF; arquivos em UTF-8 sem BOM. |
| Spark gravar diretório `part-*` em vez de um arquivo | Média | Alto | Converter para um único arquivo com o nome pedido antes de terminar o estágio. |
| Sessão do Learner Lab expirar (cerca de 4 h) no meio do trabalho | Alta | Médio | Validar o job localmente antes; rodar primeiro com volume pequeno; anotar comandos em `nuvem.md`. |
| Bloqueios do Learner Lab (SCP sobre `aws_s3_bucket`, proibição de criar IAM) | Alta | Alto | Usar alternativa para o bucket, usar a LabRole por ARN, conferir *AWS Details* antes de começar. |
| Recursos esquecidos ligados na AWS | Média | Médio | `terraform destroy` ao fim de cada sessão de trabalho. |
| Vazamento de credenciais ou de estado do Terraform | Baixa | Alto | `.gitignore` em `aws-lab/` para `tfvars`, estado e credenciais; nunca colar chaves em arquivos. |
| Imagem Docker grande e build lento por levar dados junto | Média | Baixo | `.dockerignore` excluindo `aws-lab/data/`, `output/` e `.git`. |
| Perda de trabalho ou histórico pobre | Média | Alto | Commits pequenos e frequentes, com `git push` ao fim de cada etapa. |
| Atraso no cronograma | Média | Alto | Priorizar pelo peso na nota; parte da nuvem que não depende da AWS vem primeiro. |

## 7. Cronograma

Prazo de entrega: **09/12/2026**. Para não depender do horário exato de
fechamento, a entrega está planejada para as 20h desse dia.

| Etapa | Entregáveis | Data | Situação |
|---|---|---|---|
| 1. Planejamento | `planejamento.md`, desenho de arquitetura | 06/12 a 07/12 | Concluída |
| 2. Ambiente | `Dockerfile`, `run.sh`, `.gitignore`, `.dockerignore`, `.gitattributes`, `pytest.ini` | 06/12 a 07/12 | Concluída |
| 3. Estágios por tema | wordcount, stream, nosql, rdd, sql, ml, nlp | 07/12 | Concluída |
| 4. Estágios analíticos e integração | dw, viz, pipeline, api + testes (nosql e API) | 07/12 | Concluída |
| 5. Nuvem sem AWS | job silver/gold rodando localmente, `REGRAS_SILVER.md`, Terraform (`fmt` e `validate`) | 07/12 | Concluída |
| 6. Documentação técnica | `fundamentos.md`, `DECISOES.md`, `api.md`, `modelo-dimensional.md` + `.sql` e `visualizacao.md` + gráficos | 07/12 | Concluída |
| 7. Nuvem com AWS (uma sessão de ~4 h no Learner Lab) | `plan`/`apply`, upload, Glue Job até `SUCCEEDED`, crawler, Athena, `destroy`, 6 evidências, `nuvem.md` | 07/12 (11h42 às 13h08; antecipada de 08/12) | Concluída |
| 8. Análise e fechamento | `analise.md`, `USO_DE_IA.md` + `docs/ia/`, revisão deste planejamento (seção 8), PR de entrega | 07/12 a 09/12, até 20h | Em andamento |

## 8. Revisão ao fim do projeto: o que mudou

> Rascunho com as mudanças registradas no histórico e nos documentos.
> **[PREENCHER/REVISAR:** confira cada linha e acrescente o que mais mudou.**]**

### Em relação ao processo

Este planejamento foi escrito **depois** da implementação dos estágios, e não
antes, como o enunciado pede. O arquivo foi criado vazio em 06/12 e preenchido
em 07/12, quando o código já existia. O histórico do Git mostra isso, e o
motivo está registrado em `docs/USO_DE_IA.md`. A sessão na AWS, prevista para
08/12, foi antecipada para 07/12.

### Em relação à arquitetura e às ferramentas

| O que foi planejado | O que foi feito | Por quê |
|---|---|---|
| Bucket S3 criado pelo Terraform, com uma alternativa ao `aws_s3_bucket` | Stack do CloudFormation (`AWS::S3::Bucket`) gerenciada pelo Terraform, mais um recurso que esvazia o bucket no `destroy` | A SCP do Learner Lab bloqueia `aws_s3_bucket`, e o CloudFormation não apaga bucket com objetos |
| Arquivos da raw lado a lado em `raw/` | Cada base na sua pasta: `raw/events/` e `raw/products/`; o job ganhou os parâmetros `--events` e `--products` | O Athena cria uma tabela por pasta; com os dois arquivos juntos, não seria possível consultar só os eventos para a comparação de organização física |
| Um banco no catálogo, para a gold | Dois bancos: `mercadofacil_gold` (crawler) e `mercadofacil_lake` (tabelas `raw_events` e `silver_events` criadas no Athena) | Separar as tabelas do crawler das tabelas da comparação, para o crawler não interferir nelas |
| Segunda tabela gold a definir | `funil_por_categoria` | Responde a uma pergunta diferente da receita (onde se perde o cliente) e usa todos os tipos de evento |
| Estágio `dw` | Primeira versão ordenava em Python; a versão final usa `ROW_NUMBER()` em Spark SQL | A versão em Python não demonstrava uma técnica de Data Warehouse |
| API com os métodos do contrato | Acrescentados `do_HEAD` e `do_OPTIONS` | Os testes mostraram que, sem eles, o servidor respondia 501 em HTML em vez de 405 em JSON |
| Silver gravada direto, particionada por `event_type` | `repartition("event_type")` antes de gravar | A primeira execução local gerava centenas de arquivos pequenos, ruins para o Athena |
| Job terminando com `sys.exit(main())` | `sys.exit` só em caso de erro | O Glue marcou a primeira execução como `FAILED` por causa de `SystemExit: 0` |

### Em relação ao desenho

O desenho foi revisado ao fim do projeto: a raw passou a mostrar as pastas
separadas, a gold mostra as duas tabelas escolhidas e foi acrescentado o banco
`mercadofacil_lake`, usado pelo Athena na comparação entre o JSON da raw e o
Parquet da silver.
