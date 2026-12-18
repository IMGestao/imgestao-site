# Observatório IM — especificação técnica da esfera de partículas

Registro de 3 de dezembro de 2026. A Beta 0.2.6 substituiu o cubo modular da Beta 0.2.5 por uma esfera que o visitante pode girar para explorar 19 temas. O desenho é procedimental. A referência visual é um GIF de uma esfera luminosa com marcadores hexagonais, mas o navegador gera a esfera em tempo real e os marcadores respondem individualmente às interações.

**Referências desta revisão** · [Código exato](https://github.com/IMGestao/imgestao-site/tree/089150c3f97c48dbccaf723993f67bd08826f23e) · [Preview da versão](https://a2812066.imgestao-site.pages.dev/observatorio/) · [PR 21](https://github.com/IMGestao/imgestao-site/pull/21) · [Execução de QA](https://github.com/IMGestao/imgestao-site/actions/runs/47164432981)

## Como o componente funciona

A rota `/observatorio/` é pré-renderizada pelo build do Vite. O HTML inicial apresenta a visão geral. Após a hidratação, o React Router lê o parâmetro `eixo` e a página calcula os temas visíveis. A camada React controla filtro, seleção, tabela e painel. O motor de animação projeta os mesmos temas sobre o canvas e posiciona um botão HTML sobre cada coordenada. Apenas o fundo luminoso, os pontos e as curvas são pintados no canvas.

| Para alterar | Arquivo | Responsabilidade |
| --- | --- | --- |
| Filtros, histórico do navegador, pausa, painel e tabela | [ObservatorioPage.jsx](../src/features/observatorio/ObservatorioPage.jsx) | Mantém a seleção quando ela pertence ao eixo. Caso contrário, exibe o primeiro tema do filtro. |
| Marcador, ícone e legenda | [TopicGlobe.jsx](../src/features/observatorio/TopicGlobe.jsx) | Recebe `items`, `selected`, `select`, `stageRef` e `canvasRef`. A legenda mostra o tema sob o ponteiro ou foco e volta ao selecionado ao sair. |
| Geometria, oclusão e gestos | [rotateGlobe.js](../src/features/observatorio/rotateGlobe.js) | `rotateGlobe(stage, canvas, isPaused)` devolve `syncMotion()` e `dispose()`. |
| Proporções, cores do fundo, foco e seleção | [observatorio.css](../src/features/observatorio/observatorio.css) | As regras `.globe-*` definem o palco, os hexágonos e a legenda. |
| Taxonomia e dados | [topics.js](../src/features/observatorio/topics.js) | Exporta `axes`, `colors` e `topics`. |
| HTML inicial e indexação | [prerender-dist.mjs](../scripts/prerender-dist.mjs) e [seoConfig.js](../src/shared/seo/seoConfig.js) | A rota experimental recebe HTML estático e a diretiva `noindex,nofollow`. |

## Dados e significado visual

Cada botão corresponde a um registro de `topics`. O campo `name` é a chave React, o nome acessível e o título do painel. Deve ser único. `axis` indexa a taxonomia, a cor e o ícone. `definition` alimenta o texto do painel. `count` representa publicações simuladas em 30 dias. `change` é a variação mensal simulada, em percentual. `slug` associa uma leitura do acervo pelo identificador do artigo. O link aparece quando há correspondência.

| Índice | Eixo | Parâmetro de URL | Temas | Cor e ícone |
| --- | --- | --- | ---: | --- |
| 0 | Estratégia e execução | `estrategia-e-execucao` | 6 | `#91c7fa`, barras |
| 1 | Governança e gestão | `governanca-e-gestao` | 6 | `#78d9c3`, escudo |
| 2 | Transformação organizacional e digital | `transformacao-organizacional-e-digital` | 7 | `#cab4f7`, blocos conectados |

Exemplo de acesso direto: `/observatorio/?eixo=governanca-e-gestao`. A ausência de eixo ou um valor desconhecido abre a visão geral. Os números são demonstrativos. O volume e a variação aparecem no painel e na tabela. O tamanho do hexágono depende da largura da tela. As partículas e curvas são decorativas e não representam publicações ou conexões entre empresas.

## Desenho e movimento

| Parâmetro | Valor na Beta 0.2.6 |
| --- | --- |
| Altura do palco | `clamp(280px, 43vw, 530px)` |
| Raio da esfera | 39% da menor dimensão do palco |
| Resolução interna do canvas | Dimensões CSS multiplicadas pela densidade de pixels do dispositivo, limitada a 2 |
| Superfície | 49 faixas de latitude, com aproximadamente `102 × cos(latitude)` partículas por faixa |
| Curvas luminosas | 24 curvas com 121 pontos cada, traço de 0,75 px |
| Marcador | Botão de largura `clamp(36px, 4vw, 50px)`, hexágono em CSS e pictograma SVG |
| Orientação inicial | Giro horizontal de −0,46 rad e inclinação de −0,22 rad |
| Rotação automática | 0,00016 rad/ms na horizontal, com multiplicador de velocidade conforme o ponteiro. Intervalo máximo de cálculo de 40 ms por quadro. |

O motor distribui os marcadores pelo ângulo áureo em uma esfera unitária e aplica a mesma rotação e projeção ortográfica aos pontos, curvas e botões. O componente reposiciona os botões com `translate3d` fora do ciclo de renderização do React. Um `ResizeObserver` recalcula o raio e a resolução quando o palco muda de tamanho.

**Oclusão.** A profundidade projetada determina a ordem dos marcadores, do mais próximo ao mais distante. Com profundidade igual ou inferior a −0,25 o marcador fica transparente. Nos demais, a opacidade diminui conforme a distância aos marcadores à frente, com uma faixa de transição de 12 px além da largura do botão. O ponteiro só pode acioná-lo quando a opacidade supera 0,45. Alterações de tamanho, faixa ou limiar devem ser avaliadas em movimento, especialmente na visão geral no celular.

## Interação e acessibilidade

- O ponteiro primário inicia o gesto. Um deslocamento de 5 px inicia o arraste, com sensibilidade de 0,008 rad/px. A inclinação é limitada a ±π/2. Ao terminar um arraste, o clique sintetizado é suprimido para preservar a seleção. O CSS permite rolagem vertical da página por toque.
- Clique ou toque seleciona um tema e atualiza o painel. Passar o mouse apenas antecipa o nome na legenda. A tabela **Comparar temas** também permite selecionar e consultar os indicadores.
- Os marcadores são botões nativos com `aria-label` e `aria-pressed`. O foco visível traz o tema para a frente e interrompe o giro automático. O canvas decorativo fica fora da árvore de acessibilidade.
- `requestAnimationFrame` conduz a rotação. O agendamento é suspenso durante pausa manual, arraste, foco visível na esfera ou ocultação da aba. A preferência `prefers-reduced-motion` inicia a visualização pausada e mudanças nessa preferência são observadas.
- A troca do conjunto filtrado recria o motor. A desmontagem cancela o quadro pendente, desconecta o observador e remove os listeners por `AbortController`. Novos controles devem ficar fora de `#topic-globe`: o motor interpreta cada botão descendente como marcador temático.

## Reprodução e validação

Na raiz do repositório, com Node.js 22 (versão usada no CI), execute:

```sh
npm ci
npm run lint
npm run build
npm run preview
```

Abra `/observatorio/` na origem local indicada pelo Vite. O build inclui compilação do cliente e do servidor, pré-renderização e verificação de SEO. Para repetir apenas a validação de SEO após o build, execute `npm run test:seo`.

O [workflow de homologação](../.github/workflows/observatorio-preview.yml) exercita o Preview associado ao commit. A execução histórica vinculada no início deste documento passou em Chrome a 1440 × 900 e em emulação móvel a 390 × 844. Verificou desenho no centro do canvas, rotação, pausa, arraste, seleção por clique/toque/teclado, filtros, navegação pelo histórico, movimento reduzido e coerência entre tabela e painel. As capturas do workflow têm retenção de sete dias. A verificação de pixels no centro confirma desenho, mas não mede a fluidez nem certifica fidelidade visual ou uma taxa de quadros por segundo.

**Ao manter ou evoluir a esfera:**

1. Para incluir um tema, mantenha o nome único, valide eixo e leitura relacionada, e atualize as contagens esperadas no workflow. Cada eixo filtrável precisa ter pelo menos um tema: o painel usa o primeiro item como alternativa de seleção.
2. Para incluir um eixo, atualize conjuntamente `axes`, `colors`, `axisSlugs` e `glyphs`. Preserve os slugs existentes para que os links já compartilhados continuem funcionando.
3. Para ajustar o desenho, compare a visão geral e um filtro em desktop e celular. Confira a passagem de marcadores pelas bordas, o retorno da rotação após arrastar e a seleção de um tema inicialmente oculto usando Tab e Enter.
4. Registre uma nova revisão com o commit de implementação, o Preview e a execução de QA correspondentes quando mudar o comportamento. Consulte o [fluxo de publicação](fluxo-publicacao.md) para promover uma revisão aprovada.
