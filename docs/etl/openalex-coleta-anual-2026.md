# Coleta anual OpenAlex — 07/12/2026

## Resultado verificado

A execução manual do workflow **Coleta controlada OpenAlex**, run 32, concluiu com sucesso em 7 de dezembro de 2026 na branch `feature/observatorio-im-beta-01`. A janela configurada foi de 07/12/2025 a 07/12/2026. Os 11 lotes institucionais terminaram com estado `complete`.

| Instituição | Obras retornadas |
|---|---:|
| Fundação Getulio Vargas | 1.736 |
| Universidade de São Paulo | 35.511 |
| Insper | 287 |
| Fundação Dom Cabral | 166 |
| Instituto de Pesquisa Econômica Aplicada | 196 |
| Universidade Estadual de Campinas | 12.787 |
| Universidade Federal do Rio de Janeiro | 11.265 |
| Universidade Federal de Minas Gerais | 10.369 |
| Universidade Federal do Rio Grande do Sul | 11.517 |
| Pontifícia Universidade Católica do Rio de Janeiro | 2.708 |
| Instituto de Pesquisas Tecnológicas | 130 |
| **Total de observações institucionais** | **86.672** |

A Silver contém 81.243 obras distintas e 86.672 observações de coleta. A diferença de 5.429 corresponde a observações repetidas de uma obra entre lotes institucionais; não deve ser somada como publicação distinta. As datas das obras na Silver vão de 07/12/2025 a 05/12/2026, dentro da janela pedida.

A verificação da cópia Silver do artefato retornou `PRAGMA integrity_check = ok`, nenhuma violação de chave estrangeira, 11 execuções completas e nenhuma classificação ou indicador analítico gravado.

- [Execução 32 do workflow](https://github.com/IMGestao/imgestao-site/actions/runs/47795501380)
- Commit da execução: `c2ba39c3270cbc86abbb0b2c629fd408fba4dae6`
- Artefato: `openalex-institutions-12-months-47795501380` (retenção até 21/12/2026)

## Decisões e limites

A coleta cobriu 11 instituições habilitadas. A Biblioteca FIA foi excluída do escopo como fonte, sem conector, raspagem ou ingestão. O lote também não incluiu `INST-011`; não se deve interpretar os dados como produção da FIA.

A Silver contém dados bibliográficos consolidados, mas os indicadores temáticos do Observatório ainda não podem ser atualizados com segurança. Existem 4.253 rótulos de tópicos OpenAlex ligados às obras, mas ainda falta um mapeamento revisado para os 19 temas IM. As tabelas de classificações e indicadores estão vazias.

Uma execução exploratória do classificador F06, usando somente os títulos, sugeriu 3.891 obras; esse número não é uma medida de precisão nem foi gravado como classificação. Não havia resumos nem palavras-chave suplementares disponíveis para esse ensaio. As sugestões não foram publicadas nem devem ser apresentadas como resultados validados.

O arquivo SQLite completo tem aproximadamente 423 MB e está em artefato temporário do GitHub Actions. Ele não foi copiado para o repositório público. A retenção temporária não substitui armazenamento durável privado.

## Próximas ações

1. Definir e revisar uma tabela de correspondência entre tópicos OpenAlex e os 19 temas IM, com evidências e possibilidade de múltiplos temas.
2. Revisar uma amostra de registros para avaliar relevância temática antes de calcular indicadores.
3. Formalizar indicadores que distingam obras únicas de observações por instituição e deixem a metodologia visível.
4. Definir armazenamento durável e restrito para Bronze/Silver antes de o artefato expirar.
5. Só então disponibilizar indicadores reais em homologação, mantendo os dados demonstrativos identificados e separados.

Nenhuma publicação em produção foi realizada.
