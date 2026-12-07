# Decisões técnicas

Este documento registra as decisões de implementação do projeto MercadoFacil, incluindo as alternativas consideradas, as justificativas baseadas nos dados e testes realizados, as limitações identificadas e as mudanças que seriam avaliadas em outros cenários.


---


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
- **Limitações e riscos:** a acurácia representa o desempenho apenas no conjunto de teste utilizado e não garante o mesmo resultado em dados futuros. Árvores podem sofrer sobreajuste, especialmente sem controle de profundidade. A acurácia também pode ser insuficiente se as classes estiverem desbalanceadas.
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
- **Escolha:** utilizar Python com leitura e escrita de CSV, conversão dos valores de receita para número, ordenação por receita decrescente e categoria crescente em caso de empate. Selecionar as cinco primeiras categorias ou todas quando houver menos de cinco e atribuir posições sequenciais no ranking.
- **Alternativas consideradas:** realizar o ranking com funções de janela do Spark SQL (`ROW_NUMBER`) ou utilizar uma tabela de banco de dados relacional.
- **Por que a escolha:** o resultado anterior contém apenas três categorias, portanto todas são mantidas no ranking. A ordenação determinística permite reproduzir o resultado: livros em primeiro, eletronicos em segundo e moda em terceiro.
- **Limitações e riscos:** o processamento ocorre em memória com Python e pressupõe que o CSV de entrada tenha valores numéricos válidos. A seleção limita o resultado às cinco primeiras categorias, mesmo que existam mais.
- **O que mudaria em outro cenário:** para um conjunto com muitas categorias ou integração com um Data Warehouse persistente, avaliaria executar o ranking com SQL e funções de janela, mantendo os dados organizados em tabelas analíticas.

## visualização

- **Problema:** preparar os dados de receita por categoria para permitir comparar o desempenho das categorias e sua participação no faturamento total.
- **Escolha:** utilizar Python com leitura e escrita de CSV. Calcular `pct_share` pela divisão da receita da categoria pela receita total, multiplicada por 100, formatando os valores com duas casas decimais e preservando a ordem do ranking.
- **Alternativas consideradas:** construir os indicadores diretamente em Spark SQL ou calcular os percentuais em uma ferramenta de BI durante a criação dos gráficos.
- **Por que a escolha:** o cálculo gera uma base simples e reutilizável para visualização. Na amostra, livros representam 48,76% da receita, eletronicos 37,42% e moda 13,83%. Os valores podem somar 100,01% devido ao arredondamento individual para duas casas decimais.
- **Limitações e riscos:** o estágio prepara os dados, mas não cria os gráficos. O cálculo pressupõe receitas numéricas e soma total diferente de zero; quando o total é zero, o código registra percentual igual a zero.
- **O que mudaria em outro cenário:** se os dados fossem atualizados frequentemente ou tivessem grande volume, avaliaria calcular os indicadores diretamente no Spark ou em uma camada analítica. Para análises interativas, utilizaria uma ferramenta de BI conectada à base preparada.

## pipeline integrado

- **Problema:** executar os estágios da solução MercadoFacil em uma sequência coordenada, consolidando os resultados para consulta posterior pela API.
- **Escolha:** utilizar Python como orquestrador, com uma única `SparkSession` compartilhada entre os estágios Spark. Os arquivos intermediários são organizados em diretório temporário, e os resultados necessários à API são copiados para o diretório de saída. Ao final, gerar `pipeline_summary.json` com indicadores de eventos, produtos, usuários, ranking, acurácia e sentimentos.
- **Alternativas consideradas:** utilizar Apache Airflow para orquestração ou executar cada estágio manualmente por comandos independentes.
- **Por que a escolha:** o pipeline atende à necessidade de execução integrada e reproduzível no ambiente Docker da prova, sem exigir serviços adicionais. A execução foi concluída com código de saída 0 e gerou o resumo e os três CSVs utilizados pela API.
- **Limitações e riscos:** a execução ocorre em um único processo e não possui recursos avançados de agendamento, retentativa automática ou monitoramento de tarefas. Uma falha em um estágio interrompe a sequência.
- **O que mudaria em outro cenário:** se a solução precisasse executar diariamente, controlar dependências, repetir etapas com falha e monitorar execuções, avaliaria um orquestrador como Apache Airflow ou um serviço gerenciado de workflows.

## api

- **Problema:** disponibilizar os resultados processados pela MercadoFacil por meio de endpoints HTTP, permitindo consultar receitas, ranking, resumo do pipeline e estado de funcionamento do serviço.
- **Escolha:** utilizar `ThreadingHTTPServer` e `BaseHTTPRequestHandler`, da biblioteca padrão `http.server`. Os arquivos CSV e JSON são carregados na inicialização e mantidos em memória. Os endpoints implementados são `/health`, `/receita-por-categoria`, `/receita-por-categoria/{categoria}`, `/top-categorias` e `/resumo`.
- **Alternativas consideradas:** utilizar Flask ou FastAPI, frameworks que oferecem recursos adicionais para rotas, validação e documentação automática.
- **Por que a escolha:** a biblioteca padrão atende aos endpoints exigidos sem instalar dependências adicionais, mantendo a execução offline no Docker. O `ThreadingHTTPServer` permite atender requisições de clientes em threads distintas. Os testes realizados confirmaram respostas HTTP 200, 404 e 405 nos cenários verificados.
- **Limitações e riscos:** os dados são carregados apenas na inicialização; alterações nos arquivos não aparecem automaticamente na API. O servidor não possui autenticação, controle de acesso ou documentação automática. O armazenamento em memória limita o volume de dados.
- **O que mudaria em outro cenário:** se a API precisasse atender muitos clientes, oferecer autenticação, validação de entrada, documentação OpenAPI e integração com outros serviços, avaliaria FastAPI ou uma arquitetura com serviços especializados.

## Nuvem (AWS)
Uma entrada para cada decisão abaixo, com os mesmos campos:
- Alternativa ao recurso bloqueado para criar o bucket
- Definição e propósito de cada camada (`raw`, `silver`, `gold`)
- Regras de validação da silver e tratamento dos rejeitados
- Escolha das tabelas gold
- Tipo e número de workers do job
- Organização física dos dados comparada no Athena

