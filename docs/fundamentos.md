# Fundamentos de Big Data — MercadoFacil

## 1. Características de Big Data

O projeto MercadoFacil trabalha com dados de navegação e compras de um marketplace. O cenário apresenta características associadas a Big Data, principalmente volume, variedade e velocidade.

### Volume

A amostra local contém 60 eventos, 10 produtos e 15 avaliações. O arquivo `events.jsonl` da amostra ocupa 7.790 bytes.

Para avaliar um cenário maior, foi gerado um conjunto de teste com 100.000 eventos. Seu arquivo `events.jsonl` ocupou 12.919.815 bytes, aproximadamente 12,32 MiB.

O volume padrão previsto pelo gerador é de 5.000.000 de eventos. Mantendo a média observada no teste de 100.000 registros, o arquivo JSONL teria tamanho estimado de aproximadamente 646 MB (616,06 MiB). Esse valor é uma projeção linear, não uma medição do conjunto completo.

O volume é importante porque o processamento precisa lidar com milhões de registros de eventos, agregações por usuário e categoria e transformação dos dados para análise.

### Variedade

Os dados possuem diferentes estruturas e finalidades:

- `events.jsonl` e `events.parquet`: eventos de visualização, adição ao carrinho e compra.
- `products.json` e `products.parquet`: catálogo de produtos, categorias, marcas e preços.
- `reviews.jsonl`: avaliações textuais e notas dos clientes.
- `titles.txt`: títulos dos produtos.
- `features.parquet`: atributos derivados dos eventos para treinamento de modelo.

Na amostra, foram identificados três tipos de eventos (`view`, `add_to_cart` e `purchase`), três categorias de produtos (`eletronicos`, `livros` e `moda`) e cinco marcas distintas.

Também existem dados estruturados, semiestruturados e textuais. Essa diversidade exige ferramentas capazes de ler diferentes formatos e integrar informações de fontes distintas.

### Velocidade

Os eventos possuem o campo `ts`, que registra o instante do acontecimento em formato Unix timestamp.

Na amostra, os 60 eventos estão distribuídos entre `1704067200` e `1704070740`, um intervalo de 59 minutos, em 1º de janeiro de 2024 (UTC).

A plataforma precisa estar preparada para receber novos eventos continuamente, como visualizações, adições ao carrinho e compras. O processamento por micro-lotes com Spark Structured Streaming permite agrupar eventos recebidos e atualizar resultados.

O intervalo temporal da amostra não representa uma taxa real de ingestão em produção. Para calcular eventos por segundo, seria necessário medir a chegada dos eventos em um ambiente de execução contínua.

## 2. Estratégia de escalabilidade

A estratégia adotada utiliza Apache Spark para distribuir o processamento de grandes conjuntos de dados. O projeto também utiliza Parquet para armazenar dados tabulares em formato colunar, reduzindo leituras desnecessárias em consultas analíticas.

As principais escolhas são:

- **Processamento distribuído:** Spark permite dividir operações entre partições e executores, aumentando a capacidade de processamento conforme os recursos disponíveis.
- **Formato colunar:** Parquet permite ler apenas as colunas necessárias em consultas analíticas e pode reduzir o espaço ocupado em comparação com formatos textuais.
- **Separação por etapas:** o pipeline divide ingestão, transformação, agregação, aprendizado de máquina e disponibilização dos resultados.
- **Processamento incremental:** Structured Streaming permite processar dados recebidos continuamente ou em lotes disponíveis.
- **Escalabilidade em nuvem:** Amazon S3 pode armazenar grandes volumes de dados, enquanto AWS Glue pode executar transformações sem manter servidores próprios permanentemente ativos.

### Trade-offs

O processamento distribuído aumenta a capacidade de escala, mas também traz custos de infraestrutura, comunicação entre nós e gerenciamento de partições.

Parquet melhora a eficiência das consultas analíticas, mas não é tão conveniente quanto JSONL para leitura manual e inspeção de eventos individuais.

O processamento em micro-lotes simplifica a operação e pode atender às necessidades analíticas do marketplace, mas não oferece necessariamente latência de processamento em tempo real.

A escolha deve considerar volume, frequência de ingestão, tempo de resposta esperado e custo operacional.

## 3. Ética, privacidade e proteção de dados

Uma plataforma de comércio eletrônico pode armazenar informações relacionadas ao comportamento de consumidores, como histórico de navegação, compras, identificadores de usuários e avaliações.

Mesmo quando os dados não incluem nome, CPF ou endereço, identificadores e padrões de comportamento podem permitir associação a pessoas. Por isso, devem ser tratados com cuidado.

A principal referência legal brasileira é a **Lei Geral de Proteção de Dados Pessoais (LGPD — Lei nº 13.709/2018)**.

### Riscos identificados

- **Exposição de histórico de compras:** pode revelar hábitos, preferências e aspectos pessoais dos consumidores.
- **Rastreamento excessivo:** o registro de visualizações e interações pode permitir a construção de perfis detalhados.
- **Uso incompatível dos dados:** informações coletadas para melhorar a experiência de compra podem ser reutilizadas para finalidades não informadas.
- **Vieses em modelos:** classificações e recomendações podem apresentar resultados inadequados ou discriminatórios.
- **Reidentificação:** dados aparentemente anônimos podem permitir identificar consumidores quando combinados com outras fontes.

### Medidas de proteção

- Coletar somente os dados necessários para as finalidades informadas.
- Definir e documentar uma base legal adequada para cada tratamento.
- Utilizar identificadores pseudonimizados nos conjuntos destinados à análise.
- Restringir o acesso aos dados por função e necessidade.
- Proteger dados em trânsito e em repouso.
- Definir prazos de retenção e procedimentos de descarte.
- Registrar acessos e operações relevantes.
- Evitar expor dados pessoais em logs, relatórios e evidências acadêmicas.
- Avaliar os resultados dos modelos para identificar possíveis vieses.

A pseudonimização reduz riscos, mas não transforma automaticamente dados pessoais em dados anônimos. O tratamento deve continuar observando a LGPD.

## 4. Cálculo de armazenamento HDFS

Para estimar o armazenamento distribuído, considera-se o arquivo `events.jsonl` projetado para 5.000.000 de eventos.

O teste com 100.000 eventos produziu um arquivo de 12.919.815 bytes. A estimativa para 5.000.000 de eventos é:

\[
12.919.815 \times \frac{5.000.000}{100.000}
=645.990.750\text{ bytes}
\]

Convertendo para MiB:

\[
\frac{645.990.750}{1.048.576}
\approx 616,06\text{ MiB}
\]

O HDFS utiliza blocos de 128 MiB. A quantidade de blocos é calculada por:

\[
N=\left\lceil\frac{616,06}{128}\right\rceil
=\lceil4,81\rceil=5\text{ blocos}
\]

Considerando fator de replicação igual a 3:

\[
5\times3=15\text{ cópias de blocos}
\]

A capacidade física alocada em blocos completos é:

\[
15\times128=1.920\text{ MiB}
\]

Portanto, seriam necessários 5 blocos lógicos e 15 cópias físicas, correspondendo a aproximadamente 1,875 GiB de capacidade alocada.

O fator de replicação 3 mantém três cópias de cada bloco em diferentes nós do cluster, aumentando a tolerância a falhas. Se um nó deixar de funcionar, outras cópias podem continuar disponíveis.

**Observação:** o cálculo considera a capacidade alocada em blocos completos. O espaço efetivamente ocupado pelos dados, sem considerar o preenchimento do último bloco, é menor. A estimativa também não inclui os demais arquivos do projeto nem eventuais diferenças de compressão.

## 5. Conclusão

O MercadoFacil apresenta um cenário de dados com diferentes formatos, eventos gerados continuamente e crescimento potencial para milhões de registros. A combinação de Spark, Parquet e armazenamento em nuvem oferece uma arquitetura adequada para processar e analisar esse volume.

A escalabilidade deve ser acompanhada de controle de custos, segurança, governança e proteção dos dados dos consumidores. O uso de tecnologias distribuídas, por si só, não garante qualidade ou privacidade: essas características dependem também das decisões de arquitetura e das regras de tratamento dos dados.   