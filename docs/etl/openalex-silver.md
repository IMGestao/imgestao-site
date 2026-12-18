# Importação OpenAlex para Silver

O conector da Fase 4 grava a resposta original em uma base Bronze. Este importador valida o checkpoint, os hashes, a identidade dos trabalhos, a janela, a instituição e a ordem recebida antes de gravar na Silver v1. Ele usa apenas Python e SQLite e não consulta a API OpenAlex.

## Uso

Inicialize a Silver pelo fluxo já utilizado no piloto multifonte da Fase 5. Depois, importe uma base Bronze completa:

```sh
python -B hub/etl/openalex_silver.py \
  --openalex-bronze "$BRONZE/openalex-fgv.sqlite" \
  --silver "$SILVER"
```

O catálogo padrão é `hub/catalog/institutions.json`; pode ser substituído por `--catalog`. O registro da instituição na assinatura Bronze deve corresponder ao ID OpenAlex do catálogo. O modo de coleta pode estar desativado no catálogo: esse controle impede novas chamadas, mas não invalida um lote já concluído. O comando é idempotente e pode ser repetido com a mesma Bronze.

## Regras de integração

- A leitura da Bronze é somente leitura. Apenas checkpoints completos são aceitos.
- O número de linhas deve coincidir com o total declarado; cada SHA-256 e cada ID/DOI do payload são conferidos.
- A consulta registrada deve corresponder à instituição, ao intervalo e à ordenação decrescente por data. Publicações fora da janela ou Bronze fora de ordem são recusadas.
- DOI é normalizado em minúsculas. A correspondência prioriza DOI e também verifica o ID OpenAlex. Se cada identificador apontar para uma publicação Silver diferente, a transação é interrompida para revisão humana.
- Ao encontrar uma publicação de outra fonte, o importador preserva título, data, autoria e demais valores já existentes; OpenAlex apenas completa campos ausentes. Os autores existentes não são substituídos.
- Autores, afiliações, países, tópicos OpenAlex e palavras-chave são associados sem alterar as classificações IM. A taxonomia de três eixos e 19 temas permanece independente.
- A tabela `observations` registra uma observação por trabalho e execução, contendo o SHA-256 do payload e o localizador da Bronze. Reprocessar a mesma execução não duplica observações.
- Execuções completas com zero trabalhos são registradas, sem criar publicações.

## Verificação local

Todos os fixtures são sintéticos e identificados no teste. Eles não representam publicações reais nem substituem uma coleta da API.

```sh
PYTHONPATH=hub/connectors python -B hub/etl/test_openalex_silver.py -v
PYTHONPATH=hub/connectors python -B -m unittest discover -s hub/connectors -p 'test_*.py' -v
```

Os testes exercitam união por DOI, preservação de metadados Crossref, obras sem DOI, proveniência, reprocessamento idempotente, falha de hash, conflito de identidade, checkpoint incompleto e ordenação temporal.

## Limites desta entrega

Esta implementação valida a passagem Bronze–Silver em dados sintéticos. A coleta real continua dependente de credencial OpenAlex configurada como segredo no ambiente de execução e de uma janela de dados Bronze completa. A classificação dos 19 temas, a reconciliação manual de conflitos e a persistência durável da Bronze são etapas separadas.
