# Decisões técnicas

Este documento registra as decisões de implementação do projeto MercadoFacil, incluindo as alternativas consideradas, as justificativas baseadas nos dados e testes realizados, as limitações identificadas e as mudanças que seriam avaliadas em outros cenários.


---


## Ambiente (Dockerfile)

- **Problema:** a correção constrói a imagem a partir do `Dockerfile` do repositório e executa o `run.sh` dentro do container, sem rede e sem credenciais. O ambiente precisa ter Python 3.10, JDK 17 e as bibliotecas exatamente nas versões do `requirements.txt`.
- **Escolha:** imagem base `python:3.10-slim-bookworm`, com `openjdk-17-jre-headless` e `procps` instalados pelo `apt`, `JAVA_HOME` apontando para o JDK, `SPARK_LOCAL_IP=127.0.0.1` e `SPARK_LOCAL_HOSTNAME=localhost`, e as bibliotecas instaladas com `pip install -r requirements.txt` (versões fixadas). O `requirements.txt` é copiado antes do restante do código, e um `.dockerignore` exclui `.git`, `output/` e `aws-lab/data/`.
- **Alternativas consideradas:** usar uma imagem pronta de Spark (`apache/spark-py` ou `bitnami/spark`), ou partir de uma imagem com Java (`eclipse-temurin:17`) e instalar o Python por cima.
- **Por que a escolha:** a imagem oficial do Python garante exatamente a versão 3.10 exigida; nas imagens prontas de Spark a versão do Python e do PySpark vem definida pela imagem e não necessariamente bate com o `requirements.txt`. A variante `slim` reduz o tamanho, e a `bookworm` (Debian 12) tem o OpenJDK 17 no repositório oficial. Basta o JRE `headless`: o Spark só precisa executar a JVM, sem compilar Java nem interface gráfica. O `procps` fornece o comando `ps`, usado pelos scripts de inicialização do Spark. As variáveis `SPARK_LOCAL_*` evitam que o Spark tente resolver o nome do container pela rede, o que falha num container sem rede. Copiar o `requirements.txt` antes do código mantém a camada do `pip install` em cache: mudar um arquivo `.py` não reinstala as bibliotecas. Sem o `.dockerignore`, o `COPY . .` levava para a imagem os dados em escala (centenas de MB) e o histórico do Git.
- **Limitações e riscos:** o `JAVA_HOME` aponta para o caminho da arquitetura `amd64`; num computador ARM (por exemplo, Mac com chip Apple) o caminho é outro e precisaria ser ajustado. A imagem roda como `root`. As versões do sistema instaladas pelo `apt` não estão fixadas, só as do Python.
- **O que mudaria em outro cenário:** para uso em produção, fixaria a imagem base por digest, criaria um usuário sem privilégios e usaria um build em múltiplas etapas para reduzir a imagem final.


## wordcount

- **Problema:** contar a frequência das palavras nos títulos dos produtos da MercadoFacil, considerando cada sequência separada por espaços como um token.
- **Escolha:** utilizar PySpark RDD com `textFile`, `flatMap`, `map` e `reduceByKey`. Ao final, coletar os resultados, ordenar por frequência decrescente e palavra crescente e gravar o CSV.
- **Alternativas consideradas:** utilizar Python puro com dicionário ou Spark DataFrames com funções de agrupamento.
- **Por que a escolha:** o RDD permite demonstrar explicitamente as etapas de transformação e agregação distribuída exigidas pelo tema Hadoop e MapReduce. O `reduceByKey` combina as contagens por palavra antes da coleta dos resultados.
- **Limitações e riscos:** a coleta com `collect()` traz o resultado completo para a memória do processo principal. Além disso, a contagem diferencia letras maiúsculas e minúsculas, conforme o contrato da prova.
- **O que mudaria em outro cenário:** para um volume de títulos que produzisse um resultado muito grande, avaliaria gravar os resultados distribuídos em armazenamento particionado, evitando concentrar tudo na memória do processo principal.


## stream

- **Problema:** contabilizar os eventos de navegação e compra da MercadoFacil agrupados pelo campo `event_type`.
- **Escolha:** utilizar PySpark Structured Streaming com leitura de JSON, schema explícito para `event_type`, agregação com `groupBy` e `count`, saída em memória (`memory`) e gatilho `availableNow=True`. Após a conclusão do processamento, consultar a tabela em memória, ordenar os resultados e gravar o CSV.
- **Alternativas consideradas:** utilizar Spark em processamento batch com DataFrame ou implementar um fluxo contínuo com Apache Kafka e Structured Streaming.
- **Por que a escolha:** o arquivo de amostra contém 60 eventos, distribuídos em 40 `view`, 14 `add_to_cart` e 6 `purchase`. O `availableNow=True` permite processar todos os eventos disponíveis e encerrar a consulta, atendendo ao processamento reproduzível exigido pela prova, sem manter um serviço contínuo ativo.
- **Limitações e riscos:** o gatilho utilizado processa os dados disponíveis e encerra a consulta, portanto não representa um fluxo contínuo de eventos em tempo real. O schema considera apenas `event_type`, e o uso do destino em memória limita a capacidade conforme a memória disponível.
- **O que mudaria em outro cenário:** se a MercadoFacil precisasse acompanhar eventos continuamente, avaliaria Kafka como fonte de dados, processamento contínuo com Structured Streaming e armazenamento persistente dos resultados.

## NoSQL

- **Problema:** representar o catálogo de produtos recebido em JSON como documentos e contabilizar a quantidade de produtos por categoria.
- **Escolha:** utilizar Python com `json.loads` para interpretar os documentos, normalizar os tipos de `product_id` e `price`, organizar os produtos em uma coleção em memória indexada por `product_id` e utilizar `Counter` para agregar as categorias.
- **Alternativas consideradas:** utilizar MongoDB ou outro banco NoSQL documental real, com coleção persistente e consultas no próprio banco.
- **Por que a escolha:** a implementação atende à transformação e à agregação exigidas pelo estágio sem depender de servidor externo ou conexão com a internet. A validação retornou 4 produtos em `eletronicos`, 3 em `livros` e 3 em `moda`. Também foi implementado um teste de ida e volta para verificar a preservação dos tipos e da estrutura dos documentos.
- **Normalização:** `product_id` é convertido para inteiro, `price` para ponto flutuante e os demais campos são preservados como texto. A ordem dos campos é `product_id`, `category`, `brand`, `price` e `title`.
- **Limitações e riscos:** a coleção existe somente em memória e não oferece persistência, consultas distribuídas ou escalabilidade de um banco NoSQL real. O resultado depende da validade e da unicidade de `product_id`.
- **O que mudaria em outro cenário:** se o catálogo precisasse ser persistido, atualizado por vários serviços ou consultado em grande escala, avaliaria MongoDB ou Amazon DocumentDB, considerando os custos e a infraestrutura necessários.


## RDD

- **Problema:** calcular a receita total de cada usuário considerando somente eventos do tipo `purchase`, a partir do arquivo de eventos JSONL.
- **Escolha:** utilizar PySpark RDD com `textFile`, `map`, `filter`, `reduceByKey` e `sortByKey`. Cada linha é convertida de JSON para objeto Python, filtrada por tipo de evento e transformada em um par `(user_id, price)`. As compras são somadas por usuário e ordenadas pelo identificador numérico.
- **Alternativas consideradas:** utilizar Spark DataFrames com `groupBy` e `sum`, ou realizar a agregação com Python puro usando um dicionário.
- **Por que a escolha:** o RDD demonstra transformações e ações da API de baixo nível do Spark, conforme o objetivo do estágio. A validação independente dos dados de amostra confirmou seis usuários com compras e os valores de receita gerados.
- **Limitações e riscos:** `collect()` traz todos os resultados para a memória do processo principal. A conversão de cada linha JSON pressupõe que os campos necessários estejam presentes e válidos.
- **O que mudaria em outro cenário:** para um volume muito maior de usuários, avaliaria gravar o resultado distribuído diretamente em armazenamento particionado, evitando concentrar todos os registros no processo principal.


## SQL

- **Problema:** calcular a receita total por categoria de produto, considerando somente eventos de compra e relacionando os eventos aos produtos cadastrados.
- **Escolha:** utilizar PySpark DataFrames para ler `events.parquet` e `products.parquet`, registrar ambos como views temporárias e executar uma consulta SQL com `INNER JOIN`, filtro por `purchase`, `SUM`, `GROUP BY` e `ORDER BY`.
- **Alternativas consideradas:** realizar a agregação com operações da API DataFrame (`join`, `filter` e `groupBy`) ou processar os dados com Python puro.
- **Por que a escolha:** a consulta SQL expressa diretamente o relacionamento entre eventos e produtos e a agregação por categoria. A validação independente confirmou as receitas de 679.58 para eletronicos, 885.52 para livros e 251.16 para moda.
- **Limitações e riscos:** o `collect()` traz o resultado agregado para a memória do processo principal. A consulta depende da correspondência entre `product_id` nas duas tabelas e considera apenas eventos classificados como `purchase`.
- **O que mudaria em outro cenário:** se as tabelas fossem muito maiores ou a consulta fosse reutilizada frequentemente, avaliaria particionamento, otimização de joins e persistência de tabelas intermediárias para reduzir leituras repetidas.


## ML

- **Problema:** estimar a conversão dos registros da MercadoFacil a partir das características disponíveis nos dados preparados para treinamento.
- **Escolha:** utilizar Scikit-learn com `DecisionTreeClassifier`. As variáveis de entrada são `price`, `price_ratio` e `user_bucket`, e o alvo é `converteu`. Os dados são divididos em 70% para treinamento e 30% para teste, com `random_state=42`. A avaliação utiliza `accuracy_score`.
- **Alternativas consideradas:** utilizar regressão logística ou Random Forest. A regressão logística oferece um modelo linear; Random Forest combina várias árvores de decisão.
- **Por que a escolha:** a árvore de decisão atende à classificação binária proposta e permite identificar regras de decisão a partir das variáveis de entrada. A divisão reproduzível com `random_state=42` facilita repetir a validação. Na execução realizada, a acurácia obtida foi 0.9444.
- **Limitações e riscos:** a acurácia representa o desempenho apenas no conjunto de teste utilizado e não garante o mesmo resultado em dados futuros. Árvores podem sofrer sobreajuste, especialmente sem controle de profundidade. A acurácia também pode ser insuficiente se as classes estiverem desbalanceadas. A comparação com a linha de base, em `docs/analise.md`, confirma esses riscos: com 20.000 eventos a acurácia cai para 0,8165, abaixo dos 0,8995 de prever sempre "não converte".
- **O que mudaria em outro cenário:** se houvesse grande desbalanceamento entre conversões e não conversões, avaliaria métricas como precisão, recall e F1-score. Também compararia outros modelos e ajustaria hiperparâmetros por validação cruzada.

## NLP

- **Problema:** analisar as avaliações textuais dos produtos da MercadoFacil, contabilizando palavras e classificando o sentimento de cada avaliação.
- **Escolha:** utilizar processamento textual em Python com separação por espaços (`split`) e um léxico de palavras positivas e negativas definido no enunciado. Comparar as ocorrências de cada grupo: maior quantidade positiva resulta em `pos`, maior quantidade negativa em `neg` e empate em `neu`.
- **Alternativas consideradas:** utilizar TF-IDF com um classificador supervisionado ou modelos pré-treinados de análise de sentimento.
- **Por que a escolha:** o léxico permite uma classificação determinística, simples de reproduzir e sem treinamento adicional ou dependência de serviços externos. Na amostra, foram processadas 15 avaliações: 10 negativas, 3 neutras e 2 positivas.
- **Limitações e riscos:** o método depende das palavras presentes no léxico e não compreende contexto, ironia, negações complexas ou variações não contempladas. A contagem por espaços também não realiza normalização linguística avançada.
- **O que mudaria em outro cenário:** se houvesse grande volume de avaliações ou necessidade de compreender contexto e expressões variadas, avaliaria TF-IDF com classificação supervisionada ou modelos de linguagem especializados, usando uma base de avaliações rotuladas para validação.

## DW

- **Problema:** organizar a receita por categoria em uma estrutura de ranking que permita identificar quais categorias geram maior faturamento na MercadoFacil.
- **Escolha:** utilizar Spark SQL com função de janela. O CSV de receita por categoria é lido com schema explícito (`category` texto, `revenue` double), registrado como a view `receita_por_categoria`, e o ranking é calculado com `ROW_NUMBER() OVER (ORDER BY revenue DESC, category ASC)`, mantendo `rank <= 5`. No pipeline, o estágio reaproveita a `SparkSession` já aberta.
- **Alternativas consideradas:** ordenar a lista em Python puro (a primeira versão do estágio fazia isso); usar `RANK()` ou `DENSE_RANK()` em vez de `ROW_NUMBER()`; carregar a tabela num banco relacional e fazer o ranking com SQL no banco.
- **Por que a escolha:** um ranking sobre uma tabela de fatos agregada é a consulta analítica típica de Data Warehouse, e a função de janela expressa a regra inteira (ordem, desempate e corte nas 5 primeiras) numa única consulta declarativa, que é a mesma usada no modelo dimensional de `docs/modelo-dimensional.sql`. A versão em Python puro produzia o mesmo resultado, mas não demonstrava nenhuma técnica de DW. Entre as funções de janela, só `ROW_NUMBER()` atende ao contrato: o enunciado exige posições únicas e sequenciais, com empate de receita desfeito pela categoria; `RANK()` daria a mesma posição a duas categorias empatadas e pularia a seguinte. Na amostra, o resultado é livros em primeiro, eletronicos em segundo e moda em terceiro.
- **Limitações e riscos:** a entrada tem no máximo uma linha por categoria (3 na amostra, 5 no volume em escala), então o Spark não traz ganho de desempenho aqui; quando o estágio roda isolado, o custo de iniciar a JVM é maior do que o próprio cálculo. O cálculo em `double` pode, em tese, gerar empates aparentes ou desfeitos por diferenças na última casa decimal.
- **O que mudaria em outro cenário:** com muitas categorias e cortes adicionais (por mês, por região), manteria a mesma consulta, mas sobre a tabela fato do modelo dimensional, particionando a janela (`PARTITION BY` mês), e usaria `DECIMAL` para a receita.

## visualização

- **Problema:** preparar os dados de receita por categoria para permitir comparar o desempenho das categorias e sua participação no faturamento total.
- **Escolha:** utilizar Python com leitura e escrita de CSV. Calcular `pct_share` pela divisão da receita da categoria pela receita total, multiplicada por 100, formatando os valores com duas casas decimais e preservando a ordem do ranking. Os gráficos de `docs/visualizacao.md` são gerados a partir desse arquivo por `scripts/gerar_graficos.py`, com `matplotlib`.
- **Alternativas consideradas:** construir os indicadores diretamente em Spark SQL ou calcular os percentuais em uma ferramenta de BI durante a criação dos gráficos.
- **Por que a escolha:** pelo contrato, a entrada é a saída do estágio `dw`, que tem no máximo 5 linhas. Para 5 linhas, iniciar uma sessão Spark (JVM, planejamento da consulta) custaria muito mais do que o próprio cálculo, sem nenhum ganho; Python puro é a ferramenta proporcional ao volume. Calcular o percentual aqui, uma única vez, e não na ferramenta de gráfico, garante que a API (`/top-categorias`) e os gráficos mostrem exatamente os mesmos números. Na amostra, livros representam 48,76% da receita, eletronicos 37,42% e moda 13,83%. Os valores podem somar 100,01% devido ao arredondamento individual para duas casas decimais.
- **Limitações e riscos:** o estágio prepara os dados, mas não cria os gráficos. O cálculo pressupõe receitas numéricas e soma total diferente de zero; quando o total é zero, o código registra percentual igual a zero. O percentual é calculado sobre as 5 primeiras categorias, e não sobre a receita total da empresa: com mais de 5 categorias, ele superestima a participação de cada uma.
- **O que mudaria em outro cenário:** se os dados fossem atualizados frequentemente ou tivessem grande volume, avaliaria calcular os indicadores diretamente no Spark ou em uma camada analítica. Para análises interativas, utilizaria uma ferramenta de BI conectada à base preparada.

## pipeline integrado

- **Problema:** executar os estágios da solução MercadoFacil em uma sequência coordenada, consolidando os resultados para consulta posterior pela API.
- **Escolha:** utilizar Python como orquestrador, com uma única `SparkSession` compartilhada entre os estágios Spark. Os arquivos intermediários são organizados em diretório temporário, e os resultados necessários à API são copiados para o diretório de saída. Ao final, gerar `pipeline_summary.json`, com chaves ordenadas, com indicadores de eventos, produtos, usuários, ranking, acurácia e sentimentos.
- **Alternativas consideradas:** utilizar Apache Airflow para orquestração ou executar cada estágio manualmente por comandos independentes.
- **Por que a escolha:** o pipeline atende à necessidade de execução integrada e reproduzível no ambiente Docker da prova, sem exigir serviços adicionais. A execução foi concluída com código de saída 0 e gerou o resumo e os três CSVs utilizados pela API.
- **Limitações e riscos:** a execução ocorre em um único processo e não possui recursos avançados de agendamento, retentativa automática ou monitoramento de tarefas. Uma falha em um estágio interrompe a sequência. Além do arquivo pedido em `--output`, o estágio grava `revenue_by_category.csv`, `top_categories.csv` e `dashboard_dataset.csv` na mesma pasta, porque a API precisa deles; se a pasta de saída já tiver arquivos com esses nomes, eles são substituídos.
- **O que mudaria em outro cenário:** se a solução precisasse executar diariamente, controlar dependências, repetir etapas com falha e monitorar execuções, avaliaria um orquestrador como Apache Airflow ou um serviço gerenciado de workflows.

## api

- **Problema:** disponibilizar os resultados processados pela MercadoFacil por meio de endpoints HTTP, permitindo consultar receitas, ranking, resumo do pipeline e estado de funcionamento do serviço.
- **Escolha:** utilizar `ThreadingHTTPServer` e `BaseHTTPRequestHandler`, da biblioteca padrão `http.server`. Os arquivos CSV e JSON são carregados na inicialização e mantidos em memória. Os endpoints implementados são `/health`, `/receita-por-categoria`, `/receita-por-categoria/{categoria}`, `/top-categorias` e `/resumo`.
- **Alternativas consideradas:** utilizar Flask ou FastAPI, frameworks que oferecem recursos adicionais para rotas, validação e documentação automática.
- **Por que a escolha:** a biblioteca padrão atende aos endpoints exigidos sem instalar dependências adicionais, mantendo a execução offline no Docker. O `ThreadingHTTPServer` permite atender requisições de clientes em threads distintas. Os testes realizados confirmaram respostas HTTP 200, 404 e 405 nos cenários verificados; eles também mostraram que, sem `do_HEAD` e `do_OPTIONS`, o servidor respondia 501 em HTML, o que foi corrigido.
- **Limitações e riscos:** os dados são carregados apenas na inicialização; alterações nos arquivos não aparecem automaticamente na API. O servidor não possui autenticação, controle de acesso ou documentação automática. O armazenamento em memória limita o volume de dados.
- **O que mudaria em outro cenário:** se a API precisasse atender muitos clientes, oferecer autenticação, validação de entrada, documentação OpenAPI e integração com outros serviços, avaliaria FastAPI ou uma arquitetura com serviços especializados.


---


## Nuvem (AWS)

### Bucket S3 sem o recurso `aws_s3_bucket`

- **Problema:** o data lake precisa de um bucket S3 privado, criado e destruído pelo Terraform, mas o recurso nativo `aws_s3_bucket` é bloqueado por uma SCP do Learner Lab.
- **Escolha:** criar o bucket com uma stack do CloudFormation (`aws_cloudformation_stack` com um recurso `AWS::S3::Bucket`), gerenciada pelo Terraform. O template bloqueia todo acesso público, força `BucketOwnerEnforced` (sem ACLs) e ativa criptografia SSE-S3. Como o CloudFormation não apaga bucket com objetos, um `terraform_data` dependente da stack executa `aws s3 rm --recursive` no `destroy`, antes de a stack ser removida.
- **Alternativas consideradas:** criar o bucket pela AWS CLI num script fora do Terraform; usar o provider `awscc` (`awscc_s3_bucket`, via Cloud Control API).
- **Por que a escolha:** a stack mantém o bucket dentro do ciclo `apply`/`destroy` do Terraform, que é o requisito, usando só o provider `aws` fixado em 5.31.0. Criar pela CLI deixaria o bucket fora do estado do Terraform e sujeito a ser esquecido. O `awscc` acrescentaria um segundo provider e depende de outra API, que também pode estar restrita no Lab.
- **Limitações e riscos:** o esvaziamento no `destroy` depende da AWS CLI instalada e autenticada na máquina que roda o Terraform. Mudanças nas propriedades do bucket passam pelo CloudFormation, então os erros aparecem como falha da stack, com menos detalhe.
- **O que mudaria em outro cenário:** numa conta sem a SCP, usaria `aws_s3_bucket` com `force_destroy` e os recursos de configuração separados (`aws_s3_bucket_public_access_block` etc.).

### Camadas raw, silver e gold

- **Problema:** organizar o processamento em escala de forma que os dados brutos sejam preservados, os dados limpos sejam confiáveis e as respostas de negócio sejam baratas de consultar.
- **Escolha:** `raw/` guarda os arquivos do gerador sem alteração; `silver/` guarda Parquet tipado e validado; `quarentena/` guarda o que a silver rejeitou, com o motivo; `gold/` guarda as tabelas de negócio agregadas. As regras estão em `aws-lab/REGRAS_SILVER.md`.
- **Alternativas consideradas:** processar direto do raw para as tabelas finais, sem camada intermediária; ou manter só raw e gold.
- **Por que a escolha:** com a raw imutável, qualquer mudança de regra pode ser reprocessada do zero. A silver separa a limpeza das agregações: as duas tabelas gold leem a mesma base validada, em vez de repetir a validação. Em Parquet, a silver é colunar e comprimida, o que reduz o volume lido pelo Glue e pelo Athena.
- **Limitações e riscos:** o dado fica armazenado três vezes (raw, silver e gold), o que aumenta o custo de armazenamento.
- **O que mudaria em outro cenário:** com ingestão contínua, particionaria raw e silver por data de chegada e reprocessaria só as partições novas.

### Regras da silver e tratamento dos rejeitados

- **Problema:** garantir tipos corretos, eliminar duplicatas por `event_id`, `event_type` fora do domínio e preços inválidos, sem perder o registro rejeitado.
- **Escolha:** ler todos os campos como texto e tipar depois, de forma explícita; aplicar as regras em ordem e gravar cada rejeitado na quarentena com o valor original e um único motivo; validar `products` antes de `events`, para rejeitar eventos que apontam para produto inexistente.
- **Alternativas consideradas:** ler já com schema numérico e descartar as linhas que falharem (`DROPMALFORMED`); ou corrigir os valores inválidos (por exemplo, trocar preço negativo por zero).
- **Por que a escolha:** com schema numérico na leitura, o Spark transforma `"abc"` em nulo sem avisar, e o motivo real se perde. Descartar ou corrigir em silêncio esconderia problemas da origem. A quarentena com motivo permite medir a qualidade dos dados e corrigir a fonte. Os testes em `tests/test_job_etl.py` provam cada regra com um registro inválido próprio, já que o gerador só produz dados limpos.
- **Limitações e riscos:** a deduplicação por `event_id` usa uma janela sobre todo o conjunto, o que exige shuffle dos 5 milhões de eventos. Um registro com mais de um problema recebe só o primeiro motivo.
- **O que mudaria em outro cenário:** com dados reais e volumosos, adicionaria métricas de qualidade por execução (percentual rejeitado por motivo) e alertas quando a quarentena passar de um limite.

### Tabelas gold

- **Problema:** escolher pelo menos duas tabelas de negócio, sendo uma delas a receita por categoria.
- **Escolha:** `receita_por_categoria` (mesma regra do estágio `sql`) e `funil_por_categoria` (visualizações, carrinhos, compras e taxas de passagem por categoria).
- **Alternativas consideradas:** receita por usuário (a regra do estágio `rdd`) ou receita diária.
- **Por que a escolha:** a receita por categoria responde "quanto cada categoria fatura" e permite conferir o job contra a Parte A (na amostra, os valores batem com o estágio `sql`). O funil responde a outra pergunta, "onde se perde o cliente", usando todos os tipos de evento, e não só as compras. Receita por usuário teria uma linha por usuário e serviria mais a uma API do que à análise; receita diária perderia sentido com o `ts` sintético do gerador (um evento por minuto).
- **Limitações e riscos:** o funil é calculado por contagem de eventos, e não por jornada do usuário; com o gerador, os tipos de evento são independentes entre si.
- **O que mudaria em outro cenário:** com sessões reais, calcularia o funil por sessão ou por usuário.

### Tipo e número de workers do Glue Job

- **Problema:** dimensionar o Glue Job para processar cerca de 5 milhões de eventos (centenas de MB em JSON) dentro da sessão de cerca de 4 horas do Learner Lab, com custo baixo.
- **Escolha:** `G.1X` (4 vCPU e 16 GB de memória por worker, 1 DPU) com 2 workers, o mínimo do Glue 4.0. Os dois valores são variáveis do Terraform.
- **Alternativas consideradas:** `G.2X` (8 vCPU, 32 GB) ou mais workers `G.1X`.
- **Por que a escolha:** o volume é menor que 1 GB, então cabe na memória de um executor `G.1X`; mais workers ou workers maiores multiplicam o custo por DPU-hora sem reduzir muito o tempo, que nessa escala é dominado pela partida do job. A medição confirmou: com os 5 milhões de eventos (657 MiB), o job levou 179 s, dos quais cerca de 96 s são a partida fixa do Glue (medida numa rodada com 20 mil eventos).
- **Limitações e riscos:** com volumes muito maiores (1 TB por base, na estimativa de custo), 2 workers não bastam, e o shuffle da deduplicação pode estourar a memória.
- **O que mudaria em outro cenário:** para 1 TB, escalaria o número de workers a partir do tempo medido e avaliaria o auto scaling do Glue.

### Organização física comparada no Athena

- **Problema:** mostrar, com números do Athena, como a organização física dos dados afeta o volume escaneado e o tempo de consulta.
- **Escolha:** comparar a mesma tabela de eventos em duas organizações: o `events.jsonl` da raw (JSON em linhas, sem partição) e a silver (Parquet com compressão Snappy, particionada por `event_type`), executando a mesma consulta de receita das compras.
- **Alternativas consideradas:** comparar Parquet com e sem partição, ou particionar por data.
- **Por que a escolha:** a diferença entre as duas organizações mostra os dois efeitos ao mesmo tempo: o formato colunar lê só as colunas usadas, e a partição por `event_type` faz o Athena ler só a pasta `event_type=purchase` (cerca de 10% dos eventos). Particionar por data não ajudaria nessa consulta, que não filtra por data.
- **Resultado medido:** a mesma consulta (compras e receita) escaneou 623,67 MB na raw e 2,29 MB na silver, 272 vezes menos, em 1,511 s contra 0,720 s, com resultado idêntico (500.338 compras). Detalhes em `aws-lab/nuvem.md`.
- **Limitações e riscos:** a comparação mistura dois efeitos (formato colunar e partição); para isolar cada um, seria preciso uma terceira tabela, em Parquet sem partição. Com poucos MB, o tempo do Athena é dominado pelo planejamento da consulta, então a diferença de tempo é bem menor que a de volume.
- **O que mudaria em outro cenário:** para consultas por período, acrescentaria uma partição por mês.
