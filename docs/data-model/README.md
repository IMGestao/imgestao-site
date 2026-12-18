# Modelo de dados do IM Knowledge Hub | versão 1

Fase 3, 4 de dezembro de 2026. Implementação de referência em SQLite para validação técnica. A unidade de análise é a publicação. A unidade de coleta é a observação de um registro externo em uma execução. Uma publicação encontrada por duas fontes continua sendo uma publicação para os indicadores de volume.

[Arquitetura de referência](../architecture/arquitetura-alvo-im.md) · [Migração e projeção SQL](001-initial.sql) · [Carga da taxonomia](taxonomy-v1.sql) · [JSON Schema de distribuição](publication-v1.schema.json) · [Validador](validate.py)

## Modelo conceitual e cardinalidades

```mermaid
erDiagram
  COLLECTION_SOURCES ||--o{ COLLECTION_RUNS : origina
  COLLECTION_RUNS ||--o{ OBSERVATIONS : captura
  PUBLICATIONS ||--o{ OBSERVATIONS : identifica
  SOURCES o|--o{ PUBLICATIONS : veicula
  PUBLISHERS o|--o{ PUBLICATIONS : edita
  PUBLICATIONS ||--o{ PUBLICATION_AUTHORS : credita
  AUTHORS ||--o{ PUBLICATION_AUTHORS : assina
  PUBLICATIONS ||--o{ PUBLICATION_INSTITUTIONS : associa
  INSTITUTIONS ||--o{ PUBLICATION_INSTITUTIONS : participa
  PUBLICATIONS ||--o{ PUBLICATION_COUNTRIES : associa
  COUNTRIES ||--o{ PUBLICATION_COUNTRIES : contextualiza
  PUBLICATIONS ||--o{ PUBLICATION_TERMS : descreve
  TERMS ||--o{ PUBLICATION_TERMS : indexa
  IM_AXES ||--|{ IM_TOPICS : organiza
  IM_TOPICS ||--o{ CLASSIFICATIONS : classifica
  PUBLICATIONS ||--o{ CLASSIFICATIONS : recebe
  PUBLICATIONS ||--o{ PUBLICATION_RELATIONSHIPS : origem
  PUBLICATIONS ||--o{ PUBLICATION_RELATIONSHIPS : destino
  ANALYTICAL_INDICATORS ||--o{ INDICATOR_INPUTS : fundamenta
  PUBLICATIONS ||--o{ INDICATOR_INPUTS : sustenta
```

## Dicionário lógico e contrato de leitura

O schema JSON exige todas as chaves. Campo escalar desconhecido usa null. Lista vazia expressa ausência de associação resolvida nesta edição. Os escalares textuais obrigatórios, relações, índices, restrições e chaves compostas estão declarados na migração. Uma consulta de leitura representa uma publicação por linha.

| Campo de distribuição | Origem física e semântica |
|---|---|
| schema_version, publication_id | Versão inteira do documento e chave textual permanente da publicação. Atribuir ID uma vez. Preservar o ID quando um DOI for descoberto depois. |
| doi, openalex_id | Identificadores externos opcionais e únicos por publicação. DOI armazenado em minúsculas sem prefixo de URL. Correspondência ambígua exige revisão antes da fusão. |
| title, publication_type, language | Título obrigatório. Tipo e idioma opcionais. O adaptador deve preservar forma bruta na origem e normalizar idioma para código BCP 47 quando reconhecido. |
| publication_date | Texto ISO no grau de precisão disponível: ano, ano-mês ou data completa. Dia fictício distorce a série diária. |
| authors, institutions, countries | Autores em ordem de autoria e instituições resolvidas como objetos id/name. Países como códigos ISO alfa-2 associados à publicação. Nome isolado não prova identidade, afiliação individual nem país. Autores homônimos podem possuir IDs distintos. |
| source, publisher | Veículo e editora da edição normalizada, cada um com id/name ou null. ISSNs e grafias originais podem ser recuperados na observação. |
| topics, keywords | Termos externos ou palavras-chave com ID, vocabulário e tipo na base. A projeção retorna id/name. IDs devem distinguir termos homônimos de vocabulários diferentes. |
| cited_by_count, open_access, canonical_url | Inteiro não negativo, booleano e URL HTTP(S), respectivamente. Origem pode desconhecer qualquer valor. Mudanças de contagem não implicam descoberta de publicação nova. |
| collection_source, collected_at, updated_at | Lista distinta dos provedores que recuperaram a publicação, primeiro instante observado e instante da última mudança da linha canônica. Em ingestão, serializar todos os instantes em UTC no mesmo formato com microssegundos e Z, para ordenação textual correta. |
| im_axis, im_topics, classification_score | Listas de IDs dos eixos e temas aceitos. Score é o máximo dos escores conhecidos dessas decisões, ou null. É uma síntese descritiva, sem interpretação probabilística. Cada decisão individual mantém evidência e versão. |

**Identidade e integridade.** Usar chaves estáveis independentes do título. Reutilizar o ID por DOI normalizado ou OpenAlex ID comprovado. Conflitos entre identificadores ficam em revisão. Se duas fontes discordarem de um atributo, preservar ambas as observações, registrar a regra de precedência na versão do processamento e manter o valor anterior até resolver empates. O modelo prevê um objeto canônico por obra e veículo principal. Versões editoriais identificáveis podem ser publicações distintas ligadas por predicado.

**Proveniência.** Chave de observação composta por execução e ID externo. O par hash SHA-256 e localizador identifica a coleção e o registro de entrada. Um ponteiro JSON como /17 refere-se à posição no arquivo cujos bytes foram identificados pelo hash. Um reprocessamento gera uma nova execução identificada e preserva a anterior. Resultados de classificação guardam tema, publicação, versões da regra e da taxonomia, instante, estado, evidência e score opcional. A decisão mais recente por tema prevalece. Uma revisão pendente ou rejeitada retira o tema da projeção aceita. O processo escritor deve garantir instantes distintos para decisões sucessivas sobre o mesmo tema.

**Taxonomia.** A carga inicial preserva os 19 IDs TOP do piloto e as associações originais em três eixos. AX-01 a AX-03 são chaves técnicas introduzidas nesta especificação. Rótulos e IDs de versões publicadas são imutáveis nesta revisão. Alterações futuras exigem migração versionada, registro de equivalências e nova edição do contrato quando incompatíveis.

**Indicadores e relações.** Cada indicador armazena métrica, versão da definição, período, filtros JSON, valor e edição. A chave composta em indicator_inputs impede contar a mesma publicação duas vezes como evidência do mesmo indicador. A fórmula e os denominadores são matéria da F08. publication_relationships distingue sujeito, predicado, objeto e execução de origem. Aceita relações entre obras já identificadas. Referências ainda não resolvidas permanecem na origem.

## Aplicação, atualização e retenção

1. Preparar banco novo, aplicar 001-initial.sql e taxonomy-v1.sql em ordem. Ativar PRAGMA foreign_keys=ON em toda conexão, inclusive no futuro escritor. A migração define user_version=1. Migrações posteriores devem verificar a versão anterior, produzir backup e executar em transação. Uma reaplicação acidental do DDL falha antes de sobrescrever tabelas.
2. Inserir ou atualizar linha canônica, vínculos e observação na mesma transação. A combinação run_id/external_id impede repetir o mesmo registro na mesma execução. A camada ETL da F05 deverá implementar a política de repetição e atualização. Nenhum consumidor escreve na base.
3. Distribuir somente documentos aprovados para exposição em cada edição. publication_export_v1 é a representação técnica de todos os registros com proveniência, inclusive candidatos inelegíveis. A política editorial, as licenças e o filtro de elegibilidade são responsabilidade do exportador. Evitar incluir resumos e afiliações brutas na camada pública.
4. Preservar manifestos, checksums, taxonomias e evidências enquanto uma edição depender deles. Restringir acesso aos insumos originais e aplicar o prazo permitido por fonte. Registrar retiradas, campos afetados e edição substituta. O prazo final e o destino privado dependem da política de custódia D03. Testar a restauração antes de expirar a última cópia válida.

## Consulta das aplicações

Observatório e IM Search compartilham o mesmo documento. Os filtros usam IDs estáveis. O consumidor pode exibir precisão mensal diretamente como mês/ano. Para listas paginadas, aplicar ordem estável descendente pela data, seguida de ID ascendente. Datas desconhecidas ficam ao final. Entre precisões diferentes, a ordenação é convencional e não estabelece dia ou hora de publicação.

```sql
SELECT document
FROM publication_export_v1
ORDER BY publication_date DESC, publication_id ASC;
```

O manifesto de edição, paginação HTTP, política de cache e promoção serão implementados nas fases de distribuição. A versão 1 do contrato descreve um documento de publicação. Um leitor deve selecionar a versão de schema antes de interpretar a edição.

## Evidências de validação

Executar com Python 3, SQLite com funções JSON e de janela, e pacote de teste jsonschema com suporte a formatos. A aplicação React não ganha dependências. O arquivo privado de entrada é identificado por SHA-256 no validador. Executar o teste com a variável BASE_CROSSREF apontando para a exportação identificada no inventário.

```sh
python docs/data-model/validate.py "$BASE_CROSSREF"
```

| Verificação executada | Resultado |
|---|---|
| Aplicação da migração e carga da taxonomia em SQLite 3.53.1 | Versão 1. Três eixos com 6, 6 e 7 temas. |
| Leitura do snapshot Crossref e validação da projeção com JSON Schema Draft 2020-12 | 1.923 linhas com DOI distinto e 1.923 documentos válidos. Foram projetados título, data, tipo, veículo, URL, DOI e proveniência. Campos sem mapeamento no ensaio ficam desconhecidos. |
| Reconciliação documental | 1.790 registros elegíveis e 58 com limite temporal incerto. Mantidas 1.095 datas mensais e 828 datas diárias. |
| Ensaios relacionais em transação revertida | Um registro recebeu duas origens, instituições, autorias e dois temas de eixos distintos. A revisão rejeitada removeu apenas o tema correspondente. |
| Ensaios negativos | SQLite rejeitou DOI repetido, vínculo duplicado, FK órfã e data 30 de fevereiro. integrity_check retornou ok e foreign_key_check retornou zero violações. |

A coleta Crossref contém afiliações e autores em campos textuais. A validação com dados reais preserva o acesso aos textos via hash e localizador. Os vínculos múltiplos foram exercitados separadamente com dados de teste. Ainda não há resolução institucional, classificação temática real nova, mensuração de API ou ensaio em D1. O modelo está disponível para iniciar os contratos dos conectores na F04. A extração de RSS do aplicativo continua dependente de acesso ao código.
