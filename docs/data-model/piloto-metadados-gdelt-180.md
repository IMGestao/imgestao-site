# Metadados GDELT em 30 referências por agência

[Inventário completo por campo e agência](inventario-metadados-gdelt-180.csv). [SELECT e rotina de inventário](../../hub/market/agency_field_inventory.py). [Execução autenticada](https://github.com/IMGestao/imgestao-site/actions/runs/50712740857).

Dia de referência: 01/11/2026 UTC. O SELECT deduplicou URLs por agência, ordenou pelo fingerprint da URL e selecionou 30 por agência antes de cruzar a GEMG pela URL exata no mesmo dia. Sem filtro temático ou exigência de título, editoria ou presença na GEMG. As associações usam domínio da agência ou crédito de autoria exato segundo o catálogo versionado. Um domínio próprio também pode publicar conteúdo institucional. A análise mede presença técnica no registro capturado. O conteúdo de cada página não foi revisado editorialmente.

| Agência | URLs | Domínio próprio | Crédito externo | GEMG | JSON-LD | Sinal de editoria |
|---|---:|---:|---:|---:|---:|---:|
| AFP | 30 | 0 | 30 | 29 | 27 | 25 |
| Reuters | 30 | 0 | 30 | 30 | 30 | 8 |
| AP | 30 | 0 | 30 | 30 | 27 | 20 |
| EFE | 30 | 4 | 26 | 27 | 27 | 25 |
| Agência Brasil | 30 | 14 | 16 | 27 | 11 | 13 |
| dpa | 30 | 0 | 30 | 28 | 19 | 20 |
| Total | 180 | 18 | 162 | 171 | 141 | 111 |

## Leitura do inventário

Cada linha do CSV conta URLs com pelo menos um valor preenchido no caminho, uma vez por agência. Um mesmo significado pode estar em vários campos na mesma página. Há 11 campos GAL, 6 campos GEMG, 329 chaves META e 459 caminhos JSON-LD, além de 2 indicadores calculados (correspondência GEMG e sinal de editoria). Incluem contêineres e propriedades de entidades relacionadas. O inventário percorre objetos e listas com nomes técnicos válidos (até 96 caracteres por chave) e profundidade máxima de 64. As duas tabelas refletem os dados disponíveis ao GDELT no período, e o cruzamento de um dia pode perder observações em datas distintas.

A regra exploratória de editoria verifica article:section ou articleSection preenchido, inclusive sob @graph. Antes de atribuir o rótulo a uma publicação, conferir o nó do artigo e sua identidade/canônica e tratar valores conflitantes. A autoria usada para selecionar republicações tende a aumentar a cobertura do campo author. O país do veículo requer catálogo editorial verificado. Idioma, local da notícia e endereços de entidades relacionadas designam aspectos distintos.

## Aplicações no Observatório

- Lista de notícias: URL original, título, descrição, veículo e domínio, idioma e data GAL com indicação de origem temporal.
- Navegação: editoria original, assunto normalizado e tags. Reter a procedência antes de testar aderência aos 19 temas.
- Versões: data publicada e modificada no nó do artigo, canonicalidade, hora da captura. Em GAL, a data pode representar observação.
- Catálogo: nome, logo e perfil social do veículo, autor quando declarado e evidência de crédito da agência.
- Apresentação e direitos: URL da imagem, miniatura, crédito, titular, licenças e indicação de acesso gratuito quando declarados. Presença não comprova permissão de reutilização.
- Contexto auxiliar: breadcrumb, assunto e entidades mencionadas. Rever a entidade à qual pertence cada campo.

As contagens de sinais semelhantes se sobrepõem. A captura de texto integral, endereços pessoais ou identificadores técnicos de publicidade é dispensável no produto público. O repositório registra apenas contagens e nomes dos campos. O piloto não atualiza os indicadores do site. Estimativa de 1.886.737.396 bytes e volume faturável de 1.887.436.800 bytes; essa métrica não demonstra cobrança monetária.
