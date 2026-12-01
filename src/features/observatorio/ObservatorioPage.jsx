import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import SiteHeader from "../../shared/layout/SiteHeader";
import SiteFooter from "../../shared/layout/SiteFooter";
import SeoHead from "../../shared/seo/SeoHead";
import { getObservatorioSeo } from "../../shared/seo/seoConfig";
import { publicacoes } from "../insights/data/publicacoes";
import { axes, colors, topics } from "./topics";
import { rotateSphere } from "./rotateSphere";
import "./observatorio.css";

const format = value => value.toLocaleString("pt-BR");

export default function ObservatorioPage() {
  const [axis, setAxis] = useState("-1");

  const [selected, select] = useState(
    topics.find(t => t.name === "Inteligência Artificial")
  );

  const [order, setOrder] = useState("count");
  const [paused, setPaused] = useState(false);

  const pausedRef = useRef(false);
  const sphere = useRef(null);
  const motion = useRef(null);

  const items = useMemo(
    () =>
      topics.filter(
        t => axis === "-1" || t.axis === Number(axis)
      ),
    [axis]
  );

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
      sphere.current,
      items,
      () => pausedRef.current
    );

    motion.current = handle;

    return () => {
      handle.dispose();
      motion.current = null;
    };
  }, [items]);

  useEffect(() => {
    motion.current?.refresh();
  }, [selected]);

  function togglePause() {
    pausedRef.current = !pausedRef.current;
    setPaused(pausedRef.current);
    motion.current?.syncMotion();
  }

  function filter(value) {
    setAxis(value);

    if (
      value !== "-1" &&
      selected.axis !== Number(value)
    ) {
      select(
        topics.find(t => t.axis === Number(value))
      );
    }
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
                Beta 0.2.2 · Dados exclusivamente demonstrativos
              </p>
            </div>
            {/* 02. Titulo e controles */}
            <div className="obs-heading">
              <h1>Observatório IM</h1>
              <div className="obs-controls">
                <label htmlFor="axis">
                  Eixo estratégico
                </label>
                <select
                  id="axis"
                  value={axis}
                  onChange={e => filter(e.target.value)}
                >
                  <option value="-1">
                    Todos os eixos
                  </option>
                  {axes.map((a, i) => (
                    <option key={a} value={i}>
                      {a}
                    </option>
                  ))}
                </select>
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
            {/* 03. Legenda e orientacao */}
            <div className="obs-toolbar">
              <div
                className="obs-legend"
                aria-label="Legenda dos eixos estratégicos"
              >
                {axes.map((a, i) => (
                  <span key={a}>
                    <i
                      aria-hidden="true"
                      style={{ background: colors[i] }}
                    />
                    {a}
                  </span>
                ))}
              </div>
              <div className="obs-guide">
                <p>
                  Tamanho: volume de publicações simuladas.
                </p>
                <p>
                  Cor: eixo estratégico.
                </p>
              </div>
            </div>
            {/* 04. Area principal */}
            <div className="obs-grid">
              {/* Visualizacao tridimensional */}
              <div className="obs-visualization">
                <div
                  ref={sphere}
                  id="sphere"
                  className="sphere"
                  role="group"
                  aria-label="Esfera de temas"
                >
                  {items.map(t => (
                    <button
                      type="button"
                      key={t.name}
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
