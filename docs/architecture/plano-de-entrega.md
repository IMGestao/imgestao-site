# Entrega do Observatório IM

| Entrega | Abrangência | Critério de aceite |
|---|---|---|
| 1. Consultar o piloto | F6, F8 e F9 em um primeiro recorte. Abrir o Observatório, escolher um eixo ou tema e consultar os volumes por fonte. | Edição com fontes, período e identificação das sugestões automáticas. Os 19 temas funcionam em notebook e celular. |
| 2. Confirmar os temas e ampliar as fontes | F6 e F7. Uma revisão das 19 publicações compara as duas versões. Depois, integrar OpenAlex na janela Crossref e conferir as identidades institucionais. | Uma decisão documentada sobre o vocabulário. Uma publicação encontrada em duas fontes preserva suas origens e é contada uma vez no total consolidado. |
| 3. Operar e liberar | F8 a F11. Atualizar a edição em nuvem, compartilhar a mesma base com IM Search e testar recuperação e publicação em homologação. | Um ciclo de atualização e restauração demonstrado, filtros e referências validados, aprovação humana antes de produção. |

A planilha de 48 casos pode servir para investigação posterior. Para decidir entre os dois vocabulários, a revisão prioritária usa os 19 casos pareados. A primeira entrega usa v1 como linha de base. Publicações sugeridas ainda não constituem um indicador de relevância validado. Volumes de fontes com janelas diferentes são exibidos separadamente. O plano detalhado anterior continua como histórico dos requisitos.

## Conferir a primeira entrega

No Preview do PR 21, abrir /observatorio/?dados=piloto. A edição contém as contagens agregadas da Silver da F05 e das sugestões da classificação im-f06-v1. Alternar “Dados do piloto” e “Demonstração” permite comparar a edição real com a interface demonstrativa. Comparar temas ordena o piloto pelo total de registros associados ao tema.

O exportador abaixo gera o JSON consumido pela página. Regenerar e conferir a edição antes de substituir o arquivo. Nesta versão o JSON acompanha o build. A atualização independente da aplicação integra a terceira entrega.

```sh
python hub/distribution/edition.py "$SILVER" "$EDICAO_V1/candidatos.jsonl" > /tmp/observatorio-piloto.json
diff -u src/features/observatorio/pilot.json /tmp/observatorio-piloto.json
```
