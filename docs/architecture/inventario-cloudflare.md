# Cloudflare | Inventário de 4 de dezembro de 2026

Complemento à [Fase 1](discovery-im.md), impedimento D02. Consulta autenticada em modo de leitura. Os resultados descrevem o momento da inspeção.

| Recurso | Resultado observado no painel |
|---|---|
| Workers & Pages | Lista completa com uma aplicação, o projeto Pages imgestao-site. A visão do domínio também informa ausência de Workers conectados. |
| Agendamentos | Nenhum Worker independente listado ao qual atribuir Cron Triggers de coleta. O Pages tem deploy automático por Git e informa “No deploy hooks defined”. Agendamentos externos estão fora do alcance desta consulta. |
| D1 | Lista vazia, com a mensagem “You have no D1 Databases.” |
| Workers KV | Nenhum namespace listado, armazenamento de 0 B. |
| R2 | Tela de adesão “Add R2 subscription to my account”. Não havia inventário de buckets disponível nessa tela. |
| Hyperdrive | Zero configurações e zero consultas no dia UTC. |
| Vectorize | Nenhum resultado na lista de índices e zero vetores. |
| Serviços complementares | Queues apresentou erro de carregamento e Durable Objects exibiu limite temporário de requisições. Workflows e Pipelines ficaram sem leitura conclusiva. |

O Pages apresenta produção na main em dfe5825 e Preview da branch do Observatório em 52ab2f7. O comando de build é npm run build e a saída é dist. A publicação é acionada por código. O inventário não identificou um coletor periódico nem um banco D1 existente para o Knowledge Hub.

D02 tem evidência suficiente para comparar as opções centrais D1, R2 e Workers/Cron. A lista dos serviços complementares e os vínculos específicos de cada ambiente de Pages continuam pendentes de confirmação.