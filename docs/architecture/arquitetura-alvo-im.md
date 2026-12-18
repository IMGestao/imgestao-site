# Fase 2 | Arquitetura de referência do IM Knowledge Hub

**Estado: em validação.** Esta revisão especifica a arquitetura-alvo e os ensaios que autorizam sua implantação. Baseia-se no [diagnóstico](discovery-im.md) e no [inventário autenticado da Cloudflare](inventario-cloudflare.md). A leitura de App.tsx no repositório privado voltou a retornar 404. A extração do RSS e a migração móvel continuam condicionadas à inspeção dessa revisão. Nenhuma ativação de serviço é requisito para revisar este desenho.

## Diagrama de contexto (C4 nível 1)

```mermaid
flowchart TD
  Fontes[Editores e provedores de metadados] --> Hub[IM Knowledge Hub]
  Curador[Curadoria IM] -->|revisa taxonomia e cobertura| Hub
  Hub --> Obs[Observatório IM]
  Hub --> Search[IM Search]
  Hub --> Editor[Equipe editorial de Insights]
  Obs --> Gestor[Gestor ou pesquisador]
  Search --> Gestor
  Editor --> Site[Site e Insights IM]
```

Crossref é a primeira fonte com histórico conferido. Google News RSS depende da revisão do adaptador móvel. OpenAlex entra em PoC na mesma janela de 29/11/2025 a 28/11/2026. Para SciELO, universidades e centros de pesquisa, verificar identificadores, direitos de redistribuição, cobertura, paginação e limites de consumo antes de habilitar cada fonte.

## Arquitetura-alvo por contêiner (C4 nível 2)

```mermaid
flowchart TD
  Fontes[RSS e APIs externas] --> Job[Job de dados em runner de nuvem]
  Job --> Bronze[Área restrita por execução]
  Bronze --> ETL[Processamento em lote no mesmo runner]
  ETL --> Silver[Base normalizada SQLite]
  Silver --> Gold[Exportador de indicadores e publicações]
  Gold --> Preview[Distribuição estática de homologação]
  Preview --> App[Aplicativo e Observatório]
  Preview --> Ed[Curadoria editorial]
```

O runner é efêmero. Bronze identifica insumos originais por execução e licença. Silver guarda dados normalizados, vínculos, versões e deduplicação. Gold contém somente campos liberados e séries rastreáveis. São separações lógicas. A referência prevê um snapshot recuperável da base e um manifesto antes de descartar o runner. A escolha da custódia privada depende de verificar acesso, retenção e restauração de D03. Artefatos temporários de CI servem para ensaio.

## Componentes do job de dados (C4 nível 3)

```mermaid
flowchart TD
  Cadastro[Cadastro de fontes e instituições] --> Controle[Orquestrador e cursor por fonte]
  Controle --> Adaptador[Adaptador da fonte]
  Adaptador --> Validador[Validação de registros e proveniência]
  Validador --> Rejeicao[Quarentena com motivo]
  Validador --> Identidade[Normalização e resolução de identidade]
  Identidade --> Classe[Classificador com versão e evidências]
  Classe --> Exportador[Exportação e manifesto de versão]
  Exportador --> Aceite[Validação de integridade]
  Aceite --> Ponteiro[Promoção da versão para leitura]
```

Cada adaptador recebe janela, cursor, limite de páginas e orçamento de chamadas. Entrega lote, identificação de origem, cursor seguinte e estado de completude. O cursor avança apenas após persistência consistente. Respeitar limites do provedor, interromper no teto e retomar a página incompleta. Falha parcial registra a fonte e mantém a última versão íntegra disponível. A ausência de registros por falha de coleta nunca alimenta um zero analítico.

## Decisões arquiteturais propostas

| ADR | Decisão e motivação | Consequência e gatilho de revisão |
|---|---|---|
| 001 | Usar um job em lote no GitHub Actions como primeira opção. O site já usa Actions e o piloto Crossref está em PowerShell. Verificar execução em pwsh no runner com a base conferida. | Dispensa computador ligado. Cron Triggers em Worker passa a candidato se a cadência ou latência exigida não couber em lotes. Evitar dois agendadores para a mesma fonte. |
| 002 | Usar SQLite portátil para prototipar relações e JSON versionado para leitura pelas aplicações. | Evita banco exposto ao navegador. Avaliar D1 quando filtros, concorrência ou atualizações incrementais ultrapassarem o orçamento medido do snapshot. Testar compatibilidade de migração antes de adotar D1. |
| 003 | Separar a versão de dados da versão do site. Publicar arquivos imutáveis de cada lote e trocar por último o manifesto que aponta para o lote válido. | Uma atualização de dados dispensa build institucional. A distribuição estática precisa ter publicação independente e URL de Preview estável. Escolher o destino após conferir acesso e política de exposição. |
| 004 | Preservar lista e esfera homologadas. O adaptador de leitura escolhe explicitamente a base demonstrativa ou a edição real identificada. | Vínculos por ID de tema, fonte, instituição, período e publicação. Manter os 19 temas, origem do dado e ordenação decrescente por data de publicação. Em caso de falha, mostrar última edição válida e sua data. |
| 005 | Manter insumos restritos fora do repositório público. Publicar só a lista permitida de campos e agregados. | Coleta autenticada usa segredos do ambiente confiável. PRs externos executam testes com fixtures públicas sem acesso às credenciais. Cada manifesto associa checksum, janela, versão do esquema e revisão das regras. |

## Alternativas e custos

| Opção | Uso avaliado | Decisão para o piloto |
|---|---|---|
| GitHub Actions | Coleta, validação e exportação em runner padrão. Tempo e retenção são mensuráveis por execução. | Preferido, condicionado ao saldo da conta e à custódia privada. Agendamento GitHub exige workflow na branch padrão. Até definir o repositório responsável, ensaiar por evento de PR sem credenciais e com insumos autorizados. |
| Workers, Cron e D1 | API filtrada, disparo periódico e banco SQL gerenciado. D1 mede linhas lidas/escritas, inclusive efeito de índices. | Adiar provisionamento. Medir consultas, limites por execução e custos de índices antes de optar pelo serviço. |
| R2 | Objetos originais, backups e snapshots. O painel solicita adesão. | Adiar. Comparar volume retido e operações A/B quando houver exigência de custódia que justifique adesão. |
| JSON estático | Mesmo contrato para web e mobile, cacheável. Separar índice de edições, indicadores e páginas de publicações. | Preferido para leitura inicial. Medir tamanho comprimido, tempo até o primeiro resultado e custo de filtrar no celular. |
| Backend dedicado | Busca complexa, identidade de usuários ou escrita concorrente. | Adiar até existir requisito incompatível com consultas em lote ou distribuição estática. |
| Codespaces | Desenvolvimento remoto eventual, com limites de horas de núcleo e armazenamento por plano. | Opcional. Os jobs e o agendamento independem de uma sessão de desenvolvimento aberta. |
| Microsoft 365 Family | OneDrive e Excel podem apoiar guarda manual autorizada e revisão das classificações. | Função auxiliar. Validar licenciamento e acesso antes de depender de Power Automate para fluxos em nuvem ou conectores premium. |

**Estimativa de planejamento, em USD.** Um lote diário de dez minutos representa 300 minutos de runner em 30 dias. Pela base histórica de 2.989.534 bytes, trinta cópias de tamanho igual somariam cerca de 90 MB antes de índices, logs e originais. Esses números são hipóteses de dimensionamento. A meta incremental é US$ 0/mês enquanto compute, armazenamento e tráfego couberem nas franquias efetivamente disponíveis. Conferir franquia remanescente, retenção e bloqueio de excedente antes de habilitar agendamento. Se ultrapassar o teto, suspender a coleta e servir a edição anterior. Como referência para a comparação futura, a franquia D1 Free publicada indica 5 milhões de linhas lidas/dia, 100 mil escritas/dia e 5 GB no total. São limites de serviço, não uma medição deste pipeline.

Fontes de preços, condições e gatilhos consultadas em 04/12/2026: [GitHub](https://docs.github.com/en/billing/reference/product-usage-included), [eventos de workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows), [Workers](https://developers.cloudflare.com/workers/platform/pricing/), [D1](https://developers.cloudflare.com/d1/platform/pricing/), [R2](https://developers.cloudflare.com/r2/pricing/), [Microsoft 365 Family](https://www.microsoft.com/en-us/microsoft-365/p/microsoft-365-family/cfq7ttc0k5dm), [licenciamento de Power Automate](https://learn.microsoft.com/en-us/power-platform/admin/power-automate-licensing/faqs).

## Migração e critérios de passagem

1. Ensaiar em nuvem a leitura do snapshot Crossref verificado. Reconciliar 1.923 DOI, 1.790 registros documentalmente elegíveis e 58 de limite temporal incerto. A elegibilidade temática tem validação própria.
2. Modelar IDs estáveis, proveniência e vínculos múltiplos na F03. Aprovar política de datas parciais antes de comparar meses.
3. Extrair o adaptador RSS somente após conferir a versão móvel. Ensaiar OpenAlex com IDs institucionais verificados e janela Crossref. Medir cobertura e duplicidade antes de combinar fontes.
4. Gerar edição paralela para Preview. Validar integridade dos hashes, correspondência indicador-publicações, filtros e leitura móvel. Curadoria aprova antes da troca da origem demonstrativa.
5. Simular interrupção, retomada e reversão do manifesto para a edição anterior. Liberar agendamento após restauração testada, teto financeiro conferido e definição do repositório de dados. Produção depende de autorização expressa.

**Revisão da fase.** A separação de responsabilidades, os contratos entre consumidores, o cenário econômico e a migração estão documentados. Restam validar a custódia dos dados, a revisão do app e o orçamento efetivo da conta antes da implantação. Nenhum teste de desempenho ou homologação dessas escolhas foi executado nesta fase de desenho.