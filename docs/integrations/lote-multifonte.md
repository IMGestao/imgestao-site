# Fase 4 | Coleta multifonte em lote

O manifesto `hub/connectors/pilot.json` reúne jobs de coleta. Cada job habilitado identifica o adaptador, a entrada no catálogo de fontes, os parâmetros específicos e o máximo de chamadas. Acrescentar um adaptador de linha de comando que respeite o contrato e registrá-lo no manifesto dispensa editar o executor. O manifesto é configuração confiável mantida no repositório.

| Parte do contrato | Comportamento |
|---|---|
| Entrada comum | O conector aceita --source, --database e --max-calls. Opções extras como a janela histórica são declaradas pelo job. O ID do job determina o arquivo SQLite privado. A ordem do manifesto define a precedência quando o orçamento é pequeno. |
| Resultado | Um único objeto JSON em stdout contém source, status e calls. complete retorna código 0. partial e failed retornam 2. O relatório do lote preserva os campos específicos e informa deferred para jobs sem orçamento. |
| Transporte | Cada conector controla timeout, tentativas e intervalos. O lote conta retentativas dentro do orçamento da invocação. Se faltar um resumo válido, reserva o teto daquela chamada e marca a contagem individual como desconhecida. O total calls inclui somente chamadas confirmadas. |
| Persistência e retomada | Uma base por job. Crossref retoma o cursor da janela ou reutiliza uma janela concluída. RSS registra uma nova observação a cada invocação. Para uma nova janela Crossref, usar novo ID de job. |
| Credenciais | Os dois pilotos operam com endpoints públicos. Para futuras fontes autenticadas, ler segredos do ambiente do processo autorizado. Manter credenciais fora do manifesto e dos relatórios. |
| Isolamento | Falha de uma coleta mantém seu estado transacional e permite a execução da seguinte com o saldo disponível. O lote retorna 2 enquanto houver fonte incompleta. O consumidor verifica o estado individual. |

Executar a partir da raiz em diretório privado persistente fora do site. Salvar a saída JSON por invocação junto ao estado operacional. O orçamento é por invocação sequencial. Agendamento e controle de concorrência entre invocações pertencem à Fase 10.

```sh
python -B hub/connectors/batch.py --state-dir "$DIRETORIO_BRONZE" --max-calls 4
python -B -m unittest discover -s hub/connectors -v
```

O catálogo `hub/catalog/institutions.json` preserva as 12 instituições prioritárias e IDs internos próprios. Em 06/12/2026 foram resolvidos 11 pares ROR/OpenAlex; a FIA permanece sem identificador confirmado. Todas as instituições seguem desabilitadas. O conector `openalex.py` usa a linhagem institucional e janela de publicação; seu job permanece desabilitado até configurar uma chave autorizada e aprovar o recorte. O piloto Crossref filtra periódicos por ISSN e o RSS usa termo e edição. Nenhum desses critérios isoladamente comprova afiliação individual.

## Validação de 04/12/2026

| Execução | Crossref PUB-003, 29/11 a 05/12/2025 | Google News, governança, edição BR | Chamadas reais / teto |
|---|---|---|---|
| 1 | Uma página concluída, dois registros no SQLite | 100 notícias novas | 2 / 4 |
| 2 com mesmo estado | Janela completa reaproveitada, zero chamadas | 100 repetidas, zero novas | 1 / 4 |

O cruzamento dos IDs do RSS entre as duas execuções retornou 100 correspondências. Os 13 testes de regressão e contrato passaram, incluindo falha isolada da primeira fonte, reserva conservadora do orçamento quando falta relatório, desativação de job e bloqueio da sobrescrita do limite de chamadas. As falhas foram induzidas em testes controlados. O piloto cobre um periódico e uma consulta jornalística. Deduplicação entre provedores e recuperação a partir de backup remoto ainda exigem validação nas fases correspondentes.
