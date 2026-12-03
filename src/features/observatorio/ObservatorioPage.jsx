import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { Link, useSearchParams } from "react-router-dom";
import SiteHeader from "../../shared/layout/SiteHeader";
import SiteFooter from "../../shared/layout/SiteFooter";
import SeoHead from "../../shared/seo/SeoHead";
import { getObservatorioSeo } from "../../shared/seo/seoConfig";
import { publicacoes } from "../insights/data/publicacoes";
import { axes, colors, topics } from "./topics";
import { rotateSphere } from "./rotateSphere";
import "./observatorio.css";

const format = value => value.toLocaleString("pt-BR");

const axisSlugs = ["estrategia-e-execucao", "governanca-e-gestao", "transformacao-organizacional-e-digital"];
// O HTML pré-renderizado representa a visão geral, inclusive ao abrir um link de eixo.
const subscribe = () => () => {};
const clientReady = () => true;
const serverReady = () => false;

export default function ObservatorioPage() {
  const [params] = useSearchParams();
  const hydrated = useSyncExternalStore(subscribe, clientReady, serverReady);
  const axis = hydrated ? axisSlugs.indexOf(params.get("eixo")) : -1;

  const [chosen, select] = useState(
    topics.find(t => t.name === "Inteligência Artificial")
  );

  const [order, setOrder] = useState("count");
  const [paused, setPaused] = useState(false);

  const [view, setView] = useState("sphere");
  const cube = useRef(null);
  const cubeStage = useRef(null);
  const pausedRef = useRef(false);
  const sphere = useRef(null);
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
      b[order] - a[order] ||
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
    const handle = rotateSphere(
      view === "cube" ? cubeStage.current : sphere.current,
      items,
      () => pausedRef.current,
      cube.current
    );

    motion.current = handle;

    return () => {
      handle.dispose();
      motion.current = null;
    };
  }, [items, view]);

  useEffect(() => {
    motion.current?.refresh();
  }, [selected]);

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
                Beta 0.2.4 · Dados exclusivamente demonstrativos
              </p>
            </div>
            {/* 02. Titulo e controles */}
            <div className="obs-heading">
              <h1>Observatório IM</h1>
              <div className="obs-controls">
                <div className="obs-view-switch" role="group" aria-label="Visualização">
                  <button type="button" aria-pressed={view === "sphere"} onClick={() => setView("sphere")}>Esfera</button>
                  <button type="button" aria-pressed={view === "cube"} onClick={() => setView("cube")}>Cubo</button>
                </div>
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
            <nav className="obs-axis-nav" aria-label="Explorar por eixo estratégico">
              {["Todos os eixos", ...axes].map((label, position) => {
                const index = position - 1;
                const count = index < 0 ? topics.length : topics.filter(t => t.axis === index).length;
                return (
                  <Link
                    key={label}
                    to={index < 0 ? "/observatorio/" : `/observatorio/?eixo=${axisSlugs[index]}`}
                    aria-current={axis === index ? "page" : undefined}
                    style={{ "--axis-color": colors[index] || "#edc98e" }}
                  >
                    <small>{index < 0 ? "Visão geral" : `Eixo 0${position}`} · {count} temas</small>
                    <span>{label}</span>
                  </Link>
                );
              })}
            </nav>
            <p className="obs-map-key">{view === "sphere" ? "O tamanho indica o volume de publicações simuladas. A cor identifica o eixo." : "Escolha um tema abaixo do cubo para consultar os indicadores."}</p>
            {/* 04. Area principal */}
            <div className="obs-grid">
              {/* Visualizacao tridimensional */}
              <div className="obs-visualization">
                {view === "cube" && (
                  <div className="obs-cube-stage sphere" ref={cubeStage} role="img" aria-label="Cubo modular em tons de azul">
                    <div className="obs-cube" ref={cube} aria-hidden="true">
                      {["front", "back", "right", "left", "top", "bottom"].map(face => <div key={face} className={`obs-face obs-face-${face}`} />)}
                    </div>
                  </div>
                )}
                <div
                  ref={view === "sphere" ? sphere : undefined}
                  id={view === "sphere" ? "sphere" : "cube-topics"}
                  className={view === "sphere" ? "sphere" : "obs-cube-topics"}
                  role="group"
                  aria-label={view === "sphere" ? "Esfera de temas" : "Temas do cubo"}
                >
                  {items.map(t => (
                    <button
                      type="button"
                      key={view + t.name}
                      className="tag"
                      style={{ color: colors[t.axis] }}
                      aria-pressed={selected === t}
                      onClick={() => select(t)}
                    >
                      {t.name}
                    </button>
                  ))}
                </div>
                <p className="obs-hint obs-interaction">
                  Arraste para girar. Clique ou toque para selecionar.
                </p>
                <div className="obs-mobile">
                  <strong>{selected.name}</strong>
                  <a href="#tema-detalhes">
                    Ver detalhes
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
                    <dt>Publicações em 30 dias</dt>
                    <dd>{format(selected.count)}</dd>
                  </div>
                  <div>
                    <dt>Variação mensal</dt>
                    <dd>+{selected.change}%</dd>
                  </div>
                </dl>
                <small>
                  Simulação · Contagem e variação ilustrativas.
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
            <label>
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
            </label>
            <table>
              <caption>
                Dados simulados · 30 dias ·{" "}
                {axes[Number(axis)] || "Todos os eixos"}
              </caption>
              <thead>
                <tr>
                  <th scope="col">Tema</th>
                  <th scope="col">Publicações</th>
                  <th scope="col">Variação</th>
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
                    <td>{format(t.count)}</td>
                    <td>+{t.change}%</td>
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
