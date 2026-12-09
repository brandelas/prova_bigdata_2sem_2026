# Registro resumido de assistência por IA

Registro factual, sem credenciais, tokens ou outros valores secretos. As
conversas completas estão nos arquivos desta pasta; o relatório detalhado está
em `docs/USO_DE_IA.md`.

| Data (fuso -03:00) | Ferramenta | Solicitação | Assistência prestada |
|---|---|---|---|
| 03/12/2026 | Claude Opus 5.5 (conversa de revisões) | Revisar o repositório | Análise do repositório, estimativa de nota e lista de pendências |
| 06/12/2026 | ChatGPT (GPT-6) | Desenvolver e corrigir os estágios a partir do material das aulas | Dúvidas sobre Docker, Java 17 e PySpark; interpretação de erros; revisão do `wordcount` (map, shuffle e reduce); uso do `SparkContext`; gravação do CSV com `\n`; sugestão do `pytest.ini`; revisão do `DECISOES.md` |
| 06/12/2026 | Claude Opus 5.5 (conversa de revisões) | Revisar o ambiente e a execução | Ajuda com o `Dockerfile`, o `run.sh` e a revisão do pipeline |
| 07/12/2026, 00h05 às 02h10 | Claude Opus 5.5 (conversa de implementação) | Corrigir o ambiente e organizar o Git | Remoção de BOM, `.gitattributes` com LF, `.dockerignore` e ordem dos commits por grupo |
| 07/12/2026, 00h05 às 02h10 | Claude Opus 5.5 (conversa de implementação) | Corrigir e testar o código | Testes da API e correção de `HEAD`/`OPTIONS`; chaves ordenadas no pipeline; acentos do `main.py`; `dw` com `ROW_NUMBER()` em Spark SQL |
| 07/12/2026, 00h05 às 02h10 | Claude Opus 5.5 (conversa de implementação) | Preparar a parte de nuvem sem AWS | Geração do job ETL (silver, quarentena e gold), dos testes do job, do `REGRAS_SILVER.md`, do Terraform e dos scripts da AWS |
| 07/12/2026, 00h05 às 02h10 | Claude Opus 5.5 (conversa de implementação) | Escrever a documentação | Planejamento e desenho de arquitetura, visualização e gráficos, modelo dimensional, análise, `api.md`, `DECISOES.md`, `nuvem.md` e rascunho do `USO_DE_IA.md` |
| 07/12/2026, 11h36 às 13h31 | Claude Opus 5.5 (conversa de implementação) | Executar a sessão no Learner Lab | Roteiro da sessão; diagnóstico de erros (nome do bucket, `comum.ps1` ausente, `SystemExit 0` no Glue); conferência dos prints e máscara do número da conta. Execução feita pelo aluno: `apply`, upload de 657 MiB, Glue Job em `SUCCEEDED` com 5 milhões de eventos, crawler, Athena e `terraform destroy` concluído |
| 07/12/2026, 13h31 às 14h18 | Claude Opus 5.5 (conversa de implementação) | Registrar resultados e validar a entrega | Atualização do `nuvem.md`, da `analise.md` e do `DECISOES.md` com os números medidos; revisão do planejamento e do desenho; orientação na validação da imagem construída do zero e sem rede (44 testes e pipeline com código 0) |

As alterações feitas por IA devem ser revisadas e compreendidas pelo aluno.
Este registro não deve ser editado para ocultar a participação da ferramenta.
