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
