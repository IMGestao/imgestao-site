# Fase 1 | Inventário do IM Knowledge Hub e do Observatório

Levantamento de 4 de dezembro de 2026. A IM já dispõe de uma coleta histórica reaproveitável, de regras candidatas de classificação e de uma interface homologada com indicadores demonstrativos. A ligação entre a coleta e essa interface ainda precisa ser implementada. O período para comparar OpenAlex e Crossref está identificado.

## Evidência e perímetro

Inspeção do clone com histórico e referências remotas, consulta ao PR e às execuções do GitHub Actions, leitura dos scripts PowerShell e conferência independente dos JSON e CSV exportados. Os resultados numéricos abaixo descrevem os arquivos recuperados. Não houve recoleta nem avaliação de precisão semântica. O histórico de desenvolvimento do aplicativo complementa o levantamento onde o código privado não estava acessível.

| Componente e localização | O que existe | Reuso e limite |
|---|---|---|
| Site e Insights em IMGestao/imgestao-site | React 19, React Router 7, Vite 7, Tailwind 4. Build cliente e SSR de compilação, pré-renderização em dist e validação SEO pelos scripts em scripts/. Conteúdo editorial em src/features/insights/data/. | Preservar artigos, URLs e pipeline. src/insights/data/publicacoes.js reexporta o acervo, sem constituir uma segunda base. |
| Observatório em src/features/observatorio/ | ObservatorioPage.jsx, TopicGlobe.jsx, rotateGlobe.js, observatorio.css e topics.js. Entrada em public/observatorio/index.html. A esfera combina canvas e controles HTML. Os campos count e change são definidos no código. | Preservar a apresentação Beta 0.2.6, a lista acessível e os filtros. Números de demonstração não servem de série histórica. |
| IM Search Beta 0.2 | O histórico identifica app React Native/Expo/TypeScript, App.tsx, src/data/taxonomy.ts e src/components/StrategicRadar.tsx. Consulta RSS do Google News no cliente com fast-xml-parser. | Reaproveitamento condicionado à inspeção do repositório IMGestao/im-search. A leitura de App.tsx retornou 404 com o acesso disponível. Versões e comportamento atual do app ainda por conferir. |
| ProjetoKnowledgeHub, PoC externa ao site | Coletor histórico Crossref PowerShell v0.3.2 com filtros de período, periódicos/ISSNs, paginação e saídas de execução. Recuperados o script, as exportações e o classificador. O histórico situa a execução original em ambiente local. | Reusar a lógica e os registros após conferir configuração e manifestos. Manter em área restrita os resumos que o coletor exporta separadamente. |
| Cadastro temático | src/features/observatorio/topics.js e regras-classificacao-poc04.json, versão 0.1. A comparação programática de cada nome e eixo, na ordem de origem, passou para os 19 pares. | Preservar 6 temas de Estratégia e execução, 6 de Governança e gestão e 7 de Transformação organizacional e digital. Os IDs TOP-001 a TOP-019 pertencem ao arquivo de regras. |
| Classificação | knowledge-classifier-poc04.ps1 verifica elegibilidade e revisão documental, normaliza títulos, aplica regex por tema e registra candidatos múltiplos ou revisão. | Usar como referência reproduzível. Os padrões em inglês e o uso de título limitam a cobertura. Precisão, cobertura semântica e calibração aguardam amostra rotulada. |
| Distribuição e persistência | Arquivos JSON e CSV da coleta, conteúdo e taxonomia em módulos JS no site. O coletor prevê manifesto e relatório por execução. | API comum, armazenamento durável RSS e execução agendada dos coletores permanecem sem evidência operacional. A tentativa de ler README.md de IMGestao/im-knowledge-hub retornou 404. |
| Cloudflare Pages | Projeto imgestao-site identificado pelo bot do PR. Produção institucional em imgestao.com.br e Preview por deployment. | Reutilizar fluxo de Preview. Inventário administrativo de Workers, D1, R2, Cron e bindings em aberto. Ausência no clone não estabelece ausência na conta. |

## Fluxo existente

Linhas contínuas indicam dependências inspecionadas. A linha pontilhada representa o fluxo informado no histórico do aplicativo.

```mermaid
flowchart TD
  CR[Crossref] --> PS[Coletor PowerShell]
  PS --> AR[Publicações e relatório]
  AR --> CL[Classificador piloto]
  RE[Regras temáticas] --> CL
  RSS[Google News RSS] -.-> APP[IM Search]
  JS[Taxonomia e métricas demonstrativas] --> OBS[Observatório React]
  ED[Acervo editorial JS] --> SITE[Site e Insights]
  SITE --> VT[Build Vite e pré-renderização]
  OBS --> VT
  VT --> CF[Cloudflare Pages]
```

## Bases e verificações reproduzíveis

| Arquivo de origem | Verificação | Resultado |
|---|---|---|
| relatorio-coleta.csv | Ler CSV UTF-8 com BOM e delimitador ponto e vírgula. Agrupar Inicio, Fim e Status. Somar Recuperados e Elegiveis. | 10 periódicos, todos com COMPLETA_API. Janela inclusiva de 2025-11-29 a 2026-11-28. Total de 1.923 recuperados e 1.790 elegíveis na coleta. |
| publicacoes(1).json | Contar registros, agrupar SituacaoData e ElegivelIndicador, contar DOI após remover espaços externos e converter em minúsculas. | 1.923 registros e 1.923 DOI distintos. São 1.865 registros dentro do período e 58 de limite incerto. Há 133 inelegíveis no total. A elegibilidade documental antecede a temática. |
| publicacoes.json | Comparar o conjunto de DOI com o arquivo maior. | Todos os 149 DOI constam da exportação maior. Somar os dois arquivos duplicaria esses registros. |
| crossref-collector-historico-v032.ps1 e cópia (1) | Comparar SHA-256 calculado sobre os bytes. | Cópias idênticas. Versões anteriores são evidência histórica e devem manter sua identificação. |
| Regras e topics.js | Importar topics e axes em Node e comparar cada tema/eixo com tema e eixo da regra correspondente. | 19 correspondências em 19, mesma ordem. Essa verificação cobre rótulos e eixos. |

O CSV registra 1.095 ocorrências de data parcial. Uma contagem mensal exige política explícita para precisão temporal. “Completa” é o status do coletor em relação à resposta da API por periódico. A coleta cobre dez periódicos selecionados.

**Identificação das cópias conferidas.** SHA-256 da base maior: `e1d100e2e6187c32be1434a3359882b136e8cfc466a561b1408f3607c7be980f`. Relatório: `8402fa639eacea1df28f2da9809fbc1ec748240edf80e9267122b7ebd11f3d5b`. Script v0.3.2: `fab5be704cc434a534e819685af0890cc5d7c55984d4cbde824190098f9e426e`. Regras: `3fda9cf135976006c37988025789e777fd57f89f951a22e4e8a00ba254d65c04`.

## Versões, automação e evidências

A listagem autenticada retornou um repositório acessível, IMGestao/imgestao-site. O clone revelou 22 branches remotas, excluído o alias HEAD, sem tags locais no clone. A API pública apontou sete PRs abertos: PR 21, em rascunho, e PRs 1 a 6 de dependências. A main estava em dfe58255. A branch feature/observatorio-im-beta-01 estava em 305aa6d4 antes deste registro, com 16 arquivos diferentes da base comum com main. As branches feature/sprint-01 a 04 e feature/acervo-editorial-2026 preservam as etapas institucionais anteriores.

O workflow ci.yml executa npm ci, lint, build e verificação de saídas em Node 22. observatorio-preview.yml localiza a URL divulgada pelo bot para o SHA do PR, verifica rotas e exercita a interface publicada com Chrome. Seu gatilho por caminhos não é um agendamento de coleta. O GitHub registrou sucesso nos dois workflows para 305aa6d4. O acesso HTTP direto a partir deste executor retornou 403 para o domínio institucional e o Preview histórico a2812066. Isso não comprova indisponibilidade pública. A validação citada decorre das execuções registradas no GitHub.

[Pull Request 21](https://github.com/IMGestao/imgestao-site/pull/21) · [CI do site](https://github.com/IMGestao/imgestao-site/actions/runs/47173751274) · [QA do Preview](https://github.com/IMGestao/imgestao-site/actions/runs/47173751355) · [Código auditado](https://github.com/IMGestao/imgestao-site/tree/305aa6d4dd66f82915c6b1e21839abd6f12345c3) · [Especificação da esfera](../observatorio-esfera-beta-0.2.6.md)

## Impedimentos, riscos e decisão

| ID | Evidência e impacto | Condição de fechamento |
|---|---|---|
| D01 | IM Search privado fora da listagem disponível. Há risco de duplicar o coletor RSS ou divergir da taxonomia móvel. | Obter leitura do app ou exportação da revisão usada. Conferir consulta RSS, persistência, versão e taxonomia com o site. |
| D02 | O repositório público documenta Pages. Recursos privados de dados e seus custos permanecem indeterminados. | Inventário de leitura da conta Cloudflare com nomes e tipos de recursos existentes, sem valores de segredos. |
| D03 | Bases Crossref recuperadas fora do Git. A cópia inspecionada não identifica um serviço de custódia e restauração da coleção inteira. | Vincular manifesto, scripts e arquivos por execução em local autorizado, conferir restauração e permissões. |
| D04 | Indicadores visuais estáticos e classificação candidata. Misturar indicadores simulados com registros reais comprometeria a interpretação. | Manter origem e estado dos indicadores explícitos até validar integração e classificação. |

O desenho lógico da próxima fase já pode usar a janela histórica, os três eixos e as interfaces existentes. A escolha de infraestrutura e a decisão de extrair ou substituir o coletor RSS dependem de D01 e D02. Estado da descoberta: em validação. Nenhum serviço foi provisionado. A matriz acompanha as dependências até a homologação.

## Matriz de acompanhamento

A partir da F06, o [plano em três entregas](plano-de-entrega.md) orienta a execução. A matriz abaixo preserva o detalhamento e as dependências originais.

A evidência, as decisões e os impedimentos de F01 constam das seções anteriores. A revisão de Git que introduz este arquivo identifica o registro da fase. F02 possui desenho versionado. F03 possui modelo e ensaio de dados versionados. F04 possui conector Crossref, conector RSS e ensaio conjunto com duas execuções reais. F05 possui piloto Bronze–Silver executado. F06 possui piloto de classificação executado; F07 a F11 permanecem pendentes. As entregas abaixo são previstas.

| ID e objetivo | Estado | Dependências | Atividade planejada e próxima ação | Entregável e critério de aceite | Risco ou decisão pendente |
|---|---|---|---|---|---|
| F01 Inventariar | Em validação | Acesso a fontes | Inventário e conferência de arquivos realizados. Complementar app e Cloudflare. | Inventário, fluxos, riscos e reuso documentados. Validar abrangência com a IM. | D01–D03 |
| F02 Definir arquitetura | Em validação | F01, D01 e D03 para migração | [Desenho, C4, ADRs, custos e migração elaborados](arquitetura-alvo-im.md). Validar custódia, app e orçamento antes da implantação. | C4, ADRs, estimativa e migração que permitam reutilização em nuvem. | Duplicar recursos existentes |
| F03 Modelar dados | Em validação | F02 | [Modelo e contrato v1](../data-model/README.md) implementados e testados em SQLite com a base Crossref. Revisar o contrato antes de integrar coletores. | ERD, dicionário, schema e migrações que representem múltiplas fontes e instituições. | Perder linhagem |
| F04 Padronizar conectores | Em validação | F02–03 | [Contrato comum, cadastros, testes e resultados do piloto](../integrations/lote-multifonte.md). Código RSS do IM Search conferido. Próxima atividade: ensaiar ETL com os dois lotes. | Execução conjunta confirmada, retomada e falhas isoladas testadas. | IDs institucionais externos pendentes da F07. |
| F05 Implementar ETL | Em validação | F03–04 | [Piloto multifonte com reprocessamento e recuperação](../etl/piloto-fase-5.md). Histórico de 1.923 DOI e janela sobreposta de 104 DOI reconciliados. Próximo ensaio: classificação sobre a base Silver. | Pipeline e logs com deduplicação verificável e recuperação. | Datas parciais |
| F06 Validar classificação | Em validação | F03, F05 | [Classificador bilíngue e amostra cega](../taxonomy/fase-6.md). Concluir revisão humana para medir precisão e revocação. | Taxonomia e métricas medidas sobre amostra rotulada. | Viés linguístico |
| F07 Testar OpenAlex | Não iniciada | F04–06 | Resolver IDs das 12 instituições e usar janela Crossref confirmada. | Coleta real rastreável, comparação e consumo apurado. | Ambiguidade institucional |
| F08 Derivar indicadores | Não iniciada | F05–07 | Definir denominadores, normalização e tratamento de períodos. | Séries reproduzíveis com evidência por publicação. | Dupla contagem |
| F09 Integrar aplicações | Não iniciada | F08, D01 | Consumir mesma base no app e Observatório. | Filtros, referências e ordenação por data validados em regressão. | Regressão visual |
| F10 Automatizar operação | Não iniciada | F04–09, D02 | Separar atualização dos dados, CI e deploy. | Rotinas em nuvem com orçamento, recuperação e rollback testados. | Custos e perda de dados |
| F11 Homologar | Não iniciada | F09–10 | Testar dados reais, acesso, segurança e responsividade em Preview. | Evidências, URL validada e aceite humano. | Publicação prematura |
