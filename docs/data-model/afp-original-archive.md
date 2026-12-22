# Arquivo privado do piloto AFP | dezembro de 2025 a novembro de 2026

A edição usa o contrato compartilhado de notícias e a origem afp no bucket privado im-knowledge-market. O manifesto anual é o ponto de entrada para leitura. Só consumir uma edição com o manifesto completo e os hashes conferidos.

- Manifesto: silver/market/news/v1/afp/202512-202611-manifest-v1.json
- Partições: silver/market/news/v1/afp/AAAA-MM/manifest.json e part-NNNNNN.jsonl.gz
- Chave de identidade: origem, domínio registrado no GAL e URL aparada. Publicações em domínios diferentes permanecem independentes. A primeira data no índice dentro da janela anual define o mês. Não há data editorial presumida.
- Conteúdo: metadados de referência, título, veículo, URL, versão de classificação, temas candidatos, estado de validação e identificador. Uma lista de temas vazia indica ausência de correspondência lexical. Nenhum texto integral ou imagem. Referências sensíveis são substituídas por identificadores irreversíveis e isoladas na validação.
- O arquivo é Silver privado. Nenhuma nova exportação para a interface, logs ou artefatos públicos. A classificação lexical não comprova relevância semântica, e a verificação de integridade não testa disponibilidade de páginas de terceiros.
- Origem: [agregados anuais](https://github.com/IMGestao/imgestao-site/actions/runs/50198181705), [referências temáticas](https://github.com/IMGestao/imgestao-site/actions/runs/50684145357), [reconstrução do índice histórico](https://github.com/IMGestao/imgestao-site/actions/runs/51102872364). A primeira comparação usou formatos de mês diferentes e parou antes de gravar partições. A retomada usa o resultado do mesmo job.
- Operação: na PR 70, o workflow market-bigquery-wif.yml reconhece AFP_ARCHIVE_202512_202611_V1 na última linha do controle .github/market-bigquery-wif-check.txt. A reexecução com manifesto presente verifica todos os objetos sem reler a tabela GAL. Na ausência do manifesto, a retomada exige o job de arquivo existente. Escritas são imutáveis e verificadas por leitura. Não trocar o identificador do job para repetir a coleta.

## Evidência de 22/12/2026

[Execução validada](https://github.com/IMGestao/imgestao-site/actions/runs/51103307933) e [testes do Hub](https://github.com/IMGestao/imgestao-site/actions/runs/51103327815). Reutilização do job histórico confirmada. 104.033 linhas originais, 102.649 identidades distintas com título, 499 com correspondência e 102.150 sem correspondência. As 499 referências coincidem por URL, data, canal e temas com a edição de exibição. Nenhuma URL precisou de supressão. Foram conferidos 11.997.625 bytes comprimidos de registros em 12 meses, sem contar manifestos. SHA-256 do manifesto anual: 3428d34b59c49b7602818c2a0184ff803500c0cf59ec77cb21e9f46c6f08df6a.
