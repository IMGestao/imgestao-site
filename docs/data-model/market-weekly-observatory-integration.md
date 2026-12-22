# Integração do universo de mercado e homologação

Data: 22/12/2026. PR #75, branch feature/observatorio-qualidade-dados. Base: aec275e2dbb38c44584a1fa659beccb4f661cc6c. Somente homologação.

## Evidências reutilizadas
- [Gold semanal](https://github.com/IMGestao/imgestao-site/actions/runs/50837814017): 14.203 registros, 7 partições, distribuição por 6 agências, 17 assuntos de primeiro nível IPTC e 19 incidências estratégicas candidatas. O total semanal é a soma das partições; não se afirma cobertura editorial integral nem unicidade entre edições.
- [Reconciliação residual](https://github.com/IMGestao/imgestao-site/actions/runs/50916322310): 18 notícias candidatas, 13.733 sem candidato, 452 em revisão e 0 com metadado insuficiente segundo esse contrato; 14.185 referências residuais reconciliadas, status publishable=false. Nenhum link desse objeto privado é exportado.
- Histórico de dez/2025–nov/2026 já versionado: 102.649 URLs observadas com crédito/domínio da AFP e 499 referências lexicais recuperadas. É cobertura parcial de uma agência, não uma segunda base definitiva. Sobreposição com a semana não reconciliada: não somar nem inferir total da união. Mantêm-se apenas os dados já publicados na branch e os filtros existentes.

## Critérios de aceite desta entrega
1. Universo semanal em primeiro lugar; as quatro distribuições marginais reconciliam 14.203. Seleção de uma dimensão por vez; nenhum cruzamento fabricado.
2. Drill-down agregado de agência, assunto, dia e situação estratégica, preservando o denominador. Outros registros ficam fora dos 19 temas e têm status e indisponibilidade de links explícitos.
3. Exibir cobertura histórica e referências já recuperadas no mesmo painel, com filtros de período, canal e tema, preservando o artigo editorial manual do Estadão fora do denominador.
4. Na página de temas, apresentar incidências acadêmicas e de mercado em colunas separadas; sem somar recortes temporais incompatíveis, sem ranking ou percentual combinado. Ordenação independente e detalhe por origem.
5. Validar contratos, regressão, lint, build e navegador em 390, 820 e 1440 px no preview do SHA correto. Não modificar main, credenciais, workflows ou comandos de coleta.

## Próximas etapas (não executadas por esta alteração)
- Reconciliar os identificadores das edições históricas e semanais em uma projeção canônica única, com cobertura por agência e período, antes de divulgar total global. Verificar primeiro os objetos disponíveis no R2; não ampliar consulta sem limite autorizado.
- Produzir uma projeção mínima aprovada de referências semanais (links/atribuição/data permitidos), com validação de direitos, segurança de URL, deduplicação e reconciliação por filtros; não exportar dados privados enquanto publishable=false.
- Evoluir classificação do assunto para níveis internos IPTC e validar a aderência aos 19 temas com amostra independente, mantendo indicadores candidatos explícitos.
- Homologar com o responsável; somente depois considerar integração e autorização explícita de produção.

## Segundo incremento — cruzamentos reais
A execução [50981061252](https://github.com/IMGestao/imgestao-site/actions/runs/50981061252) na PR #70 reconciliou 812 células sobre 14.203 URLs distintas, por dia, pertença a agência, assunto IPTC e situação de aderência. Arquivo agregado privado verificado SHA-256 cfbbee2dc58e7cc13192bfdf3046c6d32021be01a1c2f56372ac895f5bd14c93 (4.146 bytes compactados); 0 consultas BigQuery, 0 inferências. A projeção pública contém somente essas dimensões e contagens, não contém título, URL, identificador ou texto individual. Filtros conjuntos e tabelas agora refletem a interseção real; AP + Política = 1.562, AP + Política + 04/11/2026 + sem candidato = 499. O auditor do objeto anual confirmou os 102.649 registros e o grão mensal por escopo, sem chaves individuais para união. A publicação de referências semanais permanece não aprovada. Primeira versão (cd031216): CI e navegador aprovados; [homologação](https://github.com/IMGestao/imgestao-site/actions/runs/50980626972).

## Ajuste visual da aba Informações de mercado

Na PR #75, a partir de `48640f89`, os quatro filtros e a opção de limpar o recorte passam a anteceder diretamente o mapa e as barras. Saem o cabeçalho semanal, os três cartões de resumo, o total destacado da seleção, o parágrafo de instruções e a tabela por agência. O seletor continua oferecendo as seis agências. A mensagem de combinação vazia só aparece quando não há resultados.

O teste de navegador verifica a ordem dos blocos, a soma das sete linhas diárias após cada combinação de filtros e a correspondência dos 17 assuntos entre mapa e barras. O histórico anual e a visão acadêmica mantêm seus próprios indicadores.

## Filtros de exploração na visão de mercado

A partir da revisão `8d466efa` da PR #75, o painel de mercado adota a mesma grade e os mesmos controles de abertura e limpeza da visão acadêmica. O painel inicia aberto. Acima de 1.050 px, fica à esquerda dos gráficos. Em telas menores, aparece acima do mapa, com dois campos por linha em tablets e um por linha até 700 px. Recolher o painel preserva os quatro filtros. A ação “Limpar filtros” restaura a semana completa sem alterar a seleção histórica.

O teste de navegador verifica a posição em relação aos gráficos em 390, 820 e 1.440 px, o fechamento por clique e a reabertura por teclado com agência e assunto selecionados.

No seletor de agência, a opção “dpa (*Deutsche Presse-Agentur*)” mantém a chave `dpa` e as 3.634 notícias da edição semanal. O nome por extenso aparece em itálico nos navegadores com suporte a seletores personalizáveis. O teste seleciona a agência pelo nome completo e confere o mapa e a soma diária.

O filtro mantém “Todas” no início e ordena as agências pelo nome em português do Brasil, sem diferenciar acentos ou maiúsculas. A ordenação usa uma cópia da lista da edição. O teste de navegador verifica a sequência completa e a seleção inicial.
