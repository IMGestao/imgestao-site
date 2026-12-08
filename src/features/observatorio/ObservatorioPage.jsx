import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { Link, useSearchParams } from "react-router-dom";
import SiteHeader from "../../shared/layout/SiteHeader";
import SiteFooter from "../../shared/layout/SiteFooter";
import SeoHead from "../../shared/seo/SeoHead";
import { getObservatorioSeo } from "../../shared/seo/seoConfig";
import { publicacoes } from "../insights/data/publicacoes";
import { axes, colors, topics } from "./topics";
import { rotateGlobe } from "./rotateGlobe";
import edition from "./pilot.json";
import InstitutionalEdition from "./InstitutionalEdition";
import TopicGlobe from "./TopicGlobe";
import "./observatorio.css";

const format = value => value.toLocaleString("pt-BR");

const dateLabel = iso => iso.split("-").reverse().join("/");
const pilotCount = topic => edition.topics[topic.id].crossref + edition.topics[topic.id]["google-news"];
const axisSlugs = ["estrategia-e-execucao", "governanca-e-gestao", "transformacao-organizacional-e-digital"];
// O HTML pré-renderizado representa a visão geral, inclusive ao abrir um link de eixo.
const subscribe = () => () => {};
const clientReady = () => true;
const serverReady = () => false;

export default function ObservatorioPage() {
  const [params] = useSearchParams();
  const hydrated = useSyncExternalStore(subscribe, clientReady, serverReady);
  if (hydrated && params.get("dados") === "instituicoes") return <InstitutionalEdition />;
  return <ThematicEdition params={params} hydrated={hydrated} />;
}

function ThematicEdition({ params, hydrated }) {
  const axis = hydrated ? axisSlugs.indexOf(params.get("eixo")) : -1;

  const pilot = hydrated && params.get("dados") === "piloto";
  function viewLink(isPilot, index) {
    const query = new URLSearchParams();
    if (isPilot) query.set("dados", "piloto");
    if (index >= 0) query.set("eixo", axisSlugs[index]);
    return "/observatorio/" + (query.size ? "?" + query : "");
  }

  const [chosen, select] = useState(
    topics.find(t => t.name === "Inteligência Artificial")
  );

  const [order, setOrder] = useState("count");
  const [paused, setPaused] = useState(false);

  const canvas = useRef(null);
  const globeStage = useRef(null);
  const pausedRef = useRef(false);
  const motion = useRef(null);

  const items = useMemo(
    () =>
      topics.filter(
        t => axis === -1 || t.axis === axis
      ),
    [axis]
  );

  const selected = items.includes(chosen) ? chosen : items[0];
  const rows = [...items].sort(
    (a, b) =>
      (pilot ? pilotCount(b) - pilotCount(a) : b[order] - a[order]) ||
      a.name.localeCompare(b.name, "pt-BR")
  );

  const article = publicacoes.find(
    a => a.slug === selected.slug
  );

  useEffect(() => {
    const preference = matchMedia(
      "(prefers-reduced-motion: reduce)"
    );

    const apply = () => {
      pausedRef.current = preference.matches;
      setPaused(preference.matches);
      motion.current?.syncMotion();
    };

    apply();

    preference.addEventListener("change", apply);

    return () =>
      preference.removeEventListener("change", apply);
  }, []);

  useEffect(() => {
    const handle = rotateGlobe(globeStage.current, canvas.current, () => pausedRef.current);
    motion.current = handle;

    return () => {
      handle.dispose();
      motion.current = null;
    };
  }, [items]);

  function togglePause() {
    pausedRef.current = !pausedRef.current;
    setPaused(pausedRef.current);
    motion.current?.syncMotion();
  }

  return (
    <div className="rd-page obs-page">
      <SeoHead config={getObservatorioSeo()} />
      <SiteHeader />
      <main className="obs">
        <section className="obs-dark">
          <div className="rd-shell">
            {/* 01. Navegacao e versao */}
            <div className="obs-topbar">
              <nav
                className="obs-crumb"
                aria-label="Caminho de navegação"
              >
                <Link to="/">Início</Link>
                <span aria-hidden="true">/</span>
                <Link to="/insights">Insights</Link>
                <span aria-hidden="true">/</span>
                <span aria-current="page">
                  Observatório IM
                </span>
              </nav>
              <p className="obs-version">
                {pilot ? "Piloto · Classificação automática" : "Beta 0.2.6 · Dados exclusivamente demonstrativos"}
              </p>
            </div>
            {/* 02. Titulo e controles */}
            <div className="obs-heading">
              <h1>Observatório IM</h1>
              <div className="obs-controls">
                <button
                  type="button"
                  onClick={togglePause}
                >
                  {paused
                    ? "Iniciar rotação"
                    : "Pausar rotação"}
                </button>
              </div>
            </div>
            <nav className="obs-editions" aria-label="Base de dados">
              <Link to="/observatorio/?dados=instituicoes">Publicações por instituição</Link>
              <Link to={viewLink(true, axis)} aria-current={pilot ? "page" : undefined}>Dados do piloto</Link>
              <Link to={viewLink(false, axis)} aria-current={!pilot ? "page" : undefined}>Demonstração</Link>
            </nav>
            {pilot && <p className="obs-edition-info">
              {format(edition.sources.crossref)} artigos da Crossref ({dateLabel(edition.start)} a {dateLabel(edition.end)})
              {" e "}{format(edition.sources["google-news"])} notícias do Google News coletadas em {dateLabel(edition.newsDate)}.
              {" "}{format(edition.suggested)} publicações receberam sugestões de tema. Uma publicação pode aparecer em mais de um tema.
            </p>}
            <nav className="obs-axis-nav" aria-label="Explorar por eixo estratégico">
              {["Todos os eixos", ...axes].map((label, position) => {
                const index = position - 1;
                const count = index < 0 ? topics.length : topics.filter(t => t.axis === index).length;
                return (
                  <Link
                    key={label}
                    to={viewLink(pilot,index)}
                    aria-current={axis === index ? "page" : undefined}
                    style={{ "--axis-color": colors[index] || "#edc98e" }}
                  >
                    <small>{index < 0 ? "Visão geral" : `Eixo 0${position}`} · {count} temas</small>
                    <span>{label}</span>
                  </Link>
                );
              })}
            </nav>
            <p className="obs-map-key">Cada hexágono representa um tema. A cor indica o eixo estratégico.</p>
            {/* 04. Area principal */}
            <div className="obs-grid">
              {/* Visualizacao tridimensional */}
              <div className="obs-visualization">
                <TopicGlobe items={items} selected={selected} select={select} stageRef={globeStage} canvasRef={canvas} />
                <p className="obs-hint obs-interaction">
                  Arraste para girar. Clique ou toque para selecionar.
                </p>
                <div className="obs-mobile">
                  <span className="obs-mobile-selection">
                    <small>Tema selecionado</small>
                    <strong>{selected.name}</strong>
                  </span>
                  <a className="obs-mobile-details" href="#tema-detalhes">
                    Ver detalhes <span aria-hidden="true">↗</span>
                  </a>
                </div>
              </div>
              {/* Painel contextual */}
              <section
                className="obs-panel"
                id="tema-detalhes"
                tabIndex="-1"
                aria-live="polite"
                aria-labelledby="theme"
                style={{ "--selected-axis": colors[selected.axis] }}
              >
                <p
                  id="category"
                  style={{
                    color: colors[selected.axis]
                  }}
                >
                  {axes[selected.axis]}
                </p>
                <h2 id="theme">
                  {selected.name}
                </h2>
                <p>{selected.definition}</p>
                <dl>
                  <div>
                    <dt>{pilot ? "Artigos da Crossref" : "Publicações em 30 dias"}</dt>
                    <dd>{format(pilot ? edition.topics[selected.id].crossref : selected.count)}</dd>
                  </div>
                  <div>
                    <dt>{pilot ? "Notícias do Google News" : "Variação mensal"}</dt>
                    <dd>{pilot ? format(edition.topics[selected.id]["google-news"]) : `+${selected.change}%`}</dd>
                  </div>
                </dl>
                <small>
                  {pilot ? "Publicações com sugestão automática para este tema." : "Simulação · Contagem e variação ilustrativas."}
                </small>
                {article && (
                  <div className="obs-reading">
                    <small>Leitura relacionada</small>
                    <Link to={"/insights/" + article.slug}>
                      {article.titulo}
                    </Link>
                  </div>
                )}
              </section>
            </div>
          </div>
        </section>
        {/* 05. Comparacao dos temas */}
        <section className="rd-shell obs-comparison">
          <details>
            <summary>Comparar temas</summary>
            {!pilot && <label>
              Ordenar por
              <select
                value={order}
                onChange={e => setOrder(e.target.value)}
              >
                <option value="count">
                  Publicações
                </option>
                <option value="change">
                  Crescimento
                </option>
              </select>
            </label>}
            <table>
              <caption>
                {pilot ? "Sugestões por fonte · " : "Dados simulados · 30 dias · "}
                {axes[Number(axis)] || "Todos os eixos"}
              </caption>
              <thead>
                <tr>
                  <th scope="col">Tema</th>
                  <th scope="col">{pilot ? "Crossref" : "Publicações"}</th>
                  <th scope="col">{pilot ? "Google News" : "Variação"}</th>
                </tr>
              </thead>
              <tbody id="list">
                {rows.map(t => (
                  <tr key={t.name}>
                    <th scope="row">
                      <button
                        type="button"
                        aria-pressed={t === selected}
                        onClick={() => select(t)}
                      >
                        {t.name}
                      </button>
                    </th>
                    <td>{format(pilot ? edition.topics[t.id].crossref : t.count)}</td>
                    <td>{pilot ? format(edition.topics[t.id]["google-news"]) : `+${t.change}%`}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
          <Link
            className="rd-text-link"
            to="/insights"
          >
            Voltar ao acervo de Insights
          </Link>
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}
