# Uso de Inteligência Artificial

## 1. Ferramentas utilizadas

| Ferramenta | Modelo | Período | Registro da conversa |
|---|---|---|---|
| ChatGPT (OpenAI) | GPT-6 da OpenAI | 06/12/2026 | `docs/ia/chatgpt-*.md` |
| Claude (Anthropic), conversa 1: revisões do repositório | Claude Opus 5.5 | 03/12/2026, 06/12/2026 e 07/12/2026 | `docs/ia/claude-revisoes.md` |
| Claude (Anthropic), conversa 2: implementação e sessão na AWS | Claude Opus 5.5 | 07/12/2026 (00h05 às 02h10 e 11h36 às 14h18) | `docs/ia/claude-2026-12-07.md` |

Não usei outras ferramentas de IA além do ChatGPT e do Claude.

## 2. Linha do tempo e relação com o histórico do Git

- **02/12:** commit inicial com o enunciado e os dados.
- **Até 06/12:** escrita dos 11 estágios. O ponto de partida foram os
  materiais, os exercícios e os conteúdos desenvolvidos nas aulas da
  disciplina de Big Data, que usei como referência para construir o projeto.
  O ChatGPT me ajudou a revisar, modificar e adaptar as implementações,
  corrigir erros e adequar o código aos requisitos da prova, e houve
  participação dele também em modificações de código. O desenvolvimento foi
  incremental: o material das aulas serviu de base, e as decisões e
  intervenções foram minhas, com a IA ajudando nas modificações e nas
  dificuldades encontradas. Esse código ficou só no meu computador, sem
  commits.
- **06/12:** commit do `planejamento.md` ainda **vazio** e do `Dockerfile`.
- **07/12, a partir das 00h:** uma revisão apontou que quase nada estava no
  Git. A partir daí:
  - o código já existente foi commitado **em lotes**, um commit por grupo de
    estágios, na ordem sugerida pelo Claude (entrada 2 da seção 3.3). Como os
    comandos foram colados juntos no terminal, vários commits têm o **mesmo
    horário**: eles registram código escrito antes, e não código escrito
    naquele segundo;
  - o conteúdo do `planejamento.md` foi escrito **depois** do código, com o
    auxílio do Claude (entrada 5). O enunciado pedia o planejamento antes da
    implementação; a seção 8 do documento ("o que mudou") registra a diferença
    entre o plano e o que foi feito;
  - a maior parte da Parte B (job, Terraform e scripts) e vários documentos da
    Parte C tiveram a primeira versão gerada pelo Claude nessa sessão; eu os
    executei, testei e integrei ao projeto, como detalhado na seção 3.3;
  - a sessão no Learner Lab foi feita em 07/12, das 11h42 às 13h08 (horários
    das evidências), seguindo um roteiro do Claude, com todos os comandos
    executados por mim.
- **09/12:** revisão final e organização deste relatório (entrada 21).

## 3. Registro de cada uso

### 3.1 ChatGPT

Usos do ChatGPT durante a escrita dos estágios (o registro completo de cada
conversa está em `docs/ia/`):

- dúvidas sobre o ambiente Docker, Python, Java 17 e PySpark;
- interpretação de mensagens de erro e de resultados de testes;
- revisão do estágio `wordcount` (RDD, MapReduce, map, shuffle e reduce);
- compartilhamento e encerramento do `SparkContext`;
- gravação do CSV com quebra de linha `\n` e conferência com `od -c`;
- sugestão do `pytest.ini` com `pythonpath = src`;
- revisão do `DECISOES.md`.

### 3.2 Claude, conversa 1 (revisões do repositório)

Usei uma conversa separada com o Claude para revisar o projeto. Ela analisou
o repositório mais de uma vez, com estimativas de nota e listas de
pendências, identificou problemas e sugeriu melhorias. Também ajudou com o
`Dockerfile`, o `run.sh` e a revisão do pipeline. Os pedidos de cada sessão
estão no registro da conversa, em `docs/ia/claude-revisoes.md`.

### 3.3 Claude, conversa 2 (07/12 e 09/12/2026)

Em quase todas as interações, o que enviei foi a saída do terminal colada na
conversa, seguida de mensagens curtas como "foi e agora", "bora" ou "me ajude
a fazer esses três ajustes no planejamento corretamente". Cada entrada abaixo
traz a mensagem literal ou, quando a mensagem foi só a saída de um comando, a
descrição do que foi colado.

Nesta conversa, o Claude gerou a primeira versão de boa parte do código e dos
documentos. Eu conduzi o trabalho: executei cada etapa, testei, identifiquei
os problemas que apareceram no caminho, conferi os resultados e integrei cada
parte ao projeto, decidindo o que entrava em cada commit.

| # | Pedido | O que a IA produziu ou orientou | O que foi aproveitado | O que foi alterado ou descartado | Como foi validado |
|---|---|---|---|---|---|
| 1 | Saída do comando que criou o `pytest.ini` | Orientação: apontou que `Set-Content -Encoding UTF8` grava BOM no Windows PowerShell 5.1 e deu um comando para gravar sem BOM | O comando, usado para regravar o arquivo | Nada | `Format-Hex` mostrando `5B` no início; `pytest` no container |
| 2 | "foi e agora", com a saída do `git status` | Orientação: ordem dos commits por grupo; conteúdo do `.dockerignore` e do `.gitattributes` forçando LF | Os dois arquivos e a sequência de commits | Nada | `git status`; `docker build` com contexto menor |
| 3 | Conteúdo do `api.py` colado; depois, "reenvie o código já corrigido pois não estou encontrando" | Gerou `tests/test_api.py` (36 testes), que revelou respostas 501 em HTML para `HEAD` e `OPTIONS`; indicou a correção e, a meu pedido, enviou o `api.py` corrigido completo | Os testes e o `api.py` corrigido, sem modificações | Nada | Testes falhando antes (2 falhas) e passando depois |
| 4 | Conteúdo do `pipeline.py` e do `main.py` colado | Gerou as versões corrigidas: `sort_keys=True` no resumo e `main.py` com acentos corrigidos e sem import duplicado; deu um script para remover o BOM dos demais arquivos | Os dois arquivos e o script, como enviados | Nada | Pipeline rodado na amostra, com as chaves conferidas em ordem |
| 5 | "bora" e, depois, "me ajude a fazer esses três ajustes no planejamento corretamente" | Escreveu o `planejamento.md` e o desenho de arquitetura (`arquitetura.dot` e `.png`); depois ajustou o cronograma com as datas reais dos commits e o prazo de 09/12 | O documento e o desenho | Nada | Leitura do documento e conferência com o `DECISOES.md` |
| 6 | "foi e agora" e o código do `gerar_dados.py` colado | Gerou o job `aws-lab/job/etl_mercadofacil.py`, `tests/test_job_etl.py` e `aws-lab/REGRAS_SILVER.md`; depois acrescentou um `repartition` para evitar arquivos pequenos | Os três arquivos e o ajuste, sem modificações | Nada | 6 testes do job; execução local com 20.000 eventos (silver 20.000, quarentena 0) |
| 7 | Saída do `terraform -version` | Gerou os arquivos de `aws-lab/infra/` (bucket via CloudFormation, Glue Job, crawler e catálogo) | Os arquivos, sem modificações | Nada | `terraform init`, `fmt -check` e `validate` |
| 8 | "bora" | Gerou `scripts/gerar_graficos.py`, `docs/visualizacao.md`, `docs/modelo-dimensional.md` e `.sql` | O script e os documentos | Nada | Gráficos gerados por mim, a partir dos resultados do projeto; números conferidos |
| 9 | "bora" e a saída do script de avaliação | Gerou `scripts/avaliar_analise.py` e escreveu `docs/analise.md` | O script e o documento; os números vêm da execução no meu container | Nada | Script rodado na amostra e em 20.000 eventos |
| 10 | Conteúdo do `api.md`, do `dw.py` e do `Dockerfile` colado; depois, "onde cada um tem que ficar" | Gerou o `dw.py` com `ROW_NUMBER()` em Spark SQL, o `pipeline.py` passando a sessão, o `api.md` com exemplos e o `DECISOES.md` com ambiente, nuvem, DW e viz | Os quatro arquivos, como enviados | Nada | `Compare-Object` mostrando a saída do `dw` idêntica à anterior; 44 testes |
| 11 | Uma revisão do repositório colada na conversa | Escreveu o `aws-lab/nuvem.md` (reprodução, preços com fonte e data, IAM) e gerou os scripts de `aws-lab/scripts/` | O documento e os scripts | Nada | 44 testes; `terraform validate` |
| 12 | Conteúdo da versão anterior deste arquivo colado | Primeiro rascunho deste `USO_DE_IA.md`, com as entradas desta conversa | A estrutura e o registro das entradas | Os campos sobre o ChatGPT, a conversa 1, o trabalho antes de 07/12 e a reflexão foram escritos por mim | Comparado com o `git log` |

Sessão no AWS Learner Lab e fechamento (07/12/2026, das 11h36 às 14h18):

| # | Pedido | O que a IA produziu ou orientou | O que foi aproveitado | O que foi alterado ou descartado | Como foi validado |
|---|---|---|---|---|---|
| 13 | "bora? vou terminar hoje mesmo" | Orientação: roteiro passo a passo da sessão (credenciais, `plan`, `apply`, upload, job, crawler, Athena e `destroy`) | O roteiro, seguido na ordem | Nada | Cada passo executado por mim, no meu terminal e no console da AWS |
| 14 | Erro do `plan` (`<` e `>` no nome do bucket) | Orientação: explicou o erro de validação | A explicação, usada para corrigir o `terraform.tfvars` | Nada | `plan` sem erros (7 recursos) |
| 15 | Erro "comum.ps1 não é reconhecido" | Gerou o conteúdo do `comum.ps1`, que não tinha sido salvo | O arquivo | Nada | Upload executado |
| 16 | Tabela do Glue com `FAILED` e `SystemExit: 0` | Diagnóstico (o Glue trata `SystemExit` 0 como falha) e correção no job | A correção | Nada | Nova execução em `SUCCEEDED` |
| 17 | "verifique os meus prints, acho que está em downloads"; "nao quero tirar com a data vai ser assim mesmo, depois você mascara tudo o que precisa"; "no print 05 quero que você mascare também minha barra de ferramentas deixando somente o horário a mostra" | Conferiu cada print, pediu para refazer o 03, o 04 e o 05, e aplicou as máscaras: número da conta nos prints 01 e 05 e barra de tarefas no 05 | As conferências e as máscaras | Decidi não refazer o print 05 com a data completa; refiz o 03 e o 04 | Prints revisados um a um |
| 18 | Resultados do job, do crawler e do Athena colados | Atualizou o `aws-lab/nuvem.md`, o `docs/analise.md` e o `docs/DECISOES.md` com os números medidos e corrigiu o `04_destroy.ps1` | Os documentos atualizados e o script corrigido; os números vêm da minha execução | Nada | Números conferidos entre si (a receita da gold é igual à das consultas de comparação) |
| 19 | Uma revisão do repositório colada na conversa | Escreveu o rascunho da seção 8 do `planejamento.md`, atualizou o cronograma e revisou o desenho de arquitetura | O rascunho, o cronograma e o desenho | Nada | Leitura da seção 8 e do cronograma |
| 20 | Saídas do `docker build` e do pipeline sem rede; "o etl_mercadofacil.py está amarelo com o m" | Orientação: explicou a falha passageira do build, os avisos do log4j e o arquivo sem commit; sugeriu ignorar a pasta do Terraform no `.dockerignore` | As explicações e o ajuste no `.dockerignore` | Nada | Imagem construída do zero; 44 testes e pipeline com código 0, sem rede |

Fechamento (09/12/2026):

| # | Pedido | O que a IA produziu ou orientou | O que foi aproveitado | O que foi alterado ou descartado | Como foi validado |
|---|---|---|---|---|---|
| 21 | "chat, o que falta para eu finalizar essa avaliação?"; respostas sobre o meu uso de IA; pedido de revisão deste relatório | Lista das pendências; encaixe das minhas respostas no relatório; revisão da redação, preservando a estrutura e os fatos | A organização e a revisão do texto | O conteúdo das seções sobre o ChatGPT, a conversa 1, o trabalho antes de 07/12, o que sei explicar e a reflexão é meu; preenchi o modelo e as datas da tabela 1 | Conferência com o `git log` e com os registros em `docs/ia/` |

## 4. Responsabilidade e verificação

**O que foi produzido com auxílio da IA**

- **Antes de 07/12, com o ChatGPT:** revisões, modificações e adaptações nos
  11 estágios, que partiram do material das aulas, além de correções de erros
  e da adequação aos requisitos da prova.
- **Em 07/12, com o Claude (conversa 2):** a primeira versão de grande parte
  do código da Parte B (job, Terraform e scripts da AWS), dos testes da API e
  do job, do `dw.py` atual, das correções do `api.py`, do `pipeline.py` e do
  `main.py` e de vários documentos da Parte C (planejamento, visualização,
  modelo dimensional, análise, `nuvem.md` e partes do `DECISOES.md` e do
  `api.md`). Esses arquivos entraram no projeto depois de executados e
  testados por mim, em geral sem alterações no conteúdo.
- **Com o Claude (conversa 1):** revisões do repositório, identificação de
  pendências e sugestões de melhorias.

**O que eu conduzi, executei e validei**

- Conduzi o projeto do início ao fim: decidi a ordem das etapas, o que entrava
  em cada commit e quando cada parte estava pronta.
- Executei todos os comandos no meu computador, no container e na AWS, e
  levei para a conversa os erros e resultados reais de cada etapa.
- Identifiquei problemas no caminho, como o `comum.ps1` que não tinha sido
  salvo, o `etl_mercadofacil.py` com alteração sem commit e a necessidade de
  conferir a estrutura do repositório antes da entrega.
- Fiz a sessão completa no Learner Lab, do `apply` ao `destroy`, e tomei as
  decisões sobre as evidências.

As validações foram:

- a suíte `pytest` no container (44 testes passando), inclusive na imagem
  construída do zero e sem rede;
- a execução real na AWS: Glue Job em `SUCCEEDED` com 5 milhões de eventos,
  crawler, consultas no Athena e `terraform destroy`, com as 6 evidências;
- a execução do pipeline na amostra e do job ETL em 20.000 eventos;
- a comparação da saída do `dw` antes e depois da reescrita (idênticas);
- `terraform fmt -check`, `terraform validate` e `terraform plan`.

Não usei as respostas da IA sem verificação. Executei os comandos, observei
os erros e os resultados e fiz verificações no ambiente Docker. Um exemplo foi
a validação da interface dos estágios, em que identifiquei problemas de
execução do `run.sh` (BOM, CRLF e diretório de trabalho) que precisaram ser
corrigidos.

**O que consigo explicar e o que preciso estudar.** Consigo demonstrar, pela
execução prática: a organização do projeto e a estrutura dos estágios; a
execução com Docker; os argumentos de entrada e saída, sua validação e o
tratamento de erros; a execução de comandos pelo PowerShell; a verificação dos
CSV e dos resultados; e o funcionamento básico da API e a consulta dos
resultados. Ainda preciso aprofundar meus conhecimentos para explicar com
segurança toda a implementação interna dos 11 estágios, especialmente os
algoritmos, as decisões técnicas e o funcionamento de cada etapa do pipeline. É importante diferenciar o que
consegui executar e validar do que realmente consigo explicar e reproduzir
sem auxílio.

## 5. Reflexão final

A inteligência artificial acelerou significativamente o desenvolvimento,
principalmente na implementação de código, na identificação de erros, na
configuração do ambiente e na validação das funcionalidades.

Entretanto, reconheço que em alguns momentos utilizei soluções geradas pela IA
sem compreender completamente todos os detalhes da implementação. Isso
representa uma limitação no meu aprendizado e algo que preciso corrigir.

Se realizasse a prova novamente, utilizaria a IA de maneira mais controlada,
priorizando explicações, orientações e a revisão das minhas próprias
implementações, em vez de depender de soluções prontas.

O principal aprendizado foi perceber que conseguir executar um projeto não
significa necessariamente dominar seu funcionamento. Preciso conseguir
explicar as decisões, compreender o código e reproduzir as soluções de maneira
independente.