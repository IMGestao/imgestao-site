# Diretrizes de desenvolvimento do Observatório IM / IM Knowledge Hub

- Criar novas branches a partir de `feature/observatorio-im-beta-01` atualizada; sincronizar branches existentes com a homologação central antes de integrar. Branches dependentes também devem preservar a base específica de sua frente.
- Reutilizar o componente compartilhado `src/shared/layout/SiteHeader.jsx`, sem duplicar o cabeçalho. Preservar a navegação horizontal no topo a partir de 900 px CSS, o menu compacto durante a rolagem, o menu suspenso em telas estreitas, a fixação do cabeçalho e o alinhamento de âncoras.
- Mudanças intencionais nos arquivos compartilhados do cabeçalho devem ocorrer em PR específica da família `feature/cabecalho-*`, com revisão de impacto e testes de navegador (incluindo 980 px com toque). Não substituir arquivos compartilhados por cópias de branches antigas.
- Não mesclar em main nem publicar produção sem autorização expressa do responsável. Não integrar dados de mercado, coleta ou armazenamento ainda não aprovados.
- Fornecer links do preview exato e da PR, indicar testes pendentes ou falhas. Não apresentar dados não validados como resultados reais.
