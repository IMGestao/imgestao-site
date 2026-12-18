# Piloto controlado OpenAlex no GitHub Actions

A chave `OPENALEX_API_KEY` fica no ambiente `openalex-collection`. O workflow manual `.github/workflows/openalex-collection.yml` disponibiliza o segredo apenas ao passo de coleta, limita a execução à branch `feature/observatorio-im-beta-01` e consulta somente a Fundação Getulio Vargas (`INST-001`). Não roda por agendamento, push ou publicação do site.

## Acionamento

No GitHub, abra **Actions → Coleta controlada OpenAlex → Run workflow** e selecione a branch `feature/observatorio-im-beta-01`. Informe as datas inicial e final inclusivas. A execução aceita páginas de 25, 50 ou 100 registros e limita cada tentativa a 1, 3 ou 5 requisições. Não há período presumido.

O workflow executa os testes existentes do conector e do importador Silver, coleta dados reais em uma base Bronze SQLite e, somente quando o lote termina integralmente, importa os metadados para uma base Silver temporária. O artefato contém os relatórios e bancos SQLite, expira em 14 dias e não altera o site, a branch ou uma base institucional compartilhada.

Uma coleta parcial preserva o checkpoint como artefato e encerra a execução com falha explícita. Como o checkpoint não é reutilizado automaticamente entre execuções, reduza a janela antes de iniciar novamente.

## Segurança e limites

- O valor da chave não é escrito em arquivos, argumentos ou relatórios.
- Apenas o passo que chama o conector recebe `OPENALEX_API_KEY`.
- Um limite baixo restringe o consumo; tentativas de repetição também contam.
- A coleta real só começa após acionamento manual com a janela definida.
- O piloto não classifica publicações nos 19 temas IM nem persiste os dados de modo durável.
